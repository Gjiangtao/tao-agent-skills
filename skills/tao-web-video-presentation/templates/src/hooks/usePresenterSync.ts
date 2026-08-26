import { useCallback, useEffect, useRef, useState } from "react";
import { clampPresenterIndex } from "../presenter/pageModel";
import {
  PRESENTER_PROTOCOL,
  isPresenterMessage,
  type PresenterMessage,
} from "../presenter/protocol";

interface PresenterSyncOptions {
  role: "audience" | "presenter";
  globalIndex: number;
  total: number;
  onGoto?(index: number): void;
}

interface PresenterSyncResult {
  index: number;
  connected: boolean;
  popupBlocked: boolean;
  openPresenter(): void;
  goto(index: number): void;
}

export function usePresenterSync(
  options: PresenterSyncOptions,
): PresenterSyncResult {
  const { role, globalIndex, total, onGoto } = options;
  const [remoteIndex, setRemoteIndex] = useState(() =>
    clampPresenterIndex(globalIndex, total),
  );
  const [connected, setConnected] = useState(role === "audience");
  const [popupBlocked, setPopupBlocked] = useState(false);
  const channelRef = useRef<BroadcastChannel | null>(null);
  const popupRef = useRef<Window | null>(null);
  const currentIndexRef = useRef(clampPresenterIndex(globalIndex, total));
  const lastAudienceStateAtRef = useRef(0);
  const onGotoRef = useRef(onGoto);

  useEffect(() => {
    currentIndexRef.current = clampPresenterIndex(globalIndex, total);
    onGotoRef.current = onGoto;
  }, [globalIndex, onGoto, total]);

  const send = useCallback(
    (message: PresenterMessage) => {
      if (channelRef.current) {
        channelRef.current.postMessage(message);
        return;
      }
      const target = role === "presenter" ? window.opener : popupRef.current;
      if (target && !target.closed) {
        target.postMessage(message, window.location.origin);
      }
    },
    [role],
  );

  useEffect(() => {
    const receive = (message: PresenterMessage) => {
      if (role === "audience") {
        if (message.type === "request-state") {
          send({
            protocol: PRESENTER_PROTOCOL,
            type: "state",
            index: currentIndexRef.current,
          });
        } else if (message.type === "goto") {
          onGotoRef.current?.(clampPresenterIndex(message.index, total));
        }
        return;
      }
      if (message.type === "state") {
        setRemoteIndex(clampPresenterIndex(message.index, total));
        lastAudienceStateAtRef.current = Date.now();
        setConnected(true);
      }
    };

    const onWindowMessage = (event: MessageEvent) => {
      if (event.origin !== window.location.origin) return;
      if (isPresenterMessage(event.data)) receive(event.data);
    };

    try {
      const channelName = `tao-web-video-presenter:${window.location.pathname}`;
      const channel = new BroadcastChannel(channelName);
      channel.onmessage = (event) => {
        if (isPresenterMessage(event.data)) receive(event.data);
      };
      channelRef.current = channel;
    } catch {
      channelRef.current = null;
    }
    window.addEventListener("message", onWindowMessage);

    if (role === "presenter") {
      send({ protocol: PRESENTER_PROTOCOL, type: "request-state" });
    }
    return () => {
      window.removeEventListener("message", onWindowMessage);
      channelRef.current?.close();
      channelRef.current = null;
    };
  }, [role, send, total]);

  useEffect(() => {
    if (role !== "audience") return;
    send({
      protocol: PRESENTER_PROTOCOL,
      type: "state",
      index: clampPresenterIndex(globalIndex, total),
    });
  }, [globalIndex, role, send, total]);

  useEffect(() => {
    if (role !== "audience") return;
    const heartbeat = window.setInterval(() => {
      send({
        protocol: PRESENTER_PROTOCOL,
        type: "state",
        index: currentIndexRef.current,
      });
    }, 1000);
    return () => window.clearInterval(heartbeat);
  }, [role, send]);

  useEffect(() => {
    if (role !== "presenter") return;
    const timeoutCheck = window.setInterval(() => {
      if (
        lastAudienceStateAtRef.current > 0 &&
        Date.now() - lastAudienceStateAtRef.current > 2500
      ) {
        setConnected(false);
      }
    }, 500);
    return () => window.clearInterval(timeoutCheck);
  }, [role]);

  const goto = useCallback(
    (target: number) => {
      const next = clampPresenterIndex(target, total);
      if (role === "audience") {
        onGotoRef.current?.(next);
      } else {
        send({ protocol: PRESENTER_PROTOCOL, type: "goto", index: next });
      }
    },
    [role, send, total],
  );

  const openPresenter = useCallback(() => {
    if (role !== "audience") return;
    if (popupRef.current && !popupRef.current.closed) {
      popupRef.current.focus();
      return;
    }
    const presenterUrl = new URL(window.location.href);
    presenterUrl.searchParams.delete("preview");
    presenterUrl.searchParams.delete("auto");
    presenterUrl.searchParams.delete("audio");
    presenterUrl.searchParams.set("presenter", "1");
    const popup = window.open(
      presenterUrl.toString(),
      `tao-web-video-presenter:${window.location.pathname}`,
      "popup,width=1440,height=900",
    );
    if (!popup) {
      setPopupBlocked(true);
      window.setTimeout(() => setPopupBlocked(false), 2000);
      return;
    }
    popupRef.current = popup;
    setPopupBlocked(false);
    popup.focus();
  }, [role]);

  return {
    index:
      role === "audience"
        ? clampPresenterIndex(globalIndex, total)
        : remoteIndex,
    connected,
    popupBlocked,
    openPresenter,
    goto,
  };
}
