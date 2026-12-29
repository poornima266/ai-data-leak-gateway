import { useState, useEffect } from "react";

type ChatResult = {
  action: string;
  reply: string | null;
  reason?: string;
  redacted_items?: string[];
};

type Flagged = {
  paragraph: number;
  action: string;
  types: string[];
  preview: string;
};

type ScanResult = {
  filename: string;
  paragraphs_scanned: number;
  summary?: { allowed: number; warned: number; blocked: number };
  types_found?: string[];
  flagged?: Flagged[];
  note?: string;
};

function Chat() {
  const [input, setInput] = useState("");
  const [result, setResult] = useState<ChatResult | null>(null);
  const [loading, setLoading] = useState(false);

  async function sendMessage() {
    setLoading(true);
    setResult(null);
    try {
      const response = await fetch("http://127.0.0.1:8000/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: input }),
      });
      setResult(await response.json());
    } catch {
      setResult({ action: "error", reply: "Couldn't reach the gateway. Is the backend running?" });
    }
    setLoading(false);
  }

  return (
    <div>
      <p>Type a message. The gateway checks it before anything reaches Claude.</p>
      <textarea value={input} onChange={(e) => setInput(e.target.value)} placeholder="Type a message..." rows={4} style={{ width: "100%", padding: 8, fontSize: 16 }} />
      <button onClick={sendMessage} disabled={loading || input.trim() === ""} style={{ marginTop: 8, padding: "8px 16px", fontSize: 16 }}>
        {loading ? "Checking..." : "Send"}
      </button>
      {result && (
        <div style={{ marginTop: 24, padding: 16, border: "1px solid #888", borderRadius: 8 }}>
          <p><b>Decision:</b> {result.action}</p>
          {result.action === "blocked" ? (
            <p style={{ color: "crimson" }}>{result.reason}</p>
          ) : (
            <>
              <p><b>Reply:</b> {result.reply}</p>
              {result.redacted_items && result.redacted_items.length > 0 && (
                <p><b>Hidden before sending:</b> {result.redacted_items.join(", ")}</p>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

function ScanFile() {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<ScanResult | null>(null);
  const [loading, setLoading] = useState(false);

  const colors: Record<string, string> = { allowed: "#2e7d32", warned: "#f9a825", blocked: "#c62828" };

  async function scan() {
    if (!file) return;
    setLoading(true);
    setResult(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const response = await fetch("http://127.0.0.1:8000/scan-file", {
        method: "POST",
        body: formData, // NO Content-Type header — the browser sets it automatically for file uploads
      });
      setResult(await response.json());
    } catch {
      setResult({ filename: "", paragraphs_scanned: 0, note: "Couldn't reach the gateway. Is the backend running?" });
    }
    setLoading(false);
  }

  return (
    <div>
      <p>Upload a document (.txt, .pdf, .docx). The gateway scans each paragraph for secrets.</p>
      <input type="file" accept=".txt,.pdf,.docx" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      <button onClick={scan} disabled={loading || !file} style={{ marginLeft: 8, padding: "8px 16px", fontSize: 16 }}>
        {loading ? "Scanning..." : "Scan"}
      </button>

      {result && (
        <div style={{ marginTop: 24, padding: 16, border: "1px solid #888", borderRadius: 8 }}>
          {result.note ? (
            <p>{result.note}</p>
          ) : (
            <>
              <p><b>File:</b> {result.filename}</p>
              <p><b>Paragraphs scanned:</b> {result.paragraphs_scanned}</p>
              {result.summary && (
                <p>
                  <span style={{ color: colors.allowed }}>Allowed: {result.summary.allowed}</span>{"   "}
                  <span style={{ color: colors.warned }}>Warned: {result.summary.warned}</span>{"   "}
                  <span style={{ color: colors.blocked }}>Blocked: {result.summary.blocked}</span>
                </p>
              )}
              {result.types_found && result.types_found.length > 0 && (
                <p><b>Types found:</b> {result.types_found.join(", ")}</p>
              )}
              {result.flagged && result.flagged.length > 0 ? (
                <div style={{ marginTop: 12 }}>
                  <b>Flagged paragraphs:</b>
                  {result.flagged.map((f) => (
                    <div key={f.paragraph} style={{ marginTop: 8, padding: 8, border: "1px solid #ccc", borderRadius: 6 }}>
                      <div><b>Paragraph {f.paragraph}</b> — <span style={{ color: colors[f.action] || "#555" }}>{f.action}</span></div>
                      {f.types.length > 0 && <div>Types: {f.types.join(", ")}</div>}
                      <div style={{ color: "#555", marginTop: 4 }}>{f.preview}</div>
                    </div>
                  ))}
                </div>
              ) : (
                <p style={{ color: "#2e7d32" }}>No secrets found.</p>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

function Dashboard() {
  const [stats, setStats] = useState<Record<string, number>>({});

  useEffect(() => {
    fetch("http://127.0.0.1:8000/stats")
      .then((r) => r.json())
      .then((d) => setStats(d.by_action || {}))
      .catch(() => setStats({}));
  }, []);

  const colors: Record<string, string> = { allowed: "#2e7d32", warned: "#f9a825", blocked: "#c62828" };
  const counts = Object.values(stats);
  const max = counts.length ? Math.max(...counts) : 1;

  return (
    <div>
      <p>What the gateway has done so far, read from the log database.</p>
      {Object.keys(stats).length === 0 ? (
        <p>No data yet. Send some messages on the Chat tab.</p>
      ) : (
        Object.entries(stats).map(([action, count]) => (
          <div key={action} style={{ marginBottom: 16 }}>
            <div style={{ marginBottom: 4 }}><b>{action}</b>: {count}</div>
            <div style={{ background: colors[action] || "#555", height: 24, width: `${(count / max) * 100}%`, borderRadius: 4, minWidth: 6 }} />
          </div>
        ))
      )}
    </div>
  );
}

function App() {
  const [view, setView] = useState<"chat" | "scan" | "dashboard">("chat");
  return (
    <div style={{ maxWidth: 640, margin: "40px auto", fontFamily: "sans-serif", textAlign: "left" }}>
      <h1>AI Data-Leak Gateway</h1>
      <div style={{ marginBottom: 20 }}>
        <button onClick={() => setView("chat")} style={{ marginRight: 8, padding: "6px 14px", fontWeight: view === "chat" ? "bold" : "normal" }}>Chat</button>
        <button onClick={() => setView("scan")} style={{ marginRight: 8, padding: "6px 14px", fontWeight: view === "scan" ? "bold" : "normal" }}>Scan File</button>
        <button onClick={() => setView("dashboard")} style={{ padding: "6px 14px", fontWeight: view === "dashboard" ? "bold" : "normal" }}>Dashboard</button>
      </div>
      {view === "chat" && <Chat />}
      {view === "scan" && <ScanFile />}
      {view === "dashboard" && <Dashboard />}
    </div>
  );
}

export default App;