import assert from "node:assert/strict";
import {
  buildPresenterPages,
  clampPresenterIndex,
  cueIdForGlobalIndex,
  readPresentationView,
} from "../src/presenter/pageModel";

const chapters = [
  { id: "a", title: "A", narrations: ["a1", "a2"] },
  { id: "b", title: "B", narrations: ["b1"] },
];
const pages = buildPresenterPages(chapters);

assert.equal(pages.length, 3);
assert.deepEqual(pages[0], {
  globalIndex: 0,
  chapterIndex: 0,
  chapterId: "a",
  chapterTitle: "A",
  chapterStep: 0,
  narration: "a1",
  cueId: "P01",
});
assert.equal(pages[2]?.cueId, "P03");
assert.equal(pages[2]?.chapterStep, 0);
assert.equal(cueIdForGlobalIndex(29), "P30");
assert.equal(clampPresenterIndex(-1, 30), 0);
assert.equal(clampPresenterIndex(30, 30), 29);
assert.deepEqual(readPresentationView("?presenter=1"), { kind: "presenter" });
assert.deepEqual(readPresentationView("?preview=12"), {
  kind: "preview",
  index: 12,
});
assert.deepEqual(readPresentationView(""), { kind: "audience" });
console.log("presenter page model: PASS");
