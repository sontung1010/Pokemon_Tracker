"""A thought that goes round in circles is ended, and the model is then asked for the action (agent/thinking.py)."""
import json

import pytest

openai = pytest.importorskip("openai")
try:
    import httpx2 as httpx  # what openai 3 sends with
except ImportError:
    import httpx
import agent.lm_studio_client as lsc  # noqa: E402
from agent.llm_retry import is_transient  # noqa: E402
from agent.lm_studio_client import AgentClient  # noqa: E402
from agent.thinking import CircleWatch, complete  # noqa: E402

SENTENCE = "Let me try switching to a different Pokémon to see if the game allows it. "
# from the run of 2026-12-29 23:57, 2/12 HP against a Pidgey: the same plan and the same doubt, in other words each time
TURNS = ["So I should switch to Goldeen. Let me do that. Wait, but actually, let me reconsider. If I switch to Goldeen, the Pidgey gets a free hit. ",
         "But Goldeen is Water type and would resist Pidgey's attack. Let me just switch. Hmm, but let me reconsider once more. Wingull has 2/12 HP. ",
         "Wingull is very low HP, so the Pidgey's attack will likely KO it. So I should switch to Goldeen. Actually, let me reconsider. "]


def circles_at(text, size=7):
    watch = CircleWatch()
    return next((i for i in range(0, len(text), size) if watch.feed(text[i:i + size])), None)


def test_a_repeated_sentence_is_noticed_early():
    assert circles_at(SENTENCE * 100) < len(SENTENCE * 14)


def test_the_same_doubt_in_other_words_is_noticed():
    assert circles_at("".join(TURNS[i % 3] + ("" if i % 2 else "OK, so what else is there? ") for i in range(12))) is not None


def test_a_long_thought_that_brings_something_new_is_left_alone():
    long = " ".join(f"On route {i} a level {i + 3} foe number {i * 7} has {i * 11} HP and my move {i * 13} takes {i * 5} of it, so plan {i} costs {i * 2} turns." for i in range(200))
    assert circles_at(long) is None


def test_words_cut_in_two_by_the_stream_count_as_one():
    a, b = CircleWatch(), CircleWatch()
    text = SENTENCE * 5
    a.feed(text)
    for ch in text:
        b.feed(ch)
    assert a._seen == b._seen


def endpoint(*answers):
    """A real OpenAI client whose server gives these answers in turn: a list = the pieces of a stream, a dict = plain JSON. Notes the requests."""
    asked, left = [], list(answers)

    def handle(request):
        asked.append(json.loads(request.content))
        a = left.pop(0)
        if isinstance(a, dict):
            return httpx.Response(200, json=a)
        lines = [{"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "m", **c} for c in a]
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, text="".join(f"data: {json.dumps(c)}\n\n" for c in lines) + "data: [DONE]\n\n")
    return openai.OpenAI(base_url="http://127.0.0.1:1/v1", api_key="x", max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(handle))), asked


def piece(finish=None, **delta):
    return {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}


CALL = [piece(tool_calls=[{"index": 0, "id": "c1", "type": "function", "function": {"name": "switch_pokemon", "arguments": '{"target"'}}]),
        piece(tool_calls=[{"index": 0, "function": {"arguments": ':"Goldeen"}'}}]), piece("tool_calls"),
        {"choices": [], "usage": {"prompt_tokens": 9, "completion_tokens": 5, "total_tokens": 14, "prompt_tokens_details": {"cached_tokens": 7}}}]
THINK = [piece(reasoning="Goldeen "), piece(reasoning="is healthy."), piece(content="I switch.")]
ROUND = [piece(reasoning=SENTENCE)] * 60 + [piece("length")]


def test_a_streamed_answer_is_put_together_whole():
    llm, asked = endpoint(THINK + CALL)
    r = complete(llm.chat.completions.create, model="m", messages=[])
    m = r.choices[0].message
    assert (m.content, m.model_extra["reasoning"], r.choices[0].finish_reason) == ("I switch.", "Goldeen is healthy.", "tool_calls")
    assert (m.tool_calls[0].id, m.tool_calls[0].function.arguments) == ("c1", '{"target":"Goldeen"}')
    assert r.usage.completion_tokens == 5 and lsc.cached_prompt_tokens(r.usage) == 7 and asked[0]["stream"] is True


def test_a_server_that_streams_nothing_is_asked_plainly():
    llm, asked = endpoint([], {"error": "Unexpected endpoint or method"})
    assert complete(llm.chat.completions.create, model="m", messages=[]).choices is None and "stream" not in asked[1]


def test_a_connection_that_breaks_while_the_answer_is_written_is_tried_again():
    class Broken(httpx.SyncByteStream):
        def __iter__(self):
            yield b"data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "m", **THINK[0]}).encode() + b"\n\n"
            raise httpx.ReadError("gone")
    web = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=Broken())))
    llm = openai.OpenAI(base_url="http://127.0.0.1:1/v1", api_key="x", max_retries=0, http_client=web)
    with pytest.raises(Exception) as e:
        complete(llm.chat.completions.create, model="m", messages=[])
    assert is_transient(e.value)


def client(*answers):
    c = AgentClient.__new__(AgentClient)
    c.llm, asked = endpoint(*answers)
    c.llm_calls = c.total_prompt_tokens = c.total_completion_tokens = c.total_cached_tokens = 0
    c.messages, c.ran = [{"role": "system", "content": "s"}], []
    c._execute = lambda name, args: c.ran.append((name, args)) or "Switched in Goldeen."
    c.MAX_TOOL_ROUNDS = 2
    return c, asked


@pytest.mark.parametrize("thought, why", [(ROUND, "went round in circles"), ([piece(reasoning="A long new plan."), piece("length")], "used up its length")])
def test_a_thought_without_an_action_is_followed_by_the_question_for_one(monkeypatch, thought, why):
    monkeypatch.setattr(lsc, "LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    c, asked = client(thought, CALL)
    c.step("obs")
    assert c.ran == [("switch_pokemon", '{"target":"Goldeen"}')]
    assert why in asked[1]["messages"][-1]["content"] and asked[1]["reasoning_effort"] == "none" and "reasoning_effort" not in asked[0]
    assert asked[1]["messages"][:-1] == asked[0]["messages"]                      # the server's cache still fits
    assert [m["role"] for m in c.messages] == ["system", "user", "assistant", "tool"]          # neither the thought nor the question stays


def test_it_is_asked_only_once():
    c, asked = client(ROUND, ROUND)
    c.step("obs")
    assert len(asked) == 2 and not c.ran and c.messages[-1] == {"role": "assistant", "content": "(my reply was cut off before I acted)"}


def test_other_servers_do_not_get_the_switch_for_thinking(monkeypatch):
    monkeypatch.setattr(lsc, "LLM_BASE_URL", "https://api.example.com/v1")
    c, asked = client(ROUND, CALL)
    c.step("obs")
    assert c.ran and "reasoning_effort" not in asked[1]
