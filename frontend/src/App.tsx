import { useState, useEffect } from "react";

type ChatResult = {
  action: string;
  reply: string | null;
  reason?: string;
  redacted_items?: string[];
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
  const [view, setView] = useState<"chat" | "dashboard">("chat");
  return (
    <div style={{ maxWidth: 640, margin: "40px auto", fontFamily: "sans-serif", textAlign: "left" }}>
      <h1>AI Data-Leak Gateway</h1>
      <div style={{ marginBottom: 20 }}>
        <button onClick={() => setView("chat")} style={{ marginRight: 8, padding: "6px 14px", fontWeight: view === "chat" ? "bold" : "normal" }}>Chat</button>
        <button onClick={() => setView("dashboard")} style={{ padding: "6px 14px", fontWeight: view === "dashboard" ? "bold" : "normal" }}>Dashboard</button>
      </div>
      {view === "chat" ? <Chat /> : <Dashboard />}
    </div>
  );
}

export default App;