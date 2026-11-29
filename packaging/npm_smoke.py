"""Smoke test of the npm packages on the current runner, without the registry.

    python packaging/npm_smoke.py --version 1.0.1 --target win32-x64 --tarballs tarballs --work npm-smoke

Lays out `node_modules/` the way npm installs it (`@galon-ai/cli` and `@galon-ai/cli-<target>`, from the packed tarballs), then
runs the `galon` launcher with Node: `--version` must print `galon <version>`, `status` must exit with 3 when not
signed in. Last check: with no platform package installed, the launcher must exit with 1 and say so.
Standard library only. Python does the extraction (not `tar`) and runs Node without a shell, so Windows paths, `.exe`
and quoting behave the same on every runner.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tarfile


def extract(tgz, dest):
    """Extracts an npm tarball (every entry under `package/`) into dest, keeping the executable bit."""
    with tarfile.open(tgz, "r:gz") as archive:
        for member in archive.getmembers():
            parts = member.name.replace("\\", "/").split("/")
            if parts[0] != "package" or ".." in parts or not member.isfile():
                continue
            path = os.path.join(dest, *parts[1:])
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with archive.extractfile(member) as src, open(path, "wb") as out:
                shutil.copyfileobj(src, out)
            if os.name != "nt":
                os.chmod(path, member.mode & 0o755)


def run(node, launcher, args, env):
    r = subprocess.run([node, launcher] + args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       stdin=subprocess.DEVNULL, timeout=120)
    out, err = r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    print("$ galon %s -> exit %d\n%s%s" % (" ".join(args), r.returncode, out, err))
    return r.returncode, out.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--tarballs", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()

    node = shutil.which("node")
    if not node:
        sys.exit("node is not on PATH")
    work = os.path.abspath(a.work)
    shutil.rmtree(work, ignore_errors=True)
    modules = os.path.join(work, "node_modules")
    platform_dir = os.path.join(modules, "@galon-ai", "cli-" + a.target)
    main_dir = os.path.join(modules, "@galon-ai", "cli")
    extract(os.path.join(a.tarballs, "galon-ai-cli-%s.tgz" % a.version), main_dir)
    extract(os.path.join(a.tarballs, "galon-ai-cli-%s-%s.tgz" % (a.target, a.version)), platform_dir)

    exe = os.path.join(platform_dir, "bin", "galon.exe" if a.target.startswith("win32") else "galon")
    assert os.path.isfile(exe), "missing " + exe
    if os.name != "nt":
        assert os.access(exe, os.X_OK), "not executable: " + exe

    launcher = os.path.join(main_dir, "bin", "galon.js")
    env = dict(os.environ, GALON_CONFIG_DIR=os.path.join(work, "config"), DO_NOT_TRACK="1")
    rc, out = run(node, launcher, ["--version"], env)
    assert rc == 0 and out == "galon " + a.version, (rc, out)
    rc, _ = run(node, launcher, ["status"], env)
    assert rc == 3, rc
    # `galon upgrade` of the binary npm installed asks the npm registry, and only it (network: the public registry).
    rc, out = run(node, launcher, ["--json", "upgrade"], env)
    assert rc == 0 and '"channel": "npm"' in out and '"source": "npm"' in out, (rc, out)

    shutil.rmtree(platform_dir)
    rc, _ = run(node, launcher, ["--version"], env)
    assert rc == 1, rc
    print("npm smoke test ok:", a.target, a.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
