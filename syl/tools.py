"""Ferramentas que a Syl pode executar no computador.

Cada funcao aqui corresponde a uma tool que o Claude pode chamar via tool_use.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

# ──────────────────────────────────────────────
# Definicoes de ferramentas para a Claude API
# ──────────────────────────────────────────────

TOOL_DEFINITIONS = [
    {
        "name": "read_file",
        "description": "Le o conteudo de um arquivo no computador do usuario.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Caminho absoluto ou relativo do arquivo.",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Cria ou sobrescreve um arquivo com o conteudo fornecido.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Caminho do arquivo a ser criado/escrito.",
                },
                "content": {
                    "type": "string",
                    "description": "Conteudo a ser escrito no arquivo.",
                },
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "delete_file",
        "description": "Deleta um arquivo ou pasta do computador.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Caminho do arquivo ou pasta a deletar.",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "list_directory",
        "description": "Lista arquivos e pastas em um diretorio.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Caminho do diretorio. Padrao: diretorio atual.",
                    "default": ".",
                }
            },
            "required": [],
        },
    },
    {
        "name": "run_command",
        "description": "Executa um comando no terminal do computador e retorna a saida.",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "Comando a ser executado no terminal.",
                }
            },
            "required": ["command"],
        },
    },
    {
        "name": "open_application",
        "description": "Abre um programa ou arquivo com o aplicativo padrao do sistema.",
        "input_schema": {
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "description": "Caminho do programa ou arquivo, ou nome do executavel (ex: 'notepad', 'calc').",
                }
            },
            "required": ["target"],
        },
    },
    {
        "name": "get_clipboard",
        "description": "Le o conteudo atual da area de transferencia (clipboard).",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "set_clipboard",
        "description": "Copia texto para a area de transferencia (clipboard).",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "Texto a ser copiado para o clipboard.",
                }
            },
            "required": ["text"],
        },
    },
    {
        "name": "search_files",
        "description": "Busca arquivos pelo nome em um diretorio (recursivo).",
        "input_schema": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Diretorio raiz da busca.",
                },
                "pattern": {
                    "type": "string",
                    "description": "Padrao de nome (ex: '*.txt', 'relatorio*').",
                },
            },
            "required": ["directory", "pattern"],
        },
    },
    {
        "name": "system_info",
        "description": "Retorna informacoes sobre o sistema (SO, usuario, hora, disco, etc).",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
]


# ──────────────────────────────────────────────
# Implementacoes
# ──────────────────────────────────────────────

def read_file(path: str) -> str:
    p = Path(path).expanduser()
    if not p.exists():
        return f"Erro: arquivo '{p}' nao encontrado."
    if not p.is_file():
        return f"Erro: '{p}' nao e um arquivo."
    try:
        return p.read_text(encoding="utf-8", errors="replace")[:50_000]
    except Exception as e:
        return f"Erro ao ler: {e}"


def write_file(path: str, content: str) -> str:
    p = Path(path).expanduser()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"Arquivo '{p}' salvo com sucesso."
    except Exception as e:
        return f"Erro ao escrever: {e}"


# Pastas protegidas contra delecao acidental
_PROTECTED_DIRS = {
    "desktop", "documents", "downloads", "pictures", "videos", "music",
    "area de trabalho", "documentos", "imagens",
}


def delete_file(path: str) -> str:
    p = Path(path).expanduser().resolve()

    # Protege pastas importantes do usuario
    if p.is_dir() and p.name.lower() in _PROTECTED_DIRS:
        return f"BLOQUEADO: '{p.name}' e uma pasta protegida do sistema. Nao vou deletar."

    # Impede deletar raiz de unidade (C:\, D:\, etc)
    if p.parent == p:
        return "BLOQUEADO: nao e permitido deletar a raiz do disco."

    if not p.exists():
        return f"Erro: '{p}' nao encontrado."
    try:
        if p.is_file():
            p.unlink()
        else:
            shutil.rmtree(p)
        return f"'{p}' deletado com sucesso."
    except Exception as e:
        return f"Erro ao deletar: {e}"


def list_directory(path: str = ".") -> str:
    p = Path(path).expanduser()
    if not p.exists():
        return f"Erro: diretorio '{p}' nao encontrado."
    try:
        items = sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name.lower()))
        lines = []
        for item in items[:200]:
            prefix = "[DIR] " if item.is_dir() else "      "
            lines.append(f"{prefix}{item.name}")
        return "\n".join(lines) if lines else "(diretorio vazio)"
    except Exception as e:
        return f"Erro: {e}"


def run_command(command: str) -> str:
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        output = result.stdout + result.stderr
        return output[:10_000] if output.strip() else "(comando executado sem saida)"
    except subprocess.TimeoutExpired:
        return "Erro: comando excedeu o tempo limite de 30s."
    except Exception as e:
        return f"Erro ao executar: {e}"


def open_application(target: str) -> str:
    try:
        if sys.platform == "win32":
            os.startfile(target)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", target])
        return f"'{target}' aberto com sucesso."
    except Exception as e:
        return f"Erro ao abrir: {e}"


def get_clipboard() -> str:
    try:
        result = subprocess.run(
            ["powershell", "-command", "Get-Clipboard"],
            capture_output=True, text=True, timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        return result.stdout.strip() or "(clipboard vazio)"
    except Exception as e:
        return f"Erro: {e}"


def set_clipboard(text: str) -> str:
    try:
        process = subprocess.Popen(
            ["powershell", "-command", "Set-Clipboard", "-Value", text],
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        process.wait(timeout=5)
        return "Texto copiado para o clipboard."
    except Exception as e:
        return f"Erro: {e}"


def search_files(directory: str, pattern: str) -> str:
    p = Path(directory).expanduser()
    if not p.exists():
        return f"Erro: diretorio '{p}' nao encontrado."
    try:
        matches = list(p.rglob(pattern))[:100]
        if not matches:
            return f"Nenhum arquivo encontrado com padrao '{pattern}'."
        return "\n".join(str(m) for m in matches)
    except Exception as e:
        return f"Erro na busca: {e}"


def system_info() -> str:
    import platform
    import datetime
    try:
        info_lines = [
            f"SO: {platform.system()} {platform.release()} ({platform.version()})",
            f"Maquina: {platform.node()}",
            f"Usuario: {os.getlogin()}",
            f"Hora: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Python: {platform.python_version()}",
            f"Diretorio atual: {os.getcwd()}",
        ]
        return "\n".join(info_lines)
    except Exception as e:
        return f"Erro: {e}"


# ──────────────────────────────────────────────
# Dispatcher: mapeia nome da tool -> funcao
# ──────────────────────────────────────────────

TOOL_MAP = {
    "read_file": lambda args: read_file(args["path"]),
    "write_file": lambda args: write_file(args["path"], args["content"]),
    "delete_file": lambda args: delete_file(args["path"]),
    "list_directory": lambda args: list_directory(args.get("path", ".")),
    "run_command": lambda args: run_command(args["command"]),
    "open_application": lambda args: open_application(args["target"]),
    "get_clipboard": lambda _args: get_clipboard(),
    "set_clipboard": lambda args: set_clipboard(args["text"]),
    "search_files": lambda args: search_files(args["directory"], args["pattern"]),
    "system_info": lambda _args: system_info(),
}


def execute_tool(name: str, arguments: dict) -> str:
    """Executa uma ferramenta pelo nome e retorna o resultado."""
    handler = TOOL_MAP.get(name)
    if handler is None:
        return f"Erro: ferramenta '{name}' desconhecida."
    return handler(arguments)
