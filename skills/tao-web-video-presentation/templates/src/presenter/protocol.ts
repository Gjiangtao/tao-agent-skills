export const PRESENTER_PROTOCOL = "tao-web-video-presenter-v1";

export type PresenterMessage =
  | { protocol: typeof PRESENTER_PROTOCOL; type: "request-state" }
  | { protocol: typeof PRESENTER_PROTOCOL; type: "state"; index: number }
  | { protocol: typeof PRESENTER_PROTOCOL; type: "goto"; index: number };

export function isPresenterMessage(value: unknown): value is PresenterMessage {
  if (!value || typeof value !== "object") return false;
  const message = value as Record<string, unknown>;
  if (message.protocol !== PRESENTER_PROTOCOL) return false;
  if (message.type === "request-state") return true;
  if (message.type !== "state" && message.type !== "goto") return false;
  return (
    typeof message.index === "number" &&
    Number.isInteger(message.index) &&
    message.index >= 0
  );
}
