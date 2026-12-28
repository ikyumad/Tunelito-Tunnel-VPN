#!/usr/bin/env python3
"""Ajusta o MTU do tunel do Proton no WSL e corrige os scripts instalados.

O WireGuard do Proton encapsula cada pacote do tunel (proton0) num pacote
externo com mais 60 bytes (IPv4) ou 80 bytes (IPv6). O eth0 do WSL pode
herdar um MTU menor que 1500 do Windows: 1420 com o app Proton VPN do
Windows conectado e 1280 com Tailscale (ou outro VPN) ligado no Windows.
Se o proton0 ficar com MTU igual ou maior que o eth0, os pacotes grandes
(handshake TLS, paginas) nao cabem no caminho e o proxy SOCKS "nao
responde" (timeout / SSL UNEXPECTED_EOF).

O tunel precisa entao de MTU = eth0 - 80, no maximo 1340 (para nao ficar
maior que o necessario quando o eth0 e 1500) e no minimo 1000. O dispositivo
WireGuard aceita MTU abaixo de 1280 (verificado no kernel do WSL), entao com
eth0 1280 o proton0 fica com 1200 e o pacote externo com 1260.

O script tambem corrige o run_proxy.sh e o dispatcher do NetworkManager
instalados por versoes antigas, que travavam o MTU minimo em 1280 (e por
isso quebravam quando o eth0 do WSL estava em 1280).

Uso (como root): python3 ajustar_mtu.py [interface]
"""
import re
import subprocess
import sys

ETH_MTU_FILE = "/sys/class/net/eth0/mtu"
MIN_MTU = 1000
MAX_MTU = 1340
OVERHEAD = 80

PATCH_FILES = (
    "/opt/proton-socks/run_proxy.sh",
    "/etc/NetworkManager/dispatcher.d/50-proton-mtu",
)
OLD_CLAMP_RE = re.compile(r"(-lt\s+)1280(\s*\]\s*&&\s*MTU=)1280")


def eth_mtu() -> int:
    try:
        with open(ETH_MTU_FILE, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except Exception:
        return 1500


def tunnel_mtu(eth: int) -> int:
    return max(MIN_MTU, min(MAX_MTU, eth - OVERHEAD))


def find_iface() -> str:
    try:
        out = subprocess.run(
            ["ip", "-o", "link", "show", "up"],
            capture_output=True, text=True, timeout=10,
        ).stdout
    except Exception:
        return ""
    for line in out.splitlines():
        m = re.match(r"\d+:\s+([^:@]+)[:@]", line)
        if not m:
            continue
        name = m.group(1)
        if re.match(r"^(proton|tun|wg)", name) and not re.search(r"killswitch|ipv6leak|ksintrf", name):
            return name
    return ""


def set_mtu(iface: str, mtu: int) -> bool:
    try:
        p = subprocess.run(
            ["ip", "link", "set", "dev", iface, "mtu", str(mtu)],
            capture_output=True, text=True, timeout=10,
        )
        return p.returncode == 0
    except Exception:
        return False


def patch_scripts() -> list:
    changed = []
    for path in PATCH_FILES:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except Exception:
            continue
        new = OLD_CLAMP_RE.sub(r"\g<1>1000\g<2>1000", text)
        if new == text:
            continue
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)
            changed.append(path)
        except Exception:
            pass
    return changed


def main() -> int:
    iface = sys.argv[1] if len(sys.argv) > 1 else find_iface()
    if not iface or not re.match(r"^[A-Za-z0-9_.-]+$", iface):
        print("NO_TUNNEL_IFACE")
        return 0
    eth = eth_mtu()
    mtu = tunnel_mtu(eth)
    ok = set_mtu(iface, mtu)
    changed = patch_scripts()
    print(f"MTU eth0={eth} {iface}={mtu} set={'ok' if ok else 'fail'} patched={','.join(changed) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
