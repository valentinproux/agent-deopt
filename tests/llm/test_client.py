import json
import logging
import threading
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from deopt.contracts import Tool
from deopt.llm import Budget, HttpChatModel, LLMError, Message, ToolRequest, model_from_env
from deopt.llm.budget import BudgetExceededError
from deopt.llm.cache import ReplyCache
from deopt.llm.client import MAX_ATTEMPTS
from deopt.llm.prices import mistral_price

KEY = "sk-very-secret-value"
MODEL = "ministral-8b-2512"
API = "https://api.mistral.ai/v1"
QUESTION = [Message("system", "Réponds."), Message("user", "Payer ?")]
TOOLS = [Tool("get_invoice", "Lit une facture", {"type": "object", "properties": {}})]


def completion(content="ok", tool_calls=None, tokens=(100, 20), **choice):
    message = {"role": "assistant", "content": content, "tool_calls": tool_calls}
    return httpx.Response(
        200,
        json={
            "choices": [{"message": message, "finish_reason": "stop"} | choice],
            "usage": {"prompt_tokens": tokens[0], "completion_tokens": tokens[1]},
        },
    )


class Server:
    """Plays its answers in order, repeats the last one, and keeps the requests."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, BaseException):
            raise answer
        return httpx.Response(answer.status_code, headers=answer.headers, content=answer.content)


@pytest.fixture
def connect(tmp_path):
    def build(server, url=API, model=MODEL, cap=1.0, key=KEY, **options):
        options.setdefault("sleep", lambda seconds: None)
        return HttpChatModel(
            url,
            model,
            Budget(tmp_path / "budget.sqlite", cap),
            ReplyCache(tmp_path / "cache"),
            key,
            transport=httpx.MockTransport(server),
            **options,
        )

    return build


def spent(tmp_path):
    return Budget(tmp_path / "budget.sqlite").spent_eur()


def test_request_and_reply_follow_the_openai_format(connect):
    call = {"id": "abc123def", "function": {"name": "get_invoice", "arguments": '{"id": "F1"}'}}
    server = Server(completion(content=None, tool_calls=[call]))
    past = [
        Message("assistant", tool_requests=(ToolRequest("xyz", "get_invoice", "{}"),)),
        Message("tool", "{}", tool_name="get_invoice", tool_request_id="xyz"),
    ]
    reply = connect(server).chat(QUESTION + past, TOOLS)

    sent = json.loads(server.requests[0].content)
    assert str(server.requests[0].url) == f"{API}/chat/completions"
    assert server.requests[0].headers["Authorization"] == f"Bearer {KEY}"
    assert sent["model"] == MODEL and sent["random_seed"] == 0 and sent["max_tokens"] == 1024
    assert sent["tools"][0]["function"]["name"] == "get_invoice"
    assert sent["messages"][2]["tool_calls"][0]["function"]["arguments"] == "{}"
    assert sent["messages"][3]["tool_call_id"] == "xyz"
    assert reply.message.tool_requests == (ToolRequest("abc123def", "get_invoice", '{"id": "F1"}'),)
    assert (reply.usage.input_tokens, reply.usage.output_tokens) == (100, 20)


def test_reasoning_chunks_are_reduced_to_the_visible_text(connect):
    chunks = [{"type": "thinking", "thinking": []}, {"type": "text", "text": "ok"}]
    assert connect(Server(completion(content=chunks))).chat(QUESTION, []).message.content == "ok"


def test_local_server_is_free_and_never_receives_the_key(connect, tmp_path):
    server = Server(completion())
    model = connect(server, url="http://localhost:11434/v1", model="ministral-3:8b")
    assert model.chat(QUESTION, TOOLS).usage.euros == 0
    assert "Authorization" not in server.requests[0].headers
    assert json.loads(server.requests[0].content)["seed"] == 0
    assert spent(tmp_path) == 0


@pytest.mark.parametrize(
    "url",
    ["http://api.mistral.ai/v1", "https://example.com/v1", "https://api.mistral.ai.example.com/v1"],
)
def test_other_hosts_are_refused(connect, url):
    with pytest.raises(ValueError, match="unknown host"):
        connect(Server(completion()), url=url)


def test_paid_model_needs_a_known_price_and_a_key(connect):
    with pytest.raises(ValueError, match="no price"):
        connect(Server(completion()), model="ministral-8b-latest")
    with pytest.raises(ValueError, match="not set"):
        connect(Server(completion()), key=None)


# Retries


def test_retries_wait_as_long_as_the_server_asks(connect):
    waits = []
    date = format_datetime(datetime.now(UTC) + timedelta(seconds=30), usegmt=True)
    server = Server(
        httpx.Response(429, headers={"Retry-After": "7"}),
        httpx.Response(503, headers={"Retry-After": date}),
        httpx.Response(500),
        completion(),
    )
    assert connect(server, sleep=waits.append).chat(QUESTION, []).message.content == "ok"
    assert waits[0] == 7
    assert 25 < waits[1] <= 30
    assert 4 <= waits[2] <= 5


@pytest.mark.parametrize(
    "answer", [httpx.Response(429), httpx.Response(502), httpx.ReadTimeout("slow")]
)
def test_retries_are_bounded(connect, answer):
    server = Server(answer)
    with pytest.raises(LLMError, match=f"after {MAX_ATTEMPTS} attempts"):
        connect(server).chat(QUESTION, [])
    assert len(server.requests) == MAX_ATTEMPTS


def test_too_long_a_wait_gives_up_instead_of_calling_early(connect):
    server = Server(httpx.Response(429, headers={"Retry-After": "3600"}))
    with pytest.raises(LLMError, match="after 1 attempts"):
        connect(server).chat(QUESTION, [])


def test_client_errors_are_not_retried(connect, tmp_path):
    server = Server(httpx.Response(401, text="Unauthorized"))
    with pytest.raises(LLMError, match="401"):
        connect(server).chat(QUESTION, [])
    assert len(server.requests) == 1
    assert spent(tmp_path) == 0


# Cache


def test_identical_request_is_paid_once_even_after_a_restart(connect, tmp_path):
    server = Server(completion("é", [{"id": "a", "function": {"name": "t", "arguments": "{}"}}]))
    first = connect(server).chat(QUESTION, TOOLS)
    paid = spent(tmp_path)
    second = connect(server).chat(QUESTION, TOOLS)
    assert len(server.requests) == 1
    assert second.cached and not first.cached
    assert (second.message, second.usage) == (first.message, first.usage)
    assert spent(tmp_path) == paid


def test_any_change_in_the_request_misses_the_cache(connect):
    server = Server(completion())
    connect(server).chat(QUESTION, [])
    connect(server).chat(QUESTION, TOOLS)
    connect(server, seed=1).chat(QUESTION, [])
    connect(server, model="ministral-3b-2512").chat(QUESTION, [])
    assert len(server.requests) == 4


def test_simultaneous_identical_requests_are_paid_once(connect):
    answering = threading.Event()

    def slow(request):
        requests.append(request)
        answering.wait(0.2)
        return completion()

    requests = []
    models = [connect(slow) for _ in range(4)]
    threads = [threading.Thread(target=model.chat, args=(QUESTION, [])) for model in models]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(requests) == 1


# Spending cap


def test_real_cost_replaces_the_reservation(connect, tmp_path):
    reply = connect(Server(completion(tokens=(1_000, 200)))).chat(QUESTION, [])
    assert reply.usage.euros == mistral_price(MODEL).euros(1_000, 200)
    assert spent(tmp_path) == pytest.approx(reply.usage.euros, abs=1e-6)


def test_call_that_could_exceed_the_cap_is_not_sent(connect):
    server = Server(completion())
    with pytest.raises(BudgetExceededError):
        connect(server, cap=0.0001).chat(QUESTION, [])
    assert server.requests == []


def test_reservation_covers_the_largest_possible_call(connect, tmp_path):
    server = Server(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        connect(server).chat([Message("user", "é漢" * 500)], TOOLS)
    size = len(server.requests[0].content)
    assert spent(tmp_path) == pytest.approx(mistral_price(MODEL).euros(size, 1024), abs=1e-6)


@pytest.mark.parametrize(
    ("answer", "counted"),
    [
        (httpx.ConnectError("refused"), 0),
        (httpx.Response(429), 0),
        (httpx.Response(500), MAX_ATTEMPTS),
        (httpx.ReadTimeout("slow"), MAX_ATTEMPTS),
        (httpx.Response(200, text="<html>"), 1),
    ],
)
def test_doubtful_calls_stay_counted_at_their_maximum(connect, tmp_path, answer, counted):
    server = Server(answer)
    with pytest.raises(LLMError):
        connect(server).chat(QUESTION, [])
    maximum = mistral_price(MODEL).euros(len(server.requests[0].content), 1024)
    assert spent(tmp_path) == pytest.approx(counted * maximum, abs=1e-5)


def test_retries_stop_at_the_cap(connect, tmp_path):
    server = Server(httpx.Response(500))
    with pytest.raises(BudgetExceededError):
        connect(server, cap=0.0006).chat(QUESTION, [])
    assert 1 <= len(server.requests) < MAX_ATTEMPTS
    assert spent(tmp_path) <= 0.0006


# Secret


def test_key_never_leaks(connect, tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    echo = Server(httpx.Response(401, text=f"bad key {KEY}"))
    model = connect(echo)
    with pytest.raises(LLMError) as error:
        model.chat(QUESTION, [])
    connect(Server(completion(content=f"your key is {KEY}"))).chat(QUESTION, [])

    assert KEY not in f"{error.value!r} {model!r} {vars(model)!r}"
    assert KEY not in caplog.text
    files = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert any(path.suffix == ".json" for path in files)
    assert all(KEY.encode() not in path.read_bytes() for path in files)


@pytest.mark.parametrize("key", [KEY + "é", KEY + "\nx", KEY + " x"])
def test_malformed_key_is_refused_without_being_quoted(connect, key):
    with pytest.raises(ValueError) as error:
        connect(Server(completion()), key=key)
    assert KEY not in str(error.value)


def test_model_from_env(tmp_path):
    local = model_from_env({"DEOPT_LLM_DIR": str(tmp_path)})
    assert "localhost" in repr(local)
    paid = {"DEOPT_LLM_URL": API, "DEOPT_LLM_MODEL": MODEL, "DEOPT_LLM_DIR": str(tmp_path)}
    assert model_from_env(paid | {"MISTRAL_API_KEY": KEY}).name == MODEL
    with pytest.raises(ValueError, match="not set"):
        model_from_env(paid | {"MISTRAL_API_KEY": ""})
    with pytest.raises(ValueError, match="cap"):
        model_from_env({"DEOPT_LLM_DIR": str(tmp_path), "DEOPT_BUDGET_EUR": "30"})
