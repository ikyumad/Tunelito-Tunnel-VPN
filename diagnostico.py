"""Log detalhado do Tunelito: um arquivo unico para enviar quando algo falha.

O log fica na pasta do programa (``logs/tunelito.log``) quando ela e gravavel
(o app roda elevado) e, se nao for, em ``%LOCALAPPDATA%\\Tunelito\\logs``.
Alem das mensagens da interface, registra cada comando rodado no WSL com a
saida, e em caso de erro junta um retrato do WSL/Windows (interfaces, conexoes
do NetworkManager, status do CLI, ultimas linhas do log do Proton etc.).
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import motor

MAX_BYTES = 2 * 1024 * 1024
_LOCK = threading.Lock()
_PATH: Path | None = None
_VERSION = ""


def set_version(version: str) -> None:
    global _VERSION
    _VERSION = version or ""


def _writable(folder: Path) -> bool:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".tunelito_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except Exception:
        return False


def log_path() -> Path:
    """Caminho do log detalhado (pasta do programa, ou a pasta de dados)."""
    global _PATH
    if _PATH is not None:
        return _PATH
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "logs")
    candidates.append(motor.LOGS_DIR)
    for folder in candidates:
        if _writable(folder):
            _PATH = folder / "tunelito.log"
            return _PATH
    _PATH = motor.LOGS_DIR / "tunelito.log"
    return _PATH


def _rotate(path: Path) -> None:
    try:
        if path.exists() and path.stat().st_size > MAX_BYTES:
            old = path.with_name(path.name + ".old")
            try:
                if old.exists():
                    old.unlink()
            except Exception:
                pass
            os.replace(path, old)
    except Exception:
        pass


def log(message: str, level: str = "INFO") -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{level}] {message}\n"
    with _LOCK:
        try:
            path = log_path()
            _rotate(path)
            with open(path, "a", encoding="utf-8", errors="replace") as f:
                f.write(line)
        except Exception:
            pass


def log_wsl(cmd: str, rc: int, out: str, seconds: float) -> None:
    text = (out or "").strip()
    if len(text) > 3000:
        text = text[:3000] + f"\n... ({len(text) - 3000} caracteres cortados)"
    body = f"{cmd} -> rc={rc} ({seconds:.1f}s)"
    if text:
        body += "\n" + "\n".join("    " + ln for ln in text.splitlines()[:80])
    log(body, "WSL")


def log_exc(context: str) -> None:
    log(f"{context}\n{traceback.format_exc()}", "ERRO")


def header() -> None:
    """Cabecalho com versao, sistema e caminhos (gravado ao abrir o app)."""
    try:
        wsl = ""
        try:
            import preparo

            wsl = ", ".join(preparo.wsl_list_distros()) or "(nenhuma)"
        except Exception as e:
            wsl = f"(erro: {e})"
        log(
            "===== Tunelito iniciado =====\n"
            f"versao: {_VERSION or '?'}\n"
            f"windows: {platform.platform()} ({platform.version()})\n"
            f"python: {platform.python_version()}  frozen: {getattr(sys, 'frozen', False)}\n"
            f"exe: {sys.executable}\n"
            f"pasta de dados: {motor.BASE_DIR}\n"
            f"log detalhado: {log_path()}\n"
            f"distros WSL: {wsl}",
            "INFO",
        )
    except Exception:
        pass


def _ps(cmd: str, timeout: float = 30) -> str:
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding = [Text.Encoding]::UTF8; " + cmd],
            capture_output=True, timeout=timeout, creationflags=motor.CREATE_NO_WINDOW,
        )
        raw = proc.stdout + proc.stderr
        text = raw.decode("utf-8", "replace")
        return text.replace("\x00", "").replace("\r", "").strip()
    except Exception as e:
        return f"(erro: {e})"


def snapshot(reason: str) -> str:
    """Grava um retrato do estado do WSL/Windows para diagnostico."""
    try:
        import preparo  # import tardio: preparo importa este modulo

        parts: list[str] = []
        parts.append(f"===== DIAGNOSTICO: {reason} =====")
        parts.append(f"data: {time.strftime('%Y-%m-%d %H:%M:%S')}  versao: {_VERSION or '?'}")
        parts.append(f"windows: {platform.platform()}  python: {platform.python_version()}  frozen: {getattr(sys, 'frozen', False)}")
        parts.append(f"exe: {sys.executable}")
        parts.append(f"dados: {motor.BASE_DIR}  log: {log_path()}")
        user = preparo.WSL_USER or preparo.DEFAULT_LINUX_USER
        wsl_cmds = [
            ("interfaces", "ip -o link show", False),
            ("enderecos", "ip -o addr show", False),
            ("rotas", "ip route; ip -6 route", False),
            ("nm-conexoes", "nmcli -t con show", False),
            ("nm-ativas", "nmcli -t con show --active", False),
            ("nm-dispositivos", "nmcli -t dev status", False),
            ("servicos", "systemctl is-active NetworkManager proton-socks me.proton.vpn.split_tunneling.service", False),
            ("proton-status", preparo._proton("status"), False),
            ("proton-info", preparo._proton("info"), False),
            ("proton-config", preparo._proton("config list"), False),
            ("proton-settings", f"cat /home/{user}/.config/Proton/VPN/settings.json", False),
            ("cli-protocolo", f"grep -a CONN.CONNECT:START /home/{user}/.cache/Proton/VPN/logs/vpn-cli.log | tail -5", False),
            ("cli-log", f"tail -n 150 /home/{user}/.cache/Proton/VPN/logs/vpn-cli.log", False),
            ("nm-journal", "journalctl -u NetworkManager -n 100 --no-pager", True),
            ("protun-journal", "journalctl -u nm-protun -n 60 --no-pager", True),
            ("socks-journal", "journalctl -u proton-socks -n 40 --no-pager", True),
            ("socks-status", "systemctl status proton-socks --no-pager -n 20", False),
            ("resolv", "cat /etc/resolv.conf", False),
        ]
        for name, cmd, root in wsl_cmds:
            rc, out = preparo.wsl_run(cmd, timeout=25, quiet=True, root=root)
            parts.append(f"--- {name}: {cmd} (rc={rc}) ---")
            parts.append(out[:6000] if out else "(sem saida)")
        parts.append("--- windows: adaptadores e processos ---")
        parts.append(_ps(
            "Get-NetAdapter | Select-Object Name,InterfaceDescription,Status,ifIndex | Format-Table -AutoSize | Out-String -Width 200; "
            "Get-Process Tunelito,tunelito-tunnel,ProtonVPN -ErrorAction SilentlyContinue | Select-Object Name,Id,Path | Format-Table -AutoSize | Out-String -Width 200; "
            "Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings' -ErrorAction SilentlyContinue | Select-Object ProxyEnable,ProxyServer,ProxyOverride | Format-List | Out-String"
        ))
        text = "\n".join(parts)
        log(text, "DIAG")
        return text
    except Exception:
        log("falha ao montar o diagnostico\n" + traceback.format_exc(), "ERRO")
        return ""


def _tail(path: Path, lines: int = 40) -> str:
    try:
        if not path.exists():
            return "(nao existe)"
        data = path.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(data[-lines:]) or "(vazio)"
    except Exception as e:
        return f"(erro: {e})"


def tunnel_snapshot(reason: str) -> str:
    """Retrato do tunel do Windows (watchdog, sing-box, adaptadores, rotas).

    Chamado quando o tunel nao fica pronto (o watchdog encerrou ou o sing-box
    nao subiu): junta o status.json, o log do watchdog, o final do log do
    sing-box, adaptadores, rotas, processos, a porta da API de controle e o
    proxy do Windows no log detalhado.
    """
    try:
        parts: list[str] = []
        parts.append(f"===== DIAGNOSTICO DO TUNEL (Windows): {reason} =====")
        parts.append(f"data: {time.strftime('%Y-%m-%d %H:%M:%S')}  versao: {_VERSION or '?'}")
        try:
            parts.append(f"admin: {motor.is_admin()}")
        except Exception:
            pass
        parts.append("--- runtime/status.json ---")
        parts.append(_tail(motor.RUNTIME_DIR / "status.json", 60))
        parts.append("--- runtime/sing-box.json ---")
        parts.append(_tail(motor.RUNTIME_DIR / "sing-box.json", 200))
        parts.append("--- logs/watchdog.log (ultimas 40 linhas) ---")
        parts.append(_tail(motor.LOGS_DIR / "watchdog.log", 40))
        parts.append("--- logs/sing-box.log (ultimas 60 linhas) ---")
        parts.append(_tail(motor.LOGS_DIR / "sing-box.log", 60))
        parts.append("--- rede: gateway, interface fisica e endpoints WireGuard ---")
        try:
            net = motor.get_network_info()
            gw = net.get("gateway") or {}
            phys = net.get("physical") or {}
            parts.append(
                "gateway: {} (virtual={}, metrica={}, ip={}, index={}, mtu={})".format(
                    gw.get("alias") or "-",
                    gw.get("virtual"),
                    gw.get("metric"),
                    gw.get("ip") or "-",
                    gw.get("index"),
                    gw.get("mtu") or "?",
                )
            )
            parts.append(
                "fisica: {} (ip={}, lan={}) | wsl_subnet={}".format(
                    phys.get("alias") or "-",
                    phys.get("ip") or "-",
                    net.get("lan_cidr") or "-",
                    net.get("wsl_subnet") or "-",
                )
            )
        except Exception as e:
            parts.append(f"(erro ao detectar a rede: {e})")
        parts.append("--- mtu: TUN (runtime/sing-box.json) ---")
        try:
            cfg = motor.read_json(motor.RUNTIME_DIR / "sing-box.json", {}) or {}
            tun_mtu = None
            for ib in cfg.get("inbounds") or []:
                if isinstance(ib, dict) and ib.get("type") == "tun":
                    tun_mtu = ib.get("mtu")
                    break
            parts.append(f"tun mtu: {tun_mtu if tun_mtu is not None else '?'}")
        except Exception as e:
            parts.append(f"(erro ao ler runtime/sing-box.json: {e})")
        parts.append("--- wg show all endpoints ---")
        parts.append(motor.wireguard_endpoints_text() or "(wg.exe ausente ou sem endpoints)")
        parts.append("--- windows: adaptadores, rotas, ips, processos, porta 19090 e proxy ---")
        parts.append(_ps(
            "Get-NetAdapter -IncludeHidden | Select-Object Name,InterfaceDescription,Status,ifIndex,LinkSpeed | Format-Table -AutoSize | Out-String -Width 220; "
            "Get-NetRoute -AddressFamily IPv4 -ErrorAction SilentlyContinue | Sort-Object RouteMetric,InterfaceMetric | Select-Object -First 25 DestinationPrefix,NextHop,InterfaceAlias,RouteMetric,InterfaceMetric | Format-Table -AutoSize | Out-String -Width 220; "
            "Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object InterfaceAlias,IPAddress,PrefixLength | Format-Table -AutoSize | Out-String -Width 220; "
            "Get-Process Tunelito,tunelito-tunnel,sing-box -ErrorAction SilentlyContinue | Select-Object Name,Id,Path | Format-Table -AutoSize | Out-String -Width 220; "
            "Get-NetTCPConnection -LocalPort 19090 -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort,State,OwningProcess | Format-Table -AutoSize | Out-String -Width 220; "
            "Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings' -ErrorAction SilentlyContinue | Select-Object ProxyEnable,ProxyServer,ProxyOverride | Format-List | Out-String",
            timeout=40,
        ))
        text = "\n".join(parts)
        log(text, "DIAG")
        return text
    except Exception:
        log("falha ao montar o diagnostico do tunel\n" + traceback.format_exc(), "ERRO")
        return ""
