"""tools/study.py: the numbers of docs/study.md."""
import json

from tools.study import choices, interval, measure, report, shown_moves

LIST = ("NOW FIGHTING: Ivysaur L24. Opponent: Geodude [Rock/Ground] | Your moves: [1]Razor Leaf[Grass/Spec ×4 STAB PP:21]  [2]Leech Seed[Grass/Status — deals NO damage — drains the foe PP:9]"
        "  [3]Tackle[Normal/Phys ×0.5 PP:35] | Best move: Razor Leaf (super effective)")


def write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_the_list_of_moves_is_read_as_the_model_saw_it():
    assert shown_moves("old | Your moves: [1]Growl[Normal/Status — deals NO damage PP:40]\n" + LIST) == ({"Razor Leaf": 4.0, "Tackle": 0.5}, "Razor Leaf")
    assert shown_moves("nothing here") == ({}, "")


def test_a_run_is_measured_from_its_two_logs(tmp_path):
    def call(move):
        return {"finish": "tool_calls", "tool_calls": [{"name": "use_move", "arguments": json.dumps({"move": move})}]}
    write(tmp_path / "decisions.jsonl", [{"id": "a", "part": {"role": "user", "content": LIST}}, {"id": "b", "part": {"role": "tool", "content": "Used Tackle."}},
                                         {"call": 1, "messages": ["a"], "reply": call("Razor Leaf")}, {"call": 2, "messages": ["a", "b"], "reply": call("Tackle")},
                                         {"call": 3, "messages": ["a"], "reply": {"finish": "circles"}}, {"call": 4, "messages": ["a"], "reply": call("Leech Seed")}])
    llm = {"kind": "llm", "completion_tokens": 10}
    write(tmp_path / "run.jsonl", [{"t": 0, "kind": "start"}, {"t": 2, **llm}, {"t": 3, "kind": "tool", "name": "use_move", "result": "Used Razor Leaf.", "frames": 600},
                                   {"t": 5, **llm}, {"t": 6, "kind": "tool", "name": "use_move", "result": "'Surf' is not a known move for the active Pokémon"},
                                   {"t": 12, **llm}, {"t": 14, **llm}, {"t": 15, "kind": "ev", "ev": "battle_end", "outcome": "won", "trainer": True, "text": "won"},
                                   {"t": 16, "kind": "ev", "ev": "note", "text": "LEVEL CAP: X L25 went over L24: the game is back at the moment before that battle"},
                                   {"t": 20, "kind": "ev", "ev": "badge", "text": "Boulder Badge"}])
    c = choices(tmp_path / "decisions.jsonl")
    assert (c["attacks"], c["best multiplier"], c["had a choice"], c["suggested"], c["took the suggestion"], c["status move or not in the list"]) == (2, 1, 2, 2, 1, 1)
    m = measure(tmp_path)
    assert (m["n"]["moves"], m["n"]["unknown move"], m["n"]["trainer won"], m["n"]["taken back"], m["n"]["cut"], m["n"]["cut seconds"]) == (2, 1, 1, 1, 1, 6)
    text = report([m])
    assert "| Boulder Badge | 0.01 | 4 |" in text and "1 of 2 | 50.0%" in text


def test_the_interval_is_wilsons():
    assert interval(13, 168) == "4.6–12.8%" and interval(0, 0) == "–"
