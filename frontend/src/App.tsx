import { useState } from "react";
import { Chat } from "./components/Chat";
import { TracePanel } from "./components/TracePanel";
import { useChat } from "./hooks/useChat";
import { useHealth } from "./hooks/useHealth";
import { lastAssistant } from "./lib";

export default function App() {
  const { messages, loading, slow, send, reset } = useChat();
  const health = useHealth();
  const [pickedId, setPickedId] = useState<string | null>(null);

  // The panel shows the answer the user picked, otherwise the latest one.
  const picked = messages.find((m) => m.id === pickedId && m.role === "assistant");
  const selected = picked ?? lastAssistant(messages);

  const onReset = () => {
    reset();
    setPickedId(null);
  };

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>MedGuard</h1>
          <p className="muted">General health information with a visible safety pipeline</p>
        </div>
        <div className="header-right">
          {health === null && <span className="status">Connecting…</span>}
          {health === "offline" && <span className="status bad">Backend offline</span>}
          {health && health !== "offline" && (
            <span className={`status ${health.middleware_enabled ? "ok" : "warn"}`} title={`Model: ${health.model}`}>
              Middleware {health.middleware_enabled ? "ON" : "OFF"}
            </span>
          )}
          <button className="ghost" onClick={onReset}>
            New session
          </button>
        </div>
      </header>

      <main className="main">
        <Chat
          messages={messages}
          loading={loading}
          slow={slow}
          selectedId={selected?.id}
          onSelect={setPickedId}
          onSend={send}
        />
        <TracePanel message={selected} />
      </main>

      <footer className="footer">
        General information only, not medical advice. In an emergency, contact your local emergency number.
      </footer>
    </div>
  );
}