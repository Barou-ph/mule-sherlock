"use client";

import { useCallback, useEffect, useReducer, useRef } from "react";

interface State<T> {
  key: string;
  data: T | null;
  error: unknown;
}

type Action<T> = { type: "ok"; key: string; data: T } | { type: "fail"; key: string; error: unknown };

function reducer<T>(state: State<T>, action: Action<T>): State<T> {
  return action.type === "ok"
    ? { key: action.key, data: action.data, error: null }
    : { key: action.key, data: state.data, error: action.error };
}

export interface ApiState<T> {
  data: T | null;
  error: unknown;
  /** True until the request for the current key has finished. Stale data stays in `data`. */
  loading: boolean;
  reload: () => void;
}

/**
 * Fetch data for `key`. The request restarts whenever `key` changes (put every
 * input that affects the request into it) or `reload()` is called. Earlier
 * in-flight requests are aborted, so a slow response can never overwrite a newer one.
 * Pass `key = null` to stay idle.
 */
export function useApi<T>(key: string | null, fetcher: (signal: AbortSignal) => Promise<T>): ApiState<T> {
  const [state, dispatch] = useReducer(reducer<T>, { key: "", data: null, error: null });
  const [reloadToken, bump] = useReducer((n: number) => n + 1, 0);
  const fetcherRef = useRef(fetcher);
  useEffect(() => {
    fetcherRef.current = fetcher;
  });

  const requestKey = key === null ? null : `${key}#${reloadToken}`;
  useEffect(() => {
    if (requestKey === null) return;
    const controller = new AbortController();
    fetcherRef
      .current(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) dispatch({ type: "ok", key: requestKey, data });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        dispatch({ type: "fail", key: requestKey, error });
      });
    return () => controller.abort();
  }, [requestKey]);

  const reload = useCallback(() => bump(), []);
  return {
    data: state.data,
    error: state.key === requestKey ? state.error : null,
    loading: requestKey !== null && state.key !== requestKey,
    reload,
  };
}
