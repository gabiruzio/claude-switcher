"""Contas do Claude desktop: uma pasta de dados por conta.

Nada aqui lê, copia ou guarda senha, cookie ou token. Quem faz o login é o próprio
Claude, dentro da pasta de cada conta; trocar de conta é fechar um e abrir o outro.
"""
import ctypes
import json
import os
import subprocess
import sys
import time
import uuid
from ctypes import wintypes
from dataclasses import asdict, dataclass
from pathlib import Path

import psutil

import sessions

# Fora de AppData de propósito: o que um app da Store cria lá dentro vai para uma cópia privada.
ROOT = Path(os.environ.get("CLAUDE_SWITCHER_HOME") or Path.home() / ".claude-switcher")
LAUNCHER = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "WindowsApps" / "claude-desktop.exe"
MAIN_ID = "main"
MAIN_FOLDER = Path(os.environ["LOCALAPPDATA"]) / "Claude-Data" / "claude_pzs8sxrjxfjjc"
LAST = ROOT / "last.json"
LINK_PROGID = "ClaudeSwitcher.Link"  # registrado pelo install.ps1
DIR_FLAG = "--user-data-dir="


class SwitchError(Exception):
    pass


@dataclass
class Account:
    id: str
    name: str
    email: str = ""

    @property
    def is_main(self):
        return self.id == MAIN_ID

    @property
    def folder(self):
        """Pasta de dados da conta; None é a instalação normal do Claude."""
        return None if self.is_main else ROOT / "profiles" / self.id

    @property
    def login_id(self):
        """Identificador (não é segredo) do último login feito nesta pasta, ou vazio."""
        try:
            config = json.loads(((self.folder or MAIN_FOLDER) / "config.json").read_text("utf-8"))
        except (OSError, ValueError):
            return ""
        return config.get("lastKnownAccountUuid") or ""


class Store:
    def __init__(self):
        self.path = ROOT / "accounts.json"
        self.accounts = []
        self.load()

    def load(self):
        if self.path.exists():
            # Arquivo estragado estoura aqui: melhor que recomeçar vazio e gravar por cima.
            self.accounts = [Account(**a) for a in json.loads(self.path.read_text("utf-8"))]
        if not any(a.is_main for a in self.accounts):
            self.accounts.insert(0, Account(MAIN_ID, "Main account"))

    def save(self):
        ROOT.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps([asdict(a) for a in self.accounts], indent=2, ensure_ascii=False), "utf-8")
        temp.replace(self.path)

    def add(self, name, email):
        if email.strip() and any(a.email.lower() == email.strip().lower() for a in self.accounts):
            raise SwitchError("That email is already on the list.")
        account = Account(uuid.uuid4().hex[:12], name.strip() or email.strip(), email.strip())
        self.accounts.append(account)
        self.save()
        return account

    def remove(self, account):
        """Só tira da lista. A pasta, com o login e as conversas, continua no disco."""
        if account.is_main:
            raise SwitchError("The main account cannot be removed.")
        self.accounts.remove(account)
        self.save()


def _key(path):
    return os.path.normcase(os.path.abspath(path)) if path else ""


def folder_key(account):
    return _key(account.folder)


def running():
    """{pasta normalizada: processo principal}; a instalação normal tem chave vazia."""
    found = {}
    for proc in psutil.process_iter(["name"]):
        if (proc.info["name"] or "").lower() != "claude.exe":
            continue
        try:
            # O Claude Code também se chama claude.exe, mas roda de outra pasta.
            if "\\windowsapps\\claude_" not in proc.exe().lower():
                continue
            args = proc.cmdline()[1:]
        except psutil.Error:
            continue
        if any(a.startswith("--type=") for a in args):
            continue
        folder = next((a[len(DIR_FLAG):] for a in args if a.startswith(DIR_FLAG)), "")
        found[_key(folder)] = proc
    return found


class _UniqueProcess(ctypes.Structure):
    _fields_ = [("pid", wintypes.DWORD), ("start", wintypes.FILETIME)]


def _ask_to_quit(proc):
    """Pede para sair pelo Restart Manager do Windows, como faz um instalador.

    Fechar a janela não serve: o Claude só se esconde na bandeja.
    """
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, proc.pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return
    start, *rest = (wintypes.FILETIME() for _ in range(4))
    ok = kernel.GetProcessTimes(handle, ctypes.byref(start), *(ctypes.byref(t) for t in rest))
    kernel.CloseHandle(handle)
    if not ok:
        return

    rm = ctypes.WinDLL("rstrtmgr")
    session = wintypes.DWORD()
    if rm.RmStartSession(ctypes.byref(session), 0, ctypes.create_unicode_buffer(33)):
        return
    try:
        target = _UniqueProcess(proc.pid, start)
        if rm.RmRegisterResources(session, 0, None, 1, ctypes.byref(target), 0, None) == 0:
            rm.RmShutdown(session, 0, None)  # 0 = nunca força
    finally:
        rm.RmEndSession(session)


def _kill(proc):
    """Encerra o Claude e o que ele abriu, menos o próprio Switcher, se tiver saído dele."""
    me = psutil.Process()
    spared = {me.pid, *(p.pid for p in me.parents())} - {proc.pid}
    for p in [proc, *proc.children(recursive=True)]:
        if p.pid in spared:
            continue
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass


def close(proc, patience=12, report=lambda text: None):
    """Pede para o Claude sair; se ele não sair no prazo, encerra."""
    try:
        _ask_to_quit(proc)
        try:
            proc.wait(patience)
        except psutil.TimeoutExpired:
            report("Claude is taking too long, closing it now...")
            _kill(proc)
            proc.wait(10)
    except psutil.NoSuchProcess:
        pass
    except psutil.TimeoutExpired:
        raise SwitchError("Claude did not close. Quit it from the tray icon and try again.") from None
    except psutil.AccessDenied:
        raise SwitchError("Windows did not allow closing Claude.") from None


def launch(account, link=None):
    if not LAUNCHER.exists() and not os.path.lexists(LAUNCHER):
        raise SwitchError("Claude desktop was not found (claude-desktop.exe).")
    command = [str(LAUNCHER)]
    if account.folder:
        account.folder.mkdir(parents=True, exist_ok=True)
        command.append(f"{DIR_FLAG}{account.folder}")
    if link:
        command += ["--", link]
    if getattr(sys, "frozen", False):
        # O .exe aponta a busca de DLL para a própria pasta, e o Claude herdaria isso.
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    subprocess.Popen(command, close_fds=True, cwd=str(Path.home()))


def remember(account):
    ROOT.mkdir(parents=True, exist_ok=True)
    LAST.write_text(json.dumps(account.id), "utf-8")


def link_target(accounts, open_keys):
    """Conta que recebe um link claude://: a última aberta por aqui; se fechou, a que estiver aberta."""
    try:
        last_id = json.loads(LAST.read_text("utf-8"))
    except (OSError, ValueError):
        last_id = MAIN_ID
    last = next((a for a in accounts if a.id == last_id), accounts[0])
    if folder_key(last) in open_keys:
        return last
    return next((a for a in accounts if folder_key(a) in open_keys), last)


def deliver(link):
    """Repassa um link claude:// (como a volta do login do Google) sem guardar nem registrar.

    O link vem do navegador, então só passa se for um claude:// inteiro e sem espaço, aspas ou controle.
    """
    if not link.lower().startswith("claude://") or any(c in '"\\' or c.isspace() or not c.isprintable() for c in link):
        raise SwitchError("This is not a valid Claude link.")
    launch(link_target(Store().accounts, running()), link)


def handles_links():
    """O Windows está mandando os links claude:// para o Switcher?"""
    size = wintypes.DWORD(260)
    progid = ctypes.create_unicode_buffer(size.value)
    failed = ctypes.windll.shlwapi.AssocQueryStringW(0, 20, "claude", None, progid, ctypes.byref(size))  # PROGID
    return not failed and progid.value == LINK_PROGID


def open_link_settings():
    os.startfile("ms-settings:defaultapps?registeredAppUser=Claude%20Switcher")


def share_sessions(account, accounts):
    """Traz para esta conta as sessões do Code das outras. Só com todas fechadas."""
    target = sessions.folder_of(account.folder or MAIN_FOLDER)
    if target is None:
        return 0
    others = (sessions.folder_of(a.folder or MAIN_FOLDER) for a in accounts if a.id != account.id)
    return sessions.bring(target, [o for o in others if o], ROOT / "backup" / account.id)


def switch(account, accounts, report=lambda text: None):
    """Fecha todas as contas, leva as sessões para esta e abre."""
    mine = folder_key(account)
    for proc in running().values():
        report("Closing the current account...")
        close(proc, report=report)
    if running():
        raise SwitchError("Claude opened again by itself. Try once more.")
    report("Bringing your Code sessions...")
    share_sessions(account, accounts)
    report(f"Opening {account.name}...")
    remember(account)
    launch(account)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if mine in running():
            return
        time.sleep(0.4)
    raise SwitchError("Claude was started but did not open.")
