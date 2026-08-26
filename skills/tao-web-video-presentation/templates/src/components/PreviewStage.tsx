import { useEffect, useState } from "react";
import {
  clampPresenterIndex,
  type PresenterPage,
} from "../presenter/pageModel";
import { CHAPTERS } from "../registry/chapters";
import { Stage } from "./Stage";

interface PreviewStageProps {
  pages: readonly PresenterPage[];
  initialIndex: number;
}

export function PreviewStage({ pages, initialIndex }: PreviewStageProps) {
  const [index, setIndex] = useState(() =>
    clampPresenterIndex(initialIndex, pages.length),
  );

  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (event.origin !== window.location.origin) return;
      if (event.data?.type !== "preview-goto") return;
      if (!Number.isInteger(event.data.index)) return;
      setIndex(clampPresenterIndex(event.data.index, pages.length));
    };
    window.addEventListener("message", onMessage);
    window.parent.postMessage({ type: "preview-ready" }, window.location.origin);
    return () => window.removeEventListener("message", onMessage);
  }, [pages.length]);

  const page = pages[index]!;
  const chapter = CHAPTERS[page.chapterIndex]!;
  const Scene = chapter.Component;

  return (
    <Stage onAdvance={() => undefined}>
      <div key={`${page.chapterId}-${page.chapterStep}`} className="scene">
        <Scene step={page.chapterStep} />
      </div>
    </Stage>
  );
}
