import math
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np

# Maximum records to return in previews to protect context window
MAX_RECORD_LIMIT = 50
DEFAULT_RECORD_LIMIT = 10

def _clean_value(val: Any) -> Any:
    """Helper to convert pandas/numpy types into JSON-serializable primitives."""
    if pd.isna(val) or val is None:
        return None
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        if math.isnan(val) or math.isinf(val):
            return None
        return round(float(val), 4)
    if isinstance(val, (pd.Timestamp, np.datetime64)):
        return str(val)
    return str(val)

def _clean_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [{str(k): _clean_value(v) for k, v in rec.items()} for rec in records]


class ToolRegistry:
    """Central registry for secure, validated data-analysis tools callable by LLMs."""
    
    def __init__(self):
        self._tools = {}
        self._schemas = {}
        self._register_default_tools()

    def register(self, name: str, description: str, parameters: dict, func: callable):
        self._tools[name] = func
        self._schemas[name] = {
            "name": name,
            "description": description,
            "parameters": parameters
        }

    def get_tool_names(self) -> List[str]:
        return list(self._tools.keys())

    def get_schemas(self) -> List[dict]:
        return list(self._schemas.values())

    def get_gemini_declarations(self) -> List[dict]:
        """Returns schemas formatted for Gemini function_declarations."""
        declarations = []
        for name, spec in self._schemas.items():
            declarations.append({
                "name": name,
                "description": spec["description"],
                "parameters": spec["parameters"]
            })
        return declarations

    def get_openai_tools(self) -> List[dict]:
        """Returns schemas formatted for OpenAI / Ollama tool-calling API."""
        tools = []
        for name, spec in self._schemas.items():
            tools.append({
                "type": "function",
                "function": {
                    "name": name,
                    "description": spec["description"],
                    "parameters": spec["parameters"]
                }
            })
        return tools

    def execute(self, tool_name: str, args: Dict[str, Any], df: pd.DataFrame) -> Dict[str, Any]:
        """Validates arguments, executes the tool against the DataFrame, and returns safe structured output."""
        if tool_name not in self._tools:
            return {
                "status": "error",
                "tool": tool_name,
                "error": f"Tool '{tool_name}' not found. Available tools: {', '.join(self.get_tool_names())}"
            }

        if df is None or not isinstance(df, pd.DataFrame):
            return {
                "status": "error",
                "tool": tool_name,
                "error": "Dataset is not loaded or invalid."
            }

        func = self._tools[tool_name]
        try:
            result = func(df=df, **args)
            return {
                "status": "success",
                "tool": tool_name,
                "result": result
            }
        except TypeError as e:
            return {
                "status": "error",
                "tool": tool_name,
                "error": f"Invalid arguments provided for tool '{tool_name}': {str(e)}"
            }
        except ValueError as e:
            return {
                "status": "error",
                "tool": tool_name,
                "error": str(e)
            }
        except Exception as e:
            return {
                "status": "error",
                "tool": tool_name,
                "error": f"Execution failed in '{tool_name}': {str(e)}"
            }

    def _register_default_tools(self):
        # 1. inspect_dataset
        self.register(
            name="inspect_dataset",
            description="Inspect the dataset structure: returns row/column count, column names, data types, missing value counts, and descriptive statistics.",
            parameters={
                "type": "OBJECT",
                "properties": {},
                "required": []
            },
            func=tool_inspect_dataset
        )

        # 2. calculate_aggregate
        self.register(
            name="calculate_aggregate",
            description="Calculate an aggregate metric (sum, mean, count, min, max, median, std) on a specific dataset column.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "column": {
                        "type": "STRING",
                        "description": "The exact name of the column to aggregate."
                    },
                    "operation": {
                        "type": "STRING",
                        "description": "Aggregation operation to perform: 'sum', 'mean', 'count', 'min', 'max', 'median', or 'std'."
                    }
                },
                "required": ["column", "operation"]
            },
            func=tool_calculate_aggregate
        )

        # 3. group_and_aggregate
        self.register(
            name="group_and_aggregate",
            description="Group the dataset by a categorical/label column and calculate an aggregate on a target numeric column.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "group_by": {
                        "type": "STRING",
                        "description": "Column to group by (e.g. 'region', 'category', 'status')."
                    },
                    "column": {
                        "type": "STRING",
                        "description": "Column to aggregate (e.g. 'revenue', 'units_sold', 'sales')."
                    },
                    "operation": {
                        "type": "STRING",
                        "description": "Aggregation operation: 'sum', 'mean', 'count', 'min', 'max', or 'median'."
                    },
                    "limit": {
                        "type": "INTEGER",
                        "description": "Maximum number of top grouped records to return (default 10, max 50)."
                    }
                },
                "required": ["group_by", "column", "operation"]
            },
            func=tool_group_and_aggregate
        )

        # 4. filter_dataset
        self.register(
            name="filter_dataset",
            description="Filter dataset rows based on a column condition using comparison operators (==, !=, >, <, >=, <=, contains).",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "column": {
                        "type": "STRING",
                        "description": "The column to filter on."
                    },
                    "operator": {
                        "type": "STRING",
                        "description": "Comparison operator: '==', '!=', '>', '<', '>=', '<=', or 'contains'."
                    },
                    "value": {
                        "type": "STRING",
                        "description": "Value to compare against (will be converted automatically to numeric if column is numeric)."
                    },
                    "limit": {
                        "type": "INTEGER",
                        "description": "Maximum number of filtered rows to return in preview (default 10, max 50)."
                    }
                },
                "required": ["column", "operator", "value"]
            },
            func=tool_filter_dataset
        )

        # 5. sort_dataset
        self.register(
            name="sort_dataset",
            description="Sort the dataset by a specific column in ascending or descending order.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "column": {
                        "type": "STRING",
                        "description": "The column to sort by."
                    },
                    "descending": {
                        "type": "BOOLEAN",
                        "description": "True for descending order (highest first), False for ascending (lowest first)."
                    },
                    "limit": {
                        "type": "INTEGER",
                        "description": "Maximum number of sorted rows to return in preview (default 10, max 50)."
                    }
                },
                "required": ["column"]
            },
            func=tool_sort_dataset
        )

        # 6. get_top_bottom_records
        self.register(
            name="get_top_bottom_records",
            description="Retrieve the top or bottom N records ranked by a specific numeric column.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "column": {
                        "type": "STRING",
                        "description": "The column to rank by."
                    },
                    "n": {
                        "type": "INTEGER",
                        "description": "Number of records to retrieve (default 5, max 25)."
                    },
                    "order": {
                        "type": "STRING",
                        "description": "'top' for highest values, 'bottom' for lowest values."
                    }
                },
                "required": ["column"]
            },
            func=tool_get_top_bottom_records
        )

        # 7. correlation_analysis
        self.register(
            name="correlation_analysis",
            description="Calculate Pearson correlation coefficients between numerical columns in the dataset.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "columns": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                        "description": "Optional list of numeric columns to correlate. If omitted, all numeric columns are used."
                    }
                },
                "required": []
            },
            func=tool_correlation_analysis
        )

        # 8. generate_chart
        self.register(
            name="generate_chart",
            description="Generate structured chart data for frontend visualization (Bar, Line, Area, or Pie charts). Aggregates data and formats it with labels and values.",
            parameters={
                "type": "OBJECT",
                "properties": {
                    "label_column": {
                        "type": "STRING",
                        "description": "Column to use for category labels or slices (e.g. 'product_line', 'city', 'payment')."
                    },
                    "value_column": {
                        "type": "STRING",
                        "description": "Numeric column to aggregate for values (e.g. 'total', 'quantity', 'gross_income')."
                    },
                    "chart_type": {
                        "type": "STRING",
                        "description": "Recommended chart visualization type: 'bar', 'line', 'area', or 'pie'."
                    },
                    "operation": {
                        "type": "STRING",
                        "description": "Aggregation operation: 'sum', 'mean', 'count', 'min', or 'max'."
                    },
                    "title": {
                        "type": "STRING",
                        "description": "Brief descriptive title for the chart."
                    },
                    "limit": {
                        "type": "INTEGER",
                        "description": "Maximum data points to plot (default 10, max 30)."
                    }
                },
                "required": ["label_column", "value_column"]
            },
            func=tool_generate_chart
        )


# ==========================================
# Individual Tool Implementations
# ==========================================

def _find_column(df: pd.DataFrame, col_name: str) -> str:
    """Finds a column name in df, with case-insensitive and stripped fallback."""
    if col_name in df.columns:
        return col_name
    cleaned = col_name.strip().lower()
    for c in df.columns:
        if c.strip().lower() == cleaned:
            return c
    available = ", ".join([f"'{c}'" for c in df.columns])
    raise ValueError(f"Column '{col_name}' does not exist in dataset. Available columns are: {available}")


def tool_inspect_dataset(df: pd.DataFrame) -> Dict[str, Any]:
    if df.empty:
        return {
            "total_rows": 0,
            "total_columns": 0,
            "columns": [],
            "message": "Dataset is empty."
        }

    dtypes_dict = {col: str(dtype) for col, dtype in df.dtypes.items()}
    missing_dict = {col: int(df[col].isna().sum()) for col in df.columns}
    
    # Numerical summaries
    num_cols = df.select_dtypes(include=[np.number]).columns
    stats = {}
    for col in num_cols:
        series = df[col].dropna()
        if not series.empty:
            stats[col] = {
                "min": _clean_value(series.min()),
                "max": _clean_value(series.max()),
                "mean": _clean_value(series.mean()),
                "median": _clean_value(series.median()),
                "std": _clean_value(series.std()) if len(series) > 1 else 0.0
            }

    sample_preview = _clean_records(df.head(3).to_dict(orient="records"))

    return {
        "total_rows": int(len(df)),
        "total_columns": int(len(df.columns)),
        "columns": list(df.columns),
        "data_types": dtypes_dict,
        "missing_values": missing_dict,
        "numerical_statistics": stats,
        "sample_preview": sample_preview
    }


def tool_calculate_aggregate(df: pd.DataFrame, column: str, operation: str) -> Dict[str, Any]:
    col = _find_column(df, column)
    op = operation.strip().lower()
    
    valid_ops = {"sum", "mean", "count", "min", "max", "median", "std"}
    if op not in valid_ops:
        raise ValueError(f"Unsupported operation '{operation}'. Supported operations: {', '.join(sorted(valid_ops))}")

    if df.empty:
        return {"column": col, "operation": op, "result": None, "rows_analyzed": 0}

    series = df[col]
    
    if op != "count" and not pd.api.types.is_numeric_dtype(series):
        # Try converting to numeric
        converted = pd.to_numeric(series, errors="coerce")
        if converted.dropna().empty:
            raise ValueError(f"Column '{col}' is not numeric and cannot be aggregated with '{op}'.")
        series = converted

    series_valid = series.dropna()
    if series_valid.empty:
        return {"column": col, "operation": op, "result": None, "rows_analyzed": 0}

    if op == "sum":
        res = series_valid.sum()
    elif op == "mean":
        res = series_valid.mean()
    elif op == "count":
        res = len(series_valid)
    elif op == "min":
        res = series_valid.min()
    elif op == "max":
        res = series_valid.max()
    elif op == "median":
        res = series_valid.median()
    elif op == "std":
        res = series_valid.std() if len(series_valid) > 1 else 0.0

    return {
        "column": col,
        "operation": op,
        "result": _clean_value(res),
        "rows_analyzed": int(len(series_valid))
    }


def tool_group_and_aggregate(
    df: pd.DataFrame, 
    group_by: str, 
    column: str, 
    operation: str = "sum", 
    limit: int = DEFAULT_RECORD_LIMIT
) -> Dict[str, Any]:
    grp_col = _find_column(df, group_by)
    agg_col = _find_column(df, column)
    op = operation.strip().lower()
    
    valid_ops = {"sum", "mean", "count", "min", "max", "median"}
    if op not in valid_ops:
        raise ValueError(f"Unsupported operation '{operation}'. Supported: {', '.join(sorted(valid_ops))}")

    if df.empty:
        return {"group_by": grp_col, "column": agg_col, "operation": op, "groups": [], "chart_data": []}

    target_df = df[[grp_col, agg_col]].dropna(subset=[grp_col]).copy()
    if op != "count" and not pd.api.types.is_numeric_dtype(target_df[agg_col]):
        target_df[agg_col] = pd.to_numeric(target_df[agg_col], errors="coerce")
        target_df = target_df.dropna(subset=[agg_col])

    if target_df.empty:
        return {"group_by": grp_col, "column": agg_col, "operation": op, "groups": [], "chart_data": []}

    grouped = target_df.groupby(grp_col)[agg_col].agg(op).reset_index()
    # Sort descending by the aggregate value
    grouped = grouped.sort_values(by=agg_col, ascending=False)
    
    max_limit = min(max(1, int(limit)), MAX_RECORD_LIMIT)
    limited_grouped = grouped.head(max_limit)

    chart_data = []
    groups_list = []
    for _, row in limited_grouped.iterrows():
        label_val = str(row[grp_col])
        num_val = _clean_value(row[agg_col])
        chart_data.append({"label": label_val, "value": num_val if num_val is not None else 0})
        groups_list.append({"group": label_val, "value": num_val})

    return {
        "group_by": grp_col,
        "column": agg_col,
        "operation": op,
        "total_groups_found": int(len(grouped)),
        "groups": groups_list,
        "chart_data": chart_data
    }


def tool_filter_dataset(
    df: pd.DataFrame, 
    column: str, 
    operator: str, 
    value: Any, 
    limit: int = DEFAULT_RECORD_LIMIT
) -> Dict[str, Any]:
    col = _find_column(df, column)
    op = operator.strip().lower()
    
    valid_ops = {"==", "!=", ">", "<", ">=", "<=", "contains", "in"}
    if op not in valid_ops:
        raise ValueError(f"Unsupported operator '{operator}'. Supported: {', '.join(sorted(valid_ops))}")

    if df.empty:
        return {"column": col, "operator": op, "value": value, "matching_count": 0, "preview": []}

    series = df[col]

    # Type handling
    if pd.api.types.is_numeric_dtype(series):
        try:
            typed_val = float(value)
        except (ValueError, TypeError):
            typed_val = value
    else:
        typed_val = str(value)

    if op == "==":
        mask = (series == typed_val)
    elif op == "!=":
        mask = (series != typed_val)
    elif op == ">":
        mask = (series > typed_val)
    elif op == "<":
        mask = (series < typed_val)
    elif op == ">=":
        mask = (series >= typed_val)
    elif op == "<=":
        mask = (series <= typed_val)
    elif op == "contains":
        mask = series.astype(str).str.contains(str(value), case=False, na=False)
    elif op == "in":
        if isinstance(value, str):
            vals = [v.strip() for v in value.split(",")]
        elif isinstance(value, list):
            vals = value
        else:
            vals = [value]
        mask = series.isin(vals)

    filtered = df[mask]
    max_limit = min(max(1, int(limit)), MAX_RECORD_LIMIT)
    preview = _clean_records(filtered.head(max_limit).to_dict(orient="records"))

    return {
        "column": col,
        "operator": op,
        "comparison_value": value,
        "matching_count": int(len(filtered)),
        "total_rows": int(len(df)),
        "preview": preview
    }


def tool_sort_dataset(
    df: pd.DataFrame, 
    column: str, 
    descending: bool = True, 
    limit: int = DEFAULT_RECORD_LIMIT
) -> Dict[str, Any]:
    col = _find_column(df, column)
    if df.empty:
        return {"column": col, "descending": descending, "total_rows": 0, "records": []}

    sorted_df = df.sort_values(by=col, ascending=not descending)
    max_limit = min(max(1, int(limit)), MAX_RECORD_LIMIT)
    records = _clean_records(sorted_df.head(max_limit).to_dict(orient="records"))

    return {
        "column": col,
        "descending": bool(descending),
        "total_rows": int(len(df)),
        "returned_count": len(records),
        "records": records
    }


def tool_get_top_bottom_records(
    df: pd.DataFrame, 
    column: str, 
    n: int = 5, 
    order: str = "top"
) -> Dict[str, Any]:
    col = _find_column(df, column)
    ord_clean = order.strip().lower()
    if ord_clean not in {"top", "bottom"}:
        raise ValueError("Parameter 'order' must be either 'top' or 'bottom'.")

    limit_n = min(max(1, int(n)), 25)
    if df.empty:
        return {"column": col, "order": ord_clean, "records": []}

    ascending = (ord_clean == "bottom")
    sorted_df = df.sort_values(by=col, ascending=ascending)
    records = _clean_records(sorted_df.head(limit_n).to_dict(orient="records"))

    return {
        "column": col,
        "order": ord_clean,
        "count": len(records),
        "records": records
    }


def tool_correlation_analysis(
    df: pd.DataFrame, 
    columns: Optional[List[str]] = None
) -> Dict[str, Any]:
    if df.empty:
        return {"message": "Dataset is empty.", "correlation_matrix": {}}

    if columns:
        selected_cols = [_find_column(df, c) for c in columns]
    else:
        selected_cols = list(df.select_dtypes(include=[np.number]).columns[:8])

    if len(selected_cols) < 2:
        raise ValueError("At least 2 numeric columns are required to compute correlation analysis.")

    num_df = df[selected_cols].apply(pd.to_numeric, errors="coerce")
    corr_matrix = num_df.corr().round(4)
    
    # Format cleanly as nested dict
    corr_dict = {}
    for col1 in corr_matrix.columns:
        corr_dict[col1] = {}
        for col2 in corr_matrix.index:
            corr_dict[col1][col2] = _clean_value(corr_matrix.loc[col2, col1])

    return {
        "columns_analyzed": selected_cols,
        "correlation_matrix": corr_dict
    }


def tool_generate_chart(
    df: pd.DataFrame, 
    label_column: str, 
    value_column: str, 
    chart_type: str = "bar", 
    operation: str = "sum", 
    limit: int = 10,
    title: Optional[str] = None
) -> Dict[str, Any]:
    label_col = _find_column(df, label_column)
    val_col = _find_column(df, value_column)
    
    ctype = chart_type.strip().lower()
    if ctype not in {"bar", "line", "area", "pie"}:
        ctype = "bar"

    op = operation.strip().lower()
    valid_ops = {"sum", "mean", "count", "min", "max"}
    if op not in valid_ops:
        op = "sum"

    if df.empty:
        return {
            "chart_type": ctype,
            "title": title or f"{val_col} by {label_col}",
            "chart_data": []
        }

    target = df[[label_col, val_col]].dropna(subset=[label_col]).copy()
    if op != "count" and not pd.api.types.is_numeric_dtype(target[val_col]):
        target[val_col] = pd.to_numeric(target[val_col], errors="coerce")
        target = target.dropna(subset=[val_col])

    if target.empty:
        return {
            "chart_type": ctype,
            "title": title or f"{val_col} by {label_col}",
            "chart_data": []
        }

    grouped = target.groupby(label_col)[val_col].agg(op).reset_index()
    if ctype != "line":
        grouped = grouped.sort_values(by=val_col, ascending=False)
    
    max_pts = min(max(1, int(limit)), 30)
    grouped = grouped.head(max_pts)

    chart_data = []
    for _, row in grouped.iterrows():
        lbl = str(row[label_col])
        v = _clean_value(row[val_col])
        chart_data.append({
            "label": lbl,
            "value": v if v is not None else 0
        })

    return {
        "chart_type": ctype,
        "title": title or f"{op.capitalize()} of {val_col} by {label_col}",
        "label_column": label_col,
        "value_column": val_col,
        "operation": op,
        "data_points": len(chart_data),
        "chart_data": chart_data
    }


# Singleton registry instance for backend use
registry = ToolRegistry()
