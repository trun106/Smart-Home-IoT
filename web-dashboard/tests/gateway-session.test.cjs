const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { webcrypto } = require("node:crypto");
const { runInNewContext } = require("node:vm");
const { test } = require("node:test");
const ts = require("typescript");

const code = ts.transpileModule(readFileSync(join(__dirname, "../src/lib/api.ts"), "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;

test("reload preserves authentication and conversation without authenticating health", async () => {
  const map = new Map();
  const sessionStorage = {
    setItem: (key, value) => map.set(key, value),
    getItem: (key) => map.get(key) ?? null,
    removeItem: (key) => map.delete(key),
  };
  const requests = [];
  function load() {
    const exports = {};
    runInNewContext(code, { exports, window: { sessionStorage }, crypto: webcrypto, process,
      fetch(url, options) {
        requests.push(options.headers);
        return Promise.resolve({ ok: true, json: async () => ({}) });
      },
    });
    return exports;
  }
  const first = load();
  first.setGatewayToken("example-token");
  await first.fetchRooms();
  const reloaded = load();
  await reloaded.fetchHealth();
  await reloaded.fetchRooms();
  assert.equal(requests[0].Authorization, "Bearer example-token");
  assert.equal(requests[1].Authorization, undefined);
  assert.equal(requests[2].Authorization, requests[0].Authorization);
  assert.equal(requests[2]["X-Session-ID"], requests[0]["X-Session-ID"]);
  reloaded.setGatewayToken("");
  assert.equal(load().hasGatewayToken(), false);
});
