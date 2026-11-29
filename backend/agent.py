import time
import json
import logging
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import google.generativeai as genai
from google.generativeai import protos
from tools import ToolRegistry, registry

logger = logging.getLogger("opsanalyst.agent")
logger.setLevel(logging.INFO)

MAX_AGENT_ITERATIONS = 5

def _clean_proto_args(args: Any) -> Dict[str, Any]:
    """Convert Gemini Protobuf MapComposite arguments into standard Python dict."""
    if not args:
        return {}
    result = {}
    for k, v in args.items():
        if isinstance(v, float) and v.is_integer():
            result[k] = int(v)
        else:
            result[k] = v
    return result

def _generate_step_summary(tool_name: str, args: Dict[str, Any], result_obj: Dict[str, Any]) -> str:
    """Generate a clean, readable one-line summary for user execution traces."""
    if result_obj.get("status") == "error":
        return f"Error: {result_obj.get('error', 'Execution failed')}"

    res = result_obj.get("result", {})
    if tool_name == "inspect_dataset":
        rows = res.get("total_rows", 0)
        cols = res.get("total_columns", 0)
        return f"Inspected dataset structure ({rows} rows, {cols} columns detected)."

    elif tool_name == "calculate_aggregate":
        col = res.get("column", "")
        op = res.get("operation", "")
        val = res.get("result")
        return f"Calculated {op} on '{col}': {val} (over {res.get('rows_analyzed', 0)} rows)."

    elif tool_name == "group_and_aggregate":
        grp = res.get("group_by", "")
        col = res.get("column", "")
        op = res.get("operation", "")
        total = res.get("total_groups_found", 0)
        return f"Grouped by '{grp}' and computed {op} of '{col}' ({total} groups found)."

    elif tool_name == "filter_dataset":
        col = res.get("column", "")
        op = res.get("operator", "")
        val = res.get("value")
        rem = res.get("remaining_rows", 0)
        return f"Filtered '{col}' {op} {val} -> {rem} matching records."

    elif tool_name == "sort_dataset":
        col = res.get("by_column", "")
        asc = res.get("ascending", True)
        direction = "ascending" if asc else "descending"
        return f"Sorted dataset by '{col}' ({direction})."

    elif tool_name == "get_top_bottom_records":
        col = res.get("column", "")
        mode = res.get("mode", "top")
        n = res.get("n", 5)
        return f"Retrieved {mode} {n} records sorted by '{col}'."

    elif tool_name == "correlation_analysis":
        c1 = res.get("column1", "")
        c2 = res.get("column2", "")
        corr = res.get("pearson_correlation")
        return f"Correlation between '{c1}' and '{c2}': {corr}."

    elif tool_name == "generate_chart":
        ctype = res.get("chart_type", "bar")
        lbl = res.get("label_column", "")
        val = res.get("value_column", "")
        pts = res.get("points_count", 0)
        return f"Prepared {ctype} chart mapping '{lbl}' -> '{val}' ({pts} data points)."

    return f"Executed {tool_name} successfully."


class DataAgent:
    """Intelligent Data Agent supporting Gemini Tool Calling and Local Ollama."""

    def __init__(self, client: Any = None, tool_registry: ToolRegistry = registry, model_name: str = "gemini-3.6-flash", provider: str = "gemini"):
        self.client = client
        self.registry = tool_registry
        self.model_name = model_name
        self.provider = provider  # "gemini" or "ollama"

    def run(self, query: str, df: pd.DataFrame, max_iterations: int = MAX_AGENT_ITERATIONS) -> Dict[str, Any]:
        if self.provider == "ollama":
            return self._run_ollama(query, df, max_iterations)
        return self._run_gemini(query, df, max_iterations)

    def _get_system_instruction(self, df: pd.DataFrame) -> str:
        columns = list(df.columns)
        dtypes_str = ", ".join([f"{c} ({t})" for c, t in df.dtypes.items()])
        sample_rows = df.head(2).to_dict(orient="records")

        return f"""You are OpsAnalyst, an expert AI Data Science and Business Intelligence Agent.
You have access to a loaded dataset with {len(df)} rows.
Columns: {columns}
Data types: {dtypes_str}
Sample data: {sample_rows}

Guidelines:
1. Always use the available tools to inspect, calculate, filter, group, sort, correlate, or visualize data.
2. Never invent, hallucinate, or assume numbers. Rely strictly on data returned by tool calls.
3. If the user asks for a chart, visualization, or plot, call 'generate_chart' with appropriate label and value columns.
4. When you have collected all required information to answer the user's question, synthesize a clear, executive, human-readable summary.
5. If the user asks a general question (e.g. greeting or capabilities) that requires no data, answer directly without invoking tools."""

    def _run_ollama(self, query: str, df: pd.DataFrame, max_iterations: int = MAX_AGENT_ITERATIONS) -> Dict[str, Any]:
        """Executes agent loop using local Ollama model via OpenAI-compatible tool calling."""
        system_instruction = self._get_system_instruction(df)
        tools = self.registry.get_openai_tools()
        ollama_url = "http://127.0.0.1:11434/v1/chat/completions"

        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": query}
        ]

        execution_trace: List[Dict[str, Any]] = []
        chart_data: Optional[List[Dict[str, Any]]] = None
        seen_calls: List[Tuple[str, str]] = []
        final_answer = ""
        iterations = 0

        for it in range(max_iterations):
            iterations += 1
            payload = {
                "model": self.model_name or "llama3.2",
                "messages": messages,
                "tools": tools,
                "stream": False,
                "temperature": 0.0
            }

            try:
                req = urllib.request.Request(
                    ollama_url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=120) as resp:
                    resp_data = json.loads(resp.read().decode("utf-8"))
            except Exception as e:
                logger.error(f"Ollama request error: {str(e)}")
                return {
                    "answer": f"Error connecting to local Ollama server at http://127.0.0.1:11434: {str(e)}. Make sure Ollama is running.",
                    "execution_trace": execution_trace,
                    "chart_data": chart_data,
                    "iterations": iterations
                }

            choices = resp_data.get("choices", [])
            if not choices:
                break

            msg = choices[0].get("message", {})
            messages.append(msg)

            tool_calls = msg.get("tool_calls", [])
            if not tool_calls:
                final_answer = msg.get("content", "").strip()
                break

            for tc in tool_calls:
                func = tc.get("function", {})
                tool_name = func.get("name", "")
                raw_args = func.get("arguments", "{}")
                if isinstance(raw_args, str):
                    try:
                        tool_args = json.loads(raw_args)
                    except:
                        tool_args = {}
                else:
                    tool_args = raw_args or {}

                call_sig = (tool_name, json.dumps(tool_args, sort_keys=True))
                if seen_calls.count(call_sig) >= 2:
                    tool_result = {
                        "status": "error",
                        "tool": tool_name,
                        "error": "Repeated call detected. Synthesize final answer."
                    }
                    duration_ms = 0.0
                else:
                    seen_calls.append(call_sig)
                    start_time = time.time()
                    tool_result = self.registry.execute(tool_name=tool_name, args=tool_args, df=df)
                    duration_ms = round((time.time() - start_time) * 1000, 2)

                if tool_result.get("status") == "success":
                    res_body = tool_result.get("result", {})
                    if "chart_data" in res_body and res_body["chart_data"]:
                        chart_data = res_body["chart_data"]

                summary = _generate_step_summary(tool_name, tool_args, tool_result)
                execution_trace.append({
                    "step": len(execution_trace) + 1,
                    "tool": tool_name,
                    "arguments": tool_args,
                    "status": tool_result.get("status", "error"),
                    "summary": summary,
                    "result": tool_result.get("result") if tool_result.get("status") == "success" else {"error": tool_result.get("error")},
                    "duration_ms": duration_ms
                })

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id", f"call_{len(execution_trace)}"),
                    "name": tool_name,
                    "content": json.dumps(tool_result)
                })

        if not final_answer:
            if execution_trace:
                summaries = [f"- {t['summary']}" for t in execution_trace]
                final_answer = f"Completed {len(execution_trace)} local analysis step(s):\n" + "\n".join(summaries)
            else:
                final_answer = "Analysis completed. No additional data or operations were required."

        return {
            "answer": final_answer,
            "execution_trace": execution_trace,
            "chart_data": chart_data,
            "iterations": iterations
        }

    def _run_gemini(self, query: str, df: pd.DataFrame, max_iterations: int = MAX_AGENT_ITERATIONS) -> Dict[str, Any]:
        """Executes the agent tool-calling loop using Google Gemini."""
        system_instruction = self._get_system_instruction(df)

        declarations = self.registry.get_gemini_declarations()
        tool_declarations = [genai.protos.FunctionDeclaration(**d) for d in declarations]
        gemini_tools = [genai.protos.Tool(function_declarations=tool_declarations)]

        model = self.client.GenerativeModel(
            model_name=self.model_name,
            tools=gemini_tools,
            system_instruction=system_instruction
        )

        chat = model.start_chat(enable_automatic_function_calling=False)

        execution_trace: List[Dict[str, Any]] = []
        chart_data: Optional[List[Dict[str, Any]]] = None
        seen_calls: List[Tuple[str, str]] = []
        final_answer = ""
        iterations = 0

        response = chat.send_message(query)

        for it in range(max_iterations):
            iterations += 1
            if not response.candidates:
                break

            candidate = response.candidates[0]
            parts = candidate.content.parts if candidate.content else []

            function_calls = [p.function_call for p in parts if p.function_call and p.function_call.name]

            if not function_calls:
                text_parts = [p.text for p in parts if p.text]
                if text_parts:
                    final_answer = "".join(text_parts).strip()
                break

            function_response_parts: List[protos.Part] = []
            
            for fc in function_calls:
                tool_name = fc.name
                tool_args = _clean_proto_args(fc.args)

                call_sig = (tool_name, json.dumps(tool_args, sort_keys=True))
                if seen_calls.count(call_sig) >= 2:
                    logger.warning(f"Loop detected on tool {tool_name} with args {tool_args}")
                    tool_result = {
                        "status": "error",
                        "tool": tool_name,
                        "error": f"Tool '{tool_name}' was called repeatedly with identical parameters. Please synthesize your final answer with the available data."
                    }
                    duration_ms = 0.0
                else:
                    seen_calls.append(call_sig)
                    start_time = time.time()
                    tool_result = self.registry.execute(tool_name=tool_name, args=tool_args, df=df)
                    duration_ms = round((time.time() - start_time) * 1000, 2)

                if tool_result.get("status") == "success":
                    res_body = tool_result.get("result", {})
                    if "chart_data" in res_body and res_body["chart_data"]:
                        chart_data = res_body["chart_data"]

                summary = _generate_step_summary(tool_name, tool_args, tool_result)
                execution_trace.append({
                    "step": len(execution_trace) + 1,
                    "tool": tool_name,
                    "arguments": tool_args,
                    "status": tool_result.get("status", "error"),
                    "summary": summary,
                    "result": tool_result.get("result") if tool_result.get("status") == "success" else {"error": tool_result.get("error")},
                    "duration_ms": duration_ms
                })

                fr_part = protos.Part(
                    function_response=protos.FunctionResponse(
                        name=tool_name,
                        response={"result": tool_result}
                    )
                )
                function_response_parts.append(fr_part)

            try:
                response = chat.send_message(function_response_parts)
            except Exception as e:
                logger.error(f"Error sending tool responses to Gemini: {str(e)}")
                final_answer = f"I executed the analysis tools, but encountered a communication error with the LLM: {str(e)}"
                break

        if not final_answer:
            if execution_trace:
                summaries = [f"- {t['summary']}" for t in execution_trace]
                final_answer = f"Completed {len(execution_trace)} analysis step(s):\n" + "\n".join(summaries)
            else:
                final_answer = "Analysis completed. No additional data or operations were required."

        return {
            "answer": final_answer,
            "execution_trace": execution_trace,
            "chart_data": chart_data,
            "iterations": iterations
        }
