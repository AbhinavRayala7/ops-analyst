import React, { useState, useEffect, useRef } from "react";
import { 
  Upload, 
  Send, 
  TrendingUp, 
  Key, 
  Database,
  BarChart4,
  Wrench,
  CheckCircle2,
  Clock,
  Sparkles,
  Info,
  X,
  ExternalLink,
  Loader2,
  Layers,
  Download,
  Printer
} from "lucide-react";
import { 
  ResponsiveContainer, 
  BarChart, 
  Bar, 
  XAxis, 
  YAxis, 
  Tooltip, 
  CartesianGrid, 
  LineChart, 
  Line, 
  AreaChart, 
  Area,
  PieChart,
  Pie,
  Cell,
  Legend
} from "recharts";
import "./App.css";

interface DatasetInfo {
  status: string;
  rows?: number;
  columns?: string[];
  preview?: any[];
}

interface ChartDataPoint {
  label: string;
  value: number;
}

interface ToolTraceStep {
  step: number;
  tool: string;
  arguments: Record<string, any>;
  status: string;
  summary: string;
  result?: any;
  duration_ms?: number;
}

interface Message {
  role: "user" | "assistant";
  content: string;
  execution_trace?: ToolTraceStep[];
  code?: string;
  execution_result?: string;
  chart_data?: ChartDataPoint[];
}

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || "http://127.0.0.1:8001";

const STARTER_PROMPTS = [
  "Compare total revenue and gross income by product line",
  "Show sales breakdown by payment method as a pie chart",
  "Rank branches by customer rating",
  "What is the average spending by customer type?",
  "Find top 5 highest single-invoice transactions"
];

const PIE_COLORS = ["#4F46E5", "#0284C7", "#10B981", "#F59E0B", "#EC4899", "#8B5CF6", "#14B8A6", "#F97316"];

function App() {
  const [dataset, setDataset] = useState<DatasetInfo>({ status: "empty" });
  const [apiKey, setApiKey] = useState<string>(() => localStorage.getItem("gemini_api_key") || "");
  const [provider, setProvider] = useState<"ollama" | "gemini">(() => (localStorage.getItem("ai_provider") as any) || "ollama");
  const [showKeyInput, setShowKeyInput] = useState(false);
  const [showAboutDev, setShowAboutDev] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content: "Welcome to SalesAnalyst! I am equipped with autonomous LLM data-analysis tools (inspect, aggregate, group, filter, sort, and chart generation). Upload a dataset or click any starter prompt below to begin!"
    }
  ]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [activeChartData, setActiveChartData] = useState<ChartDataPoint[] | null>(null);
  const [activeChartType, setActiveChartType] = useState<"bar" | "line" | "area" | "pie">("bar");

  const fileInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const chartBoxRef = useRef<HTMLDivElement>(null);

  const handleDownloadChart = () => {
    if (!chartBoxRef.current) return;
    const svgElem = chartBoxRef.current.querySelector("svg");
    if (!svgElem) return;

    const svgData = new XMLSerializer().serializeToString(svgElem);
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    const img = new Image();

    const svgBlob = new Blob([svgData], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(svgBlob);

    img.onload = () => {
      canvas.width = svgElem.clientWidth || 600;
      canvas.height = svgElem.clientHeight || 300;
      if (ctx) {
        ctx.fillStyle = "#FFFFFF";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0);
        const pngUrl = canvas.toDataURL("image/png");
        const downloadLink = document.createElement("a");
        downloadLink.href = pngUrl;
        downloadLink.download = `sales-analyst-chart-${activeChartType}.png`;
        document.body.appendChild(downloadLink);
        downloadLink.click();
        document.body.removeChild(downloadLink);
      }
      URL.revokeObjectURL(url);
    };
    img.src = url;
  };

  const handlePrintChart = () => {
    window.print();
  };

  useEffect(() => {
    fetchDatasetInfo();
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const fetchDatasetInfo = async () => {
    try {
      const res = await fetch(`${BACKEND_URL}/dataset-info`);
      if (res.ok) {
        const data = await res.json();
        setDataset(data);
      }
    } catch (err) {
      console.error("Failed to fetch dataset info", err);
    }
  };

  const handleApiKeySave = (e: React.FormEvent) => {
    e.preventDefault();
    localStorage.setItem("gemini_api_key", apiKey);
    setShowKeyInput(false);
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setIsUploading(true);
    setUploadStatus("Uploading & analyzing dataset schema...");

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(`${BACKEND_URL}/upload`, {
        method: "POST",
        body: formData,
      });

      if (res.ok) {
        setUploadStatus("Dataset loaded successfully.");
        fetchDatasetInfo();
        setTimeout(() => setUploadStatus(null), 3000);
      } else {
        const errData = await res.json();
        setUploadStatus(`Error: ${errData.detail || "Upload failed"}`);
      }
    } catch {
      setUploadStatus("Connection to backend failed.");
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const sendQuery = async (queryText: string) => {
    if (!queryText.trim() || isLoading) return;

    const userMessage = queryText.trim();
    setInput("");
    setMessages(prev => [...prev, { role: "user", content: userMessage }]);
    setIsLoading(true);

    try {
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
      };
      if (apiKey) {
        headers["API-Key"] = apiKey;
      }

      const res = await fetch(`${BACKEND_URL}/query`, {
        method: "POST",
        headers,
        body: JSON.stringify({ 
          query: userMessage, 
          api_key: apiKey,
          provider: provider,
          model: provider === "ollama" ? "llama3.2" : "gemini-3.6-flash"
        }),
      });

      if (res.ok) {
        const data = await res.json();
        
        if (data.chart_data && data.chart_data.length > 0) {
          setActiveChartData(data.chart_data);
        }

        setMessages(prev => [
          ...prev,
          {
            role: "assistant",
            content: data.response,
            execution_trace: data.execution_trace,
            code: data.code,
            execution_result: data.execution_result,
            chart_data: data.chart_data,
          }
        ]);
      } else {
        const errData = await res.json();
        setMessages(prev => [
          ...prev, 
          { 
            role: "assistant", 
            content: `Error: ${errData.detail || "Failed to process query"}` 
          }
        ]);
      }
    } catch {
      setMessages(prev => [...prev, { 
        role: "assistant", 
        content: "Error: Could not connect to the data agent backend." 
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSendMessage = (e: React.FormEvent) => {
    e.preventDefault();
    sendQuery(input);
  };

  return (
    <div className="app-container">
      {/* Header */}
      <header className="app-header glass-panel">
        <div className="header-logo">
          <div className="logo-badge-icon">
            <TrendingUp size={20} />
          </div>
          <h1>
            SalesAnalyst
            <span className="badge-online">
              <span className="online-dot"></span>
              Agent Active
            </span>
          </h1>
        </div>
        
        <div className="header-actions">
          {/* Engine Selector */}
          <div className="engine-toggle-group">
            <button 
              className={`engine-toggle-btn ${provider === "ollama" ? "active" : ""}`}
              onClick={() => {
                setProvider("ollama");
                localStorage.setItem("ai_provider", "ollama");
              }}
              title="Run 100% locally with Ollama (unlimited, no rate limits)"
            >
              <Sparkles size={13} />
              Local (Ollama)
            </button>
            <button 
              className={`engine-toggle-btn ${provider === "gemini" ? "active" : ""}`}
              onClick={() => {
                setProvider("gemini");
                localStorage.setItem("ai_provider", "gemini");
              }}
              title="Run with Cloud Google Gemini 3.6"
            >
              Cloud (Gemini)
            </button>
          </div>

          <button 
            className="btn-secondary about-dev-btn"
            onClick={() => setShowAboutDev(true)}
            title="About Developer"
          >
            <Info size={16} />
            About Developer
          </button>

          {provider === "gemini" && (
            <button 
              className={`btn-secondary api-key-btn ${apiKey ? "key-saved" : ""}`}
              onClick={() => setShowKeyInput(!showKeyInput)}
            >
              <Key size={16} />
              {apiKey ? "API Key Configured" : "Configure API Key"}
            </button>
          )}
          
          <a 
            href="https://github.com/AbhinavRayala7/sales-analyst" 
            target="_blank" 
            rel="noopener noreferrer"
            className="github-link"
            aria-label="GitHub Repository"
            title="View Source on GitHub"
          >
            <svg height="20" width="20" viewBox="0 0 16 16" fill="currentColor">
              <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
            </svg>
          </a>
        </div>
      </header>

      {/* Concept 5: Quick KPI Metrics Row */}
      <section className="metrics-row">
        <div className="metric-card glass-panel">
          <div className="metric-top">
            <span>Total Dataset Rows</span>
            <span className="metric-pill pill-blue"><Layers size={12} style={{ display: 'inline', marginRight: 3 }} />Live</span>
          </div>
          <div className="metric-val">{dataset.rows ? dataset.rows.toLocaleString() : "0"}</div>
          <div className="metric-sub">{dataset.status === "loaded" ? "Active operations records" : "No dataset loaded"}</div>
        </div>

        <div className="metric-card glass-panel">
          <div className="metric-top">
            <span>Attributes / Columns</span>
            <span className="metric-pill pill-purple"><Database size={12} style={{ display: 'inline', marginRight: 3 }} />Schema</span>
          </div>
          <div className="metric-val">{dataset.columns ? dataset.columns.length : 0}</div>
          <div className="metric-sub">Indexed dimensional fields</div>
        </div>

        <div className="metric-card glass-panel">
          <div className="metric-top">
            <span>LLM Tool Architecture</span>
            <span className="metric-pill pill-green"><CheckCircle2 size={12} style={{ display: 'inline', marginRight: 3 }} />Sandboxed</span>
          </div>
          <div className="metric-val">8 Tools</div>
          <div className="metric-sub">Deterministic Python Execution</div>
        </div>

        <div className="metric-card glass-panel">
          <div className="metric-top">
            <span>AI Reasoning Engine</span>
            <span className={`metric-pill ${provider === "ollama" ? "pill-green" : "pill-purple"}`}>
              <Sparkles size={12} style={{ display: 'inline', marginRight: 3 }} />
              {provider === "ollama" ? "Unlimited Local" : "Cloud"}
            </span>
          </div>
          <div className="metric-val">{provider === "ollama" ? "llama3.2" : "gemini-3.6"}</div>
          <div className="metric-sub">{provider === "ollama" ? "Local Ollama · 0 Rate Limits" : "Google Cloud AI API"}</div>
        </div>
      </section>

      {/* About Developer Modal */}
      {showAboutDev && (
        <div className="modal-backdrop" onClick={() => setShowAboutDev(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header-row">
              <h3>Developer Profile</h3>
              <button className="modal-close-btn" onClick={() => setShowAboutDev(false)}>
                <X size={18} />
              </button>
            </div>

            <div className="dev-profile-header">
              <div className="dev-avatar-wrapper">
                AR
              </div>
              <div className="dev-meta">
                <h4>Abhinav Rayala</h4>
                <p>Full-Stack & AI Engineer</p>
              </div>
            </div>

            <p className="dev-bio">
              Architected <strong>SalesAnalyst</strong>: an autonomous operations and retail analytics agent that transforms natural language business questions into deterministic tool calls, eliminating risky arbitrary code evaluation.
            </p>

            <div className="dev-skills-section">
              <div className="dev-section-heading">Core Tech Stack</div>
              <div className="tech-badges-grid">
                <span className="tech-badge">Google Gemini 3.6</span>
                <span className="tech-badge">LLM Tool Calling</span>
                <span className="tech-badge">React 19 & TypeScript</span>
                <span className="tech-badge">FastAPI & Python 3.14</span>
                <span className="tech-badge">Pandas & OpenPyXL</span>
                <span className="tech-badge">Recharts Visualizer</span>
              </div>
            </div>

            <div className="dev-links-row">
              <a 
                href="https://github.com/AbhinavRayala7/sales-analyst" 
                target="_blank" 
                rel="noopener noreferrer" 
                className="btn-primary dev-link-btn"
              >
                <svg height="16" width="16" viewBox="0 0 16 16" fill="currentColor">
                  <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
                </svg>
                GitHub Repository
                <ExternalLink size={14} />
              </a>
              <button 
                className="btn-secondary" 
                onClick={() => setShowAboutDev(false)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* API Key Modal */}
      {showKeyInput && (
        <div className="modal-backdrop" onClick={() => setShowKeyInput(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header-row">
              <h3>Configure Gemini API Key</h3>
              <button className="modal-close-btn" onClick={() => setShowKeyInput(false)}>
                <X size={18} />
              </button>
            </div>
            <p>Enter your Google Gemini API key to empower the autonomous agent with LLM tool calling.</p>
            <form onSubmit={handleApiKeySave} className="api-key-form">
              <input 
                type="password" 
                placeholder="Enter Gemini API Key (e.g. AQ... or AIzaSy...)" 
                className="glass-input"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
              />
              <div className="modal-buttons">
                <button type="button" className="btn-secondary" onClick={() => setShowKeyInput(false)}>Cancel</button>
                <button type="submit" className="btn-primary">Save Key</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Main Workspace 3-Column Grid */}
      <div className="workspace-grid">
        {/* Left Panel - Upload & Schema Details */}
        <section className="side-panel left-panel glass-panel">
          <div className="section-title">
            <Database size={18} color="var(--primary)" />
            <h2>Dataset Management</h2>
          </div>

          <div 
            className="upload-dropzone"
            onClick={() => fileInputRef.current?.click()}
          >
            <input 
              type="file" 
              ref={fileInputRef} 
              onChange={handleFileUpload} 
              accept=".csv,.xlsx,.xls" 
              className="hidden-file-input"
            />
            {isUploading ? (
              <span className="loading-spinner animate-spin">
                <Loader2 size={28} color="var(--primary)" />
              </span>
            ) : (
              <Upload className="upload-icon" size={28} />
            )}
            <span className="upload-prompt">Click to browse or drop dataset</span>
            <span className="upload-subtitle">Supports CSV, XLSX, or XLS</span>
          </div>

          {uploadStatus && (
            <div className={`status-banner ${uploadStatus.includes("Error") ? "status-error" : "status-success"}`}>
              {uploadStatus}
            </div>
          )}

          <div className="dataset-details">
            <h3>Active Schema</h3>
            {dataset.status === "loaded" ? (
              <div className="schema-info">
                <div className="schema-stat">
                  <span>Total Rows:</span>
                  <strong>{dataset.rows}</strong>
                </div>
                <div className="schema-stat">
                  <span>Total Columns:</span>
                  <strong>{dataset.columns?.length}</strong>
                </div>
                <div className="schema-columns-list">
                  <span>Available Fields:</span>
                  <div className="column-tags">
                    {dataset.columns?.map(col => (
                      <span key={col} className="column-tag">{col}</span>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <div className="empty-state">
                <p>No dataset currently active. Upload a spreadsheet to inspect fields.</p>
              </div>
            )}
          </div>
        </section>

        {/* Center Panel - Conversational Agent Interface */}
        <section className="center-panel glass-panel">
          <div className="chat-messages-container">
            {messages.map((m, idx) => (
              <div key={idx} className={`message-row ${m.role}`}>
                <div className="avatar">
                  {m.role === "user" ? "U" : <Sparkles size={16} />}
                </div>
                <div className="message-bubble">
                  <div className="message-text">{m.content}</div>

                  {/* LLM Agent Function Calling Execution Trace */}
                  {m.execution_trace && m.execution_trace.length > 0 && (
                    <details className="agent-trace-details" open>
                      <summary className="agent-trace-summary">
                        <Wrench size={14} />
                        LLM Tool Calling Trace ({m.execution_trace.length} {m.execution_trace.length === 1 ? 'step' : 'steps'})
                      </summary>
                      <div className="trace-steps-container">
                        {m.execution_trace.map((stepItem, stepIdx) => (
                          <div key={stepIdx} className="trace-step-item">
                            <div className="trace-step-header">
                              <span className="step-badge">Step {stepItem.step}</span>
                              <span className="tool-name-badge">
                                <Wrench size={11} />
                                {stepItem.tool}
                              </span>
                              <span className={`tool-status-pill ${stepItem.status === 'success' ? 'status-ok' : 'status-err'}`}>
                                {stepItem.status === 'success' ? <CheckCircle2 size={11} /> : null}
                                {stepItem.status}
                              </span>
                              {stepItem.duration_ms !== undefined && (
                                <span className="duration-pill">
                                  <Clock size={10} />
                                  {stepItem.duration_ms}ms
                                </span>
                              )}
                            </div>
                            
                            <div className="trace-args-row">
                              <span className="args-label">Args:</span>
                              <span className="args-content">{JSON.stringify(stepItem.arguments)}</span>
                            </div>

                            <div className="trace-summary-box">
                              {stepItem.summary}
                            </div>
                          </div>
                        ))}
                      </div>
                    </details>
                  )}

                  {/* Render Visualizer Shortcut if chart data returned */}
                  {m.chart_data && m.chart_data.length > 0 && (
                    <button 
                      className="view-sources-btn"
                      onClick={() => setActiveChartData(m.chart_data || null)}
                    >
                      <BarChart4 size={14} /> View in Visualizer ({m.chart_data.length} data points)
                    </button>
                  )}
                </div>
              </div>
            ))}
            
            {isLoading && (
              <div className="message-row assistant">
                <div className="avatar"><Sparkles size={16} /></div>
                <div className="message-bubble loading-bubble">
                  <span className="loading-spinner animate-spin">
                    <Loader2 size={18} />
                  </span>
                  <span>Agent is reasoning and executing tools...</span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Concept 5: Prompt Starter Chips */}
          <div className="starter-chips-container">
            <span className="chips-label">Quick Prompts:</span>
            {STARTER_PROMPTS.map((promptText, pIdx) => (
              <button
                key={pIdx}
                className="starter-chip"
                onClick={() => sendQuery(promptText)}
                disabled={isLoading}
              >
                <Sparkles size={11} />
                {promptText}
              </button>
            ))}
          </div>

          <form onSubmit={handleSendMessage} className="chat-input-bar">
            <input 
              type="text" 
              placeholder="Ask an analytical question about sales, margin, or customer behavior..." 
              className="glass-input chat-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={isLoading}
            />
            <button type="submit" className="btn-primary send-btn" disabled={isLoading || !input.trim()}>
              <Send size={18} />
            </button>
          </form>
        </section>

        {/* Right Panel - Dynamic Visualizer Dashboard */}
        <section className="side-panel right-panel glass-panel">
          <div className="section-title">
            <BarChart4 size={18} color="var(--primary)" />
            <h2>Interactive Visualizer</h2>
            {activeChartData && activeChartData.length > 0 && (
              <div className="chart-actions-header">
                <button 
                  className="chart-action-btn"
                  onClick={handleDownloadChart}
                  title="Download PNG image"
                >
                  <Download size={14} />
                  Export
                </button>
                <button 
                  className="chart-action-btn"
                  onClick={handlePrintChart}
                  title="Print / Save PDF"
                >
                  <Printer size={14} />
                  Print
                </button>
              </div>
            )}
          </div>

          <div className="chart-workspace">
            {!activeChartData ? (
              <div className="empty-state chart-empty">
                <TrendingUp size={32} color="var(--primary)" />
                <p>Ask questions like "Compare sales by product line" to render visual charts here.</p>
              </div>
            ) : (
              <div className="active-chart-container">
                <div className="chart-selector">
                  <button 
                    className={`chart-type-btn ${activeChartType === "bar" ? "active" : ""}`}
                    onClick={() => setActiveChartType("bar")}
                  >
                    Bar
                  </button>
                  <button 
                    className={`chart-type-btn ${activeChartType === "line" ? "active" : ""}`}
                    onClick={() => setActiveChartType("line")}
                  >
                    Line
                  </button>
                  <button 
                    className={`chart-type-btn ${activeChartType === "area" ? "active" : ""}`}
                    onClick={() => setActiveChartType("area")}
                  >
                    Area
                  </button>
                  <button 
                    className={`chart-type-btn ${activeChartType === "pie" ? "active" : ""}`}
                    onClick={() => setActiveChartType("pie")}
                  >
                    Pie
                  </button>
                </div>

                <div className="chart-render-box" ref={chartBoxRef}>
                  <ResponsiveContainer width="100%" height={260}>
                    {activeChartType === "bar" ? (
                      <BarChart data={activeChartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="label" stroke="#64748B" fontSize={11} />
                        <YAxis stroke="#64748B" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#E2E8F0", borderRadius: 8, boxShadow: "0 4px 6px -1px rgba(0,0,0,0.1)" }} />
                        <Bar dataKey="value" fill="#4F46E5" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    ) : activeChartType === "line" ? (
                      <LineChart data={activeChartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="label" stroke="#64748B" fontSize={11} />
                        <YAxis stroke="#64748B" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#E2E8F0", borderRadius: 8, boxShadow: "0 4px 6px -1px rgba(0,0,0,0.1)" }} />
                        <Line type="monotone" dataKey="value" stroke="#0284C7" strokeWidth={3} activeDot={{ r: 6 }} />
                      </LineChart>
                    ) : activeChartType === "area" ? (
                      <AreaChart data={activeChartData}>
                        <defs>
                          <linearGradient id="colorVal" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#4F46E5" stopOpacity={0.6}/>
                            <stop offset="95%" stopColor="#4F46E5" stopOpacity={0.05}/>
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="label" stroke="#64748B" fontSize={11} />
                        <YAxis stroke="#64748B" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#E2E8F0", borderRadius: 8, boxShadow: "0 4px 6px -1px rgba(0,0,0,0.1)" }} />
                        <Area type="monotone" dataKey="value" stroke="#4F46E5" strokeWidth={2.5} fillOpacity={1} fill="url(#colorVal)" />
                      </AreaChart>
                    ) : (
                      <PieChart>
                        <Tooltip contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#E2E8F0", borderRadius: 8, boxShadow: "0 4px 6px -1px rgba(0,0,0,0.1)" }} />
                        <Legend wrapperStyle={{ fontSize: 11 }} />
                        <Pie
                          data={activeChartData}
                          dataKey="value"
                          nameKey="label"
                          cx="50%"
                          cy="50%"
                          outerRadius={85}
                          innerRadius={40}
                          paddingAngle={3}
                          label={({ name, percent }) => `${name ? String(name).slice(0, 10) : ''} (${((percent || 0) * 100).toFixed(0)}%)`}
                          labelLine={false}
                        >
                          {activeChartData.map((_, index) => (
                            <Cell key={`cell-${index}`} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                          ))}
                        </Pie>
                      </PieChart>
                    )}
                  </ResponsiveContainer>
                </div>
                <div className="chart-legend">
                  Rendered from {activeChartData.length} records returned by LLM Tool Calling.
                </div>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

export default App;
