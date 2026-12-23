import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import test from "node:test";

const repository = new URL("..", import.meta.url);
const read = (path) => readFileSync(new URL(path, repository), "utf8");
const packageJson = JSON.parse(read("package.json"));

// 各文件的版本号由 scripts/release_metadata.py 统一核对，这里不重复。

test("OpenClaw loads skills and MCP from the bundle, without admin tools", () => {
  const bundle = JSON.parse(read(".codex-plugin/plugin.json"));
  assert.equal(bundle.skills, "./skills/");
  assert.equal(bundle.mcpServers, "./.mcp.json");
  assert.equal(packageJson.openclaw.extensions, undefined);

  const server = JSON.parse(read(".mcp.json")).mcpServers.goofish;
  assert.deepEqual(server.toolFilter.exclude.toSorted(), [
    "auth_login",
    "auth_reset_guard",
    "message_watch",
    "skills_install",
  ]);
});

test("documents the same ClawHub install spec as the package", () => {
  for (const path of ["README.md", "docs/mcp-setup.md"]) {
    const specs = [...read(path).matchAll(/openclaw plugins install (clawhub:\S+)/g)].map((m) => m[1]);
    assert.deepEqual(specs, [packageJson.openclaw.install.clawhubSpec], path);
  }
});

test("packs everything the bundle needs and nothing private", () => {
  const output = execFileSync("npm", ["pack", "--dry-run", "--json"], { cwd: repository, encoding: "utf8" });
  const files = JSON.parse(output)[0].files.map((entry) => entry.path);

  for (const required of [
    "package.json",
    ".codex-plugin/plugin.json",
    ".mcp.json",
    "openclaw.plugin.json",
    "docs/mcp-setup.md",
    "skills/goofish-overview/SKILL.md",
  ]) {
    assert.ok(files.includes(required), `missing packed file: ${required}`);
  }

  // 比仓库级扫描更严：公开文档里这些字段只允许 <masked-…> 占位符。
  const accountValue =
    /["'](?:unb|tracknick|cid|toid|send_user_id|mid|msg_id)["']\s*:\s*["'](?!<masked-)[^"']{6,}["']/;
  for (const file of files) {
    assert.doesNotMatch(file, /^(?:src|tests)\/|cookie/, `unexpected packed file: ${file}`);
    assert.doesNotMatch(read(file), accountValue, `account identifier leaked in ${file}`);
  }
});
