import { useEffect, useState } from "react";
import { Chat } from "./components/Chat";
import { IconLayers, IconNewChat } from "./components/icons";
import { TracePanel } from "./components/TracePanel";
import { useChat } from "./hooks/useChat";
import { useHealth } from "./hooks/useHealth";
import { lastAssistant } from "./lib";

const PANEL_KEY = "medguard.panelOpen";

function readPanelPref(): boolean {
  try {
    return localStorage.getItem(PANEL_KEY) === "1";
  } catch {
    return false;
  }
}

export default function App() {
  const { messages, loading, slow, send, reset } = useChat();
  const health = useHealth();
  const [pickedId, setPickedId] = useState<string | null>(null);
  const [panelOpen, setPanelOpen] = useState<boolean>(readPanelPref);

  useEffect(() => {
    try {
      localStorage.setItem(PANEL_KEY, panelOpen ? "1" : "0");
    } catch {
      /* storage unavailable: ignore */
    }
  }, [panelOpen]);

  useEffect(() => {
    if (!panelOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPanelOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [panelOpen]);

  // The drawer shows the answer you picked, otherwise the latest one.
  const picked = messages.find((m) => m.id === pickedId && m.role === "assistant");
  const selected = picked ?? lastAssistant(messages);

  const openPipeline = (id: string) => {
    setPickedId(id);
    setPanelOpen(true);
  };
  const onReset = () => {
    reset();
    setPickedId(null);
  };

  return (
    <div className={`shell ${panelOpen ? "panel-open" : ""}`}>
      <div className="content">
        <header className="topbar">
          <span className="brand">MedGuard</span>
          <div className="topbar-actions">
            <button className="icon-btn" onClick={onReset} aria-label="New chat" title="New chat">
              <IconNewChat />
            </button>
            <button
              className={`icon-btn ${panelOpen ? "active" : ""}`}
              onClick={() => setPanelOpen((o) => !o)}
              aria-label={panelOpen ? "Close safety pipeline" : "Open safety pipeline"}
              aria-expanded={panelOpen}
              title="Safety pipeline"
            >
              <IconLayers />
            </button>
          </div>
        </header>

        {health === "offline" && <div className="banner">Can't reach the backend. Make sure the server is running.</div>}

        <Chat
          messages={messages}
          loading={loading}
          slow={slow}
          activeId={panelOpen ? selected?.id : undefined}
          onOpenPipeline={openPipeline}
          onSend={send}
        />
      </div>

      {panelOpen && <div className="backdrop" onClick={() => setPanelOpen(false)} />}
      <TracePanel message={selected} open={panelOpen} health={health} onClose={() => setPanelOpen(false)} />
    </div>
  );
}
