import { useState } from "react";
import ReactMarkdown from "react-markdown";
import type { Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { domainOf, stripSourcesFooter } from "../lib";
import type { Message } from "../types";
import { IconCheck, IconCopy, IconLayers } from "./icons";

const mdComponents: Components = {
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ),
};

interface Props {
  message: Message;
  active: boolean;
  onOpenPipeline: (id: string) => void;
}

export function MessageBubble({ message, active, onOpenPipeline }: Props) {
  const [copied, setCopied] = useState(false);

  if (message.role === "user") {
    return (
      <div className="msg user">
        <div className="user-bubble">{message.content}</div>
      </div>
    );
  }

  const { flags, trace = [], sources = [] } = message;
  const text = sources.length ? stripSourcesFooter(message.content) : message.content;
  const piiRedacted = trace.some((t) => t.layer === "PIIRedaction" && t.action === "redacted");
  const notes = [flags?.blocked && "Blocked by guardrail", flags?.rewritten && "Adjusted by safety layer", piiRedacted && "PII redacted"]
    .filter(Boolean)
    .join(" · ");

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable (for example on plain http) */
    }
  };

  return (
    <div className="msg assistant">
      <div className="md">
        <ReactMarkdown remarkPlugins={[remarkGfm]} components={mdComponents}>
          {text}
        </ReactMarkdown>
      </div>

      {flags?.emergency && <p className="emergency-note">Emergency response</p>}

      {sources.length > 0 && (
        <div className="sources">
          <span className="sources-label">Sources</span>
          {sources.map((s) => (
            <a key={s.url} className="source" href={s.url} target="_blank" rel="noopener noreferrer" title={s.title}>
              <span className="source-domain">{domainOf(s.url)}</span>
              <span className="source-title">{s.title}</span>
            </a>
          ))}
        </div>
      )}

      {!message.error && (
        <div className="actions">
          <button className="icon-btn small" onClick={copy} aria-label="Copy answer" title="Copy">
            {copied ? <IconCheck /> : <IconCopy />}
          </button>
          {trace.length > 0 && (
            <button
              className={`icon-btn small ${active ? "active" : ""}`}
              onClick={() => onOpenPipeline(message.id)}
              aria-label="Show safety pipeline for this answer"
              title="Safety pipeline"
            >
              <IconLayers />
            </button>
          )}
          {notes && <span className="note">{notes}</span>}
        </div>
      )}
    </div>
  );
}
