import { useCallback, useEffect, useState } from "react";
import { post } from "./api";
import type { ReviewState } from "./api";

export function useReview() {
  const [run, setRun] = useState(0);
  const [review, setReview] = useState<ReviewState | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fail = useCallback((reason: unknown) => {
    // fetch throws a TypeError when the server cannot be reached at all.
    const known = reason instanceof Error && !(reason instanceof TypeError);
    setError(known ? reason.message : "The demo server cannot be reached. Check that the API is running.");
  }, []);

  useEffect(() => {
    let cancelled = false;
    post("").then(
      (created) => !cancelled && setReview(created),
      (reason) => !cancelled && fail(reason),
    );
    return () => {
      cancelled = true;
    };
  }, [run, fail]);

  const send = async (path: string, body?: object) => {
    if (!review || busy) return;
    setBusy(true);
    try {
      setReview(await post(`/${review.id}${path}`, body));
    } catch (reason) {
      fail(reason);
    } finally {
      setBusy(false);
    }
  };

  const reset = () => {
    setReview(null);
    setError(null);
    setRun((n) => n + 1);
  };

  return { review, busy, error, send, reset };
}
