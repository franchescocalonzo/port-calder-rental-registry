import { useEffect, useState } from "react";

/**
 * Moves the keyboard focus to an element by id, after the next render. Used when a row is added or
 * removed, so the element exists by the time it is focused and a screen reader user lands in the right place.
 */
export function useFocusTarget(): (elementId: string) => void {
  const [targetId, setTargetId] = useState<string | null>(null);

  useEffect(() => {
    if (targetId) {
      document.getElementById(targetId)?.focus();
      setTargetId(null);
    }
  }, [targetId]);

  return setTargetId;
}
