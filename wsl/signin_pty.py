#!/usr/bin/env python3
"""Conduz `protonvpn signin <email> --totp` num pseudo-terminal e conversa por
linhas JSON com o assistente do Tunelito (stdin/stdout).

Eventos enviados ao assistente:
  {"event": "password_required"}
  {"event": "totp_required"}
  {"event": "verification_required", "url": "..."}
  {"event": "success", "account": "..."}
  {"event": "error", "message": "..."}
Respostas do assistente (uma linha JSON por vez):
  {"value": "..."}
"""
import fcntl
import json
import os
import pty
import re
import select
import subprocess
import sys
import termios
import time

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\r")


def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def read_value():
    line = sys.stdin.readline()
    if not line:
        return ""
    try:
        data = json.loads(line)
        return str(data.get("value", ""))
    except Exception:
        return line.rstrip("\n")


def clean(text):
    return ANSI_RE.sub("", text)


def main():
    if len(sys.argv) < 2:
        emit({"event": "error", "message": "email ausente"})
        return 2
    email = sys.argv[1]
    env = dict(os.environ)
    env["PROTON_LOADER_OVERRIDES"] = "keyring=json"
    # Sem isso o gnome-keyring abre os dialogos "Choose password for new
    # keyring"/"Unlock Keyring" durante o login e a conexao no WSL.
    env["PYTHON_KEYRING_BACKEND"] = "keyring.backends.null.Keyring"
    master, slave = pty.openpty()

    def _preexec():
        os.setsid()
        try:
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)
        except Exception:
            pass

    proc = subprocess.Popen(
        ["protonvpn", "signin", email, "--totp"],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        env=env,
        close_fds=True,
        preexec_fn=_preexec,
    )
    os.close(slave)
    buf = ""
    sent_password = False
    sent_totp = False
    sent_verify = False
    deadline = time.time() + 180
    try:
        while True:
            if time.time() > deadline:
                emit({"event": "error", "message": "tempo esgotado no login"})
                return 1
            r, _, _ = select.select([master], [], [], 0.4)
            if r:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    chunk = b""
                if not chunk:
                    break
                buf += clean(chunk.decode("utf-8", "replace"))
                low = buf.lower()
                if not sent_password and ("password" in low or "senha" in low):
                    sent_password = True
                    emit({"event": "password_required"})
                    value = read_value()
                    os.write(master, (value + "\n").encode("utf-8"))
                    buf = ""
                    continue
                if "2fa token" in low or "two-factor" in low and "code" in low:
                    if not sent_totp:
                        sent_totp = True
                        emit({"event": "totp_required"})
                        value = read_value()
                        os.write(master, (value + "\n").encode("utf-8"))
                        buf = ""
                        continue
                if "complete the verification in your browser" in low:
                    m = re.search(r"https?://\S+", buf)
                    url = m.group(0) if m else ""
                    if not sent_verify:
                        sent_verify = True
                        emit({"event": "verification_required", "url": url})
                        read_value()
                        os.write(master, b"\n")
                        buf = ""
                        continue
                if "successfully signed in" in low:
                    m = re.search(r"Successfully signed in as '([^']*)'", buf)
                    emit({"event": "success", "account": m.group(1) if m else ""})
                    return 0
                if "authentication failed" in low:
                    emit({"event": "error", "message": "authentication_failed"})
                    return 1
                if "invalid two-factor" in low or "invalid 2fa" in low:
                    emit({"event": "error", "message": "invalid_2fa"})
                    return 1
                if "error:" in low and len(buf) > 400:
                    buf = buf[-400:]
            if proc.poll() is not None and not r:
                break
        tail = clean(buf).strip()
        low = tail.lower()
        if "successfully signed in" in low:
            m = re.search(r"Successfully signed in as '([^']*)'", tail)
            emit({"event": "success", "account": m.group(1) if m else ""})
            return 0
        if "authentication failed" in low:
            emit({"event": "error", "message": "authentication_failed"})
            return 1
        emit({"event": "error", "message": tail[-400:] or "login_falhou"})
        return 1
    finally:
        try:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            os.close(master)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
