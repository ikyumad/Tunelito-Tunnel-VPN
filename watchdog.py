"""Watchdog do túnel: inicia o sing-box, vigia a saúde do túnel e desliga tudo em fail-open.

Se o túnel cair, o sing-box fechar, a janela da ferramenta fechar ou o tempo máximo
expirar, o sing-box é encerrado e o adaptador TUN some — o Windows volta a usar a
conexão normal automaticamente.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor  # noqa: E402

CREATE_NO_WINDOW = 0x08000000
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
JobObjectExtendedLimitInformation = 9
SYNCHRONIZE = 0x00100000
WAIT_TIMEOUT = 0x00000102


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_uint64),
        ("WriteOperationCount", ctypes.c_uint64),
        ("OtherOperationCount", ctypes.c_uint64),
        ("ReadTransferCount", ctypes.c_uint64),
        ("WriteTransferCount", ctypes.c_uint64),
        ("OtherTransferCount", ctypes.c_uint64),
    ]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def create_kill_on_close_job():
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateJobObjectW.restype = ctypes.c_void_p
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    ok = kernel32.SetInformationJobObject(
        ctypes.c_void_p(job),
        JobObjectExtendedLimitInformation,
        ctypes.byref(info),
        ctypes.sizeof(info),
    )
    if not ok:
        kernel32.CloseHandle(ctypes.c_void_p(job))
        return None
    return job


def assign_to_job(job, proc: subprocess.Popen) -> bool:
    if not job:
        return False
    kernel32 = ctypes.windll.kernel32
    kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel32.AssignProcessToJobObject.restype = ctypes.c_bool
    return bool(kernel32.AssignProcessToJobObject(ctypes.c_void_p(job), ctypes.c_void_p(int(proc._handle))))


def pid_alive(pid: int) -> bool:
    if not pid or pid <= 0:
        return False
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_bool, ctypes.c_uint32]
    handle = kernel32.OpenProcess(SYNCHRONIZE, False, pid)
    if not handle:
        return False
    try:
        res = kernel32.WaitForSingleObject(ctypes.c_void_p(handle), 0)
        return res == WAIT_TIMEOUT
    finally:
        kernel32.CloseHandle(ctypes.c_void_p(handle))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--watchdog", action="store_true", help="Executa o watchdog (modo embutido no Tunelito.exe).")
    ap.add_argument("--config", required=True)
    ap.add_argument("--sing-box", required=True)
    ap.add_argument("--gui-pid", type=int, default=0)
    ap.add_argument("--clash-port", type=int, required=True)
    ap.add_argument("--clash-secret", required=True)
    ap.add_argument("--endpoint", default=motor.WG_TAG)
    ap.add_argument("--mode", default=motor.MODE_WIREGUARD)
    ap.add_argument("--check-proton", action="store_true")
    ap.add_argument("--health-url", default=motor.HEALTH_URL)
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--failures", type=int, default=3)
    ap.add_argument("--max-minutes", type=float, default=0)
    ap.add_argument("--status-file", required=True)
    ap.add_argument("--stop-file", required=True)
    ap.add_argument("--log", required=True)
    args = ap.parse_args(argv)

    status_path = Path(args.status_file)
    stop_path = Path(args.stop_file)
    log_path = Path(args.log)
    started = time.time()

    def log(msg: str) -> None:
        motor.log_line(log_path, msg)

    def write_status(state: str, message: str = "", failures: int = 0, singbox_pid: int = 0) -> None:
        motor.write_json(
            status_path,
            {
                "state": state,
                "message": message,
                "failures": failures,
                "singbox_pid": singbox_pid,
                "watchdog_pid": os.getpid(),
                "started_at": started,
                "updated_at": time.time(),
                "last_check": time.time(),
            },
        )

    try:
        if stop_path.exists():
            stop_path.unlink()
    except Exception:
        pass

    job = create_kill_on_close_job()
    log(f"Watchdog iniciado (modo={args.mode}); iniciando sing-box.")
    proc = subprocess.Popen(
        [args.sing_box, "run", "-c", args.config],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW,
    )
    assigned = assign_to_job(job, proc)
    log(f"sing-box pid={proc.pid}; job object={'ok' if assigned else 'indisponivel'}")
    write_status("starting", "Iniciando túnel...", 0, proc.pid)

    failures = 0
    message = ""
    state = "running"
    ready = False
    ready_deadline = time.time() + 20.0
    last_check = 0.0
    last_proton_check = 0.0
    last_ready_err = ""

    try:
        while True:
            now = time.time()
            if proc.poll() is not None:
                state = "stopped"
                message = f"O sing-box encerrou sozinho (código {proc.returncode}). Fail-open aplicado."
                log(message)
                break
            if stop_path.exists():
                state = "stopped"
                message = "Desligado pelo usuário."
                log(message)
                break
            if args.gui_pid and not pid_alive(args.gui_pid):
                state = "stopped"
                message = "A janela da ferramenta foi fechada. Fail-open aplicado."
                log(message)
                break
            if args.max_minutes and args.max_minutes > 0 and (now - started) >= args.max_minutes * 60:
                state = "stopped"
                message = "Tempo máximo de sessão atingido. Desligamento automático (fail-open)."
                log(message)
                break

            if not ready:
                # Antes de pronto so testa a API local (rapido); a checagem do
                # app Proton do Windows (PowerShell) fica para depois de pronto
                # para nao atrasar a inicializacao.
                try:
                    code, _ = motor.clash_request(args.clash_port, args.clash_secret, "/proxies", timeout=2.0)
                    if code == 200:
                        ready = True
                        log("API de controle do sing-box respondeu; túnel pronto.")
                        write_status("running", "Túnel ativo.", 0, proc.pid)
                    else:
                        last_ready_err = f"HTTP {code}"
                except Exception as e:
                    last_ready_err = str(e)
                if not ready:
                    if proc.poll() is not None:
                        continue
                    if now > ready_deadline:
                        state = "stopped"
                        message = "O túnel não iniciou a tempo. Fail-open aplicado."
                        log(f"{message} (último erro da API de controle: {last_ready_err or 'sem resposta'})")
                        break
                    time.sleep(0.5)
                    continue

            if args.check_proton and now - last_proton_check >= 5.0:
                last_proton_check = now
                if motor.proton_adapter_up():
                    state = "stopped"
                    message = "O app Proton VPN do Windows foi conectado. Desligando a ferramenta (fail-open)."
                    log(message)
                    break

            if now - last_check >= args.interval:
                last_check = now
                ok, delay, err = motor.clash_delay(args.clash_port, args.clash_secret, args.endpoint, args.health_url, 4000)
                if ok:
                    if failures:
                        log(f"Túnel respondeu novamente (delay={delay} ms).")
                    failures = 0
                    write_status("running", f"Túnel ativo (último teste: {delay} ms).", 0, proc.pid)
                else:
                    failures += 1
                    log(f"Falha no teste do túnel ({failures}/{args.failures}): {err}")
                    write_status("running", f"Túnel sem resposta ({failures}/{args.failures}).", failures, proc.pid)
                    if failures >= args.failures:
                        state = "stopped"
                        message = "O túnel parou de responder. Desligando por segurança (fail-open)."
                        log(message)
                        break
            time.sleep(0.5)
    except KeyboardInterrupt:
        state = "stopped"
        message = "Watchdog interrompido. Fail-open aplicado."
        log(message)
    finally:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
        except Exception as e:
            log(f"Erro ao encerrar sing-box: {e}")
        try:
            if job:
                ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(job))
        except Exception:
            pass
        write_status(state, message, failures, 0)
        log(f"Watchdog encerrado: {message}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
