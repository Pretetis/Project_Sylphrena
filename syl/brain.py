"""Cerebro da Syl: suporte a Gemma (gratis/alto RPM), Gemini, Ollama e Claude."""

from __future__ import annotations

import json
import re
import time
from abc import ABC, abstractmethod

from syl.config import (
    BACKEND, MAX_TOKENS, SYSTEM_PROMPT,
    GEMINI_KEY, GEMINI_MODEL, GEMMA_MODEL,
    OLLAMA_BASE_URL, OLLAMA_MODEL,
    ANTHROPIC_KEY, CLAUDE_MODEL,
)
from syl.tools import TOOL_DEFINITIONS, execute_tool


# ══════════════════════════════════════════════
#  Interface base
# ══════════════════════════════════════════════

class BaseBrain(ABC):
    def __init__(self):
        self.conversation: list[dict] = []

    def reset(self) -> None:
        self.conversation.clear()

    def _trim_history(self, max_turns: int = 10) -> None:
        max_messages = max_turns * 2
        if len(self.conversation) > max_messages:
            self.conversation = self.conversation[-max_messages:]

    @abstractmethod
    def think(self, user_input: str) -> str: ...


def _retry_on_429(func, max_retries=3):
    """Wrapper para retry em caso de rate limit."""
    for attempt in range(max_retries + 1):
        try:
            return func()
        except Exception as e:
            if "429" in str(e) and attempt < max_retries:
                wait = (attempt + 1) * 15
                print(f"[Syl] Rate limit, esperando {wait}s...")
                time.sleep(wait)
            else:
                raise


# ══════════════════════════════════════════════
#  Gemma 3 (gratis, 30 RPM, 14.4K RPD)
#  Tool use via prompt engineering
# ══════════════════════════════════════════════

def _build_gemma_system_prompt() -> str:
    """Constroi system prompt com definicoes de tools para o Gemma."""
    tools_desc = []
    for t in TOOL_DEFINITIONS:
        params = []
        for pname, pdef in t["input_schema"].get("properties", {}).items():
            req = "(obrigatorio)" if pname in t["input_schema"].get("required", []) else "(opcional)"
            params.append(f'    - {pname} ({pdef.get("type", "string")}) {req}: {pdef.get("description", "")}')
        params_str = "\n".join(params) if params else "    (nenhum parametro)"
        tools_desc.append(f'  {t["name"]}: {t["description"]}\n{params_str}')

    tools_block = "\n\n".join(tools_desc)

    return f"""{SYSTEM_PROMPT}

Voce tem acesso as seguintes ferramentas para agir no computador:

{tools_block}

INSTRUCOES DE USO DE FERRAMENTAS:
- Quando precisar usar uma ferramenta, responda APENAS com um bloco JSON assim:
```tool_call
{{"name": "nome_da_ferramenta", "arguments": {{"param": "valor"}}}}
```
- Voce pode usar APENAS UMA ferramenta por vez.
- Apos receber o resultado, voce pode usar outra ferramenta ou responder ao usuario.
- Se nao precisar de ferramenta, responda normalmente em texto.
- NUNCA invente resultados. Sempre use a ferramenta para obter dados reais."""


class GemmaBrain(BaseBrain):
    def __init__(self):
        super().__init__()
        from google import genai
        self._client = genai.Client(api_key=GEMINI_KEY)
        self._model = GEMMA_MODEL
        self._system_prompt = _build_gemma_system_prompt()

    def _call_api(self, messages: list) -> str:
        from google.genai import types

        # Gemma nao suporta system_instruction, entao injeta como primeira msg
        full_messages = [
            {"role": "user", "parts": [{"text": self._system_prompt}]},
            {"role": "model", "parts": [{"text": "Entendido! Sou a Syl, pronta para ajudar."}]},
        ] + messages

        def _do():
            resp = self._client.models.generate_content(
                model=self._model,
                contents=full_messages,
                config=types.GenerateContentConfig(
                    max_output_tokens=MAX_TOKENS,
                ),
            )
            return resp.text or ""

        return _retry_on_429(_do)

    def think(self, user_input: str) -> str:
        self._trim_history()
        self.conversation.append({"role": "user", "parts": [{"text": user_input}]})

        max_tool_rounds = 5
        for _ in range(max_tool_rounds):
            response_text = self._call_api(self.conversation)
            tool_call = self._extract_tool_call(response_text)

            if tool_call is None:
                # Resposta normal, sem tool call
                self.conversation.append({"role": "model", "parts": [{"text": response_text}]})
                return response_text

            # Tem tool call — executa
            name = tool_call["name"]
            args = tool_call.get("arguments", {})
            print(f"[Syl] Executando: {name}({args})")
            result = execute_tool(name, args)

            # Adiciona ao historico: resposta do modelo + resultado da tool
            self.conversation.append({"role": "model", "parts": [{"text": response_text}]})
            self.conversation.append({"role": "user", "parts": [{"text": f"Resultado de {name}: {result}"}]})

        # Se esgotou as rodadas, retorna ultima resposta
        return response_text

    @staticmethod
    def _extract_tool_call(text: str) -> dict | None:
        """Extrai tool_call do texto de resposta do Gemma."""
        # Procura por ```tool_call\n{...}\n```
        match = re.search(r"```tool_call\s*\n?\s*(\{.*?\})\s*\n?\s*```", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                return None
        return None


# ══════════════════════════════════════════════
#  Gemini (gratis via Google AI Studio)
# ══════════════════════════════════════════════

class GeminiBrain(BaseBrain):
    def __init__(self):
        super().__init__()
        from google import genai

        self._client = genai.Client(api_key=GEMINI_KEY)
        self._model = GEMINI_MODEL
        self._tools = self._convert_tools()

    def _convert_tools(self) -> list[dict]:
        from google.genai import types

        declarations = []
        for tool in TOOL_DEFINITIONS:
            schema = tool["input_schema"]
            properties = {}
            for prop_name, prop_def in schema.get("properties", {}).items():
                prop_type = prop_def.get("type", "string").upper()
                properties[prop_name] = types.Schema(
                    type=prop_type,
                    description=prop_def.get("description", ""),
                )

            func_decl = types.FunctionDeclaration(
                name=tool["name"],
                description=tool["description"],
                parameters=types.Schema(
                    type="OBJECT",
                    properties=properties,
                    required=schema.get("required", []),
                ) if properties else None,
            )
            declarations.append(func_decl)

        return [types.Tool(function_declarations=declarations)]

    def think(self, user_input: str) -> str:
        from google.genai import types

        self._trim_history()
        self.conversation.append({"role": "user", "parts": [{"text": user_input}]})

        while True:
            def _do():
                return self._client.models.generate_content(
                    model=self._model,
                    contents=self.conversation,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        tools=self._tools,
                        max_output_tokens=MAX_TOKENS,
                    ),
                )

            response = _retry_on_429(_do)

            self.conversation.append({"role": "model", "parts": response.candidates[0].content.parts})

            function_calls = [
                part for part in response.candidates[0].content.parts
                if part.function_call
            ]

            if not function_calls:
                return response.text or ""

            function_responses = []
            for part in function_calls:
                fc = part.function_call
                args = dict(fc.args) if fc.args else {}
                print(f"[Syl] Executando: {fc.name}({args})")
                result = execute_tool(fc.name, args)
                function_responses.append(
                    types.Part.from_function_response(
                        name=fc.name,
                        response={"result": result},
                    )
                )

            self.conversation.append({"role": "user", "parts": function_responses})


# ══════════════════════════════════════════════
#  Ollama (local, gratis)
# ══════════════════════════════════════════════

class OllamaBrain(BaseBrain):
    def __init__(self):
        super().__init__()
        import httpx
        self._client = httpx.Client(base_url=OLLAMA_BASE_URL, timeout=120)
        self._model = OLLAMA_MODEL
        self._tools = self._convert_tools()

    def _convert_tools(self) -> list[dict]:
        tools = []
        for t in TOOL_DEFINITIONS:
            tools.append({
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["input_schema"],
                },
            })
        return tools

    def think(self, user_input: str) -> str:
        self._trim_history()
        self.conversation.append({"role": "user", "content": user_input})

        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + self.conversation

        while True:
            resp = self._client.post("/api/chat", json={
                "model": self._model,
                "messages": messages,
                "tools": self._tools,
                "stream": False,
            })
            resp.raise_for_status()
            data = resp.json()

            msg = data["message"]
            self.conversation.append(msg)
            messages.append(msg)

            tool_calls = msg.get("tool_calls")
            if not tool_calls:
                return msg.get("content", "")

            for tc in tool_calls:
                fn = tc["function"]
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    args = json.loads(args)
                print(f"[Syl] Executando: {fn['name']}({args})")
                result = execute_tool(fn["name"], args)

                tool_msg = {"role": "tool", "content": result}
                self.conversation.append(tool_msg)
                messages.append(tool_msg)


# ══════════════════════════════════════════════
#  Claude (pago)
# ══════════════════════════════════════════════

class ClaudeBrain(BaseBrain):
    def __init__(self):
        super().__init__()
        import anthropic
        self._client = anthropic.Anthropic(api_key=ANTHROPIC_KEY)
        self._model = CLAUDE_MODEL

    def think(self, user_input: str) -> str:
        self._trim_history()
        self.conversation.append({"role": "user", "content": user_input})

        while True:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                tools=TOOL_DEFINITIONS,
                messages=self.conversation,
            )

            assistant_message = {"role": "assistant", "content": response.content}
            self.conversation.append(assistant_message)

            if response.stop_reason != "tool_use":
                texts = [b.text for b in response.content if hasattr(b, "text")]
                return "\n".join(texts)

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    print(f"[Syl] Executando: {block.name}({block.input})")
                    result = execute_tool(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })

            self.conversation.append({"role": "user", "content": tool_results})


# ══════════════════════════════════════════════
#  Factory
# ══════════════════════════════════════════════

_BACKENDS = {
    "gemma": GemmaBrain,
    "gemini": GeminiBrain,
    "ollama": OllamaBrain,
    "claude": ClaudeBrain,
}


def create_brain() -> BaseBrain:
    """Cria o brain baseado no backend configurado no .env."""
    cls = _BACKENDS.get(BACKEND)
    if cls is None:
        raise ValueError(
            f"Backend '{BACKEND}' desconhecido. Use: {', '.join(_BACKENDS)}"
        )
    print(f"[Syl] Usando backend: {BACKEND}")
    return cls()
