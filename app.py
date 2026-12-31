"""Janela do Claude Switcher."""
import ctypes
import sys
import threading
import time
from pathlib import Path

import imgui_bundle
from imgui_bundle import ImVec2, ImVec4, hello_imgui, imgui

import core

GREEN = ImVec4(0.45, 0.80, 0.50, 1)
AMBER = ImVec4(0.95, 0.72, 0.35, 1)
RED = ImVec4(0.95, 0.45, 0.40, 1)
GRAY = ImVec4(0.60, 0.60, 0.60, 1)
TITLE = "Claude Switcher"


class App:
    def __init__(self):
        self.store = core.Store()
        self.open_keys = set()
        self.logins = {}
        self.links_ok = True
        self.signing = None       # conta que está fazendo o primeiro login
        self.busy = False
        self.message, self.color = "", GRAY
        self.name = self.email = ""
        self.pending = None       # conta esperando confirmação de troca
        self.removing = None
        self.popup = None
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        while True:
            try:
                self.open_keys = set(core.running())
                self.logins = {a.id: a.login_id for a in list(self.store.accounts)}
                self.links_ok = core.handles_links()
                self.check_signing()
            except Exception as error:
                self.say(f"Could not check Claude: {error}", RED)
            time.sleep(1)

    def twin(self, account):
        """Outra conta da lista com o mesmo login, sinal de que se entrou na conta errada."""
        login = self.logins.get(account.id)
        return login and next((a for a in self.store.accounts if a is not account and self.logins.get(a.id) == login), None)

    def connected(self, account):
        return account.is_main or bool(self.logins.get(account.id))

    def guide_sign_in(self, account):
        self.signing = account
        who = account.email or "the right account"
        self.say(f"In Claude, click Continue with Google. Your browser opens: choose {who}.", AMBER)

    def check_signing(self):
        account = self.signing
        if not account or not self.logins.get(account.id):
            return
        self.signing = None
        twin = self.twin(account)
        if twin:
            self.say(f"{account.name} signed in with the same login as {twin.name}. "
                     "Sign out in Claude and pick another Google account.", RED)
        else:
            self.say(f"{account.name} is signed in. Click Reload to bring your Code sessions.", GREEN)

    def say(self, text, color=GRAY):
        self.message, self.color = text, color

    def start_switch(self, account):
        self.busy = True

        def work():
            try:
                core.switch(account, list(self.store.accounts), self.say)
                if account.is_main or account.login_id:
                    self.say(f"{account.name} is open.", GREEN)
                else:
                    self.guide_sign_in(account)
            except Exception as error:
                self.say(str(error), RED)
            finally:
                self.busy = False

        threading.Thread(target=work, daemon=True).start()

    def request_switch(self, account):
        if core.folder_key(account) in self.open_keys:
            try:
                core.launch(account)  # já aberta: só traz a janela
                if not self.connected(account):
                    self.guide_sign_in(account)
            except (OSError, core.SwitchError) as error:
                self.say(str(error), RED)
        elif self.open_keys:
            self.pending, self.popup = account, "Switch account"
        else:
            self.start_switch(account)

    def table(self):
        flags = imgui.TableFlags_.borders_inner_h | imgui.TableFlags_.pad_outer_x
        flags |= imgui.TableFlags_.scroll_y
        # A lista rola sozinha; o formulário e a mensagem ficam sempre à vista.
        below = hello_imgui.em_size(9.5 + 2.2 * (not self.links_ok))
        height = max(imgui.get_content_region_avail().y - below, hello_imgui.em_size(7))
        if not imgui.begin_table("accounts", 4, flags, ImVec2(0, height)):
            return
        stretch, fixed = imgui.TableColumnFlags_.width_stretch, imgui.TableColumnFlags_.width_fixed
        imgui.table_setup_column("Account", stretch, 1.0)
        imgui.table_setup_column("Email", stretch, 1.5)
        imgui.table_setup_column("Status", fixed, hello_imgui.em_size(9))
        imgui.table_setup_column("", fixed, hello_imgui.em_size(18))
        imgui.table_setup_scroll_freeze(0, 1)
        imgui.table_headers_row()
        for account in list(self.store.accounts):
            imgui.push_id(account.id)
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.align_text_to_frame_padding()
            imgui.text_unformatted(account.name)
            imgui.table_next_column()
            imgui.text_unformatted(account.email or "-")
            imgui.table_next_column()
            is_open = core.folder_key(account) in self.open_keys
            if self.twin(account) and not account.is_main:
                imgui.text_colored(RED, "Repeated login")
                imgui.set_item_tooltip(f"Same login as {self.twin(account).name}")
            elif is_open:
                imgui.text_colored(GREEN, "Open now")
            elif self.connected(account):
                imgui.text_colored(GRAY, "Ready")
            else:
                imgui.text_colored(AMBER, "Needs sign-in")
            imgui.table_next_column()
            imgui.begin_disabled(self.busy)
            if imgui.button("Sign in" if not self.connected(account) else "Show" if is_open else "Switch"):
                self.request_switch(account)
            if is_open and self.connected(account):
                imgui.same_line()
                if imgui.button("Reload"):
                    self.pending, self.popup = account, "Switch account"
                imgui.set_item_tooltip("Closes Claude and opens it again with the Code sessions of every account")
            imgui.end_disabled()
            if account.email:
                imgui.same_line()
                if imgui.button("Copy email"):
                    imgui.set_clipboard_text(account.email)
            if not account.is_main:
                imgui.same_line()
                imgui.begin_disabled(self.busy)
                if imgui.button("X"):
                    self.removing, self.popup = account, "Remove account"
                imgui.end_disabled()
            imgui.pop_id()
        imgui.end_table()

    def add_form(self):
        imgui.separator_text("Add account")
        width = hello_imgui.em_size(12)
        imgui.set_next_item_width(width)
        _, self.name = imgui.input_text_with_hint("##name", "Name (Work, Personal...)", self.name)
        imgui.same_line()
        imgui.set_next_item_width(width * 1.4)
        _, self.email = imgui.input_text_with_hint("##email", "Email", self.email)
        imgui.same_line()
        imgui.begin_disabled(not (self.name.strip() or self.email.strip()))
        if imgui.button("Add"):
            try:
                account = self.store.add(self.name, self.email)
                self.name = self.email = ""
                self.say(f"{account.name} added. Click Sign in to connect it.", GREEN)
            except (OSError, core.SwitchError) as error:
                self.say(f"Could not add: {error}", RED)
        imgui.end_disabled()
        imgui.push_style_color(imgui.Col_.text, GRAY)
        imgui.text_wrapped(
            "Add the account, then click Sign in. Claude opens your browser so you can choose the "
            "Google account, and the sign-in comes back to the right place."
        )
        imgui.pop_style_color()
        if not self.links_ok:
            imgui.text_colored(AMBER, "Google sign-in needs one setting: Claude links must open with Claude Switcher.")
            imgui.same_line()
            if imgui.button("Set up"):
                core.open_link_settings()

    def popups(self):
        if self.popup:
            imgui.open_popup(self.popup)
            self.popup = None
        fit = imgui.WindowFlags_.always_auto_resize
        if imgui.begin_popup_modal("Switch account", None, fit)[0]:
            imgui.text("Claude will close and reopen as " + self.pending.name + ".")
            imgui.text_colored(AMBER, "Anything Claude is running right now will stop.")
            imgui.spacing()
            if imgui.button("Switch"):
                self.start_switch(self.pending)
                imgui.close_current_popup()
            imgui.same_line()
            if imgui.button("Cancel"):
                imgui.close_current_popup()
            imgui.end_popup()
        if imgui.begin_popup_modal("Remove account", None, fit)[0]:
            imgui.text(f"Remove {self.removing.name} from the list?")
            imgui.text("Its sign-in and conversations stay on disk, in:")
            imgui.text_colored(GRAY, str(self.removing.folder))
            imgui.spacing()
            if imgui.button("Remove"):
                try:
                    self.store.remove(self.removing)
                    self.say(f"{self.removing.name} removed from the list.")
                except (OSError, core.SwitchError) as error:
                    self.say(str(error), RED)
                imgui.close_current_popup()
            imgui.same_line()
            if imgui.button("Cancel"):
                imgui.close_current_popup()
            imgui.end_popup()

    def gui(self):
        self.table()
        imgui.spacing()
        self.add_form()
        imgui.spacing()
        if self.message:
            imgui.separator()
            imgui.push_style_color(imgui.Col_.text, self.color)
            imgui.text_wrapped(self.message)
            imgui.pop_style_color()
        self.popups()


def setup_style():
    imgui.style_colors_dark()
    style = imgui.get_style()
    for field in ("window", "child", "frame", "popup", "grab", "tab", "scrollbar"):
        setattr(style, field + "_rounding", 0.0)
    style.frame_padding = ImVec2(9, 5)
    style.item_spacing = ImVec2(8, 7)
    style.cell_padding = ImVec2(6, 5)


def build_params(app):
    params = hello_imgui.RunnerParams()
    params.app_window_params.window_title = TITLE
    params.app_window_params.window_geometry.size = (860, 420)
    params.imgui_window_params.show_menu_bar = False
    params.callbacks.setup_imgui_style = setup_style
    params.callbacks.show_gui = app.gui
    params.fps_idling.fps_idle = 4
    params.ini_filename = "claude_switcher.ini"
    params.ini_folder_type = hello_imgui.IniFolderType.temp_folder
    return params


def already_open():
    """Duas janelas gravariam a lista uma por cima da outra; a segunda só mostra a primeira."""
    kernel, user = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32")
    kernel.CreateMutexW(None, False, "ClaudeSwitcherWindow")  # dura até o programa sair
    if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        return False
    user.FindWindowW.restype = ctypes.c_void_p
    window = ctypes.c_void_p(user.FindWindowW(None, TITLE))
    if window:
        user.ShowWindow(window, 9)  # SW_RESTORE
        user.SetForegroundWindow(window)
    return True


def use_own_assets():
    """Nossa pasta primeiro: a da biblioteca também tem um icon.png, e ganharia."""
    library = Path(imgui_bundle.__file__).parent / "assets"  # as fontes vêm daqui
    hello_imgui.set_assets_folder(str(Path(__file__).resolve().parent / "assets"))
    hello_imgui.add_assets_search_path(str(library))


def main():
    link = next((a for a in sys.argv[1:] if a.lower().startswith("claude:")), None)
    if not link and already_open():
        return
    try:
        if link:
            core.deliver(link)
            return
        use_own_assets()
        hello_imgui.run(build_params(App()))
    except Exception as error:
        # O .exe não tem console: sem isto a falha seria muda.
        ctypes.windll.user32.MessageBoxW(None, f"{type(error).__name__}: {error}", TITLE, 0x10)
        sys.exit(1)


if __name__ == "__main__":
    main()
