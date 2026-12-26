import { PIPELINE, tone } from "../lib";
import type { Tone } from "../lib";
import type { Health, Message } from "../types";
import { IconClose } from "./icons";

interface Props {
  message: Message | undefined;
  open: boolean;
  health: Health | "offline" | null;
  onClose: () => void;
}

function statusLine(health: Props["health"]): string {
  if (health === null) return "Connecting…";
  if (health === "offline") return "Backend offline";
  return `Middleware ${health.middleware_enabled ? "on" : "off"} · ${health.model}`;
}

interface StepProps {
  label: string;
  state: string;
  ms?: number;
  detail: string;
  t: Tone;
}

function Step({ label, state, ms, detail, t }: StepProps) {
  return (
    <li className={`step ${t}`}>
      <span className="step-dot" />
      <div className="step-body">
        <div className="step-line">
          <span className="step-name">{label}</span>
          {state && <span className="step-state">{state}</span>}
          {ms !== undefined && <span className="step-ms">{ms.toFixed(0)} ms</span>}
        </div>
        <div className="step-detail">{detail}</div>
      </div>
    </li>
  );
}

export function TracePanel({ message, open, health, onClose }: Props) {
  const trace = message?.trace ?? [];
  const hasTrace = trace.length > 0;
  const byLayer = new Map(trace.map((t) => [t.layer, t]));
  const modelRan = byLayer.has("Grounding") || byLayer.has("OutputSafety");
  const overhead = trace.reduce((sum, t) => sum + t.ms, 0);

  return (
    <aside className="panel" aria-label="Safety pipeline" aria-hidden={!open}>
      <div className="panel-inner">
        <div className="panel-head">
          <h2>Safety pipeline</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close safety pipeline">
            <IconClose />
          </button>
        </div>
        <p className="panel-meta">{statusLine(health)}</p>

        {!message && <p className="panel-note">Send a message to see which layers ran and what they changed.</p>}
        {message && !hasTrace && <p className="panel-note">No middleware trace for this answer.</p>}
        {hasTrace && (
          <p className="panel-note">
            Middleware overhead {overhead.toFixed(0)} ms (excludes the model call).
          </p>
        )}

        <ol className="steps">
          {PIPELINE.map((p) => {
            if (p.layer === "MODEL") {
              const t: Tone = hasTrace && modelRan ? "ok" : "skipped";
              const state = !hasTrace ? "" : modelRan ? "ran" : "skipped";
              const detail = hasTrace && !modelRan ? "Short-circuited: the AI was never called." : p.blurb;
              return <Step key={p.layer} label={p.label} state={state} detail={detail} t={t} />;
            }
            const item = byLayer.get(p.layer);
            if (!item) {
              return <Step key={p.layer} label={p.label} state={hasTrace ? "not run" : ""} detail={p.blurb} t="skipped" />;
            }
            return (
              <Step
                key={p.layer}
                label={p.label}
                state={item.action.replace("_", " ")}
                ms={item.ms}
                detail={item.detail || p.blurb}
                t={tone(item.action)}
              />
            );
          })}
        </ol>
      </div>
    </aside>
  );
}
