import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { usePresenterSync } from "../hooks/usePresenterSync";
import {
  clampPresenterIndex,
  type PresenterPage,
} from "../presenter/pageModel";
import "./PresenterWindow.css";

interface PresenterWindowProps {
  pages: readonly PresenterPage[];
}

function previewUrl(index: number): string {
  const url = new URL(window.location.href);
  url.searchParams.delete("presenter");
  url.searchParams.delete("auto");
  url.searchParams.delete("audio");
  url.searchParams.set("preview", String(index));
  return url.toString();
}

function formatElapsed(milliseconds: number): string {
  const totalSeconds = Math.floor(milliseconds / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

export function PresenterWindow({ pages }: PresenterWindowProps): ReactNode {
  const { connected, goto, index: syncedIndex } = usePresenterSync({
    role: "presenter",
    globalIndex: 0,
    total: pages.length,
  });
  const index = clampPresenterIndex(syncedIndex, pages.length);
  const nextIndex = Math.min(index + 1, pages.length - 1);
  const atEnd = index === pages.length - 1;
  const page = pages[index]!;
  const currentFrameRef = useRef<HTMLIFrameElement>(null);
  const nextFrameRef = useRef<HTMLIFrameElement>(null);
  const notesRef = useRef<HTMLElement>(null);
  const startedAtRef = useRef(0);
  const [elapsed, setElapsed] = useState(0);

  const postPreview = useCallback(
    (frame: HTMLIFrameElement | null, target: number) => {
      frame?.contentWindow?.postMessage(
        { type: "preview-goto", index: target },
        window.location.origin,
      );
    },
    [],
  );

  useEffect(() => {
    postPreview(currentFrameRef.current, index);
    postPreview(nextFrameRef.current, nextIndex);
    if (notesRef.current) notesRef.current.scrollTop = 0;
  }, [index, nextIndex, postPreview]);

  useEffect(() => {
    startedAtRef.current = Date.now();
    const timer = window.setInterval(
      () => setElapsed(Date.now() - startedAtRef.current),
      250,
    );
    return () => window.clearInterval(timer);
  }, []);

  const resetTimer = useCallback(() => {
    startedAtRef.current = Date.now();
    setElapsed(0);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        window.close();
        return;
      }
      if (event.key.toLowerCase() === "r") {
        event.preventDefault();
        resetTimer();
        return;
      }
      if (
        event.key === "ArrowRight" ||
        event.key === " " ||
        event.key === "PageDown"
      ) {
        event.preventDefault();
        goto(index + 1);
      } else if (event.key === "ArrowLeft" || event.key === "PageUp") {
        event.preventDefault();
        goto(index - 1);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [goto, index, resetTimer]);

  return (
    <main className="presenter-shell">
      <section className="presenter-panel presenter-current">
        <header className="presenter-panel-header">
          <span className="presenter-status-dot presenter-status-current" />
          <strong>CURRENT</strong>
          <span className="presenter-page-counter">
            {index + 1} / {pages.length}
          </span>
        </header>
        <div className="presenter-preview-wrap">
          <div className="presenter-preview-box">
            <iframe
              ref={currentFrameRef}
              className="presenter-preview-frame"
              src={previewUrl(0)}
              title="当前页预览"
              onLoad={() => postPreview(currentFrameRef.current, index)}
            />
          </div>
        </div>
      </section>

      <section className="presenter-panel presenter-next">
        <header className="presenter-panel-header">
          <span className="presenter-status-dot presenter-status-next" />
          <strong>NEXT</strong>
          <span className="presenter-page-counter">
            {atEnd ? "结束" : index + 2}
          </span>
        </header>
        <div className="presenter-preview-wrap">
          <div className="presenter-preview-box">
            <iframe
              ref={nextFrameRef}
              className="presenter-preview-frame"
              src={previewUrl(1)}
              title="下一页预览"
              onLoad={() => postPreview(nextFrameRef.current, nextIndex)}
            />
            {atEnd && <div className="presenter-end-state">结束</div>}
          </div>
        </div>
      </section>

      <section className="presenter-panel presenter-timer">
        <header className="presenter-panel-header">
          <span className="presenter-status-dot presenter-status-timer" />
          <strong>计时</strong>
          <span
            className={connected ? "presenter-online" : "presenter-offline"}
          >
            {connected ? "已连接观众窗口" : "等待观众窗口连接"}
          </span>
        </header>
        <div className="presenter-timer-body">
          <time>{formatElapsed(elapsed)}</time>
          <div className="presenter-controls">
            <button
              type="button"
              onClick={() => goto(index - 1)}
              disabled={index === 0}
            >
              ← 上一页
            </button>
            <button
              type="button"
              onClick={() => goto(index + 1)}
              disabled={atEnd}
            >
              下一页 →
            </button>
            <button type="button" onClick={resetTimer}>
              重置计时
            </button>
          </div>
        </div>
      </section>

      <section ref={notesRef} className="presenter-panel presenter-notes">
        <header className="presenter-panel-header presenter-notes-header">
          <span className="presenter-status-dot presenter-status-notes" />
          <strong>口播</strong>
          <span className="presenter-cue">{page.cueId}</span>
        </header>
        <div className="presenter-notes-meta">
          {page.chapterTitle} · Step {page.chapterStep + 1}
        </div>
        <p>{page.narration}</p>
      </section>
    </main>
  );
}
