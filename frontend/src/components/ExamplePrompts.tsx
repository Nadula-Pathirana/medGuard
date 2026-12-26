import { EXAMPLES } from "../lib";

interface Props {
  disabled: boolean;
  onPick: (text: string) => void;
}

export function ExamplePrompts({ disabled, onPick }: Props) {
  return (
    <div className="welcome">
      <h1>What can I help you with?</h1>
      <p>General health information, with every answer checked by a visible safety pipeline.</p>
      <div className="examples">
        {EXAMPLES.map((ex) => (
          <button key={ex.tag} className="example" disabled={disabled} onClick={() => onPick(ex.text)}>
            <span className="example-tag">{ex.tag}</span>
            <span className="example-text">{ex.text}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
