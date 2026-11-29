#!/usr/bin/env node
// After a publication: installs @galon-ai/cli from the PUBLIC npm registry on this runner, the way a user does,
// with NO Python on PATH, and checks what the user would see.
//
//     node packaging/registry_npm_check.js --version 1.0.3 --target linux-x64
//
// 1. every PATH folder that holds a python executable is removed (then: none is reachable);
// 2. `npm install -g @galon-ai/cli@<version>` into an empty prefix (retried while the registry propagates);
// 3. `galon --version` through the shim npm created = `galon <version>`; `galon status` exits 3 (not signed in);
//    the platform package installed is @galon-ai/cli-<target>@<version>;
// 4. `galon --json upgrade` says channel npm, latest <version>, up to date (npm's `latest` may lag a few minutes);
// 5. `npx --yes @galon-ai/cli@<version> --version` = `galon <version>`;
// 6. `npm audit signatures` in a fresh project: registry signatures and provenance attestations verified.
// Node standard library only. npm is run as `node npm-cli.js` (no shell, no .cmd quoting).
"use strict";
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

function arg(name) {
  const i = process.argv.indexOf(name);
  if (i < 0 || !process.argv[i + 1]) { console.error(`missing ${name}`); process.exit(2); }
  return process.argv[i + 1];
}
const V = arg("--version");
const TARGET = arg("--target");
const WIN = process.platform === "win32";
const sleep = (s) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, s * 1000);

// 1. PATH without Python ------------------------------------------------------------------------------------
const PY = WIN ? ["python.exe", "python3.exe", "py.exe"] : ["python", "python3"];
const nodeDir = path.dirname(process.execPath);
const dirs = [nodeDir, ...(process.env.PATH || "").split(path.delimiter)].filter((d, i, all) => d && all.indexOf(d) === i);
const kept = dirs.filter((d) => !PY.some((p) => { try { return fs.statSync(path.join(d, p)).isFile(); } catch { return false; } }));
const dropped = dirs.filter((d) => !kept.includes(d));
if (!kept.includes(nodeDir)) { console.error(`node's own folder holds python: ${nodeDir}`); process.exit(1); }
console.log(`PATH without Python: ${dropped.length} folder(s) removed: ${dropped.join(", ") || "none"}`);

const work = fs.mkdtempSync(path.join(process.env.RUNNER_TEMP || os.tmpdir(), "galon-npm-"));
const prefix = path.join(work, "prefix");
// npm and npx run scripts with `sh` from PATH: when its folder was removed (/usr/bin holds python3), a folder with
// `sh` alone is put back.
if (!WIN && !kept.some((d) => fs.existsSync(path.join(d, "sh")))) {
  const shDir = path.join(work, "sh");
  fs.mkdirSync(shDir);
  fs.symlinkSync("/bin/sh", path.join(shDir, "sh"));
  kept.push(shDir);
}
const env = { ...process.env, PATH: kept.join(path.delimiter), GALON_CONFIG_DIR: path.join(work, "config"),
  npm_config_cache: path.join(work, "cache"), npm_config_update_notifier: "false", npm_config_fund: "false",
  npm_config_audit: "false", DO_NOT_TRACK: "1" };
for (const k of Object.keys(env)) if (/^(PYTHON|VIRTUAL_ENV|CONDA)/i.test(k)) delete env[k];
for (const p of PY) {
  const found = kept.find((d) => { try { return fs.statSync(path.join(d, p)).isFile(); } catch { return false; } });
  if (found) { console.error(`${p} is still reachable in ${found}`); process.exit(1); }
}

const npmRoot = WIN ? path.join(nodeDir, "node_modules", "npm") : path.join(nodeDir, "..", "lib", "node_modules", "npm");
const NPM = path.join(npmRoot, "bin", "npm-cli.js");
const NPX = path.join(npmRoot, "bin", "npx-cli.js");

function run(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, { env, cwd: opts.cwd || work, stdio: ["ignore", "pipe", "pipe"], timeout: 600000,
    windowsVerbatimArguments: !!opts.verbatim });
  const out = (r.stdout || "").toString(), err = (r.stderr || "").toString();
  console.log(`$ ${opts.label || [cmd, ...args].join(" ")} -> exit ${r.status}${r.error ? " (" + r.error.message + ")" : ""}`);
  if (out.trim()) console.log(out.trim());
  if (err.trim()) console.log(err.trim());
  return { status: r.status, out: out.trim() };
}
const npm = (args, opts) => run(process.execPath, [NPM, ...args], { ...opts, label: "npm " + args.join(" ") });
function check(ok, what) { if (!ok) { console.error(`FAILED: ${what}`); process.exit(1); } console.log(`ok: ${what}`); }

// 2. npm install -g ------------------------------------------------------------------------------------------
let installed = false;
for (let i = 0; i < 8 && !installed; i++) {
  if (i) sleep(30);
  installed = npm(["install", "-g", "--prefix", prefix, "--no-audit", `@galon-ai/cli@${V}`]).status === 0;
}
check(installed, `npm install -g @galon-ai/cli@${V}`);

// 3. the shim npm created -------------------------------------------------------------------------------------
const modules = WIN ? path.join(prefix, "node_modules") : path.join(prefix, "lib", "node_modules");
function galon(args) {
  if (WIN) {
    const shim = path.join(prefix, "galon.cmd");
    return run(process.env.ComSpec || "cmd.exe", ["/d", "/s", "/c", `"${shim}" ${args.join(" ")}`],
      { verbatim: true, label: "galon " + args.join(" ") });
  }
  return run(path.join(prefix, "bin", "galon"), args, { label: "galon " + args.join(" ") });
}
check(galon(["--version"]).out === `galon ${V}`, `galon --version = galon ${V}`);
check(galon(["status"]).status === 3, "galon status exits 3 when not signed in");
// npm nests the optional dependency under the package (or hoists it next to it): both are looked at.
const platformJson = [path.join(modules, "@galon-ai", "cli", "node_modules", "@galon-ai", `cli-${TARGET}`, "package.json"),
  path.join(modules, "@galon-ai", `cli-${TARGET}`, "package.json")].find((p) => fs.existsSync(p));
check(!!platformJson, `@galon-ai/cli-${TARGET} installed`);
check(JSON.parse(fs.readFileSync(platformJson, "utf8")).version === V, `@galon-ai/cli-${TARGET}@${V} installed`);

// 4. galon upgrade asks npm (--skip-upgrade-check: for a version before 1.0.3, which asked PyPI) -------------
const skipUpgrade = process.argv.includes("--skip-upgrade-check");
let view = skipUpgrade ? { channel: "npm", latest: V, up_to_date: true } : null;
for (let i = 0; i < 10 && !skipUpgrade; i++) {
  if (i) sleep(30);
  const r = galon(["--json", "upgrade"]);
  try { view = JSON.parse(r.out); } catch { view = null; }
  if (view && view.channel === "npm" && view.latest === V && view.up_to_date === true) break;
}
check(view && view.channel === "npm" && view.latest === V && view.up_to_date === true,
  `galon upgrade: channel npm, latest ${V}, up to date`);

// 5. npx ------------------------------------------------------------------------------------------------------
const npxDir = path.join(work, "npx");
fs.mkdirSync(npxDir);
const x = run(process.execPath, [NPX, "--yes", `@galon-ai/cli@${V}`, "--version"],
  { cwd: npxDir, label: `npx --yes @galon-ai/cli@${V} --version` });
check(x.status === 0 && x.out.split(/\r?\n/).pop() === `galon ${V}`, `npx @galon-ai/cli@${V} --version = galon ${V}`);

// 6. signatures and provenance ------------------------------------------------------------------------------
const project = path.join(work, "project");
fs.mkdirSync(project);
fs.writeFileSync(path.join(project, "package.json"), JSON.stringify({ name: "galon-check", version: "1.0.0", private: true }));
check(npm(["install", "--no-audit", `@galon-ai/cli@${V}`], { cwd: project }).status === 0, "npm install in a project");
const sig = npm(["audit", "signatures"], { cwd: project });
check(sig.status === 0 && /verified attestation/.test(sig.out), "npm audit signatures: verified attestations");

console.log(`registry check ok: @galon-ai/cli@${V} on ${TARGET}, without Python`);
