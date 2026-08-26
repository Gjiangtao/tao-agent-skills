import assert from "node:assert/strict";
import {
  PRESENTER_PROTOCOL,
  isPresenterMessage,
} from "../src/presenter/protocol";

assert.equal(
  isPresenterMessage({ protocol: PRESENTER_PROTOCOL, type: "request-state" }),
  true,
);
assert.equal(
  isPresenterMessage({ protocol: PRESENTER_PROTOCOL, type: "state", index: 12 }),
  true,
);
assert.equal(
  isPresenterMessage({ protocol: PRESENTER_PROTOCOL, type: "goto", index: 29 }),
  true,
);
assert.equal(
  isPresenterMessage({ protocol: PRESENTER_PROTOCOL, type: "goto", index: -1 }),
  false,
);
assert.equal(isPresenterMessage({ type: "state", index: 1 }), false);
assert.equal(isPresenterMessage("state"), false);
console.log("presenter protocol: PASS");
