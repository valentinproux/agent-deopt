"""One HTTP client for the Mistral API and for local servers (Ollama, vLLM)."""

from __future__ import annotations

import hashlib
import json
import os
import random
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx

from deopt.contracts import Json, Tool, Usage
from deopt.llm.budget import PROJECT_CAP_EUR, Budget
from deopt.llm.cache import ReplyCache
from deopt.llm.chat import LLMError, Message, Reply, ToolRequest
from deopt.llm.prices import FREE, Price, mistral_price

MISTRAL_HOST = "api.mistral.ai"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
MAX_ATTEMPTS = 5
MAX_WAIT_SECONDS = 60.0


class ApiKey(httpx.Auth):
    """Adds the key to requests and keeps it out of everything we print or store."""

    def __init__(self, value: str) -> None:
        value = value.strip()
        # Checked here because the HTTP library quotes an illegal header value in its error.
        if not value or not value.isascii() or not value.isprintable() or " " in value:
            raise ValueError("MISTRAL_API_KEY is empty or contains an unexpected character")
        self._value = value

    def auth_flow(self, request: httpx.Request):
        request.headers["Authorization"] = f"Bearer {self._value}"
        yield request

    def redact(self, text: str) -> str:
        return text.replace(self._value, "***")

    def __repr__(self) -> str:
        return "ApiKey(***)"


class HttpChatModel:
    """A model behind an OpenAI-style `/chat/completions` endpoint.

    Only two kinds of host are accepted: this machine, which is free and never sees the key, and
    the Mistral API, which needs a key and a known price.
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        budget: Budget,
        cache: ReplyCache,
        api_key: str | None = None,
        *,
        temperature: float = 0.0,
        seed: int = 0,
        max_tokens: int = 1024,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.name = model
        self._url = httpx.URL(base_url.rstrip("/") + "/chat/completions")
        self._paid = self._url.scheme == "https" and self._url.host == MISTRAL_HOST
        if self._paid:
            self._price: Price = mistral_price(model)
            if not api_key:
                raise ValueError("MISTRAL_API_KEY is not set")
            self._key = ApiKey(api_key)
        elif self._url.host in LOCAL_HOSTS:
            self._price = FREE
            self._key = None
        else:
            raise ValueError(
                f"unknown host {self._url.host!r}: use localhost or https://{MISTRAL_HOST}"
            )
        self._budget = budget
        self._cache = cache
        self._temperature = temperature
        self._seed = seed
        self._max_tokens = max_tokens
        self._sleep = sleep
        # Generous timeout: a small model on a laptop CPU can take minutes.
        # Proxy settings of the environment must not capture traffic meant for this machine.
        self._http = httpx.Client(
            auth=self._key, timeout=300, transport=transport, trust_env=self._paid
        )

    def __repr__(self) -> str:
        return f"HttpChatModel(model={self.name!r}, url={str(self._url)!r})"

    def chat(self, messages: Sequence[Message], tools: Sequence[Tool]) -> Reply:
        payload = {
            "model": self.name,
            "messages": [_encode_message(message) for message in messages],
            "tools": [_encode_tool(tool) for tool in tools],
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
            "random_seed" if self._paid else "seed": self._seed,
        }
        body = json.dumps(payload, ensure_ascii=False).encode()
        fingerprint = hashlib.sha256(str(self._url).encode() + b"\n" + body).hexdigest()
        with self._cache.lock(fingerprint):
            reply = self._cache.get(fingerprint)
            if reply is None:
                reply = self._send(body)
                self._cache.put(fingerprint, reply)
        return reply

    def _send(self, body: bytes) -> Reply:
        # A token covers at least one byte, so the body size bounds the number of input tokens.
        max_cost = self._price.euros(len(body), self._max_tokens)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            reservation = self._budget.reserve(self.name, max_cost)
            retry_after = None
            try:
                response = self._http.post(
                    self._url, content=body, headers={"Content-Type": "application/json"}
                )
            except (httpx.ConnectError, httpx.ConnectTimeout) as error:
                self._budget.settle(reservation, 0.0)  # nothing was sent
                problem = type(error).__name__
            except httpx.RequestError as error:
                # The model may have answered: the reservation stays counted.
                problem = type(error).__name__
            else:
                if response.status_code == 200:
                    return self._read(response, reservation)
                problem = f"HTTP {response.status_code}: {self._redact(response.text)[:300]}"
                if response.status_code < 500:
                    self._budget.settle(reservation, 0.0)  # refused, so not billed
                    if response.status_code != 429:
                        raise LLMError(problem)
                retry_after = _retry_after(response.headers.get("Retry-After"))
            wait = 2 ** (attempt - 1) + random.random() if retry_after is None else retry_after
            if attempt == MAX_ATTEMPTS or wait > MAX_WAIT_SECONDS:
                break
            self._sleep(wait)
        raise LLMError(f"gave up after {attempt} attempts, last problem: {problem}")

    def _read(self, response: httpx.Response, reservation: int) -> Reply:
        try:
            data = json.loads(self._redact(response.text))
            tokens = data["usage"]
            used = (int(tokens["prompt_tokens"]), int(tokens["completion_tokens"]))
            choice = data["choices"][0]
            message = _decode_message(choice["message"])
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise LLMError(f"unreadable reply ({type(error).__name__})") from None
        euros = self._price.euros(*used)
        self._budget.settle(reservation, euros)
        if choice.get("finish_reason") == "error":
            raise LLMError("the server reported an error while generating")
        return Reply(message, Usage(1, *used, euros))

    def _redact(self, text: str) -> str:
        return self._key.redact(text) if self._key else text


def _encode_message(message: Message) -> dict[str, Json]:
    encoded: dict[str, Json] = {"role": message.role, "content": message.content}
    if message.tool_requests:
        encoded["tool_calls"] = [
            {
                "id": request.id,
                "type": "function",
                "function": {"name": request.name, "arguments": request.arguments},
            }
            for request in message.tool_requests
        ]
    if message.role == "tool":
        encoded |= {"name": message.tool_name, "tool_call_id": message.tool_request_id}
    return encoded


def _encode_tool(tool: Tool) -> dict[str, Json]:
    function = {
        "name": tool.name,
        "description": tool.description,
        "parameters": tool.parameters,
    }
    return {"type": "function", "function": function}


def _decode_message(data: Mapping[str, Json]) -> Message:
    content = data.get("content") or ""
    if not isinstance(content, str):
        # Reasoning models answer with typed chunks. Only the visible text is kept.
        content = "".join(chunk["text"] for chunk in content if chunk["type"] == "text")
    requests = []
    for call in data.get("tool_calls") or ():
        arguments = call["function"]["arguments"]
        if not isinstance(arguments, str):
            arguments = json.dumps(arguments, ensure_ascii=False)
        requests.append(ToolRequest(call["id"], call["function"]["name"], arguments))
    return Message("assistant", content, tuple(requests))


def _retry_after(value: str | None) -> float | None:
    """Seconds to wait. The header holds either a number of seconds or a date."""
    if value is None:
        return None
    try:
        return max(0.0, float(int(value)))
    except ValueError:
        pass
    try:
        date = parsedate_to_datetime(value)
    except ValueError:
        return None
    if date.tzinfo is None:
        date = date.replace(tzinfo=UTC)
    return max(0.0, (date - datetime.now(UTC)).total_seconds())


def budget_from_env(environ: Mapping[str, str] = os.environ) -> Budget:
    cap = float(environ.get("DEOPT_BUDGET_EUR") or PROJECT_CAP_EUR)
    return Budget(_data_folder(environ) / "budget.sqlite", cap)


def model_from_env(environ: Mapping[str, str] = os.environ) -> HttpChatModel:
    """Build the model described in `.env.example`. Defaults to a local Ollama."""
    return HttpChatModel(
        environ.get("DEOPT_LLM_URL") or "http://localhost:11434/v1",
        environ.get("DEOPT_LLM_MODEL") or "ministral-3:8b",
        budget_from_env(environ),
        ReplyCache(_data_folder(environ) / "cache"),
        environ.get("MISTRAL_API_KEY"),
    )


def _data_folder(environ: Mapping[str, str]) -> Path:
    # Outside the repository, so that every clone and every folder shares the same cap.
    default = "~/.local/share/agent-deopt"
    return Path(environ.get("DEOPT_LLM_DIR") or default).expanduser()
