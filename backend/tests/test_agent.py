import unittest
from unittest.mock import MagicMock, patch
import pandas as pd
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from agent import DataAgent
from tools import registry

class MockFunctionCall:
    def __init__(self, name: str, args: dict):
        self.name = name
        self.args = args

class MockPart:
    def __init__(self, text: str = None, function_call: MockFunctionCall = None):
        self.text = text
        self.function_call = function_call

class MockCandidate:
    def __init__(self, parts):
        self.content = MagicMock()
        self.content.parts = parts

class MockResponse:
    def __init__(self, parts):
        self.candidates = [MockCandidate(parts)]

class TestDataAgent(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame({
            "region": ["North", "South", "West", "North"],
            "revenue": [100.0, 300.0, 50.0, 150.0]
        })
        self.mock_client = MagicMock()
        self.mock_model = MagicMock()
        self.mock_chat = MagicMock()
        self.mock_client.GenerativeModel.return_value = self.mock_model
        self.mock_model.start_chat.return_value = self.mock_chat

    def test_agent_no_tool_call(self):
        # Gemini answers directly without calling any tools
        resp1 = MockResponse([MockPart(text="Hello! I am your AI sales assistant.")])
        self.mock_chat.send_message.return_value = resp1

        agent = DataAgent(client=self.mock_client, tool_registry=registry)
        result = agent.run("Hello there!", self.df)

        self.assertEqual(result["answer"], "Hello! I am your AI sales assistant.")
        self.assertEqual(len(result["execution_trace"]), 0)
        self.assertEqual(result["iterations"], 1)

    def test_agent_single_tool_call(self):
        # Turn 1: Gemini asks for calculate_aggregate
        fc = MockFunctionCall("calculate_aggregate", {"column": "revenue", "operation": "sum"})
        resp1 = MockResponse([MockPart(function_call=fc)])

        # Turn 2: Gemini receives tool response and answers
        resp2 = MockResponse([MockPart(text="The total sales revenue is $600.00.")])
        self.mock_chat.send_message.side_effect = [resp1, resp2]

        agent = DataAgent(client=self.mock_client, tool_registry=registry)
        result = agent.run("What is the total revenue?", self.df)

        self.assertEqual(result["answer"], "The total sales revenue is $600.00.")
        self.assertEqual(len(result["execution_trace"]), 1)
        step = result["execution_trace"][0]
        self.assertEqual(step["tool"], "calculate_aggregate")
        self.assertEqual(step["status"], "success")
        self.assertEqual(step["result"]["result"], 600.0)

    def test_agent_multiple_sequential_tool_calls(self):
        # Turn 1: group_and_aggregate
        fc1 = MockFunctionCall("group_and_aggregate", {"group_by": "region", "column": "revenue", "operation": "sum"})
        resp1 = MockResponse([MockPart(function_call=fc1)])

        # Turn 2: generate_chart
        fc2 = MockFunctionCall("generate_chart", {"label_column": "region", "value_column": "revenue", "chart_type": "bar"})
        resp2 = MockResponse([MockPart(function_call=fc2)])

        # Turn 3: Final synthesis
        resp3 = MockResponse([MockPart(text="South has the highest revenue with $300.")])
        self.mock_chat.send_message.side_effect = [resp1, resp2, resp3]

        agent = DataAgent(client=self.mock_client, tool_registry=registry)
        result = agent.run("Analyze revenue by region and plot a chart", self.df)

        self.assertEqual(len(result["execution_trace"]), 2)
        self.assertEqual(result["execution_trace"][0]["tool"], "group_and_aggregate")
        self.assertEqual(result["execution_trace"][1]["tool"], "generate_chart")
        self.assertIsNotNone(result["chart_data"])
        self.assertEqual(len(result["chart_data"]), 3)
        self.assertIn("South", result["answer"])

    def test_agent_tool_execution_failure_handling(self):
        # Gemini asks for a non-existent column
        fc = MockFunctionCall("calculate_aggregate", {"column": "profit_margin", "operation": "sum"})
        resp1 = MockResponse([MockPart(function_call=fc)])

        # Gemini receives the error message and explains it to the user
        resp2 = MockResponse([MockPart(text="The column 'profit_margin' was not found in the dataset.")])
        self.mock_chat.send_message.side_effect = [resp1, resp2]

        agent = DataAgent(client=self.mock_client, tool_registry=registry)
        result = agent.run("What is the total profit margin?", self.df)

        self.assertEqual(len(result["execution_trace"]), 1)
        step = result["execution_trace"][0]
        self.assertEqual(step["status"], "error")
        self.assertIn("does not exist", step["result"]["error"])
        self.assertIn("profit_margin", result["answer"])

    def test_agent_loop_protection(self):
        # Gemini calls the exact same tool repeatedly
        fc = MockFunctionCall("inspect_dataset", {})
        resp_call = MockResponse([MockPart(function_call=fc)])
        resp_final = MockResponse([MockPart(text="Dataset has 4 rows.")])
        
        # 3 calls then final
        self.mock_chat.send_message.side_effect = [resp_call, resp_call, resp_call, resp_final]

        agent = DataAgent(client=self.mock_client, tool_registry=registry)
        result = agent.run("Inspect data", self.df)

        # 3rd identical call triggers loop detector
        self.assertEqual(len(result["execution_trace"]), 3)
        third_call = result["execution_trace"][2]
        self.assertEqual(third_call["status"], "error")
        self.assertIn("repeatedly", third_call["result"]["error"])

    def test_agent_max_iteration_limit(self):
        # Infinitely calling tools
        fc = MockFunctionCall("inspect_dataset", {})
        infinite_resp = MockResponse([MockPart(function_call=fc)])
        self.mock_chat.send_message.return_value = infinite_resp

        agent = DataAgent(client=self.mock_client, tool_registry=registry)
        result = agent.run("Run analysis forever", self.df, max_iterations=3)

        self.assertEqual(result["iterations"], 3)
        self.assertIn("Completed", result["answer"])

if __name__ == "__main__":
    unittest.main()
