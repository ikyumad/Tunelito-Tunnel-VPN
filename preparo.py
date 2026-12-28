"""Preparo automático do modo WSL2 Proton: WSL, Proton Linux, proxy SOCKS e app do Windows."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import diagnostico
import motor

BASE_DIR = Path(__file__).resolve().parent
PROTON_CTL = motor.PROTON_CTL
WSL_DISTRO = os.environ.get("TUNELITO_WSL_DISTRO", "Ubuntu")
WSL_USER = os.environ.get("TUNELITO_WSL_USER", "")
PROXY_SERVICE = "proton-socks"
KEEPALIVE_MARK = "tunelito-keepalive"
# keyring=json: guarda a sessao em arquivos JSON (~/.config/Proton) em vez do
# gnome-keyring; PYTHON_KEYRING_BACKEND=null: qualquer outro caminho que use a
# biblioteca keyring nao abre os dialogos "Choose password for new keyring" /
# "Unlock Keyring" (que travavam o login e a conexao no WSL).
PROTON_ENV = "PROTON_LOADER_OVERRIDES=keyring=json PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring"
# Paises preferidos para o servidor (servicos como o DeepSeek gratuito so
# funcionam nos EUA/Canada/Reino Unido/Australia). No plano Free o CLI nao
# aceita --country: ele escolhe o servidor free mais rapido; se o escolhido
# nao for de um pais preferido, tentamos reconectar algumas vezes.
PREFERRED_COUNTRIES = ("United States", "Canada", "United Kingdom", "Australia")
WSL_DIR = motor.RES_DIR / "wsl"
DEFAULT_LINUX_USER = "tunelito"


def _proton(args: str) -> str:
    return f"{PROTON_ENV} protonvpn {args}"


class PrepError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _decode(raw: bytes) -> str:
    text = raw.decode("utf-8", "replace")
    return text.replace("\x00", "").replace("\r", "").strip()


def _decode_wsl(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in raw[:80]:
        text = raw.decode("utf-16le", "ignore")
    else:
        text = raw.decode("utf-8", "replace")
    return text.replace("\x00", "").replace("\r", "").strip()


def wsl_run(cmd: str, timeout: float = 60, root: bool = False, user: str | None = None, input: bytes | None = None, quiet: bool = False) -> tuple[int, str]:
    args = ["wsl", "-d", WSL_DISTRO]
    if root:
        args += ["-u", "root"]
    elif user:
        args += ["-u", user]
    args += ["--", "bash", "-lc", cmd]
    started = time.time()
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            timeout=timeout,
            creationflags=motor.CREATE_NO_WINDOW,
            input=input,
        )
    except subprocess.TimeoutExpired:
        out = f"tempo esgotado ({int(timeout)}s)"
        if not quiet:
            diagnostico.log_wsl(cmd, 124, out, time.time() - started)
        return 124, out
    except FileNotFoundError:
        out = "comando wsl não encontrado"
        if not quiet:
            diagnostico.log_wsl(cmd, 127, out, time.time() - started)
        return 127, out
    out = _decode(proc.stdout + proc.stderr)
    if not quiet:
        diagnostico.log_wsl(cmd, proc.returncode, out, time.time() - started)
    return proc.returncode, out


def wsl_list_distros() -> list[str]:
    try:
        proc = subprocess.run(["wsl", "-l", "-q"], capture_output=True, timeout=20, creationflags=motor.CREATE_NO_WINDOW)
    except Exception:
        return []
    text = _decode_wsl(proc.stdout + proc.stderr)
    out = []
    for line in text.splitlines():
        name = line.strip().lstrip("*").strip()
        if name and "installed" not in name.lower() and "instalado" not in name.lower():
            out.append(name)
    return out


def wsl_installed() -> bool:
    try:
        proc = subprocess.run(["wsl", "--status"], capture_output=True, timeout=20, creationflags=motor.CREATE_NO_WINDOW)
    except FileNotFoundError:
        return False
    except Exception:
        return False
    text = _decode_wsl(proc.stdout + proc.stderr)
    low = text.lower()
    if "not installed" in low or "não está instalado" in low or "não foi possível" in low:
        return False
    if proc.returncode == 0 and text:
        return True
    return "default version" in low or "versão padrão" in low or "kernel version" in low


def distro_exists() -> bool:
    return any(d.lower() == WSL_DISTRO.lower() for d in wsl_list_distros())


def default_user() -> str:
    rc, out = wsl_run("id -un", timeout=30)
    if rc == 0 and out and out.strip() != "root":
        return out.strip().splitlines()[-1].strip()
    return ""


def systemd_active() -> bool:
    rc, out = wsl_run("ps -p 1 -o comm=", timeout=20)
    return rc == 0 and out.strip() == "systemd"


def cli_installed() -> bool:
    rc, out = wsl_run("command -v protonvpn >/dev/null 2>&1 && echo yes", timeout=20)
    return rc == 0 and "yes" in out


def logged_in() -> bool:
    rc, out = wsl_run(_proton("info"), timeout=30)
    return _account_ok(out)


def proxy_active() -> bool:
    rc, out = wsl_run(f"systemctl is-active {PROXY_SERVICE}", timeout=20)
    return rc == 0 and out.strip() == "active"


def needs_wizard() -> bool:
    if not wsl_installed():
        return True
    if not distro_exists():
        return True
    if not systemd_active():
        return True
    if not cli_installed():
        return True
    if not logged_in():
        return True
    return False


def win_to_wsl_path(path: Path) -> str:
    s = str(Path(path).resolve())
    if len(s) >= 2 and s[1] == ":":
        drive = s[0].lower()
        rest = s[2:].replace("\\", "/")
        return f"/mnt/{drive}{rest}"
    return s.replace("\\", "/")


def stage_script(name: str) -> Path:
    src = WSL_DIR / name
    dst = Path(tempfile.gettempdir()) / f"tunelito_{name}"
    shutil.copyfile(src, dst)
    return dst


def ensure_linux_user(progress) -> str:
    user = default_user()
    if user:
        return user
    progress("Criando o usuário Linux do Tunelito...")
    wsl_run(
        f"id -u {DEFAULT_LINUX_USER} >/dev/null 2>&1 || useradd -m -s /bin/bash {DEFAULT_LINUX_USER}; "
        f"usermod -aG sudo {DEFAULT_LINUX_USER}",
        timeout=60,
        root=True,
    )
    wsl_run(
        f"if grep -q '^\\[user\\]' /etc/wsl.conf 2>/dev/null; then "
        f"sed -i 's/^default=.*/default={DEFAULT_LINUX_USER}/' /etc/wsl.conf; "
        f"else printf '\\n[user]\\ndefault={DEFAULT_LINUX_USER}\\n' >> /etc/wsl.conf; fi",
        timeout=30,
        root=True,
    )
    try:
        subprocess.run(["wsl", "--terminate", WSL_DISTRO], capture_output=True, timeout=30, creationflags=motor.CREATE_NO_WINDOW)
    except Exception:
        pass
    time.sleep(1.5)
    return default_user() or DEFAULT_LINUX_USER


def run_setup(progress) -> None:
    script = stage_script("setup_proton_wsl.sh")
    wsl_path = win_to_wsl_path(script)
    for _ in range(3):
        progress("Preparando o Ubuntu (pacotes, Proton VPN CLI, proxy)...")
        rc, out = wsl_run(f"bash '{wsl_path}'", timeout=1200, root=True)
        if rc == 0:
            return
        if rc == 42:
            progress("Ativando o systemd no Ubuntu e reiniciando o WSL...")
            try:
                subprocess.run(["wsl", "--terminate", WSL_DISTRO], capture_output=True, timeout=60, creationflags=motor.CREATE_NO_WINDOW)
            except Exception:
                pass
            time.sleep(3.0)
            continue
        raise PrepError("setup", f"Falha ao preparar o Ubuntu (código {rc}). Detalhe: {out[-500:]}")
    raise PrepError("setup", "Não foi possível concluir o preparo do Ubuntu.")


# Mensagens do instalador do WSL/DISM quando o Windows precisa ser reiniciado
# para concluir (ex.: "Êxito na operação requisitada. As alterações só terão
# efeito depois que o sistema for reiniciado."). Nesse caso o assistente mostra
# a tela de reiniciar em vez de "Algo deu errado".
REBOOT_MARKERS = (
    "alterações só terão efeito depois que o sistema for reiniciado",
    "alteracoes so terao efeito depois que o sistema for reiniciado",
    "changes will not be effective until the system is rebooted",
    "the requested operation is successful",
    "êxito na operação requisitada",
    "exito na operacao requisitada",
    "a restart is required",
    "restart is required",
    "reboot is required",
    "a reboot is required",
    "must be restarted",
    "precisa ser reiniciado",
    "é necessário reiniciar",
    "e necessario reiniciar",
    "depois que o sistema for reiniciado",
    "after the system is rebooted",
    "restart your computer",
    "reinicie o computador",
    "reinicie o seu computador",
    "restart the computer",
    "reiniciar o computador",
)


def needs_reboot(out: str) -> bool:
    """True quando a saida do instalador do WSL pede para reiniciar o Windows."""
    low = (out or "").lower()
    return any(m in low for m in REBOOT_MARKERS)


def _run_install(args: list[str], timeout: float) -> tuple[int, str]:
    """Roda um comando do instalador do WSL fechando janelas de boas-vindas.

    Em algumas versoes do WSL o instalador abre uma janela "Welcome to Windows
    Subsystem for Linux"/Ubuntu; ela e fechada enquanto o comando roda e logo
    depois que ele termina (so as janelas que apareceram durante a instalacao).
    """
    before = motor.wsl_welcome_windows()
    try:
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=motor.CREATE_NO_WINDOW,
        )
    except FileNotFoundError:
        return 127, "comando wsl não encontrado"
    except Exception as e:
        return 1, str(e)
    chunks: list[bytes] = []

    def _reader() -> None:
        try:
            if proc.stdout is not None:
                chunks.append(proc.stdout.read())
        except Exception:
            pass

    reader = threading.Thread(target=_reader, daemon=True)
    reader.start()
    deadline = time.time() + timeout
    timed_out = False
    while proc.poll() is None:
        motor.close_wsl_welcome_windows(before)
        if time.time() > deadline:
            timed_out = True
            try:
                proc.kill()
            except Exception:
                pass
            break
        time.sleep(1.5)
    reader.join(timeout=5)
    motor.close_wsl_welcome_windows(before)
    # Algumas versoes abrem a janela de boas-vindas alguns segundos depois que
    # o comando termina; fecha tambem nesse intervalo.
    for _ in range(4):
        time.sleep(1.0)
        motor.close_wsl_welcome_windows(before)
    out = _decode_wsl(b"".join(chunks))
    if timed_out:
        return 124, out
    rc = proc.returncode if proc.returncode is not None else 1
    return rc, out


def install_wsl(progress) -> tuple[str, str]:
    """Instala o WSL2. Retorna ("ok" | "reboot" | "error", saida)."""
    progress("Instalando o WSL2... isso pode levar alguns minutos.")
    rc, out = _run_install(["wsl", "--install", "--no-distribution"], timeout=900)
    if rc == 124:
        return "error", "tempo esgotado ao instalar o WSL2"
    if needs_reboot(out):
        return "reboot", out
    if wsl_installed():
        return "ok", out
    return "error", out or f"código {rc}"


def install_ubuntu(progress) -> tuple[str, str]:
    """Instala o Ubuntu no WSL. Retorna ("ok" | "reboot" | "error", saida)."""
    progress("Baixando e instalando o Ubuntu... isso pode levar alguns minutos.")
    rc, out = _run_install(["wsl", "--install", "-d", WSL_DISTRO, "--no-launch"], timeout=1800)
    if rc == 124:
        return "error", "tempo esgotado ao instalar o Ubuntu"
    if distro_exists():
        return "ok", out
    if needs_reboot(out):
        return "reboot", out
    return "error", out or f"código {rc}"


class SigninSession:
    """Conversa com wsl/signin_pty.py (login do CLI do Proton dentro do WSL)."""

    def __init__(self, email: str) -> None:
        self.email = email
        self.proc: subprocess.Popen | None = None

    def start(self) -> None:
        script = stage_script("signin_pty.py")
        wsl_path = win_to_wsl_path(script)
        self.proc = subprocess.Popen(
            ["wsl", "-d", WSL_DISTRO, "--", "python3", wsl_path, self.email],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=motor.CREATE_NO_WINDOW,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )

    def read_event(self) -> dict | None:
        if self.proc is None or self.proc.stdout is None:
            return None
        while True:
            line = self.proc.stdout.readline()
            if not line:
                return None
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except Exception:
                continue
            if isinstance(data, dict):
                return data

    def send(self, value: str) -> None:
        if self.proc is not None and self.proc.stdin is not None:
            try:
                self.proc.stdin.write(json.dumps({"value": value}) + "\n")
                self.proc.stdin.flush()
            except Exception:
                pass

    def close(self) -> None:
        if self.proc is None:
            return
        try:
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=4)
                except Exception:
                    self.proc.kill()
        except Exception:
            pass
        self.proc = None


def start_keepalive() -> subprocess.Popen | None:
    try:
        return subprocess.Popen(
            ["wsl", "-d", WSL_DISTRO, "--", "bash", "-lc", f"exec -a {KEEPALIVE_MARK} sleep infinity"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=motor.CREATE_NO_WINDOW,
        )
    except Exception:
        return None


def stop_keepalive(proc: subprocess.Popen | None) -> None:
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
        except Exception:
            pass
    try:
        wsl_run(f"pkill -f '^{KEEPALIVE_MARK}' || true", timeout=10)
    except Exception:
        pass


def ensure_wsl(progress) -> None:
    progress("Iniciando o WSL (Ubuntu)...")
    if not wsl_installed() or not distro_exists():
        raise PrepError(
            "wizard",
            "O WSL2/Ubuntu ainda não está configurado. Use o assistente para instalar e configurar.",
        )
    rc, out = wsl_run("echo ok", timeout=90)
    if rc != 0 or "ok" not in out:
        raise PrepError(
            "wizard",
            "Não foi possível iniciar o WSL (Ubuntu). Use o assistente para conferir a instalação. "
            f"Detalhe: {out[:200] or 'sem resposta'}",
        )


def ensure_windows_proton_off(progress) -> None:
    if not motor.proton_adapter_up():
        return
    progress("Desconectando o app Proton VPN do Windows...")
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PROTON_CTL), "-Action", "disconnect"],
            capture_output=True,
            timeout=45,
            creationflags=motor.CREATE_NO_WINDOW,
        )
        out = _decode(proc.stdout + proc.stderr)
    except Exception as e:
        out = str(e)
    deadline = time.time() + 30
    while time.time() < deadline:
        if not motor.proton_adapter_up():
            return
        time.sleep(1.0)
    raise PrepError(
        "proton_app",
        "O app Proton VPN do Windows está conectado e não foi possível desconectá-lo automaticamente "
        "(o modo WSL2 exige o app do Windows desconectado). Abra o app Proton VPN, clique em Desconectar "
        f"e depois em Tentar de novo. Detalhe: {out[:200] or 'sem resposta'}",
    )


def _login_error(detail: str = "") -> PrepError:
    return PrepError(
        "login",
        "A sessão do Proton VPN no WSL expirou ou não está logada. Use o assistente (Abrir assistente) "
        "para entrar de novo com seu e-mail e senha do Proton. Depois clique em Tentar de novo."
        + (f" Detalhe: {detail[:200]}" if detail else ""),
    )


def _parse_status(out: str) -> dict:
    info = {"connected": False, "server": "", "server_line": "", "ip": ""}
    if re.search(r"Status:\s*Connected", out, re.I):
        info["connected"] = True
    m = re.search(r"Server:\s*(.+)", out)
    if m:
        info["server_line"] = m.group(1).strip()
        info["server"] = info["server_line"].split(" in ")[0].strip()
    return info


def _parse_connect(out: str) -> dict:
    info = {"server": "", "server_line": "", "ip": ""}
    m = re.search(r"Connected to\s+(.+?)\s+in\s+(.+?)\.", out)
    if m:
        info["server"] = m.group(1).strip()
        info["server_line"] = f"{m.group(1).strip()} in {m.group(2).strip()}"
    m2 = re.search(r"Your new IP address is\s+(\d{1,3}(?:\.\d{1,3}){3})", out)
    if m2:
        info["ip"] = m2.group(1)
    return info


def _is_tunnel_name(name: str) -> bool:
    low = (name or "").lower()
    if not low:
        return False
    if "killswitch" in low or "ipv6leak" in low or "ksintrf" in low:
        return False
    return low.startswith(("proton", "tun", "wg")) or "proton" in low or "pvpn" in low


def _list_ifaces() -> list[tuple[str, bool]]:
    """Interfaces de rede do WSL como (nome, up).

    O comando e simples de proposito: o wsl.exe passa o comando por um shell
    externo que expande $ e aspas, entao nada de grep/awk com $ aqui.
    """
    rc, out = wsl_run("ip -o link show", timeout=20)
    ifaces: list[tuple[str, bool]] = []
    if rc == 0 and out:
        for line in out.splitlines():
            m = re.match(r"^\d+:\s+([^:@\s]+)(?:@\S+)?:\s+<([^>]*)>", line)
            if m:
                ifaces.append((m.group(1), "UP" in m.group(2).split(",")))
        if ifaces:
            return ifaces
    rc, out = wsl_run("ls /sys/class/net", timeout=20)
    if rc == 0:
        for name in out.split():
            ifaces.append((name, True))
    return ifaces


def _tunnel_iface() -> str:
    """Nome da interface do tunel do Proton no WSL (proton0/tun*/wg*), ou ""."""
    for name, up in _list_ifaces():
        if _is_tunnel_name(name) and up:
            return name
    return ""


def _proton_iface_up() -> bool:
    return bool(_tunnel_iface())


def wsl_subnet() -> str | None:
    """Rede do WSL2 (ex.: 172.19.176.0/20) lida de dentro do WSL (eth0).

    O adaptador vEthernet (WSL) do Windows nem sempre aparece no
    Get-NetAdapter (em alguns Windows 11 ele so aparece nas rotas/IPs), entao
    a rede do WSL e lida do proprio eth0. Ela precisa ficar fora das rotas do
    TUN do Windows (route_exclude_address): senao o trafego do WSL (inclusive
    os pacotes WireGuard do Proton) entra no tunel do Windows, a volta pelo
    NAT do WSL se perde e o proxy SOCKS para de responder.
    """
    try:
        rc, out = wsl_run("ip -o -4 addr show dev eth0", timeout=15, quiet=True)
    except Exception:
        return None
    m = re.search(r"inet (\d{1,3}(?:\.\d{1,3}){3})/(\d{1,2})", out or "")
    if not m:
        return None
    try:
        import ipaddress

        return str(ipaddress.ip_interface(f"{m.group(1)}/{m.group(2)}").network)
    except Exception:
        return None


def _bring_tunnel_up() -> bool:
    """Se a interface do tunel existe mas esta down, tenta levanta-la."""
    for name, up in _list_ifaces():
        if _is_tunnel_name(name) and not up and re.match(r"^[A-Za-z0-9_.-]+$", name):
            wsl_run(f"ip link set dev {name} up", timeout=20, root=True)
            time.sleep(1.0)
            return _proton_iface_up()
    return False


def _wait_iface(seconds: float) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if _proton_iface_up():
            return True
        time.sleep(1.0)
    if _proton_iface_up():
        return True
    return _bring_tunnel_up()


def _fix_tunnel_mtu() -> None:
    """Ajusta o MTU do tunel do Proton para caber no caminho do WSL (eth0).

    O WireGuard do Proton encapsula cada pacote do tunel num pacote externo
    com mais 60 bytes (IPv4) ou 80 bytes (IPv6). O eth0 do WSL pode herdar um
    MTU menor que 1500 do Windows: 1420 com o app Proton VPN do Windows
    conectado e 1280 com Tailscale (ou outro VPN) ligado no Windows. Se o
    proton0 ficar com MTU igual ou maior que o eth0, os pacotes grandes
    (handshake TLS, paginas) nao cabem no caminho e o proxy SOCKS "nao
    responde" (timeout / SSL UNEXPECTED_EOF). O script ajustar_mtu.py le o
    MTU do eth0, limita o proton0 a eth0 - 80 (no maximo 1340, no minimo
    1000; o WireGuard aceita MTU abaixo de 1280) e corrige o run_proxy.sh e o
    dispatcher do NetworkManager instalados por versoes antigas, que travavam
    o minimo em 1280.
    """
    try:
        script = stage_script("ajustar_mtu.py")
        wsl_run(f"timeout 20 python3 '{win_to_wsl_path(script)}'", timeout=30, root=True)
    except Exception:
        pass


def _connect_diag() -> str:
    """Resumo de interfaces e status do CLI para a mensagem de erro."""
    parts = []
    ifaces = _list_ifaces()
    if ifaces:
        parts.append("interfaces: " + ", ".join(n if up else f"{n}(down)" for n, up in ifaces))
    rc, out = wsl_run(_proton("status"), timeout=30)
    st = " ".join(out.split())
    if st:
        parts.append("status: " + st[:160])
    return "; ".join(parts)[:400]


def _server_preferred(server_line: str) -> bool:
    line = server_line or ""
    return any(country in line for country in PREFERRED_COUNTRIES)


def _account_ok(out: str) -> bool:
    return "Account:" in out and "None" not in out.split("Account:", 1)[1][:20]


def _check_logged_in() -> None:
    last = ""
    for attempt in range(2):
        rc, out = wsl_run(_proton("info"), timeout=30)
        last = out
        if _account_ok(out):
            return
        low = out.lower()
        if any(k in low for k in ("sign in", "signin", "not logged", "unauthorized", "authentication", "login", "no account")):
            raise _login_error(out)
        if out and rc != 0:
            raise _login_error(out)
        time.sleep(2.0)
    rc, out = wsl_run(f"timeout 15 {_proton('info')}", timeout=25)
    if _account_ok(out):
        try:
            script = stage_script("migrar_sessao.py")
            wsl_run(f"timeout 25 python3 '{win_to_wsl_path(script)}'", timeout=35)
        except Exception:
            pass
        rc, out = wsl_run(_proton("info"), timeout=30)
        if _account_ok(out):
            return
    if not last.strip():
        raise PrepError(
            "cli",
            "O CLI do Proton VPN no WSL não respondeu. Clique em Tentar de novo; se continuar, use o assistente.",
        )
    raise _login_error(last or out)


def _force_wireguard_protocol() -> None:
    """Garante protocolo WireGuard no CLI do Proton (evita o protun-smart).

    O CLI 7.0.0 escolhe "protun-smart" por padrao para contas gratis quando a
    flag LinuxProtunDefaultForFree esta ligada para a conta; no WSL2 o protun
    conecta e cai em seguida (DeviceDisconnected) e o proton0 nunca aparece.
    O script grava "protocol": "wireguard" em ~/.config/Proton/VPN/settings.json
    do usuario do CLI, preservando as demais configuracoes.
    """
    try:
        script = stage_script("forcar_wireguard.py")
        wsl_run(f"timeout 20 python3 '{win_to_wsl_path(script)}'", timeout=30)
    except Exception:
        pass


def _cleanup_proton_state() -> None:
    """Remove sobras de tentativas anteriores antes de conectar o Proton.

    O CLI do Proton cria a conexao ``pvpn-killswitch-ipv6`` (interface
    ``ipv6leakintrf0``) e espera o sinal "device-added" do NetworkManager para
    saber que a interface subiu. Se a interface ja existir (sobra de uma sessao
    anterior, que sobrevive ao ``wsl --terminate``), o sinal nao dispara, o CLI
    estoura o timeout de 10s e o connect falha mesmo com o tunel tendo subido
    (erro "o Proton VPN disse que conectou, mas a interface do tunel nao
    apareceu"). Limpar conexoes e interfaces do kill switch antes de conectar
    evita esse estado. Tambem forca o protocolo WireGuard (ver
    ``_force_wireguard_protocol``).
    """
    cmds = [
        "nmcli con delete pvpn-killswitch-ipv6",
        "nmcli con delete pvpn-killswitch-ipv6-perm",
        "nmcli con delete pvpn-killswitch",
        "nmcli con delete pvpn-killswitch-perm",
        "ip link del ipv6leakintrf0",
        "ip link del ipv6leakintrf1",
        "ip link del pvpnksintrf0",
        "ip link del pvpnksintrf1",
        "ip link del proton0",
        "ip link del dummy0",
    ]
    wsl_run("; ".join(f"{c} 2>/dev/null" for c in cmds) + "; true", timeout=30, root=True)
    _force_wireguard_protocol()


def _connect_proton(progress) -> dict:
    progress("Conectando o Proton VPN no WSL (pode levar alguns segundos)...")
    out = ""
    info: dict = {}
    last = ""
    for attempt in range(4):
        _cleanup_proton_state()
        rc, out = wsl_run(_proton("connect"), timeout=150)
        low = out.lower()
        if any(k in low for k in ("sign in", "signin", "not logged", "unauthorized", "authentication", "login")):
            raise _login_error(out)
        if rc == 0 and "Connected to" in out:
            info = _parse_connect(out)
            if _wait_iface(30):
                break
            # O CLI disse que conectou mas a interface nao apareceu: desconecta
            # e tenta de novo (as vezes o NetworkManager demora ou falha a
            # primeira ativacao do WireGuard).
            last = "interface"
            progress("O Proton VPN conectou, mas a interface do túnel não apareceu; tentando de novo...")
            wsl_run(_proton("disconnect"), timeout=30)
            time.sleep(2.0)
            info = {}
        else:
            last = "connect"
        if attempt == 0:
            time.sleep(3.0)
        elif attempt == 1:
            progress("Conexão falhou; reiniciando os serviços de rede do WSL...")
            wsl_run("systemctl restart NetworkManager me.proton.vpn.split_tunneling.service", timeout=40, root=True)
            time.sleep(4.0)
        elif attempt == 2:
            progress("Conexão falhou; reiniciando o WSL para limpar o estado...")
            try:
                subprocess.run(["wsl", "--terminate", WSL_DISTRO], capture_output=True, timeout=30, creationflags=motor.CREATE_NO_WINDOW)
            except Exception:
                pass
            time.sleep(3.0)
            ensure_wsl(progress)
            time.sleep(3.0)
    if not info or not _proton_iface_up():
        diag = _connect_diag()
        diagnostico.snapshot(f"falha ao conectar o Proton VPN no WSL (ultimo erro: {last or 'connect'})")
        if last == "interface":
            msg = ("O Proton VPN disse que conectou, mas a interface do túnel (proton0) não apareceu no WSL. "
                   "Clique em Tentar de novo.")
        else:
            msg = ("Não foi possível conectar o Proton VPN dentro do WSL. Clique em Tentar de novo; se continuar, "
                   "use o assistente (protonvpn status).")
        raise PrepError("connect", f"{msg} Detalhe: {diag or out[:300] or 'sem resposta'}")
    _fix_tunnel_mtu()
    # Preferencia por servidores nos EUA/Canada/Reino Unido/Australia: no plano
    # Free o CLI nao aceita --country, entao se o servidor escolhido ficar fora
    # desses paises tentamos reconectar (sem nunca deixar o tunel desligado).
    for _ in range(2):
        if _server_preferred(info.get("server_line", "")):
            break
        wsl_run(_proton("disconnect"), timeout=30)
        time.sleep(1.5)
        _cleanup_proton_state()
        rc2, out2 = wsl_run(_proton("connect"), timeout=150)
        if rc2 == 0 and "Connected to" in out2 and _wait_iface(30):
            info2 = _parse_connect(out2)
            if info2.get("server_line"):
                info = info2
            _fix_tunnel_mtu()
        else:
            # A tentativa extra falhou: restaura a conexao com o servidor free.
            wsl_run(_proton("disconnect"), timeout=30)
            time.sleep(1.5)
            _cleanup_proton_state()
            rc3, out3 = wsl_run(_proton("connect"), timeout=150)
            if rc3 == 0 and "Connected to" in out3 and _wait_iface(30):
                info3 = _parse_connect(out3)
                if info3.get("server_line"):
                    info = info3
                _fix_tunnel_mtu()
            else:
                diagnostico.snapshot("falha ao reconectar o Proton VPN depois de trocar de servidor")
                raise PrepError(
                    "connect",
                    "Não foi possível reconectar o Proton VPN no WSL depois de trocar de servidor. "
                    f"Clique em Tentar de novo. Detalhe: {out3[:200] or 'sem resposta'}",
                )
            break
    return info


def ensure_proton_linux(progress) -> dict:
    progress("Verificando a conexão do Proton VPN no WSL...")
    _check_logged_in()
    rc, out = wsl_run(_proton("status"), timeout=30)
    st = _parse_status(out)
    if st["connected"] and _proton_iface_up():
        _fix_tunnel_mtu()
        if not st["ip"]:
            ok, ip = motor.test_socks_proxy(motor.WSL_SOCKS_HOST, motor.WSL_SOCKS_PORT, timeout=8)
            st["ip"] = ip if ok else ""
        return st
    if st["connected"] and not _proton_iface_up():
        wsl_run(_proton("disconnect"), timeout=30)
    info = _connect_proton(progress)
    rc, out = wsl_run(_proton("status"), timeout=30)
    st2 = _parse_status(out)
    if st2.get("server_line"):
        info["server_line"] = st2["server_line"]
        info["server"] = st2.get("server") or info["server"]
    return info


def _proxy_active() -> bool:
    rc, out = wsl_run(f"systemctl is-active {PROXY_SERVICE}", timeout=20)
    return rc == 0 and out.strip() == "active"


def _restart_proxy() -> None:
    wsl_run(f"systemctl restart {PROXY_SERVICE}", timeout=30, root=True)
    # O run_proxy.sh de versoes antigas trava o MTU do tunel em 1280 ao subir;
    # espera o servico iniciar e reaplica o MTU certo (eth0 - 80).
    time.sleep(1.5)
    _fix_tunnel_mtu()


def ensure_proxy(progress, host: str, port: int) -> str:
    progress("Verificando o proxy SOCKS do WSL...")
    if not _proxy_active():
        _restart_proxy()
        deadline = time.time() + 20
        while time.time() < deadline:
            if _proxy_active():
                break
            time.sleep(1.0)
    if not _proxy_active():
        rc, out = wsl_run(f"systemctl status {PROXY_SERVICE} --no-pager -n 8", timeout=20)
        raise PrepError(
            "proxy",
            "O serviço do proxy SOCKS (proton-socks) não está ativo no WSL. Clique em Tentar de novo; "
            f"se continuar, use o assistente. Detalhe: {out[:300] or 'sem resposta'}",
        )
    # Garante o MTU do tunel depois que o proxy subiu (o run_proxy.sh pode ter
    # rodado antes da correcao dos scripts).
    _fix_tunnel_mtu()
    last = ""
    deadline = time.time() + 20
    while time.time() < deadline:
        ok, res = motor.test_socks_proxy(host, port, timeout=10)
        if ok:
            return res
        last = res
        time.sleep(2.0)
    raise PrepError("proxy", f"O proxy SOCKS do WSL ({host}:{port}) não respondeu: {last}")


def preparar_wsl(progress, host: str = motor.WSL_SOCKS_HOST, port: int = motor.WSL_SOCKS_PORT) -> dict:
    ensure_wsl(progress)
    ensure_windows_proton_off(progress)
    info = ensure_proton_linux(progress)
    try:
        proxy_ip = ensure_proxy(progress, host, port)
    except PrepError as e:
        if e.code != "proxy":
            raise
        progress("Proxy não respondeu; reconectando o Proton VPN no WSL...")
        wsl_run(_proton("disconnect"), timeout=30)
        time.sleep(2.0)
        info = _connect_proton(progress)
        _restart_proxy()
        time.sleep(2.0)
        proxy_ip = ensure_proxy(progress, host, port)
    if not info.get("ip"):
        info["ip"] = proxy_ip
    return {
        "server": info.get("server") or "Proton VPN",
        "server_line": info.get("server_line") or info.get("server") or "Proton VPN",
        "ip": info.get("ip") or proxy_ip,
        "proxy_ip": proxy_ip,
    }
