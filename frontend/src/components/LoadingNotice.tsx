import { useRotatingIndex } from "../hooks/useRotatingIndex";
import { useSlowLoading } from "../hooks/useSlowLoading";
import { cn } from "../lib/cn";
import { Spinner } from "./ui/Spinner";

/** The first message is the honest one. The others keep the wait lively. The last one stays until loading ends. */
export const WAKING_UP_MESSAGES = [
  "It looks like the server is waking up from idle.",
  "Opening the registry ledger...",
  "Checking the fee balances...",
  "Counting units and annual fees...",
  "Almost there. A free server can take up to a minute.",
];

/** A shorter list for a button that is already spinning (sign in, save, upload). */
export const WAKING_UP_FORM_MESSAGES = [
  "It looks like the server is waking up from idle.",
  "Almost there. A free server can take up to a minute.",
];

/** Messages for the first 4 seconds of a slow wait, then rotating. A screen reader hears only the first one. */
function useWaitingMessage(active: boolean, messages: string[]) {
  const slow = useSlowLoading(active);
  const index = useRotatingIndex(messages.length, slow);
  return { slow, text: messages[index] };
}

interface LoadingNoticeProps {
  /** What is loading, for example "Loading properties". Replaced by the waking-up messages when it takes long. */
  label: string;
  /** Use inside a small area such as a form section: less padding, smaller text and a shorter message list. */
  compact?: boolean;
}

/** A spinner with a status message. After a few seconds the text changes to rotating waking-up messages. */
export function LoadingNotice({ label, compact = false }: LoadingNoticeProps) {
  // The component only exists while loading, so the timer starts when it mounts.
  const { slow, text } = useWaitingMessage(true, compact ? WAKING_UP_FORM_MESSAGES : WAKING_UP_MESSAGES);
  const visibleText = slow ? text : `${label}...`;
  return (
    <div className={cn("text-muted-foreground", compact ? "text-sm" : "py-6")}>
      {/* The announcement changes once (loading, then waking up). The rotating text below is hidden from screen readers. */}
      <p role="status" className="sr-only">
        {slow ? WAKING_UP_MESSAGES[0] : `${label}...`}
      </p>
      <div aria-hidden="true" className={cn("flex items-start gap-2", compact ? "min-h-10" : "min-h-12")}>
        <Spinner className="mt-1 shrink-0" />
        {/* The key makes the text fade in again every time it changes. */}
        <span key={visibleText} className="message-in">
          {visibleText}
        </span>
      </div>
    </div>
  );
}

interface WakingUpNoticeProps {
  active: boolean;
  messages?: string[];
}

/** Shows the waking-up messages under a button that already spins. Takes no space until the wait is slow. */
export function WakingUpNotice({ active, messages = WAKING_UP_FORM_MESSAGES }: WakingUpNoticeProps) {
  const { slow, text } = useWaitingMessage(active, messages);
  const showing = active && slow;
  return (
    <>
      {/* While empty it is visually hidden (sr-only is out of the layout), so it adds no gap to the form. */}
      <p role="status" className="sr-only">
        {showing ? messages[0] : ""}
      </p>
      {showing && (
        <p aria-hidden="true" className="min-h-10 text-sm text-muted-foreground">
          <span key={text} className="message-in">
            {text}
          </span>
        </p>
      )}
    </>
  );
}
