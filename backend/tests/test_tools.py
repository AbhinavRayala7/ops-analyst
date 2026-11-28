import unittest
import pandas as pd
import numpy as np
import sys
import os

# Add parent directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tools import (
    registry,
    tool_inspect_dataset,
    tool_calculate_aggregate,
    tool_group_and_aggregate,
    tool_filter_dataset,
    tool_sort_dataset,
    tool_get_top_bottom_records,
    tool_correlation_analysis,
    tool_generate_chart
)

class TestDataTools(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame({
            "order_id": [1, 2, 3, 4, 5],
            "region": ["North", "South", "North", "West", "South"],
            "category": ["Tech", "Furniture", "Tech", "Office", "Furniture"],
            "revenue": [100.0, 200.0, 150.0, 50.0, 300.0],
            "units": [10, 20, 15, 5, 30],
            "notes": ["ok", "pending", None, "ok", "delivered"]
        })

    # 1. inspect_dataset
    def test_inspect_dataset_normal(self):
        res = tool_inspect_dataset(self.df)
        self.assertEqual(res["total_rows"], 5)
        self.assertEqual(res["total_columns"], 6)
        self.assertIn("revenue", res["columns"])
        self.assertEqual(res["missing_values"]["notes"], 1)
        self.assertIn("revenue", res["numerical_statistics"])

    def test_inspect_dataset_empty(self):
        empty_df = pd.DataFrame()
        res = tool_inspect_dataset(empty_df)
        self.assertEqual(res["total_rows"], 0)
        self.assertEqual(res["total_columns"], 0)

    # 2. calculate_aggregate
    def test_calculate_aggregate_operations(self):
        res_sum = tool_calculate_aggregate(self.df, "revenue", "sum")
        self.assertEqual(res_sum["result"], 800.0)

        res_mean = tool_calculate_aggregate(self.df, "revenue", "mean")
        self.assertEqual(res_mean["result"], 160.0)

        res_min = tool_calculate_aggregate(self.df, "revenue", "min")
        self.assertEqual(res_min["result"], 50.0)

        res_max = tool_calculate_aggregate(self.df, "revenue", "max")
        self.assertEqual(res_max["result"], 300.0)

        res_median = tool_calculate_aggregate(self.df, "revenue", "median")
        self.assertEqual(res_median["result"], 150.0)

        res_count = tool_calculate_aggregate(self.df, "notes", "count")
        self.assertEqual(res_count["result"], 4)

    def test_calculate_aggregate_invalid_column(self):
        with self.assertRaises(ValueError):
            tool_calculate_aggregate(self.df, "non_existent_column", "sum")

    def test_calculate_aggregate_unsupported_operation(self):
        with self.assertRaises(ValueError):
            tool_calculate_aggregate(self.df, "revenue", "cube_root")

    def test_calculate_aggregate_non_numeric(self):
        with self.assertRaises(ValueError):
            tool_calculate_aggregate(self.df, "region", "sum")

    # 3. group_and_aggregate
    def test_group_and_aggregate(self):
        res = tool_group_and_aggregate(self.df, group_by="region", column="revenue", operation="sum")
        self.assertEqual(res["group_by"], "region")
        self.assertEqual(res["column"], "revenue")
        self.assertEqual(res["total_groups_found"], 3)
        # North = 250, South = 500, West = 50. Sorted descending: South first
        self.assertEqual(res["groups"][0]["group"], "South")
        self.assertEqual(res["groups"][0]["value"], 500.0)
        self.assertEqual(len(res["chart_data"]), 3)

    def test_group_and_aggregate_invalid_column(self):
        with self.assertRaises(ValueError):
            tool_group_and_aggregate(self.df, group_by="invalid_col", column="revenue", operation="sum")

    # 4. filter_dataset
    def test_filter_dataset_operators(self):
        # ==
        eq_res = tool_filter_dataset(self.df, "region", "==", "North")
        self.assertEqual(eq_res["matching_count"], 2)

        # >
        gt_res = tool_filter_dataset(self.df, "revenue", ">", 150)
        self.assertEqual(gt_res["matching_count"], 2)  # 200 and 300

        # contains
        contains_res = tool_filter_dataset(self.df, "notes", "contains", "deliv")
        self.assertEqual(contains_res["matching_count"], 1)

    def test_filter_dataset_invalid_column(self):
        with self.assertRaises(ValueError):
            tool_filter_dataset(self.df, "ghost_column", "==", 10)

    def test_filter_dataset_unsupported_operator(self):
        with self.assertRaises(ValueError):
            tool_filter_dataset(self.df, "revenue", "regex_match", 100)

    # 5. sort_dataset
    def test_sort_dataset(self):
        res_desc = tool_sort_dataset(self.df, "revenue", descending=True, limit=2)
        self.assertEqual(res_desc["returned_count"], 2)
        self.assertEqual(res_desc["records"][0]["revenue"], 300.0)

        res_asc = tool_sort_dataset(self.df, "revenue", descending=False, limit=2)
        self.assertEqual(res_asc["records"][0]["revenue"], 50.0)

    # 6. get_top_bottom_records
    def test_get_top_bottom_records(self):
        top_res = tool_get_top_bottom_records(self.df, "revenue", n=2, order="top")
        self.assertEqual(len(top_res["records"]), 2)
        self.assertEqual(top_res["records"][0]["revenue"], 300.0)

        bottom_res = tool_get_top_bottom_records(self.df, "revenue", n=2, order="bottom")
        self.assertEqual(len(bottom_res["records"]), 2)
        self.assertEqual(bottom_res["records"][0]["revenue"], 50.0)

    def test_get_top_bottom_invalid_order(self):
        with self.assertRaises(ValueError):
            tool_get_top_bottom_records(self.df, "revenue", n=2, order="middle")

    # 7. correlation_analysis
    def test_correlation_analysis(self):
        res = tool_correlation_analysis(self.df, columns=["revenue", "units"])
        self.assertIn("correlation_matrix", res)
        self.assertIn("revenue", res["correlation_matrix"])
        self.assertEqual(res["correlation_matrix"]["revenue"]["revenue"], 1.0)

    def test_correlation_insufficient_columns(self):
        with self.assertRaises(ValueError):
            tool_correlation_analysis(self.df, columns=["revenue"])

    # 8. generate_chart
    def test_generate_chart(self):
        res = tool_generate_chart(self.df, label_column="region", value_column="revenue", chart_type="bar", operation="sum")
        self.assertEqual(res["chart_type"], "bar")
        self.assertEqual(res["data_points"], 3)
        self.assertEqual(res["chart_data"][0]["label"], "South")
        self.assertEqual(res["chart_data"][0]["value"], 500.0)

    # Registry Security & Execution
    def test_registry_execute_valid(self):
        res = registry.execute("calculate_aggregate", {"column": "revenue", "operation": "sum"}, self.df)
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["result"]["result"], 800.0)

    def test_registry_execute_unknown_tool(self):
        res = registry.execute("hack_database", {}, self.df)
        self.assertEqual(res["status"], "error")
        self.assertIn("not found", res["error"])

    def test_registry_execute_error_handling(self):
        res = registry.execute("calculate_aggregate", {"column": "nonexistent", "operation": "sum"}, self.df)
        self.assertEqual(res["status"], "error")
        self.assertIn("does not exist", res["error"])

    def test_dataset_isolation(self):
        # Verify original DataFrame values are untouched after running tools
        orig_copy = self.df.copy()
        registry.execute("filter_dataset", {"column": "revenue", "operator": ">", "value": 100}, self.df)
        registry.execute("sort_dataset", {"column": "revenue", "descending": True}, self.df)
        pd.testing.assert_frame_equal(self.df, orig_copy)

if __name__ == "__main__":
    unittest.main()
