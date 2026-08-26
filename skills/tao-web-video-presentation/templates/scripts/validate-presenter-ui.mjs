import assert from "node:assert/strict";
import fs from "node:fs";

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), "utf8");
const app = read("../src/App.tsx");
const sync = read("../src/hooks/usePresenterSync.ts");
const presenter = read("../src/components/PresenterWindow.tsx");
const preview = read("../src/components/PreviewStage.tsx");

assert.match(app, /readPresentationView/);
assert.match(app, /PresenterWindow/);
assert.match(app, /PreviewStage/);
assert.match(app, /event\.key\.toLowerCase\(\) !== "s"/);
assert.match(sync, /BroadcastChannel/);
assert.match(sync, /window\.opener/);
assert.match(sync, /window\.open/);
assert.match(sync, /setInterval/);
assert.match(presenter, /CURRENT/);
assert.match(presenter, /NEXT/);
assert.match(presenter, /口播/);
assert.match(presenter, /计时/);
assert.match(preview, /preview-goto/);
console.log("presenter UI contract: PASS");
