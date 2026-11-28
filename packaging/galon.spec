# PyInstaller spec of the standalone `galon` binary (one file, no Python needed on the user's machine).
#   python -m PyInstaller --clean --noconfirm packaging/galon.spec      (from the repository root)
# The CLI loads galon_connexion.py, galon_commandes.py and galon_catalogue.py BY PATH, next to cli_complete.py
# (importlib.util.spec_from_file_location). So they are shipped twice: as source files in galon/ (data, the path the
# code opens) and as hidden imports (so PyInstaller sees and bundles the standard-library modules they import).
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
SRC = os.path.join(ROOT, "python", "src")
BY_PATH = ("galon_connexion", "galon_commandes", "galon_catalogue")

a = Analysis(
    [os.path.join(ROOT, "packaging", "entry.py")],
    pathex=[SRC],
    datas=[(os.path.join(SRC, "galon", m + ".py"), "galon") for m in BY_PATH],
    hiddenimports=["galon." + m for m in BY_PATH] + ["galon.mcp_server", "webbrowser"],
    excludes=["tkinter", "unittest", "pydoc_data", "test"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="galon",
    console=True,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
)
