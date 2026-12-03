import { useEffect, useState } from "react";

/** How long each waiting message stays on screen. */
export const MESSAGE_INTERVAL_MS = 3500;

/** Counts 0, 1, 2... every `intervalMs` while `active`, and stops on the last message instead of looping. */
export function useRotatingIndex(count: number, active: boolean, intervalMs: number = MESSAGE_INTERVAL_MS): number {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (!active) {
      setIndex(0);
      return;
    }
    const timer = window.setInterval(() => setIndex((current) => Math.min(current + 1, count - 1)), intervalMs);
    return () => window.clearInterval(timer);
  }, [active, count, intervalMs]);

  return index;
}
