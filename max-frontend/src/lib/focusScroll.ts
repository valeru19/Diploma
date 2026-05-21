import type { FocusEvent } from "react";

/**
 * При фокусе на date/time не дёргать страницу: только минимальный сдвиг, если поле вне экрана.
 */
export function onPickerFocusKeepViewport(event: FocusEvent<HTMLInputElement>): void {
  event.currentTarget.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "auto" });
}
