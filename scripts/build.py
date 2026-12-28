"""Build do Tunelito: Tunelito.exe (PyInstaller) + tunelito-tunnel.exe + instalador (Inno Setup).

Uso:
  python scripts/build.py            # gera dist/Tunelito/ (exe + tunel + docs)
  python scripts/build.py --installer  # gera tambem dist/Tunelito-Setup-1.0.10.exe
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
CACHE = BUILD / "cache"
DIST = ROOT / "dist"
APP_NAME = "Tunelito"
VERSION = "1.0.10"
SING_BOX_VERSION = "1.14.11"
SING_BOX_URL = f"https://github.com/SagerNet/sing-box/releases/download/v{SING_BOX_VERSION}/sing-box-{SING_BOX_VERSION}-windows-amd64.zip"
SING_BOX_SHA256 = "221a7ecb4e3caa723f77976ed4e085d625f54d776d1425492aeef4a90cb814d6"
RCEDIT_URL = "https://github.com/electron/rcedit/releases/download/v2.0.0/rcedit-x64.exe"
RCEDIT_SHA256 = ""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"Baixando {url}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=120) as resp, open(tmp, "wb") as f:
        shutil.copyfileobj(resp, f)
    os.replace(tmp, dest)


def ensure_sing_box() -> Path:
    exe = CACHE / f"sing-box-{SING_BOX_VERSION}.exe"
    if not exe.exists():
        zpath = CACHE / f"sing-box-{SING_BOX_VERSION}-windows-amd64.zip"
        if not zpath.exists():
            download(SING_BOX_URL, zpath)
        with zipfile.ZipFile(zpath) as zf:
            member = next(n for n in zf.namelist() if n.lower().endswith("sing-box.exe"))
            with zf.open(member) as src, open(exe, "wb") as dst:
                shutil.copyfileobj(src, dst)
    digest = sha256(exe)
    if digest != SING_BOX_SHA256:
        raise SystemExit(f"sing-box com sha256 inesperado: {digest}")
    return exe


def ensure_rcedit() -> Path:
    exe = CACHE / "rcedit-x64.exe"
    if not exe.exists():
        download(RCEDIT_URL, exe)
    if RCEDIT_SHA256 and sha256(exe) != RCEDIT_SHA256:
        raise SystemExit("rcedit com sha256 inesperado")
    return exe


def build_tunnel_binary() -> Path:
    src = ensure_sing_box()
    rcedit = ensure_rcedit()
    out = ROOT / "bin" / "tunelito-tunnel.exe"
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, out)
    args = [
        str(rcedit), str(out),
        "--set-icon", str(ROOT / "assets" / "icon.ico"),
        "--set-file-version", f"{VERSION}.0",
        "--set-product-version", f"{VERSION}.0",
        "--set-version-string", "ProductName", APP_NAME,
        "--set-version-string", "FileDescription", APP_NAME,
        "--set-version-string", "CompanyName", APP_NAME,
        "--set-version-string", "LegalCopyright", f"Copyright (C) 2026 {APP_NAME} contributors. Inclui sing-box {SING_BOX_VERSION} (GPL-3.0).",
        "--set-version-string", "OriginalFilename", "tunelito-tunnel.exe",
        "--set-version-string", "InternalName", "tunelito-tunnel",
    ]
    subprocess.run(args, check=True)
    print(f"tunelito-tunnel.exe pronto ({out.stat().st_size // 1024 // 1024} MB)")
    return out


def stage_assets() -> Path:
    stage = BUILD / "stage"
    if stage.exists():
        shutil.rmtree(stage)
    assets = stage / "assets"
    assets.mkdir(parents=True)
    for name in ("icon.ico", "icon.png", "logotype.png", "logotype-dark.png"):
        shutil.copyfile(ROOT / "assets" / name, assets / name)
    shutil.copytree(ROOT / "assets" / "flags", assets / "flags")
    return stage


def build_exe() -> Path:
    stage = stage_assets()
    dist_app = DIST / APP_NAME
    if dist_app.exists():
        shutil.rmtree(dist_app)
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onedir", "--windowed", "--noupx",
        "--name", APP_NAME,
        "--icon", str(ROOT / "assets" / "icon.ico"),
        "--version-file", str(BUILD / "version_info.txt"),
        "--add-data", f"{stage / 'assets'};assets",
        "--add-data", f"{ROOT / 'locales'};locales",
        "--add-data", f"{ROOT / 'wsl'};wsl",
        "--add-data", f"{ROOT / 'proton_ctl.ps1'};.",
        "--hidden-import", "watchdog",
        "--exclude-module", "numpy",
        "--exclude-module", "matplotlib",
        "--exclude-module", "pandas",
        "--distpath", str(DIST),
        "--workpath", str(BUILD / "pyinstaller"),
        "--specpath", str(BUILD),
        str(ROOT / "vpn_por_app.py"),
    ]
    subprocess.run(cmd, check=True, cwd=str(ROOT))
    bin_dir = dist_app / "bin"
    bin_dir.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "bin" / "tunelito-tunnel.exe", bin_dir / "tunelito-tunnel.exe")
    for name in ("abrir_vpn.vbs", "LICENSE", "THIRD-PARTY-NOTICES.md", "README.md"):
        src = ROOT / name
        if src.exists():
            shutil.copyfile(src, dist_app / name)
    print(f"dist pronto: {dist_app}")
    return dist_app


def build_installer() -> Path:
    iscc_candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    ]
    iscc = next((p for p in iscc_candidates if p.exists()), None)
    if iscc is None:
        raise SystemExit("ISCC.exe (Inno Setup 6) nao encontrado. Instale o Inno Setup 6.")
    subprocess.run([str(iscc), str(ROOT / "installer" / "tunelito.iss")], check=True, cwd=str(ROOT))
    out = DIST / f"{APP_NAME}-Setup-{VERSION}.exe"
    print(f"instalador pronto: {out}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--installer", action="store_true")
    ap.add_argument("--skip-exe", action="store_true")
    args = ap.parse_args()
    build_tunnel_binary()
    if not args.skip_exe:
        build_exe()
    if args.installer:
        build_installer()
    return 0


if __name__ == "__main__":
    sys.exit(main())
