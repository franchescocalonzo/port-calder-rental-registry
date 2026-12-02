import { useEffect } from "react";

/** Sets the browser tab title, so each page is named for screen reader and tab users. */
export function useDocumentTitle(title: string): void {
  useEffect(() => {
    document.title = `${title} | Port Calder Rental Registry`;
  }, [title]);
}
