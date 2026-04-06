"""Hotkeys globais e icone na bandeja do sistema (system tray)."""

import threading
import keyboard
import pystray
from PIL import Image, ImageDraw

from syl.config import HOTKEY_ACTIVATE, HOTKEY_STOP


class HotkeyManager:
    """Gerencia hotkeys globais e system tray."""

    def __init__(self, on_activate=None, on_stop=None):
        self.on_activate = on_activate
        self.on_stop = on_stop
        self._tray: pystray.Icon | None = None
        self._running = False

    def start(self) -> None:
        """Registra hotkeys globais."""
        self._running = True

        if self.on_activate:
            keyboard.add_hotkey(HOTKEY_ACTIVATE, self._handle_activate)
        if self.on_stop:
            keyboard.add_hotkey(HOTKEY_STOP, self._handle_stop)

        print(f"[Syl] Hotkeys registradas:")
        print(f"  {HOTKEY_ACTIVATE} = ativar escuta")
        print(f"  {HOTKEY_STOP} = parar")

    def _handle_activate(self) -> None:
        if self.on_activate:
            # Roda em thread separada para nao bloquear o hotkey listener
            threading.Thread(target=self.on_activate, daemon=True).start()

    def _handle_stop(self) -> None:
        if self.on_stop:
            self.on_stop()

    def stop(self) -> None:
        """Remove hotkeys."""
        self._running = False
        keyboard.unhook_all_hotkeys()
        if self._tray:
            self._tray.stop()

    # ── System Tray ──────────────────────────────

    def start_tray(self, on_quit=None) -> None:
        """Inicia icone na bandeja do sistema em thread separada."""
        icon_image = self._create_icon()

        menu = pystray.Menu(
            pystray.MenuItem("Syl - Assistente IA", lambda: None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                f"Ativar ({HOTKEY_ACTIVATE})",
                lambda: self._handle_activate(),
            ),
            pystray.MenuItem("Sair", lambda: self._quit(on_quit)),
        )

        self._tray = pystray.Icon("syl", icon_image, "Syl", menu)
        threading.Thread(target=self._tray.run, daemon=True).start()
        print("[Syl] Icone na bandeja do sistema ativo.")

    def _quit(self, callback=None) -> None:
        self.stop()
        if callback:
            callback()

    @staticmethod
    def _create_icon() -> Image.Image:
        """Cria um icone simples (circulo azul com S)."""
        size = 64
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        # Circulo azul
        draw.ellipse([2, 2, size - 2, size - 2], fill=(70, 130, 230), outline=(50, 100, 200))
        # Letra S
        draw.text((size // 2 - 6, size // 2 - 10), "S", fill="white")
        return img
