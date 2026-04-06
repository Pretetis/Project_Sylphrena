import os
from pathlib import Path
from dotenv import load_dotenv

# Carrega .env da raiz do projeto
_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_ROOT / ".env", override=True)

# ── Backend: "gemma" (gratis,alto RPM), "gemini" (gratis), "ollama" (local), "claude" (pago) ──
BACKEND: str = os.getenv("backend", "gemma")

# --- API Keys ---
ANTHROPIC_KEY: str = os.getenv("anthropic_key", "")
GEMINI_KEY: str = os.getenv("gemini_key", "")

# --- Ollama ---
OLLAMA_BASE_URL: str = os.getenv("ollama_url", "http://localhost:11434")
OLLAMA_MODEL: str = os.getenv("ollama_model", "llama3.2")

# --- Gemma (usa mesma key do Gemini, mas 30 RPM / 14.4K RPD) ---
GEMMA_MODEL: str = os.getenv("gemma_model", "gemma-3-27b-it")

# --- Gemini ---
GEMINI_MODEL: str = os.getenv("gemini_model", "gemini-2.5-flash")

# --- Claude ---
CLAUDE_MODEL: str = os.getenv("claude_model", "claude-haiku-4-5-20251001")

# --- Audio ---
SAMPLE_RATE: int = 16000
WHISPER_MODEL: str = "tiny"  # tiny = rapido e leve, small = melhor precisao
WHISPER_LANGUAGE: str = "pt"

# --- TTS ---
TTS_VOICE: str = "pt-BR-FranciscaNeural"  # voz feminina BR natural
TTS_RATE: str = "+10%"

# --- Hotkey ---
HOTKEY_ACTIVATE: str = "ctrl+shift+s"  # ativa escuta da Syl
HOTKEY_STOP: str = "ctrl+shift+x"      # para a Syl

# --- Sistema ---
MAX_TOKENS: int = 1024
SYSTEM_PROMPT: str = """Voce e Syl, uma assistente de IA pessoal inspirada em Sylphrena do livro O Caminho dos Reis.
Voce e alegre, curiosa e prestativa. Fala em portugues brasileiro de forma natural e concisa.
Voce pode executar acoes no computador do usuario usando as ferramentas disponiveis.
Seja direta nas respostas — nada de enrolacao."""
