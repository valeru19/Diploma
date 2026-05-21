/**
 * Одна быстрая прокрутка к раскрытому блоку (без повторных коррекций — они давали дёрганье).
 */
import { useLayoutEffect, useRef } from "react";

import { cancelComfortableScrollAnimation, scrollIntoComfortableView } from "@/lib/scrollIntoComfortableView";

export function useScrollToExpandedElement<T extends HTMLElement>(expandedKey: string | number | null) {
  const ref = useRef<T | null>(null);

  useLayoutEffect(() => {
    if (expandedKey == null) {
      return;
    }

    let cancelled = false;
    cancelComfortableScrollAnimation();

    const run = () => {
      if (cancelled || !ref.current) return;
      scrollIntoComfortableView(ref.current, { durationMs: 240 });
    };

    const raf = requestAnimationFrame(() => {
      requestAnimationFrame(run);
    });

    return () => {
      cancelled = true;
      cancelAnimationFrame(raf);
      cancelComfortableScrollAnimation();
    };
  }, [expandedKey]);

  return ref;
}
