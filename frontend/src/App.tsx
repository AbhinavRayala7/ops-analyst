import React, { useState, useEffect, useRef } from "react";
import { 
  Upload, 
  Send, 
  FileSpreadsheet, 
  TrendingUp, 
  Code, 
  AlertCircle, 
  Loader2, 
  Key, 
  Database,
  BarChart4,
  Wrench,
  CheckCircle2,
  Clock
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
  Area 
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

const BACKEND_URL = "http://127.0.0.1:8001";

function App() {
  const [dataset, setDataset] = useState<DatasetInfo>({ status: "empty" });
  const [apiKey, setApiKey] = useState<string>(() => localStorage.getItem("gemini_api_key") || "");
  const [showKeyInput, setShowKeyInput] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content: "Welcome to the AI Sales & Operations Analyst! I am equipped with autonomous data-analysis tools (inspect, aggregate, group, filter, sort, and chart generation). Upload an operations dataset or ask questions to begin!"
    }
  ]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [activeChartData, setActiveChartData] = useState<ChartDataPoint[] | null>(null);
  const [activeChartType, setActiveChartType] = useState<"bar" | "line" | "area">("bar");

  const fileInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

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

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userQuery = input;
    setInput("");
    setMessages(prev => [...prev, { role: "user", content: userQuery }]);
    setIsLoading(true);

    try {
      const res = await fetch(`${BACKEND_URL}/query`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(apiKey && { "X-API-Key": apiKey })
        },
        body: JSON.stringify({ query: userQuery }),
      });

      if (res.ok) {
        const data = await res.json();
        setMessages(prev => [...prev, { 
          role: "assistant", 
          content: data.answer,
          execution_trace: data.execution_trace || undefined,
          code: data.code,
          execution_result: data.execution_result,
          chart_data: data.chart_data || undefined
        }]);
        
        if (data.chart_data && data.chart_data.length > 0) {
          setActiveChartData(data.chart_data);
          if (data.chart_data.length > 10) {
            setActiveChartType("line");
          } else {
            setActiveChartType("bar");
          }
        }
      } else {
        const errData = await res.json();
        setMessages(prev => [...prev, { 
          role: "assistant", 
          content: `Error: ${errData.detail || "Failed to process query."}` 
        }]);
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

  return (
    <div className="app-container">
      {/* Header */}
      <header className="app-header glass-panel">
        <div className="header-logo">
          <TrendingUp className="logo-icon animate-pulse" />
          <h1>OpsAnalyst <span className="badge">AI Tool Agent</span></h1>
        </div>
        
        <div className="header-actions">
          <button 
            className={`btn-secondary api-key-btn ${apiKey ? "key-saved" : ""}`}
            onClick={() => setShowKeyInput(!showKeyInput)}
          >
            <Key size={16} />
            {apiKey ? "API Key Set" : "Configure API Key"}
          </button>
          
          <a 
            href="https://github.com/AbhinavRayala7/ai_mini-project" 
            target="_blank" 
            rel="noopener noreferrer"
            className="github-link"
            aria-label="GitHub Repository"
          >
            <svg height="20" width="20" viewBox="0 0 16 16" fill="currentColor">
              <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
            </svg>
          </a>
        </div>
      </header>

      {/* API Key Modal */}
      {showKeyInput && (
        <div className="modal-backdrop">
          <div className="modal-content glass-panel">
            <h3>Configure Google Gemini API Key</h3>
            <p>Enter your Gemini API key to empower the autonomous agent with LLM tool calling.</p>
            <form onSubmit={handleApiKeySave} className="api-key-form">
              <input 
                type="password" 
                placeholder="Enter Gemini API Key (e.g. AIzaSy... or AQ...)" 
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

      {/* Grid Layout */}
      <main className="workspace-grid">
        
        {/* Left Panel - Dataset Upload & Schema */}
        <section className="side-panel left-panel glass-panel">
          <div className="section-title">
            <Database size={18} />
            <h2>Data Console</h2>
          </div>

          <div 
            className={`upload-dropzone ${isUploading ? "uploading-active" : ""}`}
            onClick={() => fileInputRef.current?.click()}
          >
            {isUploading ? (
              <Loader2 className="upload-icon animate-spin" size={32} />
            ) : (
              <Upload className="upload-icon" size={32} />
            )}
            <p className="upload-prompt">{isUploading ? "Analyzing Dataset..." : "Load CSV/Excel File"}</p>
            <span className="upload-subtitle">Drag dataset here to inspect</span>
            <input 
              type="file" 
              ref={fileInputRef} 
              className="hidden-file-input" 
              accept=".csv,.xlsx,.xls"
              disabled={isUploading}
              onChange={handleFileUpload} 
            />
          </div>

          {uploadStatus && (
            <div className={`status-banner ${uploadStatus.includes("Error") ? "status-error" : "status-success"}`}>
              <AlertCircle size={14} />
              <span>{uploadStatus}</span>
            </div>
          )}

          {/* Dataset Schema Info */}
          <div className="dataset-details">
            <h3>Active Schema</h3>
            {dataset.status === "empty" ? (
              <div className="empty-state">
                <FileSpreadsheet size={28} />
                <p>No active dataset loaded.</p>
              </div>
            ) : (
              <div className="schema-info">
                <div className="schema-stat">
                  <span>Total Rows:</span>
                  <strong>{dataset.rows}</strong>
                </div>
                <div className="schema-columns-list">
                  <span>Columns Detected:</span>
                  <div className="column-tags">
                    {dataset.columns?.map((col, idx) => (
                      <span key={idx} className="column-tag">{col}</span>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </section>

        {/* Center Panel - Conversational Analyst */}
        <section className="center-panel glass-panel">
          <div className="chat-messages-container">
            {messages.map((msg, idx) => (
              <div key={idx} className={`message-row ${msg.role}`}>
                <div className="avatar">
                  {msg.role === "assistant" ? "AI" : "ME"}
                </div>
                <div className="message-bubble">
                  <div className="message-content">{msg.content}</div>
                  
                  {/* Tool-Calling Execution Trace */}
                  {msg.execution_trace && msg.execution_trace.length > 0 && (
                    <details className="agent-trace-details" open>
                      <summary className="agent-trace-summary">
                        <Wrench size={13} />
                        <span>LLM Tool-Calling Trace ({msg.execution_trace.length} tool executions)</span>
                      </summary>
                      
                      <div className="trace-steps-container">
                        {msg.execution_trace.map((step) => (
                          <div key={step.step} className="trace-step-item">
                            <div className="trace-step-header">
                              <span className="step-badge">Step {step.step}</span>
                              <span className="tool-name-badge">
                                <Code size={11} />
                                {step.tool}
                              </span>
                              <span className={`tool-status-pill ${step.status === "success" ? "status-ok" : "status-err"}`}>
                                {step.status === "success" ? <CheckCircle2 size={11} /> : <AlertCircle size={11} />}
                                {step.status}
                              </span>
                              {step.duration_ms !== undefined && (
                                <span className="duration-pill">
                                  <Clock size={10} />
                                  {step.duration_ms}ms
                                </span>
                              )}
                            </div>

                            {/* Arguments */}
                            {Object.keys(step.arguments).length > 0 && (
                              <div className="trace-args-row">
                                <span className="args-label">Arguments:</span>
                                <code className="args-content">
                                  {JSON.stringify(step.arguments)}
                                </code>
                              </div>
                            )}

                            {/* Result Summary */}
                            <div className="trace-summary-box">
                              {step.summary}
                            </div>
                          </div>
                        ))}
                      </div>
                    </details>
                  )}
                  
                  {/* Visualization button */}
                  {msg.chart_data && msg.chart_data.length > 0 && (
                    <button 
                      className="view-sources-btn"
                      onClick={() => setActiveChartData(msg.chart_data || null)}
                    >
                      <BarChart4 size={12} />
                      Render Visualization ({msg.chart_data.length} data points)
                    </button>
                  )}
                </div>
              </div>
            ))}
            {isLoading && (
              <div className="message-row assistant">
                <div className="avatar">AI</div>
                <div className="message-bubble loading-bubble">
                  <Loader2 className="animate-spin" size={18} />
                  <span>Agent selecting tools & executing queries...</span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <form onSubmit={handleSendMessage} className="chat-input-bar">
            <input 
              type="text" 
              placeholder="e.g. Which region generated the highest revenue?" 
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
            <BarChart4 size={18} />
            <h2>Interactive Visualizer</h2>
          </div>

          <div className="chart-workspace">
            {!activeChartData ? (
              <div className="empty-state chart-empty">
                <TrendingUp size={32} />
                <p>Ask questions like "Plot total revenue grouped by region" to render charts here.</p>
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
                </div>

                <div className="chart-render-box">
                  <ResponsiveContainer width="100%" height={260}>
                    {activeChartType === "bar" ? (
                      <BarChart data={activeChartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#222A3F" />
                        <XAxis dataKey="label" stroke="#9CA3AF" fontSize={11} />
                        <YAxis stroke="#9CA3AF" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: "#111625", borderColor: "#222A3F" }} />
                        <Bar dataKey="value" fill="#8B5CF6" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    ) : activeChartType === "line" ? (
                      <LineChart data={activeChartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#222A3F" />
                        <XAxis dataKey="label" stroke="#9CA3AF" fontSize={11} />
                        <YAxis stroke="#9CA3AF" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: "#111625", borderColor: "#222A3F" }} />
                        <Line type="monotone" dataKey="value" stroke="#06B6D4" strokeWidth={3} activeDot={{ r: 6 }} />
                      </LineChart>
                    ) : (
                      <AreaChart data={activeChartData}>
                        <defs>
                          <linearGradient id="colorVal" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#8B5CF6" stopOpacity={0.8}/>
                            <stop offset="95%" stopColor="#8B5CF6" stopOpacity={0}/>
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#222A3F" />
                        <XAxis dataKey="label" stroke="#9CA3AF" fontSize={11} />
                        <YAxis stroke="#9CA3AF" fontSize={11} />
                        <Tooltip contentStyle={{ backgroundColor: "#111625", borderColor: "#222A3F" }} />
                        <Area type="monotone" dataKey="value" stroke="#8B5CF6" fillOpacity={1} fill="url(#colorVal)" />
                      </AreaChart>
                    )}
                  </ResponsiveContainer>
                </div>

                <div className="chart-legend">
                  <span>Data Series: Real Aggregated Metric Values</span>
                </div>
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}

export default App;
