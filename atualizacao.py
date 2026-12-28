"""Atualizacao do Tunelito pelo GitHub Releases (sem dependencias externas).

O botao "Atualizar" consulta a ultima release em
https://api.github.com/repos/ikyumad/Tunelito-Tunnel-VPN/releases/latest,
baixa o asset ``Tunelito-Setup-<versao>.exe`` para ``%LOCALAPPDATA%\\Tunelito\\update``
confere tamanho e SHA256 (quando a release publica ``SHA256: <hex>``) e entrega
o caminho para o app fechar e rodar o instalador em modo silencioso.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

import motor

GITHUB_REPO = "ikyumad/Tunelito-Tunnel-VPN"
API_LATEST = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
USER_AGENT = "Tunelito-Updater"


class UpdateError(Exception):
    pass


def parse_version(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", (text or "").lstrip("vV"))
    return tuple(int(n) for n in nums[:4]) if nums else (0,)


def is_newer(latest: str, current: str) -> bool:
    a, b = parse_version(latest), parse_version(current)
    n = max(len(a), len(b))
    a = a + (0,) * (n - len(a))
    b = b + (0,) * (n - len(b))
    return a > b


def _get_json(url: str, timeout: float = 15) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        raise UpdateError(f"GitHub respondeu HTTP {e.code}") from e
    except Exception as e:
        raise UpdateError(str(e)) from e


def check_latest(timeout: float = 15) -> dict:
    """Consulta a ultima release e devolve os dados do instalador."""
    data = _get_json(API_LATEST, timeout)
    tag = str(data.get("tag_name") or "").strip()
    version = tag.lstrip("vV")
    if not version:
        raise UpdateError("resposta do GitHub sem versao")
    assets = data.get("assets") or []
    asset = None
    want = f"Tunelito-Setup-{version}.exe".lower()
    for a in assets:
        if str(a.get("name", "")).lower() == want:
            asset = a
            break
    if asset is None:
        for a in assets:
            name = str(a.get("name", "")).lower()
            if name.startswith("tunelito-setup-") and name.endswith(".exe"):
                asset = a
                break
    if asset is None:
        raise UpdateError("a release nao tem o instalador Tunelito-Setup-*.exe")
    body = str(data.get("body") or "")
    m = re.search(r"SHA256:\s*([0-9a-fA-F]{64})", body)
    return {
        "version": version,
        "tag": tag,
        "asset_name": str(asset.get("name")),
        "url": str(asset.get("browser_download_url")),
        "size": int(asset.get("size") or 0),
        "sha256": (m.group(1).lower() if m else ""),
        "notes": body,
        "page": str(data.get("html_url") or ""),
    }


def download(info: dict, progress=None, timeout: float = 30) -> Path:
    """Baixa o instalador para a pasta de atualizacao e confere tamanho/SHA256."""
    dest_dir = motor.BASE_DIR / "update"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / info["asset_name"]
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(info["url"], headers={"User-Agent": USER_AGENT})
    digest = hashlib.sha256()
    got = 0
    total = int(info.get("size") or 0)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as f:
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                digest.update(chunk)
                got += len(chunk)
                if progress and total:
                    progress(min(100, int(got * 100 / total)))
    except Exception as e:
        try:
            tmp.unlink()
        except Exception:
            pass
        raise UpdateError(f"falha ao baixar: {e}") from e
    if total and got != total:
        try:
            tmp.unlink()
        except Exception:
            pass
        raise UpdateError(f"download incompleto ({got} de {total} bytes)")
    if info.get("sha256") and digest.hexdigest() != info["sha256"]:
        try:
            tmp.unlink()
        except Exception:
            pass
        raise UpdateError("o arquivo baixado nao confere com o SHA256 publicado")
    os.replace(tmp, dest)
    return dest
