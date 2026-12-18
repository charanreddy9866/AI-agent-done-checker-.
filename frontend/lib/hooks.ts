"use client";

import { useCallback, useEffect, useState } from "react";
import { messageOf } from "./api";

interface Loaded<T> {
  key: string;
  data?: T;
  error?: string;
}

/** Loads data whenever the key changes. Answers that arrive after a newer request are ignored. */
export function useLoad<T>(key: string, load: () => Promise<T>) {
  const [version, setVersion] = useState(0);
  const [state, setState] = useState<Loaded<T>>({ key: "" });
  const current = `${version}:${key}`;

  useEffect(() => {
    let active = true;
    load().then(
      (data) => active && setState({ key: current, data }),
      (error: unknown) => active && setState({ key: current, error: messageOf(error) }),
    );
    return () => {
      active = false;
    };
    // `load` is a new function on every render. The key says when its result would differ.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current]);

  const reload = useCallback(() => setVersion((value) => value + 1), []);
  return { data: state.data, error: state.error, loading: state.key !== current, reload };
}

/** Runs an action once at a time and keeps its error message. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async (action: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (caught) {
      setError(messageOf(caught));
    } finally {
      setBusy(false);
    }
  };
  return { busy, error, run };
}
