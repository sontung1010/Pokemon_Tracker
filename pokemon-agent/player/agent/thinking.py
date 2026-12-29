"""A thought that goes round in circles is ended, and a thought that ended without an action is followed by one short question: which tool?

The model may think as long as it brings something new. Up to 2026-12-29 every long run lost 30 to 40 % of its thinking time to answers that ran into MAX_TOKENS and did
nothing: one sentence written a hundred times, or "I should switch to Goldeen. Wait, let me reconsider" over and over. So the answer is read while it is written
(`complete`), and `CircleWatch` ends it once half of the last 150 words are phrases it had written before. In the 55 thoughts logged until then the four real circles
reached 0.63 to 1.0, every other thought stayed under 0.5."""
import re

from openai import Stream
from openai.types.chat import ChatCompletion

WINDOW, PHRASE, SHARE = 150, 4, 0.5
_WORD = re.compile(r"[a-z0-9×']+")


class CircleWatch:
    def __init__(self):
        self._rest, self._last, self._seen, self._old = "", [], set(), []

    def feed(self, text: str) -> bool:
        """More of the thought. True once it goes round in circles."""
        *lines, self._rest = re.split(r"\s+", self._rest + text)         # the last word may still be half written
        circling = False
        for word in _WORD.findall(" ".join(lines).lower()):
            self._last = (self._last + [word])[-PHRASE:]
            if len(self._last) < PHRASE:
                continue
            phrase = tuple(self._last)
            self._old = (self._old + [phrase in self._seen])[-WINDOW:]
            self._seen.add(phrase)
            circling = circling or (len(self._old) == WINDOW and sum(self._old) >= SHARE * WINDOW)
        return circling


def _thought(delta) -> str:
    extra = delta.model_extra or {}
    return extra.get("reasoning_content") or extra.get("reasoning") or ""


def complete(create, **request):
    """One chat completion, read while it is written. finish_reason is "circles" when it was ended for going round in circles."""
    reply = create(stream=True, stream_options={"include_usage": True}, **request)
    if not isinstance(reply, Stream):                     # the endpoint does not stream
        return reply
    watch, head, usage, finish = CircleWatch(), None, None, None
    thought, text, calls = [], [], {}
    with reply:                                           # leaving it early closes the connection, and the server stops writing
        for chunk in reply:
            head, usage = head or chunk, chunk.usage or usage
            if not chunk.choices:
                continue
            finish, delta = chunk.choices[0].finish_reason or finish, chunk.choices[0].delta
            thought.append(_thought(delta))
            text.append(delta.content or "")
            for c in delta.tool_calls or []:
                call = calls.setdefault(c.index, {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                call["id"] = c.id or call["id"]
                if c.function:
                    call["function"]["name"] += c.function.name or ""
                    call["function"]["arguments"] += c.function.arguments or ""
            if not calls and not finish and watch.feed(thought[-1] + text[-1]):
                finish = "circles"
                break
    if head is None or finish is None and not (calls or any(text) or any(thought)):
        return create(**request)                          # nothing came: ask plainly, the answer then says what is wrong
    message = {"role": "assistant", "content": "".join(text), "tool_calls": [calls[i] for i in sorted(calls)] or None}
    if any(thought):
        message["reasoning"] = "".join(thought)
    done = ChatCompletion.model_validate({
        "id": head.id, "created": head.created, "model": head.model, "object": "chat.completion", "usage": usage.model_dump() if usage else None,
        "choices": [{"index": 0, "finish_reason": "length" if finish == "circles" else finish or "stop", "logprobs": None, "message": message}]})
    if finish == "circles":
        done.choices[0].finish_reason = finish
    return done


def decide_now(reasoning: str, finish: str) -> dict:
    """The message that asks for the action a thought did not come to. It is sent once and not kept in the history."""
    why = "went round in circles" if finish == "circles" else "used up its length"
    return {"role": "user", "content": f"(Your thinking {why} and nothing was done yet. It ended with: \"…{reasoning[-500:].strip()}\"\n"
                                       "Do not weigh it again: take the option you came back to most often and call that ONE tool now.)"}
