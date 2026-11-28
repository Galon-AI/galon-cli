#!/usr/bin/env node
// Runs the standalone `galon` binary that npm installed for this platform (an optional dependency
// @galon-ai/cli-<os>-<cpu>). No install script, nothing downloaded at run time.
"use strict";
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");

const SUPPORTED = ["linux-x64", "linux-arm64", "darwin-x64", "darwin-arm64", "win32-x64"];
const target = `${process.platform}-${process.arch}`;
const exe = process.platform === "win32" ? "galon.exe" : "galon";

let bin;
try {
  bin = require.resolve(`@galon-ai/cli-${target}/bin/${exe}`);
} catch {
  console.error(`galon: no binary installed for ${target} (supported: ${SUPPORTED.join(", ")}).`);
  console.error("Reinstall without --omit=optional / --no-optional, or use: pip install galon");
  process.exit(1);
}
if (process.platform !== "win32") {
  try { fs.accessSync(bin, fs.constants.X_OK); } catch { try { fs.chmodSync(bin, 0o755); } catch { /* reported below */ } }
}
const r = spawnSync(bin, process.argv.slice(2), { stdio: "inherit", windowsHide: false });
if (r.error) {
  console.error(`galon: ${r.error.message}`);
  process.exit(1);
}
if (r.signal) {
  process.kill(process.pid, r.signal);
}
process.exit(r.status ?? 1);
