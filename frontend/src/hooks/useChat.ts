import { useCallback, useRef, useState } from "react";
import { describeError, sendChat } from "../api";
import { uid } from "../lib";
import type { Message } from "../types";

const SLOW_MS = 6000; // show a "server is waking up" hint (free hosting cold-starts in Phase 5)

export function useChat() {
    const [messages, setMessages] = useState<Message[]>([]);
    const [loading, setLoading] = useState(false);
    const [slow, setSlow] = useState(false);
    const [sessionId, setSessionId] = useState<string>(uid); // new page load = new session (backend memory is in-process)
    const abortRef = useRef<AbortController | null>(null);

    const send = useCallback(
        async (text: string) => {
            const content = text.trim();
            if (!content || loading) return;

            setMessages((m) => [...m, { id: uid(), role: "user", content }]);
            setLoading(true);
            setSlow(false);
            const timer = window.setTimeout(() => setSlow(true), SLOW_MS);
            const ctrl = new AbortController();
            abortRef.current = ctrl;

            try {
                const r = await sendChat(sessionId, content, ctrl.signal);
                setMessages((m) => [
                    ...m,
                    { id: uid(), role: "assistant", content: r.reply, sources: r.sources, trace: r.trace, flags: r.flags },
                ]);
            } catch (e) {
                if ((e as Error).name === "AbortError") return; // user reset the session mid-request
                setMessages((m) => [...m, { id: uid(), role: "assistant", content: describeError(e), error: true }]);
            } finally {
                window.clearTimeout(timer);
                setLoading(false);
                setSlow(false);
            }
        },
        [loading, sessionId],
    );

    const reset = useCallback(() => {
        abortRef.current?.abort();
        setMessages([]);
        setSessionId(uid());
        setLoading(false);
        setSlow(false);
    }, []);

    return { messages, loading, slow, send, reset };
}