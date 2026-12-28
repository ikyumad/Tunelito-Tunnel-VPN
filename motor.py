"""Motor da ferramenta Tunelito: rede, config WireGuard, config sing-box e apps."""
from __future__ import annotations

import ctypes
import ipaddress
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def _resource_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent


def _data_dir() -> Path:
    override = os.environ.get("TUNELITO_DATA_DIR")
    if override:
        return Path(override)
    if getattr(sys, "frozen", False):
        local = os.environ.get("LOCALAPPDATA")
        base = Path(local) if local else Path.home() / "AppData" / "Local"
        return base / "Tunelito"
    return Path(__file__).resolve().parent


RES_DIR = _resource_dir()
BASE_DIR = _data_dir()
BIN_DIR = (Path(sys.executable).resolve().parent / "bin") if getattr(sys, "frozen", False) else BASE_DIR / "bin"
CONFIG_DIR = BASE_DIR / "config"
LOGS_DIR = BASE_DIR / "logs"
RUNTIME_DIR = BASE_DIR / "runtime"
SING_BOX = BIN_DIR / "tunelito-tunnel.exe"
if not SING_BOX.exists() and (BIN_DIR / "sing-box.exe").exists():
    SING_BOX = BIN_DIR / "sing-box.exe"
PROTON_CTL = RES_DIR / "proton_ctl.ps1"
WG_CONF = CONFIG_DIR / "proton.conf"
PREFS_FILE = CONFIG_DIR / "preferencias.json"
APPS_CACHE = CONFIG_DIR / "apps.json"

TUN_NAME = "CapySplitTun"
WG_TAG = "wg-proton"
WSL_TAG = "via-wsl"
WSL_SOCKS_HOST = "127.0.0.1"
WSL_SOCKS_PORT = 10808
TUN_ADDRESS = "172.19.0.1/30"
_TUN_ADDRESS_CANDIDATES = (
    "172.19.0.1/30",
    "172.20.0.1/30",
    "172.21.0.1/30",
    "172.22.0.1/30",
    "10.250.0.1/30",
    "10.251.0.1/30",
)
CLASH_PORT = 19090
HEALTH_URL = "https://api.ipify.org"
CREATE_NO_WINDOW = 0x08000000
MODE_WSL = "wsl"
MODE_WIREGUARD = "wireguard"


def ensure_dirs() -> None:
    dirs = [CONFIG_DIR, LOGS_DIR, RUNTIME_DIR]
    if not getattr(sys, "frozen", False):
        dirs.insert(0, BIN_DIR)
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def run_ps(script: str, timeout: int = 30) -> str:
    full = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; " + script
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", full],
        capture_output=True,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    if proc.returncode != 0 and not out.strip():
        raise RuntimeError(err.strip() or f"PowerShell falhou ({proc.returncode})")
    return out


def run_ps_json(script: str, timeout: int = 30):
    out = run_ps(script, timeout=timeout).strip()
    if not out:
        return None
    return json.loads(out)


def _is_excluded_iface(alias: str) -> bool:
    low = (alias or "").strip().lower()
    if not low:
        return True
    if low in (TUN_NAME.lower(), "protun", "loopback pseudo-interface 1"):
        return True
    return low.startswith("loopback")


def get_network_info() -> dict:
    script = r"""
$routes = Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue
$list = @()
foreach ($r in $routes) {
  $a = Get-NetAdapter -IncludeHidden -InterfaceIndex $r.InterfaceIndex -ErrorAction SilentlyContinue
  if (-not $a) { $a = Get-NetAdapter -InterfaceIndex $r.InterfaceIndex -ErrorAction SilentlyContinue }
  $ip = Get-NetIPAddress -InterfaceIndex $r.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1
  $dns = Get-DnsClientServerAddress -InterfaceIndex $r.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue
  $rm = if ($null -eq $r.RouteMetric) { 0 } else { [int]$r.RouteMetric }
  $im = if ($null -eq $r.InterfaceMetric) { 0 } else { [int]$r.InterfaceMetric }
  $mtu = 0
  $nif = Get-NetIPInterface -InterfaceIndex $r.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($nif -and $nif.NlMtu) { $mtu = [int]$nif.NlMtu }
  if (-not $mtu -and $a -and $a.MtuSize) { $mtu = [int]$a.MtuSize }
  $list += [pscustomobject]@{
    alias = $r.InterfaceAlias
    index = $r.InterfaceIndex
    nextHop = $r.NextHop
    routeMetric = $rm
    ifMetric = $im
    mtu = $mtu
    virtual = [bool]($a.Virtual)
    description = "$($a.InterfaceDescription)"
    status = "$($a.Status)"
    ip = "$($ip.IPAddress)"
    prefix = [int]$ip.PrefixLength
    dns = @($dns.ServerAddresses)
  }
}
$proton = $false
$pa = Get-NetAdapter -Name 'ProTUN' -ErrorAction SilentlyContinue
if ($pa -and "$($pa.Status)" -eq 'Up') { $proton = $true }
$tun = $false
$ta = Get-NetAdapter -Name 'CapySplitTun' -ErrorAction SilentlyContinue
if ($ta -and "$($ta.Status)" -eq 'Up') { $tun = $true }
$wsl = $null
$wip = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.InterfaceAlias -like 'vEthernet (WSL*' -and $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1
if ($wip) {
  $wsl = [pscustomobject]@{ alias = $wip.InterfaceAlias; index = $wip.InterfaceIndex; ip = "$($wip.IPAddress)"; prefix = [int]$wip.PrefixLength; status = 'Up' }
}
[pscustomobject]@{ routes = $list; protonConnected = $proton; tunPresent = $tun; wsl = $wsl } | ConvertTo-Json -Depth 5
"""
    data = run_ps_json(script) or {}
    routes = data.get("routes") or []
    if isinstance(routes, dict):
        routes = [routes]
    clean_routes = []
    for r in routes:
        if not isinstance(r, dict):
            continue
        r = dict(r)
        for key in ("routeMetric", "ifMetric", "index", "prefix", "mtu"):
            try:
                r[key] = int(r.get(key) or 0)
            except (TypeError, ValueError):
                r[key] = 0
        if not isinstance(r.get("dns"), list):
            r["dns"] = [r["dns"]] if r.get("dns") else []
        r["alias"] = (r.get("alias") or "").strip()
        r["virtual"] = bool(r.get("virtual"))
        r["description"] = str(r.get("description") or "")
        r["status"] = str(r.get("status") or "")
        r["ip"] = str(r.get("ip") or "")
        r["nextHop"] = str(r.get("nextHop") or "")
        clean_routes.append(r)
    routes = clean_routes
    physical = None
    candidates = []
    for r in routes:
        if _is_excluded_iface(r["alias"]):
            continue
        if r["virtual"]:
            continue
        desc = r["description"].lower()
        if "wireguard" in desc or "wintun" in desc:
            continue
        if r["status"].lower() != "up":
            continue
        if not r["ip"]:
            continue
        candidates.append(r)
    candidates.sort(key=lambda r: (r["routeMetric"] + r["ifMetric"], r["index"]))
    if candidates:
        physical = candidates[0]
    gateway = None
    gw_candidates = []
    for r in routes:
        if _is_excluded_iface(r["alias"]):
            continue
        if r["status"].lower() != "up":
            continue
        gw_candidates.append(r)
    gw_candidates.sort(key=lambda r: (r["routeMetric"] + r["ifMetric"], r["index"]))
    if gw_candidates:
        g = gw_candidates[0]
        gateway = {
            "alias": g["alias"],
            "index": g["index"],
            "ip": g["ip"],
            "prefix": g["prefix"],
            "virtual": g["virtual"],
            "description": g["description"],
            "metric": g["routeMetric"] + g["ifMetric"],
            "routeMetric": g["routeMetric"],
            "ifMetric": g["ifMetric"],
            "mtu": g["mtu"],
            "nextHop": g["nextHop"],
            "status": g["status"],
            "dns": g["dns"],
        }
    lan_cidr = None
    if physical and physical.get("ip") and physical.get("prefix"):
        try:
            lan_cidr = str(ipaddress.ip_interface(f"{physical['ip']}/{physical['prefix']}").network)
        except Exception:
            lan_cidr = None
    local_dns = []
    if physical:
        for d in physical.get("dns") or []:
            if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", str(d)):
                local_dns.append(str(d))
    wsl = data.get("wsl")
    wsl_subnet = None
    if isinstance(wsl, dict) and wsl.get("ip") and wsl.get("prefix"):
        try:
            wsl_subnet = str(ipaddress.ip_interface(f"{wsl['ip']}/{wsl['prefix']}").network)
        except Exception:
            wsl_subnet = None
    return {
        "physical": physical,
        "gateway": gateway,
        "gateway_mtu": gateway["mtu"] if gateway else 0,
        "lan_cidr": lan_cidr,
        "local_dns": local_dns,
        "proton_connected": bool(data.get("protonConnected")),
        "tun_present": bool(data.get("tunPresent")),
        "wsl": wsl if isinstance(wsl, dict) else None,
        "wsl_subnet": wsl_subnet,
        "routes": routes,
    }


def parse_wireguard_conf(path: Path) -> dict:
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    section = None
    iface: dict = {}
    peer: dict = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lower()
        value = value.strip()
        target = iface if section == "interface" else peer if section == "peer" else None
        if target is None:
            continue
        if key in ("address", "dns", "allowedips", "allowed_ips"):
            target.setdefault(key, []).extend([v.strip() for v in value.split(",") if v.strip()])
        else:
            target[key] = value

    private_key = iface.get("privatekey") or iface.get("private_key")
    addresses = iface.get("address") or []
    dns_list = iface.get("dns") or []
    public_key = peer.get("publickey") or peer.get("public_key")
    endpoint = peer.get("endpoint")
    preshared = peer.get("presharedkey") or peer.get("pre_shared_key")
    keepalive = peer.get("persistentkeepalive") or peer.get("persistent_keepalive")
    mtu = iface.get("mtu")
    if not private_key:
        raise ValueError("Config WireGuard sem PrivateKey em [Interface].")
    if not public_key:
        raise ValueError("Config WireGuard sem PublicKey em [Peer].")
    if not endpoint or ":" not in endpoint:
        raise ValueError("Config WireGuard sem Endpoint em [Peer] (formato host:porta).")
    host, port_s = endpoint.rsplit(":", 1)
    host = host.strip("[]")
    try:
        port = int(port_s)
    except ValueError:
        raise ValueError(f"Porta inválida no Endpoint: {endpoint}")
    ipv4_addrs = [a for a in addresses if ":" not in a]
    if not ipv4_addrs:
        raise ValueError("Config WireGuard sem Address IPv4 em [Interface].")
    ipv4_dns = [d for d in dns_list if ":" not in d and re.match(r"^\d{1,3}(\.\d{1,3}){3}$", d)]
    server_ip = host
    if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host):
        try:
            server_ip = socket.gethostbyname(host)
        except Exception:
            raise ValueError(f"Não foi possível resolver o servidor WireGuard: {host}")
    return {
        "private_key": private_key,
        "addresses": ipv4_addrs,
        "dns": ipv4_dns,
        "mtu": int(mtu) if mtu and str(mtu).isdigit() else None,
        "public_key": public_key,
        "preshared_key": preshared or None,
        "server_host": host,
        "server_ip": server_ip,
        "server_port": port,
        "allowed_ips": peer.get("allowedips") or peer.get("allowed_ips") or ["0.0.0.0/0"],
        "persistent_keepalive": int(keepalive) if keepalive and str(keepalive).isdigit() else 25,
    }


def _process_name_variants(exes: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for exe in exes:
        name = os.path.basename(str(exe).strip())
        if not name:
            continue
        for variant in (name, name.lower(), name.upper()):
            if variant not in seen:
                seen.add(variant)
                out.append(variant)
    return out


def pick_tun_address(*cidrs: str | None) -> str:
    """Escolhe o endereco do TUN (CapySplitTun) sem conflitar com outras redes.

    O endereco padrao e 172.19.0.1/30, mas a rede do WSL2 (vEthernet (WSL))
    muda a cada boot e pode cair em 172.19.0.0/20 (o mesmo IP 172.19.0.1 do
    host); nesse caso o sing-box nao consegue configurar o TUN. Escolhe o
    primeiro candidato que nao sobrepoe a LAN nem a rede do WSL.
    """
    nets = []
    for c in cidrs:
        if not c:
            continue
        try:
            nets.append(ipaddress.ip_network(str(c), strict=False))
        except Exception:
            pass
    for cand in _TUN_ADDRESS_CANDIDATES:
        try:
            net = ipaddress.ip_interface(cand).network
        except Exception:
            continue
        if not any(net.overlaps(n) for n in nets):
            return cand
    return TUN_ADDRESS


DIRECT_PHYSICAL_TAG = "direct-physical"


def _wg_exe() -> Path | None:
    candidates = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "WireGuard" / "wg.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "WireGuard" / "wg.exe",
    ]
    for p in candidates:
        try:
            if p.exists():
                return p
        except Exception:
            pass
    try:
        found = shutil.which("wg.exe") or shutil.which("wg")
    except Exception:
        found = None
    return Path(found) if found else None


def parse_wg_endpoints(text: str) -> list[str]:
    """Extrai os IPv4 dos endpoints da saida de `wg show all endpoints`."""
    out: list[str] = []
    seen: set[str] = set()
    for line in (text or "").splitlines():
        for token in line.replace("\t", " ").split():
            host = token.strip().strip(",;")
            if not host or host.startswith("["):
                continue
            if host.count(":") == 1:
                host = host.split(":", 1)[0]
            elif host.count(":") > 1:
                continue
            try:
                ip = str(ipaddress.IPv4Address(host))
            except Exception:
                continue
            if ip == "0.0.0.0" or ip.startswith("127."):
                continue
            if ip not in seen:
                seen.add(ip)
                out.append(ip)
    return out


def _run_wg_endpoints() -> tuple[bool, str]:
    exe = _wg_exe()
    if not exe:
        return False, ""
    try:
        proc = subprocess.run(
            [str(exe), "show", "all", "endpoints"],
            capture_output=True,
            timeout=8,
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception as e:
        return False, f"(erro ao executar wg.exe: {e})"
    out = (proc.stdout + proc.stderr).decode("utf-8", "replace").strip()
    return proc.returncode == 0, out


def wireguard_endpoints_text() -> str:
    """Saida bruta de `wg.exe show all endpoints` (para o log de diagnostico)."""
    return _run_wg_endpoints()[1]


def wireguard_endpoints() -> list[str]:
    """IPs dos endpoints WireGuard ativos (best-effort; [] se wg.exe nao existir)."""
    ok, out = _run_wg_endpoints()
    return parse_wg_endpoints(out) if ok else []


def _gateway_is_virtual(gw: dict) -> bool:
    if gw.get("virtual"):
        return True
    desc = str(gw.get("description") or "").lower()
    return "wireguard" in desc or "wintun" in desc


def gateway_interface(net: dict) -> str | None:
    """Interface do gateway quando a rota padrao e de um adaptador virtual (outra VPN).

    Sem outra VPN full-tunnel o gateway e a propria interface fisica e o
    comportamento antigo e mantido. Com outra VPN full-tunnel (ex.: WireGuard
    corporativo) o gateway e o adaptador virtual dela: o direct precisa sair
    por esse adaptador para nao cair no kill-switch da outra VPN.
    """
    gw = net.get("gateway")
    if not isinstance(gw, dict):
        return None
    alias = (gw.get("alias") or "").strip()
    if not alias:
        return None
    phys = net.get("physical")
    phys_alias = (phys.get("alias") or "").strip() if isinstance(phys, dict) else ""
    if phys_alias and alias.lower() == phys_alias.lower():
        return None
    if not _gateway_is_virtual(gw):
        return None
    return alias


def _resolve_wg_endpoints(net: dict) -> list[str]:
    if "wg_endpoints" in net:
        raw = net.get("wg_endpoints")
        if isinstance(raw, str):
            return parse_wg_endpoints(raw)
        return parse_wg_endpoints("\n".join(str(x) for x in (raw or [])))
    return wireguard_endpoints()


def _direct_outbounds_and_rules(net: dict, physical_alias: str, selected_rule: dict) -> tuple[list[dict], list[dict], dict]:
    gw_alias = gateway_interface(net)
    endpoints: list[str] = []
    outbounds: list[dict] = []
    rules: list[dict] = []
    if gw_alias:
        endpoints = _resolve_wg_endpoints(net)
        outbounds.append({"type": "direct", "tag": "direct", "bind_interface": gw_alias})
        outbounds.append({"type": "direct", "tag": DIRECT_PHYSICAL_TAG, "bind_interface": physical_alias})
        if endpoints:
            rules.append({
                "ip_cidr": [f"{ip}/32" for ip in endpoints],
                "action": "route",
                "outbound": DIRECT_PHYSICAL_TAG,
            })
        rules.append({"ip_is_private": True, "action": "route", "outbound": "direct"})
        rules.append(selected_rule)
    else:
        outbounds.append({"type": "direct", "tag": "direct", "bind_interface": physical_alias})
        rules.append({"ip_is_private": True, "action": "route", "outbound": "direct"})
        rules.append(selected_rule)
    info = {
        "gateway_interface": gw_alias,
        "direct_interface": gw_alias or physical_alias,
        "wireguard_endpoints": endpoints,
    }
    return outbounds, rules, info


TUN_MTU_DEFAULT = 1500
TUN_MTU_MIN = 1280
TUN_MTU_MAX = 1500


def tun_mtu_for(net: dict) -> int:
    """MTU do TUN: segue o MTU do gateway (outra VPN) quando conhecido e valido.

    O TUN precisa caber no caminho por onde o resto do PC sai. Sem outra VPN o
    gateway e a interface fisica (1500) -> TUN 1500. Com outra VPN full-tunnel
    (ex.: Azure-SP-OpenNAT com MTU 1360) -> TUN 1360, para o MSS/TCP e os
    datagramas dos apps nao marcados caberem no adaptador da outra VPN.
    """
    gw = net.get("gateway")
    mtu = 0
    if isinstance(gw, dict):
        try:
            mtu = int(gw.get("mtu") or 0)
        except (TypeError, ValueError):
            mtu = 0
    if mtu <= 0:
        try:
            mtu = int(net.get("gateway_mtu") or 0)
        except (TypeError, ValueError):
            mtu = 0
    if mtu <= 0:
        return TUN_MTU_DEFAULT
    return max(TUN_MTU_MIN, min(TUN_MTU_MAX, mtu))


def build_singbox_config(wg: dict, selected_exes: list[str], net: dict, clash_port: int = CLASH_PORT) -> tuple[dict, dict]:
    physical = net.get("physical")
    if not physical:
        raise RuntimeError("Nenhuma interface física ativa encontrada (Ethernet/Wi-Fi).")
    iface_name = physical["alias"]
    lan_cidr = net.get("lan_cidr") or "192.168.0.0/16"
    local_dns = (net.get("local_dns") or ["8.8.8.8"])[0]
    tunnel_dns = (wg.get("dns") or ["10.2.0.1"])[0]
    names = _process_name_variants(selected_exes)
    if not names:
        raise ValueError("Selecione pelo menos um aplicativo.")
    secret = secrets.token_hex(16)
    exclude = [
        lan_cidr,
        "127.0.0.0/8",
        "169.254.0.0/16",
        "224.0.0.0/4",
        "255.255.255.255/32",
        f"{wg['server_ip']}/32",
    ]
    tun_address = pick_tun_address(lan_cidr, net.get("wsl_subnet"))
    tun_mtu = tun_mtu_for(net)
    peer = {
        "address": wg["server_ip"],
        "port": wg["server_port"],
        "public_key": wg["public_key"],
        "allowed_ips": ["0.0.0.0/0"],
        "persistent_keepalive_interval": wg.get("persistent_keepalive") or 25,
    }
    if wg.get("preshared_key"):
        peer["pre_shared_key"] = wg["preshared_key"]
    direct_outbounds, route_rules, direct_info = _direct_outbounds_and_rules(
        net, iface_name, {"process_name": names, "action": "route", "outbound": WG_TAG}
    )
    config = {
        "log": {
            "level": "info",
            "output": str(LOGS_DIR / "sing-box.log"),
            "timestamp": True,
        },
        "experimental": {
            "clash_api": {
                "external_controller": f"127.0.0.1:{clash_port}",
                "secret": secret,
            }
        },
        "dns": {
            "servers": [
                {"tag": "dns-tun", "type": "udp", "server": tunnel_dns, "detour": WG_TAG},
                {"tag": "dns-local", "type": "udp", "server": local_dns, "detour": "direct"},
            ],
            "rules": [
                {"process_name": names, "server": "dns-tun"},
            ],
            "final": "dns-local",
            "strategy": "ipv4_only",
        },
        "inbounds": [
            {
                "type": "tun",
                "tag": "tun-in",
                "interface_name": TUN_NAME,
                "address": [tun_address],
                "mtu": tun_mtu,
                "auto_route": True,
                "strict_route": False,
                "dns_mode": "hijack",
                "route_exclude_address": exclude,
                "stack": "mixed",
            }
        ],
        "endpoints": [
            {
                "type": "wireguard",
                "tag": WG_TAG,
                "address": wg["addresses"],
                "private_key": wg["private_key"],
                "mtu": wg.get("mtu") or 1420,
                "peers": [peer],
            }
        ],
        "outbounds": direct_outbounds,
        "route": {
            "auto_detect_interface": False,
            "default_domain_resolver": "dns-local",
            "rules": route_rules,
            "final": "direct",
        },
    }
    meta = {
        "clash_port": clash_port,
        "clash_secret": secret,
        "endpoint_tag": WG_TAG,
        "physical_interface": iface_name,
        "physical_ip": physical.get("ip"),
        "gateway": net.get("gateway"),
        "gateway_interface": direct_info["gateway_interface"],
        "direct_interface": direct_info["direct_interface"],
        "wireguard_endpoints": direct_info["wireguard_endpoints"],
        "tun_mtu": tun_mtu,
        "lan_cidr": lan_cidr,
        "local_dns": local_dns,
        "tunnel_dns": tunnel_dns,
        "server_ip": wg["server_ip"],
        "server_port": wg["server_port"],
        "selected": names,
    }
    return config, meta


def build_singbox_config_wsl(selected_exes: list[str], net: dict, socks_host: str = WSL_SOCKS_HOST, socks_port: int = WSL_SOCKS_PORT, clash_port: int = CLASH_PORT) -> tuple[dict, dict]:
    physical = net.get("physical")
    if not physical:
        raise RuntimeError("Nenhuma interface física ativa encontrada (Ethernet/Wi-Fi).")
    iface_name = physical["alias"]
    lan_cidr = net.get("lan_cidr") or "192.168.0.0/16"
    local_dns = (net.get("local_dns") or ["8.8.8.8"])[0]
    names = _process_name_variants(selected_exes)
    if not names:
        raise ValueError("Selecione pelo menos um aplicativo.")
    secret = secrets.token_hex(16)
    exclude = [
        lan_cidr,
        "127.0.0.0/8",
        "169.254.0.0/16",
        "224.0.0.0/4",
        "255.255.255.255/32",
    ]
    if net.get("wsl_subnet"):
        exclude.append(net["wsl_subnet"])
    tun_address = pick_tun_address(lan_cidr, net.get("wsl_subnet"))
    tun_mtu = tun_mtu_for(net)
    direct_outbounds, route_rules, direct_info = _direct_outbounds_and_rules(
        net, iface_name, {"process_name": names, "action": "route", "outbound": WSL_TAG}
    )
    config = {
        "log": {
            "level": "info",
            "output": str(LOGS_DIR / "sing-box.log"),
            "timestamp": True,
        },
        "experimental": {
            "clash_api": {
                "external_controller": f"127.0.0.1:{clash_port}",
                "secret": secret,
            }
        },
        "dns": {
            "servers": [
                {"tag": "dns-wsl", "type": "tcp", "server": "1.1.1.1", "detour": WSL_TAG},
                {"tag": "dns-local", "type": "udp", "server": local_dns, "detour": "direct"},
            ],
            "rules": [
                {"process_name": names, "server": "dns-wsl"},
            ],
            "final": "dns-local",
            "strategy": "ipv4_only",
        },
        "inbounds": [
            {
                "type": "tun",
                "tag": "tun-in",
                "interface_name": TUN_NAME,
                "address": [tun_address],
                "mtu": tun_mtu,
                "auto_route": True,
                "strict_route": False,
                "dns_mode": "hijack",
                "route_exclude_address": exclude,
                "stack": "mixed",
            }
        ],
        "outbounds": [
            {
                "type": "socks",
                "tag": WSL_TAG,
                "server": socks_host,
                "server_port": int(socks_port),
                "version": "5",
            },
        ] + direct_outbounds,
        "route": {
            "auto_detect_interface": False,
            "default_domain_resolver": "dns-local",
            "rules": route_rules,
            "final": "direct",
        },
    }
    meta = {
        "mode": MODE_WSL,
        "clash_port": clash_port,
        "clash_secret": secret,
        "endpoint_tag": WSL_TAG,
        "physical_interface": iface_name,
        "physical_ip": physical.get("ip"),
        "gateway": net.get("gateway"),
        "gateway_interface": direct_info["gateway_interface"],
        "direct_interface": direct_info["direct_interface"],
        "wireguard_endpoints": direct_info["wireguard_endpoints"],
        "tun_mtu": tun_mtu,
        "lan_cidr": lan_cidr,
        "local_dns": local_dns,
        "socks_host": socks_host,
        "socks_port": int(socks_port),
        "wsl_subnet": net.get("wsl_subnet"),
        "selected": names,
    }
    return config, meta


def proton_adapter_up() -> bool:
    try:
        out = run_ps("$a = Get-NetAdapter -Name 'ProTUN' -ErrorAction SilentlyContinue; if ($a -and \"$($a.Status)\" -eq 'Up') { 'UP' } else { 'DOWN' }", timeout=15).strip()
        return out.upper().endswith("UP")
    except Exception:
        return False


def wsl_status() -> dict:
    try:
        proc = subprocess.run(["wsl", "--status"], capture_output=True, timeout=15, creationflags=CREATE_NO_WINDOW)
        raw = proc.stdout + proc.stderr
        text = raw.decode("utf-16le", "ignore") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in raw[:40] else raw.decode("utf-8", "replace")
        text = text.replace("\x00", "").strip()
        installed = "não está instalado" not in text.lower() and "not installed" not in text.lower() and bool(text)
        return {"installed": installed, "text": text[:400]}
    except Exception as e:
        return {"installed": False, "text": str(e)}


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("conexão encerrada")
        buf += chunk
    return buf


def test_socks_proxy(host: str = WSL_SOCKS_HOST, port: int = WSL_SOCKS_PORT, timeout: float = 8.0) -> tuple[bool, str]:
    import ssl
    try:
        sock = socket.create_connection((host, int(port)), timeout=timeout)
    except Exception as e:
        return False, f"não conectou ao proxy SOCKS {host}:{port} ({e})"
    try:
        sock.settimeout(timeout)
        sock.sendall(b"\x05\x01\x00")
        resp = _recv_exact(sock, 2)
        if resp != b"\x05\x00":
            return False, f"proxy SOCKS recusou a negociação (resposta {resp!r})"
        target = "api.ipify.org"
        tbytes = target.encode("ascii")
        sock.sendall(b"\x05\x01\x00\x03" + bytes([len(tbytes)]) + tbytes + (443).to_bytes(2, "big"))
        head = _recv_exact(sock, 4)
        if head[0] != 5 or head[1] != 0:
            return False, f"proxy SOCKS não conectou ao destino (código {head[1]})"
        atyp = head[3]
        if atyp == 1:
            _recv_exact(sock, 4 + 2)
        elif atyp == 3:
            ln = _recv_exact(sock, 1)[0]
            _recv_exact(sock, ln + 2)
        elif atyp == 4:
            _recv_exact(sock, 16 + 2)
        ctx = ssl.create_default_context()
        ss = ctx.wrap_socket(sock, server_hostname=target)
        ss.sendall(b"GET / HTTP/1.1\r\nHost: api.ipify.org\r\nConnection: close\r\n\r\n")
        data = b""
        while True:
            chunk = ss.recv(4096)
            if not chunk:
                break
            data += chunk
            if len(data) > 8192:
                break
        ss.close()
        body = data.split(b"\r\n\r\n", 1)[-1].decode("utf-8", "replace").strip()
        ip = body.splitlines()[-1].strip() if body else ""
        if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ip):
            return True, ip
        return False, f"resposta inesperada do teste: {body[:120]!r}"
    except Exception as e:
        try:
            sock.close()
        except Exception:
            pass
        return False, f"falha no teste via proxy SOCKS: {e}"


def check_singbox_config(config_path: Path) -> tuple[bool, str]:
    proc = subprocess.run(
        [str(SING_BOX), "check", "-c", str(config_path)],
        capture_output=True,
        timeout=30,
        creationflags=CREATE_NO_WINDOW,
    )
    out = (proc.stdout + proc.stderr).decode("utf-8", "replace").strip()
    return proc.returncode == 0, out


# A API de controle do sing-box e local (127.0.0.1). Se o Windows tiver um
# proxy configurado (Internet Settings), o urllib mandaria ate esse pedido
# pelo proxy (o "<local>" do Windows nao isenta 127.0.0.1) e o watchdog nunca
# veria o tunel pronto. Este opener ignora proxy, ambiente e registro.
_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def clash_request(port: int, secret: str, path: str, timeout: float = 6.0) -> tuple[int, bytes]:
    url = f"http://127.0.0.1:{port}{path}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {secret}"})
    try:
        with _NO_PROXY_OPENER.open(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def clash_delay(port: int, secret: str, tag: str, url: str = HEALTH_URL, timeout_ms: int = 4000) -> tuple[bool, int, str]:
    q = urllib.parse.urlencode({"url": url, "timeout": timeout_ms})
    try:
        code, body = clash_request(port, secret, f"/proxies/{tag}/delay?{q}", timeout=(timeout_ms / 1000.0) + 3)
        if code == 200:
            data = json.loads(body.decode("utf-8", "replace"))
            return True, int(data.get("delay", 0)), ""
        return False, 0, f"HTTP {code}: {body.decode('utf-8', 'replace')[:200]}"
    except Exception as e:
        return False, 0, str(e)


def get_direct_ip(timeout: float = 8.0) -> str:
    try:
        with urllib.request.urlopen("https://api.ipify.org", timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace").strip()
    except Exception as e:
        return f"erro: {e}"


def load_prefs() -> dict:
    ensure_dirs()
    if PREFS_FILE.exists():
        try:
            return json.loads(PREFS_FILE.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return {"selecionados": [], "apps_extras": [], "auto_desligar_min": 0}


def save_prefs(prefs: dict) -> None:
    ensure_dirs()
    PREFS_FILE.write_text(json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8")


CURATED_APPS = [
    {"name": "Microsoft Edge", "exe": "msedge.exe", "path": "", "source": "conhecido"},
    {"name": "Capy", "exe": "Capy.exe", "path": "", "source": "conhecido"},
]


def list_apps() -> list[dict]:
    script = r"""
$apps = @{}
$shell = New-Object -ComObject WScript.Shell
$dirs = @(
  "$env:APPDATA\Microsoft\Windows\Start Menu\Programs",
  "$env:ProgramData\Microsoft\Windows\Start Menu\Programs",
  "$env:USERPROFILE\Desktop",
  "$env:PUBLIC\Desktop"
)
foreach ($d in $dirs) {
  if (Test-Path $d) {
    Get-ChildItem -Path $d -Recurse -Filter *.lnk -ErrorAction SilentlyContinue | ForEach-Object {
      try {
        $sc = $shell.CreateShortcut($_.FullName)
        $t = $sc.TargetPath
        if ($t -and $t.ToLower().EndsWith('.exe') -and (Test-Path $t)) {
          $exe = [IO.Path]::GetFileName($t)
          if ($exe -notmatch '(?i)unins|uninstall|setup|install|update|crash|report|readme|help|redist|vc_redist|dxsetup') {
            $name = $_.BaseName
            $k = $exe.ToLower()
            if (-not $apps.ContainsKey($k) -or $name.Length -lt $apps[$k].name.Length) {
              $apps[$k] = @{ name = $name; exe = $exe; path = $t; source = 'instalado'; running = $false }
            }
          }
        }
      } catch {}
    }
  }
}
Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -ne '' -or $_.ProcessName -match '^(msedge|Capy)$' } | ForEach-Object {
  $exe = $_.ProcessName + '.exe'
  $p = ''
  try { $p = $_.Path } catch {}
  $k = $exe.ToLower()
  if (-not $apps.ContainsKey($k)) {
    $apps[$k] = @{ name = $_.ProcessName; exe = $exe; path = $p; source = 'em execucao'; running = $true }
  } else {
    $apps[$k].running = $true
  }
}
$apps.Values | ConvertTo-Json -Depth 3
"""
    try:
        data = run_ps_json(script, timeout=40) or []
    except Exception:
        data = []
    if isinstance(data, dict):
        data = [data]
    by_exe: dict[str, dict] = {}
    for app in data:
        exe = (app.get("exe") or "").strip()
        if not exe:
            continue
        app["exe"] = exe
        app["running"] = bool(app.get("running"))
        by_exe[exe.lower()] = app
    for cur in CURATED_APPS:
        k = cur["exe"].lower()
        if k not in by_exe:
            by_exe[k] = dict(cur, running=False)
        else:
            if not by_exe[k].get("name"):
                by_exe[k]["name"] = cur["name"]
    for extra in load_prefs().get("apps_extras", []):
        exe = (extra.get("exe") or "").strip()
        if exe and exe.lower() not in by_exe:
            by_exe[exe.lower()] = {
                "name": extra.get("name") or exe,
                "exe": exe,
                "path": extra.get("path", ""),
                "source": "adicionado",
                "running": False,
            }
    apps = list(by_exe.values())
    apps.sort(key=lambda a: (not a.get("running"), (a.get("name") or a["exe"]).lower()))
    return apps


# ---------- janelas de boas-vindas do WSL/Ubuntu ----------
# Em algumas versoes do WSL o instalador (`wsl --install`) abre uma janela
# "Welcome to Windows Subsystem for Linux"/Ubuntu. O assistente fecha essas
# janelas (so as que apareceram durante a instalacao) para nao interromper o
# usuario.
_WSL_WINDOW_HINTS = (
    "windows subsystem for linux",
    "subsistema do windows para linux",
    "wsl.exe",
    "ubuntu",
    "bem-vindo",
    "welcome to",
)
_WSL_WINDOW_SKIP_PROCS = (
    "tunelito",
    "explorer",
    "chrome",
    "msedge",
    "firefox",
    "brave",
    "opera",
    "iexplore",
    "python",
    "code",
    "powershell",
    "pwsh",
    "cmd",
    "notepad",
    "winword",
    "excel",
    "powerpnt",
    "teams",
    "slack",
    "discord",
    "spotify",
    "steam",
    "capy",
)


def _window_proc_name(pid: int) -> str:
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_bool, ctypes.c_ulong]
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulong)]
        kernel32.QueryFullProcessImageNameW.restype = ctypes.c_bool
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        h = kernel32.OpenProcess(0x1000, False, int(pid))
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = ctypes.c_ulong(1024)
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return os.path.basename(buf.value).lower()
        finally:
            kernel32.CloseHandle(h)
    except Exception:
        pass
    return ""


def wsl_welcome_windows() -> set[int]:
    """Handles das janelas visiveis que parecem ser de boas-vindas do WSL/Ubuntu."""
    try:
        user32 = ctypes.windll.user32
    except Exception:
        return set()
    found: set[int] = set()
    own = os.getpid()
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
    user32.IsWindowVisible.restype = ctypes.c_bool
    user32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    user32.GetWindowThreadProcessId.restype = ctypes.c_ulong
    user32.EnumWindows.argtypes = [EnumProc, ctypes.c_void_p]
    user32.EnumWindows.restype = ctypes.c_bool

    def _cb(hwnd, _lparam):
        try:
            if not hwnd or not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip().lower()
            if not title or not any(h in title for h in _WSL_WINDOW_HINTS):
                return True
            pid = ctypes.c_ulong(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == own:
                return True
            proc = _window_proc_name(pid.value)
            if proc and any(proc.startswith(s) for s in _WSL_WINDOW_SKIP_PROCS):
                return True
            found.add(int(hwnd))
        except Exception:
            pass
        return True

    try:
        user32.EnumWindows(EnumProc(_cb), 0)
    except Exception:
        pass
    return found


def close_wsl_welcome_windows(known: set[int] | None = None) -> int:
    """Fecha janelas de boas-vindas do WSL/Ubuntu que apareceram depois de `known`."""
    known = known or set()
    closed = 0
    try:
        user32 = ctypes.windll.user32
        user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        user32.PostMessageW.restype = ctypes.c_bool
    except Exception:
        return 0
    for hwnd in wsl_welcome_windows() - known:
        try:
            user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
            closed += 1
        except Exception:
            pass
    return closed


def write_json(path: Path, data) -> None:
    ensure_dirs()
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def log_line(path: Path, message: str) -> None:
    ensure_dirs()
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {message}\n")
    except Exception:
        pass
