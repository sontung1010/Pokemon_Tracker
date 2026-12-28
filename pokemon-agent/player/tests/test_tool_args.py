"""Tolerant tool arguments (agent.tool_args): repair the model's habits, explain the rest with the tool's own signature."""
import pytest

pytest.importorskip("openai")

from agent.tool_args import repair_args, signature  # noqa: E402
from agent.tools import tool_schema  # noqa: E402


def test_the_watched_run_call_is_repaired_use_hm_with_hm_instead_of_move():
    args, problem = repair_args("use_hm", {"hm": "Dig"}, tool_schema("use_hm"))
    assert problem == "" and args == {"move": "Dig"}


def test_synonyms_and_a_single_stray_name_map_onto_the_one_missing_argument():
    assert repair_args("go_to", {"location": "Pewter City"}, tool_schema("go_to"))[0]["destination"] == "Pewter City"
    assert repair_args("use_item", {"item_name": "Potion"}, tool_schema("use_item"))[0]["item"] == "Potion"
    assert repair_args("record_milestone", {"milestone": "got_fly"}, tool_schema("record_milestone"))[0]["name"] == "got_fly"       # one stray, one missing


def test_strings_are_coerced_to_the_schema_types():
    args, problem = repair_args("walk_to", {"x": "12", "y": 5.0}, tool_schema("walk_to"))
    assert problem == "" and args == {"x": 12, "y": 5}


def test_a_bare_value_goes_to_the_only_required_parameter():
    assert repair_args("use_move", "Thunder", tool_schema("use_move"))[0] == {"move": "Thunder"}
    assert repair_args("walk_to", [1, 2], tool_schema("walk_to"))[1].startswith("walk_to takes named arguments")


def test_a_really_missing_argument_is_explained_with_the_signature():
    args, problem = repair_args("walk_to", {"x": 3}, tool_schema("walk_to"))
    assert "walk_to needs y" in problem and "walk_to(x: integer, y: integer)" in problem and "x=3" in problem


def test_a_correct_call_and_unknown_tools_are_untouched():
    good = {"destination": "Pewter City", "force": True}
    assert repair_args("go_to", dict(good), tool_schema("go_to")) == (good, "")
    assert repair_args("no_such_tool", {"a": 1}, None) == ({"a": 1}, "")
    assert "go_to(" in signature("go_to", tool_schema("go_to"))


def test_the_client_names_the_signature_when_an_argument_is_missing():
    from agent.lm_studio_client import AgentClient
    out = AgentClient._failure_text("use_hm", '{"hm": 5}', KeyError("move"))
    assert out.startswith("Tool use_hm failed:") and "use_hm(" in out
    assert AgentClient._failure_text("heal", "{}", ValueError("boom")) == "Tool heal failed: boom"


def test_a_whole_call_written_as_the_tool_name_is_the_call_it_means():
    import json

    from agent.tool_args import split_call

    def split(name, args="{}"):
        tool, text = split_call(name, args, tool_schema)
        return tool, json.loads(text)
    assert split("go_to(destination='Viridian City')") == ("go_to", {"destination": "Viridian City"})
    assert split("quest('brock')") == ("quest", {"name": "brock"})
    assert split("go_to_map(direction='North'") == ("go_to_map", {"direction": "North"})                      # the bracket went missing
    assert split("walk_to(3, y=4)") == ("walk_to", {"x": 3, "y": 4})
    assert split("heal()") == ("heal", {})
    assert split("go_to('Route 1')", '{"force": true}') == ("go_to", {"destination": "Route 1", "force": True})
    for odd in ("go_to", "no_such_tool('x')", "go_to(open('f'))", "go_to(destination=)", "", None):          # nothing is run and nothing is guessed
        assert split_call(odd, "{}", tool_schema) == (odd, "{}")


def test_the_call_it_means_is_what_runs_and_what_the_history_shows(monkeypatch):
    import types

    from agent import lm_studio_client as lc
    c = lc.AgentClient.__new__(lc.AgentClient)
    c.messages, ran = [], []
    call = types.SimpleNamespace(id="1", function=types.SimpleNamespace(name="quest('brock')", arguments="{}"))
    call.model_dump = lambda: {"id": "1", "type": "function", "function": {"name": call.function.name, "arguments": call.function.arguments}}
    replies = [[call], None]
    c._chat = lambda: types.SimpleNamespace(usage=None, choices=[types.SimpleNamespace(finish_reason="stop", message=types.SimpleNamespace(content="", tool_calls=replies.pop(0)))])
    c.llm_calls, c.total_prompt_tokens, c.total_completion_tokens, c.total_cached_tokens, c.total_cost_usd = 0, 0, 0, 0, 0.0
    monkeypatch.setattr(c, "_price", lambda: None, raising=False)
    monkeypatch.setattr(c, "_execute", lambda name, args: ran.append((name, args)) or "done", raising=False)
    c.step("Context: OVERWORLD")
    assert ran == [("quest", '{"name": "brock"}')]
    assert any(m.get("tool_calls") and m["tool_calls"][0]["function"]["name"] == "quest" for m in c.messages)
