import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import type { Action } from "../api";
import { ACTIONS } from "../copy";
import type { InvoiceFile, Reveal } from "./api";

const CHOICES: Action[] = ["pay", "hold", "manager"];
const REASONS: Record<Action, string[]> = {
  pay: ["Everything matches"],
  hold: ["Supplier problem", "Order or receipt missing", "Price or amount too high"],
  manager: ["Above the limit", "New instruction"],
};

interface Props {
  file: InvoiceFile;
  reveal: Reveal | null;
  busy: boolean;
  send: (path: string, body?: object) => void;
}

/** Mounted once per invoice, so that nothing typed for the last one is left. */
export function AnswerPanel({ file, reveal, busy, send }: Props) {
  const [action, setAction] = useState<Action | null>(null);
  const [reason, setReason] = useState("");
  const [shortcuts, setShortcuts] = useState(true);
  const reasonField = useRef<HTMLInputElement>(null);
  const nextButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (reveal) nextButton.current?.focus();
  }, [reveal]);

  useEffect(() => {
    if (!shortcuts || reveal) return;
    const onKey = (event: KeyboardEvent) => {
      const typing = event.target instanceof HTMLInputElement && event.target.type === "text";
      const choice = CHOICES[Number(event.key) - 1];
      if (typing || !choice || event.ctrlKey || event.metaKey || event.altKey) return;
      event.preventDefault(); // or the digit would land in the reason field
      setAction(choice);
      reasonField.current?.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [shortcuts, reveal]);

  if (reveal) {
    const agree = reveal.program === reveal.person;
    return (
      <section className="answer" aria-labelledby="answer-title">
        <h2 id="answer-title">{agree ? "You agree with the program" : "You disagree with the program"}</h2>
        <dl id="verdicts" className={agree ? "verdicts" : "verdicts differ"}>
          <div>
            <dt>You</dt>
            <dd>{ACTIONS[reveal.person]}</dd>
          </div>
          <div>
            <dt>Program</dt>
            <dd>{ACTIONS[reveal.program]}</dd>
          </div>
        </dl>
        <p className="soft">Your answer is what happens to this invoice. The program can be wrong, and so can you.</p>
        <button
          ref={nextButton}
          type="button"
          className="main"
          aria-describedby="answer-title verdicts"
          onClick={() => send("/next")}
        >
          Next invoice <kbd>Enter</kbd>
        </button>
      </section>
    );
  }

  const ready = action !== null && reason.trim() !== "" && !busy;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (ready) send("/answer", { case_id: file.case_id, action, reason });
  };
  return (
    <section className="answer" aria-labelledby="answer-title">
      <h2 id="answer-title">What should happen to it?</h2>
      <form onSubmit={submit}>
        <fieldset>
          <legend className="hidden">Action</legend>
          {CHOICES.map((choice, i) => (
            <label key={choice}>
              <input
                type="radio"
                name="action"
                checked={action === choice}
                onChange={() => setAction(choice)}
              />
              <span>
                {ACTIONS[choice]} {shortcuts && <kbd>{i + 1}</kbd>}
              </span>
            </label>
          ))}
        </fieldset>
        <label className="reason">
          Why, in a few words
          <input
            ref={reasonField}
            type="text"
            maxLength={200}
            autoComplete="off"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </label>
        {action && (
          <p className="suggestions">
            {REASONS[action].map((text) => (
              <button
                key={text}
                type="button"
                onClick={() => {
                  setReason(text);
                  reasonField.current?.focus();
                }}
              >
                {text}
              </button>
            ))}
          </p>
        )}
        <div className="submit">
          <button type="submit" className="main" aria-disabled={!ready}>
            Answer, then see the program <kbd>Enter</kbd>
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => send("/skip", { case_id: file.case_id, reason: "cannot tell" })}
          >
            I cannot tell
          </button>
        </div>
        <label className="toggle">
          <input
            type="checkbox"
            checked={shortcuts}
            onChange={(event) => setShortcuts(event.target.checked)}
          />
          Keys 1, 2 and 3 choose an action
        </label>
      </form>
    </section>
  );
}
