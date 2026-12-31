import type { ChangeName, Snapshot } from "./api";
import { Chart } from "./Chart";
import { CHANGES, story } from "./copy";
import { Lane } from "./Lane";
import { Ledger } from "./Ledger";
import { Log } from "./Log";
import { Nav } from "./Nav";
import { useSimulation } from "./useSimulation";

const SPEEDS = [
  { value: 8, label: "1×" },
  { value: 40, label: "5×" },
  { value: 160, label: "20×" },
];

/** Both limit changes set the same limit, so only one of them makes sense per run. */
function unavailable(snapshot: Snapshot, name: ChangeName): boolean {
  const done = snapshot.changes.map((c) => c.name);
  const limit = name === "oral" || name === "announced";
  return done.includes(name) || (limit && (done.includes("oral") || done.includes("announced")));
}

export function App() {
  const { snapshot, running, setRunning, speed, setSpeed, finished, error, changeRule, reset } =
    useSimulation();

  return (
    <main>
      <header>
        <Nav current="" />
        <h1>Two copies of one program check the same invoices. Only the right one is watched.</h1>
        <p className="notice">Simulation on synthetic invoices, no language model involved</p>
      </header>

      {error && (
        <div className="error" role="alert">
          <p>{error}</p>
          <button type="button" onClick={reset}>
            Start again
          </button>
        </div>
      )}

      {snapshot && (
        <>
          <section className="rules" aria-labelledby="rules-title">
            <h2 id="rules-title">Change a rule while it runs</h2>
            <div className="choices">
              {CHANGES.map(({ name, title, detail }) => {
                const applied = snapshot.changes.some((c) => c.name === name);
                const off = finished || unavailable(snapshot, name);
                return (
                  // aria-disabled rather than disabled: keyboard focus stays where it was.
                  <button
                    key={name}
                    type="button"
                    className={applied ? "applied" : undefined}
                    aria-disabled={off}
                    onClick={() => !off && changeRule(name)}
                  >
                    <b>{title}</b>
                    <span>{applied ? `In force. ${detail}` : detail}</span>
                  </button>
                );
              })}
            </div>
          </section>

          <div className="playback" role="group" aria-label="Playback">
            <button type="button" onClick={() => setRunning(!running)} disabled={finished}>
              {running ? "Pause" : "Play"}
            </button>
            <button type="button" onClick={reset}>
              Reset
            </button>
            <fieldset>
              <legend>Speed</legend>
              {SPEEDS.map(({ value, label }) => (
                <label key={value}>
                  <input
                    type="radio"
                    name="speed"
                    checked={speed === value}
                    onChange={() => setSpeed(value)}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </fieldset>
          </div>

          <p className="story" role="status">
            {story(snapshot)}
          </p>

          <div className="lanes">
            <Lane name="unmonitored" side={snapshot.sides.unmonitored} />
            <Lane name="monitored" side={snapshot.sides.monitored} />
            <p className="truth">
              <b>Only the simulator can count this amount.</b> It knows the rule in force. In a real
              company nobody sees this number, which is why the program on the left stays silent. The
              reference is the slow, costly decider: a large model or a person who knows the rule. It
              is wrong 1% of the time.
            </p>
          </div>

          <div className="details">
            <Ledger rows={snapshot.rows} />
            <Chart snapshot={snapshot} />
            <Log snapshot={snapshot} />
          </div>
        </>
      )}
    </main>
  );
}
