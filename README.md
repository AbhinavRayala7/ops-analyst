# OpsAnalyst – AI Operations Data Agent (LLM Function Calling)

OpsAnalyst is an autonomous, AI-powered data-analysis application built with **React**, **TypeScript**, **FastAPI**, **Python**, **Pandas**, **Recharts**, and **Google Gemini API**. 

Unlike conventional chatbots that rely on fragile prompt engineering or dangerous `exec()` code evaluation, OpsAnalyst implements **genuine LLM Tool / Function Calling**: the LLM decides which tools to call and with what arguments based on the user's natural-language inquiry, the backend validates and executes the tools on the uploaded dataset, and the LLM formulates the final answer from actual returned results.

---

## 🌟 What is LLM Function Calling in OpsAnalyst?

In this project, the Gemini model (`gemini-3.6-flash`) is provided with a strongly-typed schema of predefined data-analysis tools. The interaction follows an agentic loop:

1. **Natural Language Inquiry**: The user asks a question (e.g. *"Which region generated the highest revenue?"*).
2. **LLM Decision**: Gemini analyzes the user's request against the active dataset schema and determines whether tools are required.
3. **Structured Function Call**: Gemini emits structured function calls (e.g. `group_and_aggregate(group_by="region", column="revenue", operation="sum")`).
4. **Backend Validation & Execution**: The central Tool Registry checks tool names, validates parameter types, confirms column existence against the active DataFrame, and executes the deterministic Python function safely.
5. **Tool Response Turn**: The structured execution result is returned to Gemini via a `function_response` turn.
6. **Multi-Turn Synthesis / Follow-up**: Gemini can trigger follow-up tools (e.g. sorting or visualization) or synthesize an executive summary.
7. **Interactive Recharts Visualization**: When visualization tools run, structured chart payloads (`[{label, value}]`) dynamically power responsive SVG Bar, Line, and Area charts.

---

## 🏗️ Architecture & Agent Execution Flow

```
                      User Question
                            │
                            ▼
               FastAPI Backend (/query)
                            │
                            ▼
              Gemini GenerativeModel
         (Equipped with Tool Declarations)
                            │
             ┌──────────────┴──────────────┐
             ▼                             ▼
       Direct Answer?              Function Call(s)?
       (e.g. Greeting)                     │
             │                             ▼
             │                   Central Tool Registry
             │                   ├── Schema Validation
             │                   ├── Column Existence Check
             │                   ├── Type Coercion & Bounds
             │                   └── Sandboxed Execution
             │                             │
             │                             ▼
             │                   Function Response Part
             │                             │
             │                             ▼
             └────────────────► Gemini Synthesis Loop
                                           │
                                           ▼
                                 Final Executive Answer
                                           +
                               Interactive Execution Trace
                                           +
                                Real Recharts Chart Data
```

---

## 🛠️ Tool Catalog

OpsAnalyst features a suite of predefined, safe data-analysis tools:

| Tool | Purpose | Key Arguments |
| :--- | :--- | :--- |
| `inspect_dataset` | Inspects dataset shape, column names, data types, missing value counts, and summary statistics. | None |
| `calculate_aggregate` | Computes aggregation metrics (`sum`, `mean`, `count`, `min`, `max`, `median`, `std`) on a column. | `column`, `operation` |
| `group_and_aggregate` | Groups data by a categorical column and aggregates a target numeric column with auto-sorting. | `group_by`, `column`, `operation`, `limit` |
| `filter_dataset` | Filters rows using comparison operators (`==`, `!=`, `>`, `<`, `>=`, `<=`, `contains`, `in`). | `column`, `operator`, `value`, `limit` |
| `sort_dataset` | Sorts dataset ascending or descending by a specified column. | `column`, `descending`, `limit` |
| `get_top_bottom_records` | Retrieves top or bottom N records ranked by a target numeric column. | `column`, `n`, `order` |
| `correlation_analysis` | Computes Pearson correlation matrix between numerical columns. | `columns` (optional) |
| `generate_chart` | Creates structured label/value data points for Recharts Bar, Line, and Area charts. | `label_column`, `value_column`, `chart_type`, `operation` |

---

## 🔒 Security & Safety Design

* **Zero Arbitrary Code Execution**: No `eval()` or `exec()` for AI-generated code.
* **Dataset Isolation**: Operations execute on copies and slices; original datasets are immutable.
* **Loop Protection**: Detects repeated identical tool calls and halts to prevent infinite loops.
* **Iteration Limits**: Hard cap of 5 agent iterations per query.
* **Context Truncation Guard**: Result sets are bounded (`limit`) to avoid context exhaustion.

---

## 🖥️ User Interface & Execution Trace

The frontend UI features a dedicated, expandable **LLM Tool-Calling Trace** for every query:
- **Step Number** & **Tool Badge**: Shows the exact sequence of tools selected by the model.
- **Status Indicator**: Clear visual badges (`success` / `error`).
- **Execution Duration**: Millisecond runtime measurement for backend execution.
- **Tool Arguments**: Formatted parameter values sent by the LLM.
- **Summary**: Concise, human-readable description of what the tool calculated.
- **Render Visualization Button**: Instantly plots real calculated data in the Recharts panel.

---

## 🚀 Quickstart Guide

### Prerequisites
- Python 3.10+
- Node.js 18+ and npm
- Google Gemini API key (from [Google AI Studio](https://aistudio.google.com/))

### 1. Backend Setup
```bash
cd backend

# Install dependencies
pip install fastapi uvicorn google-generativeai pandas openpyxl numpy

# Run the backend server (runs on http://localhost:8001)
python main.py
```

### 2. Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Run the development server (runs on http://localhost:5174)
npm run dev
```

Open [http://localhost:5174](http://localhost:5174) in your browser.

---

## 🧪 Running Automated Tests

OpsAnalyst includes a comprehensive test suite covering all 8 tools, argument validations, error boundaries, dataset safety, and mocked Gemini agent loops:

```bash
cd backend
python -m unittest discover -s tests -p "test_*.py" -v
```

All 27 unit and integration tests run in under 0.1s.

---

## 📄 License
MIT License
