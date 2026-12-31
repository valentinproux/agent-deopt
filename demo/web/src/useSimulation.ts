import { useCallback, useEffect, useState } from "react";
import * as api from "./api";
import type { ChangeName, Snapshot } from "./api";

const TICK_MS = 250;

/** A late answer to an older request must not take the page back in time. */
function newest(current: Snapshot | null, next: Snapshot): Snapshot {
  if (current?.id !== next.id) return current ?? next;
  const older = next.position < current.position || next.changes.length < current.changes.length;
  return older ? current : next;
}

export function useSimulation() {
  const [run, setRun] = useState(0);
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [running, setRunning] = useState(
    () => !window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [speed, setSpeed] = useState(40);
  const [error, setError] = useState<string | null>(null);

  const id = snapshot?.id;
  const finished = snapshot !== null && snapshot.position >= snapshot.horizon;

  const fail = useCallback((reason: unknown) => {
    // fetch throws a TypeError when the server cannot be reached at all.
    const known = reason instanceof Error && !(reason instanceof TypeError);
    setError(known ? reason.message : "The demo server cannot be reached. Check that the API is running.");
  }, []);

  useEffect(() => {
    let cancelled = false;
    api.create().then(
      (created) => !cancelled && setSnapshot(created),
      (reason) => !cancelled && fail(reason),
    );
    return () => {
      cancelled = true;
    };
  }, [run, fail]);

  useEffect(() => {
    if (!id || !running || finished || error) return;
    let cancelled = false;
    let timer: number;
    const tick = async () => {
      try {
        const next = await api.advance(id, (speed * TICK_MS) / 1000);
        if (cancelled) return;
        setSnapshot((current) => newest(current, next));
        timer = window.setTimeout(tick, TICK_MS);
      } catch (reason) {
        if (!cancelled) fail(reason);
      }
    };
    timer = window.setTimeout(tick, TICK_MS);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [id, running, finished, error, speed, fail]);

  const changeRule = (name: ChangeName) => {
    if (!id) return;
    api.change(id, name).then((next) => {
      setSnapshot((current) => newest(current, next));
      setRunning(true);
    }, fail);
  };

  const reset = () => {
    setSnapshot(null);
    setError(null);
    setRunning(true);
    setRun((n) => n + 1);
  };

  return { snapshot, running, setRunning, speed, setSpeed, finished, error, changeRule, reset };
}
