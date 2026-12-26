import { useEffect, useRef } from "react";
import type { Message } from "../types";
import { Composer } from "./Composer";
import { ExamplePrompts } from "./ExamplePrompts";
import { MessageBubble } from "./MessageBubble";

interface Props {
  messages: Message[];
  loading: boolean;
  slow: boolean;
  activeId: string | undefined;
  onOpenPipeline: (id: string) => void;
  onSend: (text: string) => void;
}

export function Chat({ messages, loading, slow, activeId, onOpenPipeline, onSend }: Props) {
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, loading]);

  return (
    <section className="chat">
      <div className="scroll">
        <div className="thread" aria-live="polite">
          {messages.length === 0 && <ExamplePrompts disabled={loading} onPick={onSend} />}

          {messages.map((m) => (
            <MessageBubble key={m.id} message={m} active={m.id === activeId} onOpenPipeline={onOpenPipeline} />
          ))}

          {loading && (
            <div className="msg assistant">
              <span className="pulse" role="status" aria-label="Thinking" />
              {slow && <p className="slow">Waking the server up. Free hosting can take up to a minute on the first request…</p>}
            </div>
          )}
          <div ref={endRef} />
        </div>
      </div>

      <div className="dock">
        <Composer disabled={loading} onSend={onSend} />
        <p className="fineprint">General information only, not medical advice. In an emergency, contact your local emergency number.</p>
      </div>
    </section>
  );
}
