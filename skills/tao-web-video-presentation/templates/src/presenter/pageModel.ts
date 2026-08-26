export interface PresenterChapterInput {
  id: string;
  title: string;
  narrations: readonly string[];
}

export interface PresenterPage {
  globalIndex: number;
  chapterIndex: number;
  chapterId: string;
  chapterTitle: string;
  chapterStep: number;
  narration: string;
  cueId: string;
}

export type PresentationView =
  | { kind: "audience" }
  | { kind: "presenter" }
  | { kind: "preview"; index: number };

export function cueIdForGlobalIndex(globalIndex: number): string {
  return `P${String(globalIndex + 1).padStart(2, "0")}`;
}

export function buildPresenterPages(
  chapters: readonly PresenterChapterInput[],
): PresenterPage[] {
  const pages: PresenterPage[] = [];
  chapters.forEach((chapter, chapterIndex) => {
    chapter.narrations.forEach((narration, chapterStep) => {
      const globalIndex = pages.length;
      pages.push({
        globalIndex,
        chapterIndex,
        chapterId: chapter.id,
        chapterTitle: chapter.title,
        chapterStep,
        narration,
        cueId: cueIdForGlobalIndex(globalIndex),
      });
    });
  });
  return pages;
}

export function clampPresenterIndex(index: number, total: number): number {
  if (total <= 0) return 0;
  return Math.max(0, Math.min(Math.trunc(index), total - 1));
}

export function readPresentationView(search: string): PresentationView {
  const params = new URLSearchParams(search);
  if (params.get("presenter") === "1") return { kind: "presenter" };
  const preview = params.get("preview");
  if (preview !== null) {
    const parsed = Number.parseInt(preview, 10);
    return { kind: "preview", index: Number.isFinite(parsed) ? parsed : 0 };
  }
  return { kind: "audience" };
}
