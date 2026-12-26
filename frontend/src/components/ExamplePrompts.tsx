import { EXAMPLES } from "../lib";

interface Props {
    disabled: boolean;
    onPick: (text: string) => void;
}

export function ExamplePrompts({ disabled, onPick }: Props) {
    return (
        <div className="welcome">
            <h2>Safer medical information, enforced by middleware</h2>
            <p>
                Ask a general health question. Every message passes through a pipeline of safety layers, and the panel on the
                right shows exactly what each layer did. Try an example:
            </p>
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