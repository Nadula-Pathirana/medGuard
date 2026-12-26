import { useEffect, useRef, useState } from "react";
import { MAX_CHARS } from "../lib";
import { IconArrowUp } from "./icons";

interface Props {
  disabled: boolean;
  onSend: (text: string) => void;
}

export function Composer({ disabled, onSend }: Props) {
  const [text, setText] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  // Auto-grow up to ~8 lines (the CSS sets max-height).
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [text]);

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
        ref={ref}
        value={text}
        rows={1}
        maxLength={MAX_CHARS}
        placeholder="Ask a health question"
        aria-label="Message"
        autoFocus
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            submit();
          }
        }}
      />
      {text.length > MAX_CHARS - 200 && (
        <span className="count">
          {text.length}/{MAX_CHARS}
        </span>
      )}
      <button type="submit" className="send" disabled={disabled || !text.trim()} aria-label="Send message">
        <IconArrowUp />
      </button>
    </form>
  );
}
