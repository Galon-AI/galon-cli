"""Writes the Homebrew formula and the winget manifests of a release, with the real sha256 of its archives.

    python packaging/distribution_files.py --version 1.0.1 --assets assets/ --out distribution/

`assets/` holds the release archives (galon-<version>-<target>.tar.gz / .zip). Writes:
    distribution/homebrew-tap/Formula/galon.rb                       -> copy into Galon-AI/homebrew-tap
    distribution/winget/manifests/g/GalonAI/Galon/<version>/*.yaml   -> pull request to microsoft/winget-pkgs
Nothing is published by this script. Standard library only.
"""
import argparse
import datetime
import hashlib
import os
import sys

REPO = "https://github.com/Galon-AI/galon-cli"
DESC = "Deploy sites, functions and more to Galon Cloud from the terminal"   # = the published tap formula
TARGETS = {  # target -> archive extension
    "darwin-arm64": "tar.gz", "darwin-x64": "tar.gz", "linux-arm64": "tar.gz", "linux-x64": "tar.gz",
    "win32-x64": "zip",
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote", path)


def formula(version, art):
    def block(target):
        name, digest = art[target]
        return ('      url "%s/releases/download/v%s/%s"\n      sha256 "%s"' % (REPO, version, name, digest))
    return '''# Homebrew formula of the Galon CLI (standalone binary, no Python needed).
#   brew install galon-ai/tap/galon
class Galon < Formula
  desc "{desc}"
  homepage "https://galon.ai"
  version "{v}"
  license "MIT"

  on_macos do
    on_arm do
{darwin_arm64}
    end
    on_intel do
{darwin_x64}
    end
  end

  on_linux do
    on_arm do
{linux_arm64}
    end
    on_intel do
{linux_x64}
    end
  end

  def install
    bin.install "galon"
    generate_completions_from_executable(bin/"galon", "completion", shells: [:bash, :zsh, :fish])
  end

  test do
    assert_equal "galon #{{version}}", shell_output("#{{bin}}/galon --version").strip
  end
end
'''.format(v=version, desc=DESC, darwin_arm64=block("darwin-arm64"), darwin_x64=block("darwin-x64"),
           linux_arm64=block("linux-arm64"), linux_x64=block("linux-x64"))


#: The winget manifest schema the microsoft/winget-pkgs pull request template asks for.
WINGET_SCHEMA = "1.28.0"


def winget(version, art, today=None):
    name, digest = art["win32-x64"]
    head = "# yaml-language-server: $schema=https://aka.ms/winget-manifest.%%s.%s.schema.json\n\n" % WINGET_SCHEMA
    ident = "PackageIdentifier: GalonAI.Galon\nPackageVersion: %s\n" % version
    tail = "ManifestVersion: %s\n" % WINGET_SCHEMA
    today = today or datetime.date.today().isoformat()
    return {
        "GalonAI.Galon.yaml": head % "version" + ident + "DefaultLocale: en-US\nManifestType: version\n" + tail,
        "GalonAI.Galon.installer.yaml": head % "installer" + ident +
            "InstallerType: zip\nNestedInstallerType: portable\nNestedInstallerFiles:\n"
            "- RelativeFilePath: galon.exe\n  PortableCommandAlias: galon\nCommands:\n- galon\n"
            "ReleaseDate: %s\nInstallers:\n- Architecture: x64\n  InstallerUrl: %s/releases/download/v%s/%s\n"
            "  InstallerSha256: %s\nManifestType: installer\n" % (today, REPO, version, name, digest.upper()) + tail,
        "GalonAI.Galon.locale.en-US.yaml": head % "defaultLocale" + ident +
            "PackageLocale: en-US\nPublisher: Galon AI\nPublisherUrl: https://galon.ai\n"
            "PublisherSupportUrl: %s/issues\nAuthor: Galon AI\nPackageName: Galon CLI\nPackageUrl: %s\nLicense: MIT\n"
            "LicenseUrl: %s/blob/main/LICENSE\nCopyright: Copyright (c) 2026 GALON AI LTD\n"
            "ShortDescription: Galon CLI — your AI deploys for you.\n"
            "Description: |-\n"
            "  The galon command line for Galon Cloud. Sign in once in the browser with galon login, then deploy a folder\n"
            "  from the terminal with galon deploy ./dist. The same actions are available to AI assistants through the\n"
            "  Galon MCP server.\n"
            "Moniker: galon\nTags:\n- cli\n- cloud\n- deploy\n- hosting\n- mcp\n"
            "ReleaseNotesUrl: %s/releases/tag/v%s\nManifestType: defaultLocale\n" % (REPO, REPO, REPO, REPO, version)
            + tail,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--assets", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    art = {}
    for target, ext in TARGETS.items():
        name = "galon-%s-%s.%s" % (a.version, target, ext)
        path = os.path.join(a.assets, name)
        if not os.path.isfile(path):
            sys.exit("missing archive: %s" % path)
        art[target] = (name, sha256(path))
    write(os.path.join(a.out, "homebrew-tap", "Formula", "galon.rb"), formula(a.version, art))
    folder = os.path.join(a.out, "winget", "manifests", "g", "GalonAI", "Galon", a.version)
    for name, text in winget(a.version, art).items():
        write(os.path.join(folder, name), text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
