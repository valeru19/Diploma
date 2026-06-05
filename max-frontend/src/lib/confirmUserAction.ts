import { isMaxWebAppClient } from "@/auth/maxWebApp";

/**
 * Подтверждение действия. В MAX Mini App `window.confirm` часто не отображается
 * и сразу возвращает false — запросы за кнопкой не выполняются.
 */
export function confirmUserAction(message: string): boolean {
  if (isMaxWebAppClient()) {
    return true;
  }
  return window.confirm(message);
}
