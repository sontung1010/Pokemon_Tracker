"""RunLog directories: parallel runs must not share one."""
import json

from memory.run_log import RunLog


def test_two_runs_started_in_the_same_second_get_their_own_directories(tmp_path):
    a = RunLog(tmp_path, stamp="20261121-221209")
    b = RunLog(tmp_path, stamp="20261121-221209")
    c = RunLog(tmp_path, stamp="20261121-221209")
    assert len({a.dir, b.dir, c.dir}) == 3
    assert a.dir.name == "20261121-221209" and b.dir.name.endswith("-2") and c.dir.name.endswith("-3")
    a.event("tick", n=1)
    b.event("tick", n=2)
    for log in (a, b, c):
        log.close()
    assert [json.loads(line)["n"] for line in (a.dir / "run.jsonl").read_text().splitlines()] == [1]
    assert [json.loads(line)["n"] for line in (b.dir / "run.jsonl").read_text().splitlines()] == [2]


def test_a_decision_is_kept_word_for_word_and_each_part_is_stored_once(tmp_path):
    import json

    from tools.export_training import examples
    log = RunLog(tmp_path, stamp="r")
    system, look = {"role": "system", "content": "s" * 5000}, {"role": "user", "content": [{"type": "text", "text": "obs"}, {"type": "image_url", "image_url": {"url": "data:..."}}]}
    reply = {"reasoning": "why " * 1000, "content": "", "finish": "tool_calls", "tool_calls": [{"name": "use_move", "arguments": '{"move": "Surf"}'}]}
    tools = [{"type": "function", "function": {"name": "use_move"}}]
    log.decision(1, [system], tools, reply)
    log.decision(2, [system, look], tools, reply)
    log.decision(3, [system], tools, {**reply, "finish": "length"})
    log.decision(4, [system], tools, {**reply, "finish": "circles"})
    log.close()
    text = (tmp_path / "r" / "decisions.jsonl").read_text()
    assert text.count("s" * 5000) == 1 and "data:..." not in text
    first, second = examples(tmp_path / "r")                          # the reply that was cut off is not an example
    assert first["messages"][0] == system and first["tools"] == tools and json.loads(json.dumps(first)) == first
    assert second["messages"][1]["content"][1] == {"type": "text", "text": "[screenshot]"}
    assert second["messages"][-1]["reasoning_content"] == reply["reasoning"] and second["messages"][-1]["tool_calls"][0]["function"]["name"] == "use_move"
