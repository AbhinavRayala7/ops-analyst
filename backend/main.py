import os
import io
import sys
import math
import json
import pandas as pd
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import google.generativeai as genai

from tools import registry, _clean_records
from agent import DataAgent

app = FastAPI(title="AI Operations & Sales Analyst Agent Backend")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_FILE = "uploaded_sales_data.csv"

def get_gemini_client(api_key: Optional[str] = None):
    key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise HTTPException(
            status_code=401, 
            detail="Gemini API Key missing. Configure it in the API-Key header or UI settings."
        )
    genai.configure(api_key=key)
    return genai

class QueryRequest(BaseModel):
    query: str
    api_key: Optional[str] = None
    provider: Optional[str] = "ollama"  # "ollama" (local) or "gemini" (cloud)
    model: Optional[str] = "llama3.2"

class ToolTraceStep(BaseModel):
    step: int
    tool: str
    arguments: Dict[str, Any]
    status: str
    summary: str
    result: Optional[Any] = None
    duration_ms: Optional[float] = None

class QueryResponse(BaseModel):
    answer: str
    execution_trace: List[ToolTraceStep] = []
    chart_data: Optional[List[Dict[str, Any]]] = None
    # Backward compatibility fields
    code: Optional[str] = ""
    execution_result: Optional[str] = ""

@app.post("/upload")
async def upload_dataset(
    file: UploadFile = File(...),
):
    ext = os.path.splitext(file.filename)[1].lower()
    contents = await file.read()
    
    try:
        if ext == ".csv":
            df = pd.read_csv(io.BytesIO(contents))
        elif ext in [".xls", ".xlsx"]:
            try:
                df = pd.read_excel(io.BytesIO(contents))
            except Exception:
                # Direct fallback parsing using openpyxl to bypass version check
                import openpyxl
                wb = openpyxl.load_workbook(io.BytesIO(contents), data_only=True)
                sheet = wb.active
                data = list(sheet.iter_rows(values_only=True))
                if not data:
                    raise ValueError("Uploaded Excel sheet contains no data.")
                headers = [str(c) if c is not None else f"col_{i}" for i, c in enumerate(data[0])]
                df = pd.DataFrame(data[1:], columns=headers)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Please upload a CSV or Excel file.")
        
        # Clean column names to valid strings
        df.columns = [str(c).strip() if c is not None and not (isinstance(c, float) and math.isnan(c)) else f"col_{i}" for i, c in enumerate(df.columns)]
        
        # Save as standard CSV
        df.to_csv(DATA_FILE, index=False)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse dataset: {str(e)}")

    info_buf = io.StringIO()
    df.info(buf=info_buf)
    
    clean_preview = _clean_records(df.head(3).to_dict(orient="records"))
    
    return {
        "filename": file.filename,
        "rows": len(df),
        "columns": [str(c) for c in df.columns],
        "schema": info_buf.getvalue(),
        "preview": clean_preview
    }

@app.get("/dataset-info")
async def get_dataset_info():
    if not os.path.exists(DATA_FILE):
        return {"status": "empty", "message": "No dataset uploaded yet."}
    
    try:
        df = pd.read_csv(DATA_FILE)
        clean_preview = _clean_records(df.head(5).to_dict(orient="records"))
        return {
            "status": "ready",
            "rows": len(df),
            "columns": [str(c) for c in df.columns],
            "preview": clean_preview
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/tools")
async def list_available_tools():
    """Returns the schemas of all registered data analysis tools."""
    return {
        "tools": registry.get_schemas(),
        "count": len(registry.get_tool_names())
    }

@app.post("/query", response_model=QueryResponse)
async def query_dataset(
    request: QueryRequest,
    x_api_key: Optional[str] = Header(None),
    api_key: Optional[str] = Header(None)
):
    provider = (request.provider or "ollama").lower()
    client = None
    
    if provider == "gemini":
        actual_key = request.api_key or x_api_key or api_key
        client = get_gemini_client(actual_key)

    if not os.path.exists(DATA_FILE):
        raise HTTPException(status_code=400, detail="No dataset uploaded. Please upload a CSV/Excel file first.")

    try:
        df = pd.read_csv(DATA_FILE)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read dataset: {str(e)}")

    if df.empty:
        raise HTTPException(status_code=400, detail="The uploaded dataset is empty.")

    # Initialize the LLM Tool-Calling Agent with requested provider
    model_name = request.model or ("llama3.2" if provider == "ollama" else "gemini-3.6-flash")
    agent = DataAgent(client=client, tool_registry=registry, model_name=model_name, provider=provider)

    try:
        agent_output = agent.run(query=request.query, df=df)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {str(e)}")

    # Format trace summaries for backward compatibility code display if desired
    synthetic_code = "\n".join([
        f"# Step {t['step']}: {t['tool']}({', '.join([f'{k}={repr(v)}' for k, v in t['arguments'].items()])})"
        for t in agent_output["execution_trace"]
    ])
    synthetic_result = "\n".join([
        f"[{t['status'].upper()}] {t['summary']}"
        for t in agent_output["execution_trace"]
    ])

    return {
        "answer": agent_output["answer"],
        "execution_trace": agent_output["execution_trace"],
        "chart_data": agent_output["chart_data"],
        "code": synthetic_code,
        "execution_result": synthetic_result
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8001, reload=True)
