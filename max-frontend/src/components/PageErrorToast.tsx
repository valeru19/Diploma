/**
 * Плавающее уведомление об ошибке вверху viewport (portal → body).
 * Иначе position:fixed ломается из‑за transform на .page-outlet-frame.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

const LEAVE_MS = 350;
/** Не скрывать сразу после выбора файла (событие change на input). */
const INTERACTION_LISTEN_DELAY_MS = 600;

const DISMISS_EVENTS = ["pointerdown", "keydown", "input", "submit"] as const;

type PageErrorToastProps = {
  message: string | null;
  onDismiss: () => void;
  autoHideMs?: number;
};

type Phase = "hidden" | "visible" | "leaving";

export function PageErrorToast({ message, onDismiss, autoHideMs = 6000 }: PageErrorToastProps) {
  const [phase, setPhase] = useState<Phase>("hidden");
  const [displayText, setDisplayText] = useState<string | null>(null);
  const phaseRef = useRef<Phase>("hidden");
  const autoHideTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const leaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const interactionDelayRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  phaseRef.current = phase;

  const clearTimers = useCallback(() => {
    if (autoHideTimerRef.current) clearTimeout(autoHideTimerRef.current);
    if (leaveTimerRef.current) clearTimeout(leaveTimerRef.current);
    if (interactionDelayRef.current) clearTimeout(interactionDelayRef.current);
    autoHideTimerRef.current = null;
    leaveTimerRef.current = null;
    interactionDelayRef.current = null;
  }, []);

  const beginHide = useCallback(() => {
    if (phaseRef.current === "leaving" || phaseRef.current === "hidden") return;
    setPhase("leaving");
    if (autoHideTimerRef.current) clearTimeout(autoHideTimerRef.current);
    leaveTimerRef.current = setTimeout(() => {
      setPhase("hidden");
      setDisplayText(null);
      phaseRef.current = "hidden";
      onDismiss();
    }, LEAVE_MS);
  }, [onDismiss]);

  useEffect(() => {
    clearTimers();

    if (!message) {
      setPhase("hidden");
      setDisplayText(null);
      phaseRef.current = "hidden";
      return;
    }

    setDisplayText(message);
    setPhase("hidden");
    phaseRef.current = "hidden";
    const showFrame = requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        setPhase("visible");
        phaseRef.current = "visible";
      });
    });

    autoHideTimerRef.current = setTimeout(() => beginHide(), autoHideMs);

    const onUserAction = () => beginHide();
    interactionDelayRef.current = setTimeout(() => {
      for (const eventName of DISMISS_EVENTS) {
        document.addEventListener(eventName, onUserAction, { capture: true });
      }
    }, INTERACTION_LISTEN_DELAY_MS);

    return () => {
      cancelAnimationFrame(showFrame);
      clearTimers();
      for (const eventName of DISMISS_EVENTS) {
        document.removeEventListener(eventName, onUserAction, { capture: true });
      }
    };
  }, [message, autoHideMs, beginHide, clearTimers]);

  if (phase === "hidden" && !displayText) {
    return null;
  }

  return createPortal(
    <div
      className={`page-error-toast${phase === "visible" ? " page-error-toast--visible" : ""}${
        phase === "leaving" ? " page-error-toast--leaving" : ""
      }`}
      role="alert"
      aria-live="assertive"
    >
      <p className="page-error-toast__text">{displayText}</p>
    </div>,
    document.body,
  );
}
