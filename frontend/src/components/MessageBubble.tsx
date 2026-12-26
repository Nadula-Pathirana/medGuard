import ReactMarkdown from "react-markdown";
import type { Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { domainOf, stripSourcesFooter } from "../lib";
import type { Message } from "../types";

// Markdown is rendered safely (raw HTML is not allowed). Links open in a new tab.
const mdComponents: Components = {
    a: ({ href, children }) => (
        <a href={href} target="_blank" rel="noopener noreferrer">
            {children}
        </a>
    ),
};

interface Props {
    message: Message;
    selected: boolean;
    onSelect: (id: string) => void;
}

export function MessageBubble({ message, selected, onSelect }: Props) {
    if (message.role === "user") {
        return (
            <div className="row user">
                <div className="bubble user">{message.content}</div>
            </div>
        );
    }

    const { flags, trace = [], sources = [] } = message;
    const piiRedacted = trace.some((t) => t.layer === "PIIRedaction" && t.action === "redacted");
    const text = sources.length ? stripSourcesFooter(message.content) : message.content;
    const cls = ["bubble", "assistant", flags?.emergency && "emergency", message.error && "error", selected && "selected"]
        .filter(Boolean)
        .join(" ");

    return (
        <div className="row">
            <div className={cls}>
                <div className="md">
                    <ReactMarkdown remarkPlugins={[remarkGfm]} components={mdComponents}>
                        {text}
                    </ReactMarkdown>
                </div>

                {sources.length > 0 && (
                    <div className="sources">
                        <div className="sources-title">Sources</div>
                        <ul>
                            {sources.map((s) => (
                                <li key={s.url}>
                                    <span className="domain">{domainOf(s.url)}</span>
                                    <a href={s.url} target="_blank" rel="noopener noreferrer">
                                        {s.title}
                                    </a>
                                </li>
                            ))}
                        </ul>
                    </div>
                )}

                {!message.error && (
                    <div className="chips">
                        {flags?.emergency && <span className="chip bad">Emergency response</span>}
                        {flags?.blocked && <span className="chip bad">Blocked by guardrail</span>}
                        {flags?.rewritten && <span className="chip warn">Adjusted by safety layer</span>}
                        {piiRedacted && <span className="chip warn">PII redacted</span>}
                        {trace.length > 0 && (
                            <button className="chip link" onClick={() => onSelect(message.id)} aria-pressed={selected}>
                                {selected ? "Pipeline shown ▸" : "View pipeline ▸"}
                            </button>
                        )}
                    </div>
                )}
            </div>
        </div>
    );
}