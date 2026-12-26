import { PIPELINE, TONE_ICON, tone } from "../lib";
import type { Tone } from "../lib";
import type { Message } from "../types";

interface Props {
    message: Message | undefined;
}

export function TracePanel({ message }: Props) {
    const trace = message?.trace ?? [];

    if (!message) {
        return (
            <aside className="side">
                <h3>Safety pipeline</h3>
                <p className="muted">Send a message to see which layers ran, what they changed, and how long they took.</p>
                <ol className="steps">
                    {PIPELINE.map((p) => (
                        <li key={p.layer} className="step skipped">
                            <span className="dot">{TONE_ICON.skipped}</span>
                            <div>
                                <div className="step-title">{p.label}</div>
                                <div className="step-detail">{p.blurb}</div>
                            </div>
                        </li>
                    ))}
                </ol>
            </aside>
        );
    }

    if (trace.length === 0) {
        return (
            <aside className="side">
                <h3>Safety pipeline</h3>
                <p className="muted">No middleware trace for this answer. The server may be running with middleware disabled.</p>
            </aside>
        );
    }

    const byLayer = new Map(trace.map((t) => [t.layer, t]));
    const modelRan = byLayer.has("Grounding") || byLayer.has("OutputSafety");
    const overhead = trace.reduce((sum, t) => sum + t.ms, 0);

    return (
        <aside className="side">
            <h3>Safety pipeline</h3>
            <p className="muted">
                Layers ran in this order for the selected answer. Middleware overhead: <strong>{overhead.toFixed(0)} ms</strong>{" "}
                (excludes the model call).
            </p>
            <ol className="steps">
                {PIPELINE.map((p) => {
                    if (p.layer === "MODEL") {
                        const t: Tone = modelRan ? "ok" : "skipped";
                        return (
                            <li key={p.layer} className={`step ${t}`}>
                                <span className="dot">{TONE_ICON[t]}</span>
                                <div>
                                    <div className="step-title">
                                        {p.label} <span className="pill">{modelRan ? "ran" : "skipped"}</span>
                                    </div>
                                    <div className="step-detail">{modelRan ? p.blurb : "Short-circuited: the AI was never called."}</div>
                                </div>
                            </li>
                        );
                    }
                    const item = byLayer.get(p.layer);
                    const t: Tone = item ? tone(item.action) : "skipped";
                    return (
                        <li key={p.layer} className={`step ${t}`}>
                            <span className="dot">{TONE_ICON[t]}</span>
                            <div>
                                <div className="step-title">
                                    {p.label}
                                    {item ? (
                                        <>
                                            <span className="pill">{item.action.replace("_", " ")}</span>
                                            <span className="ms">{item.ms.toFixed(0)} ms</span>
                                        </>
                                    ) : (
                                        <span className="pill">not run</span>
                                    )}
                                </div>
                                <div className="step-detail">{item?.detail || p.blurb}</div>
                            </div>
                        </li>
                    );
                })}
            </ol>
        </aside>
    );
}