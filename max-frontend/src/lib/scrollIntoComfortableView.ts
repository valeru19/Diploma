/**
 * Быстрая плавная прокрутка: один проход, без повторных «дёрганий».
 */

function readHeaderOffsetPx(): number {
  const raw = getComputedStyle(document.documentElement).getPropertyValue("--app-header-offset").trim();
  const parsed = Number.parseInt(raw, 10);
  return Number.isFinite(parsed) ? parsed : 64;
}

export type ScrollIntoComfortableViewOptions = {
  minTopPx?: number;
  minBottomPx?: number;
  skipIfFullyVisible?: boolean;
  /** Длительность (мс). По умолчанию ~240 — быстро, но плавно. */
  durationMs?: number;
};

let activeScrollAnimation = 0;

/** Быстрое замедление в конце — ощущение отзывчивости, не «замедленности». */
function easeOutQuart(t: number): number {
  return 1 - (1 - t) ** 4;
}

function computeScrollDelta(element: HTMLElement, options: ScrollIntoComfortableViewOptions): number | null {
  const minTop = options.minTopPx ?? readHeaderOffsetPx() + 16;
  const minBottom = options.minBottomPx ?? 40;
  const rect = element.getBoundingClientRect();
  const viewportHeight = window.innerHeight;
  const visibleHeight = viewportHeight - minTop - minBottom;

  if (visibleHeight <= 0) {
    return null;
  }

  if (options.skipIfFullyVisible && rect.top >= minTop && rect.bottom <= viewportHeight - minBottom) {
    return null;
  }

  const elementMid = rect.top + rect.height / 2;
  const targetMid = minTop + visibleHeight / 2;
  let delta = elementMid - targetMid;

  if (rect.bottom > viewportHeight - minBottom) {
    delta = Math.max(delta, rect.bottom - (viewportHeight - minBottom) + 8);
  }
  if (rect.top < minTop) {
    delta = Math.min(delta, rect.top - minTop - 8);
  }

  if (Math.abs(delta) < 12) {
    return null;
  }

  return delta;
}

function animateWindowScrollBy(delta: number, durationMs: number): void {
  if (durationMs <= 0) {
    window.scrollBy({ top: delta, behavior: "auto" });
    return;
  }

  activeScrollAnimation += 1;
  const animationId = activeScrollAnimation;
  const startY = window.scrollY;
  const targetY = startY + delta;
  const startTime = performance.now();

  const step = (now: number) => {
    if (animationId !== activeScrollAnimation) {
      return;
    }
    const progress = Math.min(1, (now - startTime) / durationMs);
    window.scrollTo({ top: startY + (targetY - startY) * easeOutQuart(progress), behavior: "auto" });
    if (progress < 1) {
      requestAnimationFrame(step);
    }
  };

  requestAnimationFrame(step);
}

export function scrollIntoComfortableView(
  element: HTMLElement,
  options: ScrollIntoComfortableViewOptions = {},
): void {
  const delta = computeScrollDelta(element, options);
  if (delta == null) {
    return;
  }

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const durationMs = options.durationMs ?? (reduceMotion ? 0 : 240);

  animateWindowScrollBy(delta, durationMs);
}

export function cancelComfortableScrollAnimation(): void {
  activeScrollAnimation += 1;
}
