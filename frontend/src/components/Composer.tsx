import { useState } from "react";
import { MAX_CHARS } from "../lib";

interface Props {
    disabled: boolean;
    onSend: (text: string) => void;
}

export function Composer({ disabled, onSend }: Props) {
    const [text, setText] = useState("");

    const submit = () => {
        const t = text.trim();
        if (!t || disabled) return;
        onSend(t);
        setText("");
    };

    return (
        <form
            className="composer"
            onSubmit={(e) => {
                e.preventDefault();
                submit();
            }}
        >
            <textarea
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                        e.preventDefault();
                        submit();
                    }
                }}
                placeholder="Ask a general health question…  (Enter to send, Shift+Enter for a new line)"
                rows={2}
                maxLength={MAX_CHARS}
                aria-label="Message"
                autoFocus
            />
            <div className="composer-row">
                <span className="count">
                    {text.length}/{MAX_CHARS}
                </span>
                <button type="submit" disabled={disabled || !text.trim()}>
                    Send
                </button>
            </div>
        </form>
    );
}