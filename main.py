"""
Syl - Assistente IA pessoal
Inspirada em Sylphrena, do Caminho dos Reis.

Uso:
  python main.py          -> inicia com hotkeys + system tray
  python main.py --text   -> modo texto (sem voz, para testes)
"""

import io
import sys
import threading

# Forca UTF-8 no stdout do Windows (evita crash com emoji/acentos)
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")

from syl.brain import create_brain
from syl.config import BACKEND, HOTKEY_ACTIVATE, HOTKEY_STOP


def run_voice_mode():
    """Modo principal: hotkey ativa microfone, Syl responde por voz."""
    from syl.audio import listen
    from syl.tts import speak
    from syl.hotkey import HotkeyManager

    brain = create_brain()
    is_listening = threading.Event()

    def on_activate():
        if is_listening.is_set():
            return  # ja esta ouvindo
        is_listening.set()
        try:
            text = listen()
            if not text:
                print("[Syl] Nao entendi nada, tente novamente.")
                is_listening.clear()
                return

            response = brain.think(text)
            if response:
                speak(response)
        except Exception as e:
            print(f"[Syl] Erro: {e}")
        finally:
            is_listening.clear()

    def on_stop():
        print("[Syl] Encerrando...")
        hotkeys.stop()
        sys.exit(0)

    hotkeys = HotkeyManager(on_activate=on_activate, on_stop=on_stop)
    hotkeys.start()
    hotkeys.start_tray(on_quit=on_stop)

    print()
    print("=" * 50)
    print("  Syl esta ativa!")
    print(f"  Pressione {HOTKEY_ACTIVATE} para falar")
    print(f"  Pressione {HOTKEY_STOP} para sair")
    print("=" * 50)
    print()

    # Mantem o programa rodando
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        on_stop()


def run_text_mode():
    """Modo texto: conversa digitando no terminal (sem voz)."""
    brain = create_brain()

    print()
    print("=" * 50)
    print(f"  Syl - Modo Texto ({BACKEND})")
    print("  Digite 'sair' para encerrar")
    print("  Digite 'reset' para limpar conversa")
    print("=" * 50)
    print()

    while True:
        try:
            user_input = input("Voce: ").strip()
        except (KeyboardInterrupt, EOFError):
            break

        if not user_input:
            continue
        if user_input.lower() in ("sair", "exit", "quit"):
            break
        if user_input.lower() == "reset":
            brain.reset()
            print("[Syl] Conversa limpa.\n")
            continue

        try:
            response = brain.think(user_input)
            print(f"\nSyl: {response}\n")
        except Exception as e:
            print(f"\n[Erro] {e}\n")

    print("[Syl] Ate mais! :)")


if __name__ == "__main__":
    if "--text" in sys.argv:
        run_text_mode()
    else:
        run_voice_mode()
