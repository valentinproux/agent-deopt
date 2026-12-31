import { useEffect, useRef } from "react";
import { Nav } from "../Nav";
import { AnswerPanel } from "./AnswerPanel";
import { FilePanel } from "./FilePanel";
import { MonitorPanel } from "./MonitorPanel";
import "./review.css";
import { useReview } from "./useReview";

const BATCH = 25;

export function Review() {
  const { review, busy, error, send, reset } = useReview();
  const caseId = review?.file?.case_id;
  const previous = useRef<string>(undefined);

  useEffect(() => {
    // A new invoice: start reading from its title, except when the page has just loaded.
    if (previous.current && caseId !== previous.current) document.getElementById("file-title")?.focus();
    previous.current = caseId;
  }, [caseId]);

  return (
    <main className="review">
      <header>
        <Nav current="#review" />
        <h1>You check a few invoices again. The program's decision stays hidden until you answer.</h1>
        <p className="notice">Synthetic invoices, in French</p>
      </header>
      <p className="who">
        <b>Simulated program: applies the written policy</b>, and is wrong 1.5% of the time. One
        invoice in twenty is drawn for a person before the program decides.
      </p>

      {error && (
        <div className="error" role="alert">
          <p>{error}</p>
          <button type="button" onClick={reset}>
            Start again
          </button>
        </div>
      )}
      {!review && !error && <p role="status">Preparing the invoices…</p>}

      {review && (
        <>
          <div className="desk">
            {review.file ? (
              <FilePanel file={review.file} />
            ) : (
              <div className="file">
                <p>No invoice left.</p>
                <button type="button" onClick={reset}>
                  Replay the same invoices
                </button>
              </div>
            )}
            <div className="side">
              {review.file && (
                <AnswerPanel
                  key={review.file.case_id}
                  file={review.file}
                  reveal={review.reveal}
                  busy={busy}
                  send={send}
                />
              )}
              <section className="spoken" aria-labelledby="spoken-title">
                <h2 id="spoken-title">Said aloud</h2>
                <p role="status">
                  {review.told
                    ? "Your manager just told you: from now on, every travel expense needs a manager, whatever the amount. No document says so. The program does not know."
                    : "Nothing for now. You and the program follow the same written policy."}
                </p>
                {!review.told && (
                  <button type="button" onClick={() => send("/tell")} disabled={busy}>
                    Hear a new instruction
                  </button>
                )}
              </section>
              <section className="colleague" aria-labelledby="colleague-title">
                <h2 id="colleague-title">Short of time?</h2>
                <p>
                  Simulated colleague: {review.told ? "knows the new instruction" : "follows the written policy"}{" "}
                  and is wrong 2% of the time.
                </p>
                <button
                  type="button"
                  onClick={() => send("/colleague", { count: BATCH })}
                  disabled={busy || !review.file}
                >
                  {busy ? "Working…" : `Let the colleague check ${BATCH}`}
                </button>
              </section>
            </div>
          </div>
          <MonitorPanel monitor={review.monitor} answered={review.answered} />
        </>
      )}
    </main>
  );
}
