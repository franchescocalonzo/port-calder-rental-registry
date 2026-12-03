import { useEffect, useState } from "react";

/** How long a request may take before we assume the free-tier server is waking up from idle. */
export const SLOW_LOADING_MS = 4000;

/** True once `active` has stayed true for `delayMs`. Resets as soon as `active` turns false. */
export function useSlowLoading(active: boolean, delayMs: number = SLOW_LOADING_MS): boolean {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (!active) {
      setSlow(false);
      return;
    }
    const timer = window.setTimeout(() => setSlow(true), delayMs);
    return () => window.clearTimeout(timer);
  }, [active, delayMs]);

  return slow;
}
