/** Открыть нативный date/time/datetime picker; в WebView MAX часто нужен showPicker() или focus. */
export function openNativePicker(input: HTMLInputElement | null | undefined): void {
  if (!input || input.disabled) return;
  try {
    if (typeof input.showPicker === "function") {
      input.showPicker();
      return;
    }
  } catch {
    /* showPicker может бросать, если нет user gesture */
  }
  input.focus({ preventScroll: false });
  input.click();
}
