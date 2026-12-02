import { useEffect, useState } from "react";

import { ApiError, isAbortError } from "../api/request";

interface ResourceState<T> {
  data: T | null;
  error: ApiError | null;
  loading: boolean;
}

/**
 * Loads data when the page opens or the dependencies change, and cancels the request if they change again.
 * Old data stays on screen while a reload is in progress.
 */
export function useResource<T>(load: (signal: AbortSignal) => Promise<T>, dependencies: unknown[]) {
  const [state, setState] = useState<ResourceState<T>>({ data: null, error: null, loading: true });
  const [reloadCount, setReloadCount] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState((previous) => ({ ...previous, loading: true, error: null }));
    load(controller.signal)
      .then((data) => setState({ data, error: null, loading: false }))
      .catch((error: unknown) => {
        if (isAbortError(error)) {
          return;
        }
        const apiError = error instanceof ApiError ? error : new ApiError(0, "unknown", "Something went wrong.");
        setState({ data: null, error: apiError, loading: false });
      });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...dependencies, reloadCount]);

  return { ...state, reload: () => setReloadCount((count) => count + 1) };
}
