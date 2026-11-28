import time
import json
import logging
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
        val = res.get("comparison_value", "")
        matched = res.get("matching_count", 0)
        return f"Filtered '{col}' {op} {val} (Matched {matched} records)."

    elif tool_name == "sort_dataset":
        col = res.get("column", "")
        desc = "descending" if res.get("descending") else "ascending"
        return f"Sorted records by '{col}' ({desc}, returned {res.get('returned_count', 0)} rows)."

    elif tool_name == "get_top_bottom_records":
        col = res.get("column", "")
        order = res.get("order", "top")
        cnt = res.get("count", 0)
        return f"Retrieved {order} {cnt} records ranked by '{col}'."

    elif tool_name == "correlation_analysis":
        cols = res.get("columns_analyzed", [])
        return f"Computed Pearson correlation matrix across {len(cols)} columns: {', '.join(cols)}."

    elif tool_name == "generate_chart":
        ctype = res.get("chart_type", "bar")
        lbl = res.get("label_column", "")
        val = res.get("value_column", "")
        pts = res.get("data_points", 0)
        return f"Generated {ctype} visualization for '{val}' by '{lbl}' ({pts} data points)."

    return f"Executed {tool_name} successfully."


class DataAgent:
    """Intelligent Data Agent powered by genuine Gemini Tool / Function Calling."""

    def __init__(self, client: Any, tool_registry: ToolRegistry = registry, model_name: str = "gemini-3.6-flash"):
        self.client = client
        self.registry = tool_registry
        self.model_name = model_name

    def run(self, query: str, df: pd.DataFrame, max_iterations: int = MAX_AGENT_ITERATIONS) -> Dict[str, Any]:
        """
        Executes the agent tool-calling loop:
        1. Formulates system instruction with dataset schema.
        2. Configures Gemini GenerativeModel with registered tool declarations.
        3. Loops while Gemini requests function calls (up to max_iterations).
        4. Validates and executes tool calls via the central registry.
        5. Sends structured results back to Gemini.
        6. Captures full execution trace and returns final answer + chart data.
        """
        # Step 0: Extract quick schema context for the prompt
        columns = list(df.columns)
        dtypes_str = ", ".join([f"{c} ({t})" for c, t in df.dtypes.items()])
        sample_rows = df.head(2).to_dict(orient="records")

        system_instruction = f"""You are OpsAnalyst, an expert AI Data Science and Business Intelligence Agent.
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

        # Prepare Gemini tools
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
        seen_calls: List[Tuple[str, str]] = []  # For loop detection
        final_answer = ""
        iterations = 0

        # Initial message
        response = chat.send_message(query)

        while iterations < max_iterations:
            iterations += 1
            
            # Check for candidate and function calls
            if not response.candidates or not response.candidates[0].content.parts:
                break

            parts = response.candidates[0].content.parts
            function_calls = [p.function_call for p in parts if p.function_call and p.function_call.name]

            # If no function calls, Gemini returned the final response text
            if not function_calls:
                text_parts = [p.text for p in parts if p.text]
                if text_parts:
                    final_answer = "".join(text_parts).strip()
                break

            # Execute all function calls requested in this turn
            function_response_parts: List[protos.Part] = []
            
            for fc in function_calls:
                tool_name = fc.name
                tool_args = _clean_proto_args(fc.args)

                # Loop detection: detect repeated identical calls
                call_sig = (tool_name, json.dumps(tool_args, sort_keys=True))
                if seen_calls.count(call_sig) >= 2:
                    logger.warning(f"Loop detected on tool {tool_name} with args {tool_args}")
                    tool_result = {
                        "status": "error",
                        "tool": tool_name,
                        "error": f"Tool '{tool_name}' was called repeatedly with identical parameters. Please synthesize your final answer with the available data."
                    }
                else:
                    seen_calls.append(call_sig)
                    start_time = time.time()
                    tool_result = self.registry.execute(tool_name=tool_name, args=tool_args, df=df)
                    duration_ms = round((time.time() - start_time) * 1000, 2)

                # Capture chart_data if produced
                if tool_result.get("status") == "success":
                    res_body = tool_result.get("result", {})
                    if "chart_data" in res_body and res_body["chart_data"]:
                        chart_data = res_body["chart_data"]

                # Log trace step
                summary = _generate_step_summary(tool_name, tool_args, tool_result)
                execution_trace.append({
                    "step": len(execution_trace) + 1,
                    "tool": tool_name,
                    "arguments": tool_args,
                    "status": tool_result.get("status", "error"),
                    "summary": summary,
                    "result": tool_result.get("result") if tool_result.get("status") == "success" else {"error": tool_result.get("error")},
                    "duration_ms": duration_ms if "duration_ms" in locals() else 0.0
                })

                # Build Gemini function response part
                fr_part = protos.Part(
                    function_response=protos.FunctionResponse(
                        name=tool_name,
                        response={"result": tool_result}
                    )
                )
                function_response_parts.append(fr_part)

            # Send function responses back to Gemini
            try:
                response = chat.send_message(function_response_parts)
            except Exception as e:
                logger.error(f"Error sending tool responses to Gemini: {str(e)}")
                final_answer = f"I executed the analysis tools, but encountered a communication error with the LLM: {str(e)}"
                break

        # If max iterations reached without final text, generate fallback summary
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
