"""Assistente de primeiro uso do Tunelito: WSL2, Ubuntu, CLI do Proton VPN, login e conexão."""
from __future__ import annotations

import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from pathlib import Path

from PIL import Image, ImageDraw, ImageTk

import diagnostico
import i18n
import motor
import preparo

BG = "#F3EEE7"
CARD = "#FFFBF4"
BORDER = "#EFE6DA"
TEXT = "#1F1A17"
TEXT_SOFT = "#5B544C"
TEXT_MUTED = "#8A8378"
ACCENT = "#F5A316"
ACCENT_HOVER = "#E5940C"
GREEN = "#1FA85A"
GREEN_HOVER = "#188C4A"
GREEN_BG = "#E0F8E5"
GREEN_TEXT = "#1E8E4E"
RED = "#EE4442"
RED_HOVER = "#D93A38"
BTN_BG = "#FDFBF7"
BTN_HOVER = "#F4EDE2"
BTN_BORDER = "#DDD5C9"
LOG_BG = "#1E2530"
LOG_TEXT = "#DDE3EC"
LOG_OK = "#B9F0C9"
LOG_WARN = "#F2C879"
LOG_ERR = "#FF9B8A"

APP_TITLE = "Tunelito — Assistente"


def _rounded_image(w: int, h: int, radius: int, fill: str, outline: str | None = None, outline_w: int = 1) -> ImageTk.PhotoImage:
    """Retangulo arredondado suave (superamostragem 4x + LANCZOS), como no app."""
    scale = 4
    W, H = max(1, w * scale), max(1, h * scale)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if outline:
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=radius * scale, fill=fill, outline=outline, width=outline_w * scale)
    else:
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=radius * scale, fill=fill)
    im = im.resize((w, h), Image.LANCZOS)
    return ImageTk.PhotoImage(im)


class RoundButton(tk.Canvas):
    """Botao arredondado no estilo do app (hover, clique e estado desabilitado)."""

    def __init__(self, parent: tk.Misc, text: str, command, primary: bool = False, height: int = 38, radius: int = 12, padx: int = 18) -> None:
        self._bg = str(parent.cget("bg"))
        super().__init__(parent, bg=self._bg, highlightthickness=0, bd=0, width=10, height=height)
        self._command = command
        self._primary = primary
        self._height = height
        self._radius = radius
        self._padx = padx
        self._font = ("Segoe UI", 10, "bold" if primary else "normal")
        self._text = text
        self._state = "normal"
        self._hover = False
        self._pressed = False
        self._img: ImageTk.PhotoImage | None = None
        self._img_id: int | None = None
        self._txt_id: int | None = None
        self._render()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        try:
            self.configure(cursor="hand2")
        except Exception:
            pass

    def _colors(self) -> tuple[str, str]:
        if self._primary:
            if self._state == "disabled":
                return "#D9D2C7", "#FFFFFF"
            if self._pressed:
                return "#D9860A", "#FFFFFF"
            if self._hover:
                return ACCENT_HOVER, "#FFFFFF"
            return ACCENT, "#FFFFFF"
        if self._state == "disabled":
            return BTN_BG, TEXT_MUTED
        if self._pressed:
            return "#EADFCF", TEXT
        if self._hover:
            return BTN_HOVER, TEXT
        return BTN_BG, TEXT

    def _render(self) -> None:
        try:
            f = tkfont.Font(font=self._font)
            tw = f.measure(self._text)
        except Exception:
            tw = len(self._text) * 8
        w = max(40, tw + self._padx * 2)
        h = self._height
        fill, fg = self._colors()
        self._img = _rounded_image(w, h, self._radius, fill, None if self._primary else BTN_BORDER, 1)
        super().configure(width=w, height=h)
        if self._img_id is None:
            self._img_id = self.create_image(0, 0, anchor="nw", image=self._img)
            self._txt_id = self.create_text(w // 2, h // 2, text=self._text, fill=fg, font=self._font)
        else:
            self.itemconfigure(self._img_id, image=self._img)
            self.itemconfigure(self._txt_id, text=self._text, fill=fg)
            self.coords(self._txt_id, w // 2, h // 2)

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = {**cnf, **kw}
            cnf = None
        if cnf is None and kw:
            changed = False
            if "text" in kw:
                self._text = str(kw.pop("text"))
                changed = True
            if "state" in kw:
                self._state = str(kw.pop("state"))
                changed = True
            if "command" in kw:
                self._command = kw.pop("command")
            if changed:
                self._render()
            if kw:
                super().configure(**kw)
            return None
        return super().configure(cnf, **kw)

    config = configure

    def _on_enter(self, _e) -> None:
        if self._state == "normal":
            self._hover = True
            self._render()

    def _on_leave(self, _e) -> None:
        if self._hover or self._pressed:
            self._hover = False
            self._pressed = False
            self._render()

    def _on_press(self, _e) -> None:
        if self._state == "normal":
            self._pressed = True
            self._render()

    def _on_release(self, e) -> None:
        was = self._pressed
        self._pressed = False
        self._render()
        if was and self._state == "normal" and self._command is not None:
            try:
                inside = 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height()
            except Exception:
                inside = True
            if inside:
                self._command()


class Spinner(tk.Canvas):
    """Indicador giratorio (arco) para o passo em andamento nas verificacoes."""

    def __init__(self, parent: tk.Misc, size: int = 16, color: str = ACCENT, width: int = 2, frames: int = 12) -> None:
        bg = str(parent.cget("bg"))
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, width=size, height=size)
        self._size = size
        self._frames: list[ImageTk.PhotoImage] = []
        self._idx = 0
        self._job = None
        self._running = False
        scale = 4
        S = size * scale
        w = width * scale
        box = [w // 2, w // 2, S - w // 2 - 1, S - w // 2 - 1]
        for i in range(frames):
            im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            start = -90 + i * (360 / frames)
            d.arc(box, start=start, end=start + 270, fill=color, width=w)
            self._frames.append(ImageTk.PhotoImage(im.resize((size, size), Image.LANCZOS)))
        self._img_id = self.create_image(0, 0, anchor="nw", image=self._frames[0])

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._tick()

    def stop(self) -> None:
        self._running = False
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None

    def _tick(self) -> None:
        if not self._running:
            return
        self._idx = (self._idx + 1) % len(self._frames)
        try:
            self.itemconfigure(self._img_id, image=self._frames[self._idx])
            self._job = self.after(80, self._tick)
        except Exception:
            self._running = False


class Wizard:
    def __init__(self, parent: tk.Misc | None = None) -> None:
        self.standalone = parent is None
        self.ok = False
        self.prefs = motor.load_prefs()
        lang = str(self.prefs.get("idioma", i18n.DEFAULT_LANG))
        self.i18n = i18n.Translator(lang if lang in i18n.LANG_BY_CODE else i18n.DEFAULT_LANG)
        self.q: queue.Queue = queue.Queue()
        self.reply_q: queue.Queue = queue.Queue()
        self.busy = False
        self.checks: dict[str, bool | None] = {}
        self._check_rows: dict[str, tuple[tk.Label, tk.Label]] = {}
        self._check_spins: dict[str, Spinner] = {}
        self._session: preparo.SigninSession | None = None
        self._signin_email = ""
        self._signin_password = ""
        self._closed = False
        self._after_id = None

        if self.standalone:
            self.win: tk.Misc = tk.Tk()
            self.win.title(APP_TITLE)
        else:
            self.win = tk.Toplevel(parent)
            self.win.title(APP_TITLE)
            try:
                self.win.transient(parent)
            except Exception:
                pass
        self.win.configure(bg=BG)
        self.win.resizable(False, False)
        self._set_icon()
        self._center(780, 760)
        self.win.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build()
        self._show_page("welcome")
        self._after_id = self.win.after(100, self._poll)

    # ---------- janela ----------
    def tr(self, key: str, **kwargs) -> str:
        return self.i18n.t(key, **kwargs)

    def _set_icon(self) -> None:
        ico = motor.RES_DIR / "assets" / "icon.ico"
        try:
            if ico.exists():
                self.win.iconbitmap(default=str(ico))
        except Exception:
            pass

    def _center(self, w: int, h: int) -> None:
        try:
            self.win.update_idletasks()
            sw = self.win.winfo_screenwidth()
            sh = self.win.winfo_screenheight()
            x = max(0, (sw - w) // 2)
            y = max(0, (sh - h) // 2 - 20)
            self.win.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            pass

    def _build(self) -> None:
        self.win.configure(bg=BG)
        header = tk.Frame(self.win, bg=BG)
        header.pack(fill="x", padx=28, pady=(22, 10))
        try:
            icon_path = motor.RES_DIR / "assets" / "icon.png"
            im = Image.open(icon_path).convert("RGBA")
            im.thumbnail((56, 56), Image.LANCZOS)
            self._icon_img = ImageTk.PhotoImage(im)
            tk.Label(header, image=self._icon_img, bg=BG).pack(side="left", padx=(0, 14))
        except Exception:
            pass
        titles = tk.Frame(header, bg=BG)
        titles.pack(side="left", fill="x", expand=True)
        tk.Label(titles, text=self.tr("wiz_title"), bg=BG, fg=TEXT, font=("Segoe UI", 16, "bold"), anchor="w").pack(fill="x")
        tk.Label(titles, text=self.tr("wiz_subtitle"), bg=BG, fg=TEXT_SOFT, font=("Segoe UI", 10), anchor="w", wraplength=600, justify="left").pack(fill="x", pady=(2, 0))

        self.card = tk.Frame(self.win, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        self.card.pack(fill="both", expand=True, padx=28, pady=(4, 12))

        self.pages: dict[str, tk.Frame] = {}
        for name in ("welcome", "setup", "reboot", "done"):
            self.pages[name] = tk.Frame(self.card, bg=CARD)
        self._build_welcome(self.pages["welcome"])
        self._build_setup(self.pages["setup"])
        self._build_reboot(self.pages["reboot"])
        self._build_done(self.pages["done"])

        self.log_text = tk.Text(self.win, height=4, bg=LOG_BG, fg=LOG_TEXT, bd=0, highlightthickness=0, font=("Consolas", 9), wrap="word", state="disabled", padx=10, pady=8)
        self.log_text.pack(fill="x", padx=28, pady=(0, 10))
        self.log_text.tag_configure("ok", foreground=LOG_OK)
        self.log_text.tag_configure("warn", foreground=LOG_WARN)
        self.log_text.tag_configure("err", foreground=LOG_ERR)

    def _build_welcome(self, page: tk.Frame) -> None:
        tk.Label(page, text=self.tr("wiz_welcome_title"), bg=CARD, fg=TEXT, font=("Segoe UI", 15, "bold"), anchor="w").pack(fill="x", padx=28, pady=(26, 8))
        tk.Label(page, text=self.tr("wiz_welcome_body"), bg=CARD, fg=TEXT_SOFT, font=("Segoe UI", 10), anchor="w", justify="left", wraplength=640).pack(fill="x", padx=28)
        row = tk.Frame(page, bg=CARD)
        row.pack(side="bottom", fill="x", padx=28, pady=22)
        self._btn(row, self.tr("wiz_btn_start"), self._start_auto, primary=True).pack(side="right")
        self._btn(row, self.tr("wiz_btn_cancel"), self._on_close).pack(side="right", padx=(0, 10))

    def _build_setup(self, page: tk.Frame) -> None:
        tk.Label(page, text=self.tr("wiz_check_title"), bg=CARD, fg=TEXT, font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x", padx=28, pady=(20, 8))
        checks = tk.Frame(page, bg=CARD)
        checks.pack(fill="x", padx=28)
        for key, label_key in (
            ("wsl", "wiz_check_wsl"),
            ("ubuntu", "wiz_check_ubuntu"),
            ("systemd", "wiz_check_systemd"),
            ("cli", "wiz_check_cli"),
            ("login", "wiz_check_login"),
        ):
            row = tk.Frame(checks, bg=CARD)
            row.pack(fill="x", pady=3)
            dot = tk.Label(row, text="•", bg=CARD, fg=TEXT_MUTED, font=("Segoe UI", 12, "bold"), width=2)
            dot.pack(side="left")
            tk.Label(row, text=self.tr(label_key), bg=CARD, fg=TEXT, font=("Segoe UI", 10), anchor="w").pack(side="left")
            status = tk.Label(row, text=self.tr("wiz_status_checking"), bg=CARD, fg=TEXT_MUTED, font=("Segoe UI", 9), anchor="e")
            status.pack(side="right")
            self._check_rows[key] = (dot, status)
            self._check_spins[key] = Spinner(row, size=16, color=ACCENT, width=2)

        self.progress_label = tk.Label(page, text="", bg=CARD, fg=TEXT_SOFT, font=("Segoe UI", 10), anchor="w", justify="left", wraplength=640)
        self.progress_label.pack(fill="x", padx=28, pady=(12, 4))

        self.signin_frame = tk.Frame(page, bg="#FAF1E2", highlightbackground="#EADFCB", highlightthickness=1)
        self._build_signin(self.signin_frame)

        self.verify_frame = tk.Frame(page, bg="#FAF1E2", highlightbackground="#EADFCB", highlightthickness=1)
        self.verify_label = tk.Label(self.verify_frame, text="", bg="#FAF1E2", fg=TEXT_SOFT, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=600)
        self.verify_label.pack(fill="x", padx=14, pady=(10, 6))
        vrow = tk.Frame(self.verify_frame, bg="#FAF1E2")
        vrow.pack(fill="x", padx=14, pady=(0, 10))
        self._btn(vrow, self.tr("wiz_signin_open_browser"), self._open_verify_url).pack(side="left")
        self._btn(vrow, self.tr("wiz_signin_verified"), self._confirm_verify, primary=True).pack(side="left", padx=(8, 0))
        self._verify_url = ""

        row = tk.Frame(page, bg=CARD)
        row.pack(side="bottom", fill="x", padx=28, pady=18)
        self.action_btn = self._btn(row, self.tr("wiz_action_all"), self._start_auto, primary=True)
        self.action_btn.pack(side="right")
        self._btn(row, self.tr("wiz_btn_check_again"), self._recheck).pack(side="right", padx=(0, 10))
        self._btn(row, self.tr("wiz_btn_cancel"), self._on_close).pack(side="left")

    def _build_signin(self, frame: tk.Frame) -> None:
        tk.Label(frame, text=self.tr("wiz_signin_title"), bg="#FAF1E2", fg=TEXT, font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x", padx=14, pady=(10, 2))
        tk.Label(frame, text=self.tr("wiz_signin_body"), bg="#FAF1E2", fg=TEXT_SOFT, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=600).pack(fill="x", padx=14, pady=(0, 8))
        form = tk.Frame(frame, bg="#FAF1E2")
        form.pack(fill="x", padx=14, pady=(0, 10))
        self.signin_form = form
        tk.Label(form, text=self.tr("wiz_signin_email"), bg="#FAF1E2", fg=TEXT_SOFT, font=("Segoe UI", 9), anchor="w").grid(row=0, column=0, sticky="w", pady=2)
        self.email_entry = tk.Entry(form, width=34, font=("Segoe UI", 10), bg="#FFFFFF", fg=TEXT, relief="solid", bd=1)
        self.email_entry.grid(row=0, column=1, sticky="w", padx=(10, 0), pady=2)
        tk.Label(form, text=self.tr("wiz_signin_password"), bg="#FAF1E2", fg=TEXT_SOFT, font=("Segoe UI", 9), anchor="w").grid(row=1, column=0, sticky="w", pady=2)
        self.pass_entry = tk.Entry(form, width=34, show="•", font=("Segoe UI", 10), bg="#FFFFFF", fg=TEXT, relief="solid", bd=1)
        self.pass_entry.grid(row=1, column=1, sticky="w", padx=(10, 0), pady=2)
        self.totp_label = tk.Label(form, text=self.tr("wiz_signin_totp"), bg="#FAF1E2", fg=TEXT_SOFT, font=("Segoe UI", 9), anchor="w")
        self.totp_entry = tk.Entry(form, width=20, font=("Segoe UI", 10), bg="#FFFFFF", fg=TEXT, relief="solid", bd=1)
        self.signin_msg = tk.Label(frame, text="", bg="#FAF1E2", fg=RED, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=600)
        self.signin_msg.pack(fill="x", padx=14, pady=(0, 4))
        srow = tk.Frame(frame, bg="#FAF1E2")
        srow.pack(fill="x", padx=14, pady=(0, 10))
        self.signin_row = srow
        self.signin_btn = self._btn(srow, self.tr("wiz_signin_btn"), self._submit_signin, primary=True)
        self.signin_btn.pack(side="left")
        self.totp_btn = self._btn(srow, self.tr("wiz_signin_btn"), self._submit_totp, primary=True)
        self.pass_entry.bind("<Return>", lambda e: self._submit_signin())
        self.email_entry.bind("<Return>", lambda e: self.pass_entry.focus_set())
        self.totp_entry.bind("<Return>", lambda e: self._submit_totp())

    def _build_reboot(self, page: tk.Frame) -> None:
        tk.Label(page, text=self.tr("wiz_reboot_title"), bg=CARD, fg=TEXT, font=("Segoe UI", 15, "bold"), anchor="w").pack(fill="x", padx=28, pady=(26, 8))
        tk.Label(page, text=self.tr("wiz_reboot_body"), bg=CARD, fg=TEXT_SOFT, font=("Segoe UI", 10), anchor="w", justify="left", wraplength=640).pack(fill="x", padx=28)
        row = tk.Frame(page, bg=CARD)
        row.pack(side="bottom", fill="x", padx=28, pady=22)
        self._btn(row, self.tr("wiz_reboot_btn"), self._reboot_now, primary=True).pack(side="right")
        self._btn(row, self.tr("wiz_reboot_later"), self._on_close).pack(side="right", padx=(0, 10))

    def _build_done(self, page: tk.Frame) -> None:
        tk.Label(page, text=self.tr("wiz_done_title"), bg=CARD, fg=GREEN_TEXT, font=("Segoe UI", 15, "bold"), anchor="w").pack(fill="x", padx=28, pady=(26, 8))
        tk.Label(page, text=self.tr("wiz_done_body"), bg=CARD, fg=TEXT_SOFT, font=("Segoe UI", 10), anchor="w", justify="left", wraplength=640).pack(fill="x", padx=28)
        row = tk.Frame(page, bg=CARD)
        row.pack(side="bottom", fill="x", padx=28, pady=22)
        self._btn(row, self.tr("wiz_btn_finish"), self._finish, primary=True).pack(side="right")

    def _btn(self, parent: tk.Misc, text: str, cmd, primary: bool = False) -> RoundButton:
        return RoundButton(parent, text, cmd, primary=primary)

    def _show_page(self, name: str) -> None:
        for key, page in self.pages.items():
            if key == name:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()
        self.page = name

    # ---------- log ----------
    def _log(self, text: str, kind: str = "normal") -> None:
        try:
            self.log_text.configure(state="normal")
            stamp = time.strftime("%H:%M:%S")
            self.log_text.insert("end", f"[{stamp}] {text}\n", kind)
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        except Exception:
            pass

    def _post(self, kind: str, payload=None) -> None:
        self.q.put((kind, payload))

    def _poll(self) -> None:
        if self._closed:
            return
        try:
            while True:
                kind, payload = self.q.get_nowait()
                self._handle(kind, payload)
        except queue.Empty:
            pass
        try:
            self._after_id = self.win.after(100, self._poll)
        except Exception:
            pass

    # ---------- ações ----------
    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        try:
            self.action_btn.configure(state="disabled" if busy else "normal")
            self.signin_btn.configure(state="disabled" if busy else "normal")
            self.totp_btn.configure(state="disabled" if busy else "normal")
        except Exception:
            pass
        if not busy:
            for key, spin in self._check_spins.items():
                try:
                    spin.stop()
                    spin.pack_forget()
                    row = self._check_rows.get(key)
                    if row is not None:
                        row[1].pack(side="right")
                except Exception:
                    pass

    def _progress(self, text: str) -> None:
        self._post("progress", text)

    def _start_auto(self) -> None:
        if self.busy:
            return
        self._show_page("setup")
        self.signin_frame.pack_forget()
        self.verify_frame.pack_forget()
        self.action_btn.configure(text=self.tr("wiz_action_all"))
        self._set_busy(True)
        self.progress_label.configure(text=self.tr("wiz_status_working"))
        threading.Thread(target=self._auto_worker, daemon=True).start()

    def _auto_worker(self) -> None:
        try:
            self._post("checks_update", self._run_checks())
            if not preparo.wsl_installed():
                status, out = preparo.install_wsl(self._progress)
                if status == "reboot":
                    self._post("reboot", out)
                    return
                if status != "ok":
                    self._post("error", out or "wsl")
                    return
                self._post("checks_update", self._run_checks())
            if not preparo.distro_exists():
                status, out = preparo.install_ubuntu(self._progress)
                if status == "reboot":
                    self._post("reboot", out)
                    return
                if status != "ok":
                    self._post("error", out or "ubuntu")
                    return
                self._post("checks_update", self._run_checks())
            preparo.ensure_linux_user(self._progress)
            if not preparo.systemd_active() or not preparo.cli_installed():
                preparo.run_setup(self._progress)
            self._post("checks_update", self._run_checks())
            if not preparo.logged_in():
                self._post("need_signin", None)
                return
            self._connect_worker()
        except preparo.PrepError as e:
            threading.Thread(
                target=diagnostico.snapshot,
                args=(f"assistente: falha no preparo ({e.code}): {e.message}",),
                daemon=True,
            ).start()
            self._post("error", e.message)
        except Exception as e:
            diagnostico.log_exc(f"assistente: erro inesperado no preparo: {e}")
            threading.Thread(
                target=diagnostico.snapshot,
                args=(f"assistente: erro inesperado no preparo: {e}",),
                daemon=True,
            ).start()
            self._post("error", str(e))

    def _run_checks(self) -> dict:
        wsl_ok = preparo.wsl_installed()
        ubuntu_ok = wsl_ok and preparo.distro_exists()
        systemd_ok = ubuntu_ok and preparo.systemd_active()
        cli_ok = ubuntu_ok and preparo.cli_installed()
        login_ok = cli_ok and preparo.logged_in()
        return {"wsl": wsl_ok, "ubuntu": ubuntu_ok, "systemd": systemd_ok, "cli": cli_ok, "login": login_ok}

    def _connect_worker(self) -> None:
        try:
            self._progress(self.tr("wiz_connecting"))
            preparo.ensure_windows_proton_off(self._progress)
            preparo._connect_proton(self._progress)
            host = motor.WSL_SOCKS_HOST
            port = motor.WSL_SOCKS_PORT
            try:
                preparo.ensure_proxy(self._progress, host, port)
            except preparo.PrepError:
                preparo._restart_proxy()
                time.sleep(2.0)
                preparo.ensure_proxy(self._progress, host, port)
            self._post("done", None)
        except preparo.PrepError as e:
            if e.code != "connect":
                threading.Thread(
                    target=diagnostico.snapshot,
                    args=(f"assistente: falha na conexao ({e.code}): {e.message}",),
                    daemon=True,
                ).start()
            self._post("error", e.message)
        except Exception as e:
            diagnostico.log_exc(f"assistente: erro inesperado na conexao: {e}")
            threading.Thread(
                target=diagnostico.snapshot,
                args=(f"assistente: erro inesperado na conexao: {e}",),
                daemon=True,
            ).start()
            self._post("error", str(e))

    def _recheck(self) -> None:
        if self.busy:
            return
        self._show_page("setup")
        self._set_busy(True)
        self.progress_label.configure(text=self.tr("wiz_status_checking"))
        threading.Thread(target=self._check_worker, daemon=True).start()

    def _check_worker(self) -> None:
        try:
            self._post("checks", self._run_checks())
        except Exception as e:
            self._post("error", str(e))

    def _submit_signin(self) -> None:
        if self.busy:
            return
        email = self.email_entry.get().strip()
        password = self.pass_entry.get()
        if not email or not password:
            self.signin_msg.configure(text=self.tr("wiz_signin_bad"))
            return
        self._signin_email = email
        self._signin_password = password
        self.signin_msg.configure(text="")
        self._set_busy(True)
        self.signin_btn.configure(state="disabled")
        self.progress_label.configure(text=self.tr("wiz_signin_waiting"))
        threading.Thread(target=self._signin_worker, args=(email, password), daemon=True).start()

    def _signin_worker(self, email: str, password: str) -> None:
        session = preparo.SigninSession(email)
        self._session = session
        try:
            session.start()
            while True:
                ev = session.read_event()
                if ev is None:
                    self._post("signin_error", "login_falhou")
                    return
                kind = ev.get("event")
                if kind == "password_required":
                    session.send(password)
                elif kind == "totp_required":
                    self._post("signin_totp", ev)
                    code = self.reply_q.get()
                    session.send(code)
                elif kind == "verification_required":
                    self._post("signin_verify", ev.get("url", ""))
                    self.reply_q.get()
                    session.send("")
                elif kind == "success":
                    self._post("signin_ok", ev.get("account", ""))
                    return
                elif kind == "error":
                    self._post("signin_error", ev.get("message", ""))
                    return
        except Exception as e:
            self._post("signin_error", str(e))
        finally:
            session.close()
            self._session = None

    def _show_signin_btn(self) -> None:
        """Linha de botoes do login no estado inicial: so o botao Entrar do formulario."""
        try:
            self.totp_btn.pack_forget()
            self.totp_label.grid_remove()
            self.totp_entry.grid_remove()
            self.signin_btn.pack_forget()
            self.signin_btn.pack(side="left")
        except Exception:
            pass

    def _show_totp_btn(self) -> None:
        """Troca o botao Entrar do formulario pelo botao que envia o codigo 2FA."""
        try:
            self.signin_btn.pack_forget()
            self.totp_btn.pack_forget()
            self.totp_btn.pack(side="left")
        except Exception:
            pass

    def _submit_totp(self) -> None:
        code = self.totp_entry.get().strip()
        if not code:
            self.signin_msg.configure(text=self.tr("wiz_signin_2fa_empty"))
            self.totp_entry.focus_set()
            return
        self.signin_msg.configure(text="")
        self.totp_label.grid_remove()
        self.totp_entry.grid_remove()
        self.totp_btn.pack_forget()
        self.totp_btn.configure(state="disabled")
        self.reply_q.put(code)

    def _open_verify_url(self) -> None:
        if self._verify_url:
            try:
                webbrowser.open(self._verify_url)
            except Exception:
                pass

    def _confirm_verify(self) -> None:
        self.verify_frame.pack_forget()
        self.reply_q.put("")

    def _reboot_now(self) -> None:
        try:
            subprocess.Popen(["shutdown", "/r", "/t", "5"], creationflags=motor.CREATE_NO_WINDOW)
        except Exception:
            pass
        self._on_close()

    def _finish(self) -> None:
        self.ok = True
        self._close_window()

    def _on_close(self) -> None:
        self.ok = False
        self._close_window()

    def _close_window(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._session is not None:
            self._session.close()
        try:
            if self._after_id is not None:
                self.win.after_cancel(self._after_id)
        except Exception:
            pass
        try:
            if not self.standalone:
                try:
                    self.win.grab_release()
                except Exception:
                    pass
            self.win.destroy()
        except Exception:
            pass

    # ---------- eventos da thread ----------
    def _handle(self, kind: str, payload) -> None:
        if kind == "progress":
            text = self.i18n.t("wiz_progress_prefix", text=str(payload))
            self.progress_label.configure(text=text)
            self._log(str(payload))
        elif kind in ("checks", "checks_update"):
            self.checks = payload or {}
            all_ok = True
            in_progress = None
            if kind == "checks_update" and self.busy:
                for key in ("wsl", "ubuntu", "systemd", "cli", "login"):
                    if not self.checks.get(key):
                        in_progress = key
                        break
            for key, (dot, status) in self._check_rows.items():
                ok = bool(self.checks.get(key))
                spin = self._check_spins.get(key)
                if ok:
                    dot.configure(text="✓", fg=GREEN_TEXT)
                    status.configure(text=self.tr("wiz_status_ok"), fg=GREEN_TEXT)
                    if spin is not None:
                        spin.stop()
                        spin.pack_forget()
                    status.pack(side="right")
                elif key == in_progress:
                    all_ok = False
                    dot.configure(text="•", fg=ACCENT)
                    status.pack_forget()
                    if spin is not None:
                        spin.pack(side="right")
                        spin.start()
                else:
                    all_ok = False
                    dot.configure(text="•", fg=ACCENT)
                    status.configure(text=self.tr("wiz_status_missing"), fg=ACCENT_HOVER)
                    if spin is not None:
                        spin.stop()
                        spin.pack_forget()
                    status.pack(side="right")
            if kind == "checks":
                self._set_busy(False)
                if all_ok:
                    self._show_page("done")
                else:
                    self.progress_label.configure(text=self.tr("wiz_action_hint"))
        elif kind == "need_signin":
            self._set_busy(False)
            self._show_signin_btn()
            self.signin_msg.configure(text="")
            self.action_btn.configure(text=self.tr("wiz_action_all"))
            self.progress_label.configure(text=self.tr("wiz_signin_hint"))
            self.signin_frame.pack(fill="x", padx=28, pady=(8, 4), before=self.action_btn.master)
            self.email_entry.focus_set()
        elif kind == "signin_totp":
            retry = bool(isinstance(payload, dict) and payload.get("retry"))
            self.progress_label.configure(text=self.tr("wiz_signin_2fa"))
            self.totp_label.grid(row=2, column=0, sticky="w", pady=2)
            self.totp_entry.grid(row=2, column=1, sticky="w", padx=(10, 0), pady=2)
            self.totp_entry.delete(0, "end")
            self._show_totp_btn()
            self.totp_btn.configure(state="normal")
            self.signin_msg.configure(text=self.tr("wiz_signin_2fa_bad") if retry else "")
            self.totp_entry.focus_set()
        elif kind == "signin_verify":
            self._verify_url = str(payload or "")
            self.progress_label.configure(text=self.tr("wiz_signin_verify"))
            self.verify_label.configure(text=self._verify_url or self.tr("wiz_signin_verify"))
            self.verify_frame.pack(fill="x", padx=28, pady=(8, 4), before=self.action_btn.master)
        elif kind == "signin_ok":
            self._log(self.tr("wiz_signin_ok"), "ok")
            self.signin_frame.pack_forget()
            self.verify_frame.pack_forget()
            self._set_busy(True)
            self.progress_label.configure(text=self.tr("wiz_connecting"))
            threading.Thread(target=self._connect_worker, daemon=True).start()
        elif kind == "signin_error":
            self._set_busy(False)
            self._show_signin_btn()
            msg = str(payload or "")
            if msg == "authentication_failed":
                text = self.tr("wiz_signin_bad")
            elif msg == "invalid_2fa":
                text = self.tr("wiz_signin_2fa_bad")
            else:
                text = self.tr("wiz_error_body", detail=msg[:300])
            self.signin_msg.configure(text=text)
            self.progress_label.configure(text="")
            self._log(text, "err")
        elif kind == "done":
            self._set_busy(False)
            self._show_page("done")
        elif kind == "reboot":
            self._set_busy(False)
            self._show_page("reboot")
        elif kind == "error":
            self._set_busy(False)
            self.action_btn.configure(text=self.tr("wiz_btn_retry"))
            text = self.tr("wiz_error_body", detail=str(payload or "")[:400])
            self.progress_label.configure(text=text)
            self._log(text, "err")

    # ---------- execução ----------
    def run(self) -> bool:
        if self.standalone:
            self.win.mainloop()
        else:
            try:
                self.win.grab_set()
            except Exception:
                pass
            self.win.wait_window()
        return self.ok


def run_standalone() -> bool:
    w = Wizard(None)
    return w.run()


def run_modal(parent: tk.Misc) -> bool:
    w = Wizard(parent)
    return w.run()


if __name__ == "__main__":
    sys.exit(0 if run_standalone() else 1)
