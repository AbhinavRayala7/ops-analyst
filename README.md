# OpsAnalyst Data Agent

An interactive operational analytics agent and dashboard that turns raw tabular data (CSV/Excel) into automated Python-driven summaries, statistical insights, and dynamic charts using **FastAPI**, **React + TypeScript**, **Recharts**, and **Google Gemini API**.

---

## 🌟 Features
- **Instant Data Ingestion**: Drag & drop CSV or Excel files for real-time preview and schema inspection.
- **Autonomous Code Generation & Execution**: Gemini acts as a code-interpreter agent, dynamically generating pandas/numpy data processing scripts and executing them locally.
- **Interactive Visualizations**: Synthesizes structured data into interactive Bar, Line, and Area charts using Recharts.
- **Transparent Terminal Logs**: Inspect the generated Python code, reasoning, and standard execution output in real time.
- **Flexible API Key Configuration**: Provide your Gemini API key in the UI settings or configure it in the backend environment.

---

## 🛠️ Tech Stack
- **Frontend**: React, TypeScript, Vite, Recharts, Lucide Icons
- **Backend**: FastAPI, Uvicorn, Pandas, OpenPyXL, NumPy
- **AI/LLM**: Google Generative AI (Gemini) SDK

---

## 🚀 Quickstart Guide

### Prerequisites
- Python 3.10+
- Node.js 18+ and npm
- A Google Gemini API key (from [Google AI Studio](https://aistudio.google.com/))

### 1. Backend Setup
```bash
cd backend

# Create and activate a virtual environment (optional)
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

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

## 📄 License
MIT License
