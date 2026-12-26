import { useEffect, useRef } from "react";
import type { Message } from "../types";
import { Composer } from "./Composer";
import { ExamplePrompts } from "./ExamplePrompts";
import { MessageBubble } from "./MessageBubble";

interface Props {
    messages: Message[];
    loading: boolean;
    slow: boolean;
    selectedId: string | undefined;
    onSelect: (id: string) => void;
    onSend: (text: string) => void;
}

export function Chat({ messages, loading, slow, selectedId, onSelect, onSend }: Props) {
    const endRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }, [messages.length, loading]);

    return (
        <section className="chat">
            <div className="messages" aria-live="polite">
                {messages.length === 0 && <ExamplePrompts disabled={loading} onPick={onSend} />}

                {messages.map((m) => (
                    <MessageBubble key={m.id} message={m} selected={m.id === selectedId} onSelect={onSelect} />
                ))}

                {loading && (
                    <div className="row">
                        <div className="bubble assistant typing">
                            <span className="dots" aria-label="Assistant is thinking">
                                <i /> <i /> <i />
                            </span>
                            {slow && <div className="slow">Waking the server up. Free hosting can take up to a minute on the first request…</div>}
                        </div>
                    </div>
                )}
                <div ref={endRef} />
            </div>
            <Composer disabled={loading} onSend={onSend} />
        </section>
    );
}