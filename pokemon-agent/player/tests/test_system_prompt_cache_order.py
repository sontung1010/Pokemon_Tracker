"""The system prompt keeps what changes as you play LAST, so the long static rules stay an identical prefix the server can reuse from its prompt cache (a watched run: 54% of prompt tokens cached,
and only ~224 on the first call of most steps, because 'Battles: N won' sat at the top and changed nearly every step). No emulator."""
import os
from types import SimpleNamespace as NS

from knowledge.system_prompt import build_system_prompt


def prompt(**over):
    data = {"badges_earned": 1, "gyms_beaten": ["Brock"], "towns_visited": ["Pallet Town"], "milestones": ["starter_chosen"], "battles_won": 10, "battles_lost": 0, "starter": "squirtle"}
    data.update(over)
    return build_system_prompt(NS(data=data), NS(get_loss_lessons=lambda e: "LESSON: lead with water" if e else ""), use_vision=True, current_enemy=over.get("enemy", ""))


def test_play_progress_only_changes_the_end_of_the_prompt():
    a = prompt()
    b = prompt(battles_won=11, towns_visited=["Pallet Town", "Viridian City"], milestones=["starter_chosen", "got_cut"], battles_lost=1)
    c = prompt(enemy="Misty")                                                       # a battle with loss lessons
    for other in (b, c):
        shared = len(os.path.commonprefix([a, other]))
        assert shared / len(a) > 0.9, f"only {shared / len(a):.0%} of the prompt is a shared prefix"
        assert shared > a.index("## Current status") - 5                            # nothing before the status block differs


def test_the_changing_blocks_are_in_the_final_status_section():
    s = prompt()
    head, _, tail = s.partition("## Current status")
    assert "Battles: 10 won" in tail and "Gyms beaten: Brock" in tail and "### Navigation" in tail
    assert "Battles:" not in head and "Towns visited" not in head and "### Navigation" not in head


def test_only_the_newest_observation_carries_what_changes(monkeypatch):
    """The system message stays word for word the same from step to step, so a local model does not read it again."""
    pytest = __import__("pytest")
    pytest.importorskip("openai")
    from agent import lm_studio_client as lc
    from knowledge import house_rules
    c = lc.AgentClient.__new__(lc.AgentClient)
    c.messages, sent = [], []

    def answer():
        sent.append([dict(m) for m in c.messages])
        return NS(usage=None, choices=[NS(finish_reason="stop", message=NS(content="ok", tool_calls=None))])
    c._chat, c.llm_calls, c.total_prompt_tokens, c.total_completion_tokens, c.total_cached_tokens, c.total_cost_usd = answer, 0, 0, 0, 0, 0.0
    monkeypatch.setattr(c, "_price", lambda: None, raising=False)
    for won in (10, 11):
        c.set_system(prompt(battles_won=won) + house_rules.block(step=f"beat_{won}"))
        c.step(f"Context: OVERWORLD {won}")
    first, second = sent
    assert first[0] == second[0] and "Battles:" not in first[0]["content"] and "NEXT STORY STEP" not in first[0]["content"]
    assert second[1]["content"] == "Context: OVERWORLD 10"                        # the old status is gone
    newest = second[-1]["content"]
    assert newest.startswith("Context: OVERWORLD 11") and "Battles: 11 won" in newest and "beat_11" in newest and "beat_10" not in newest


def test_the_history_is_cut_seldom_and_by_much():
    __import__("pytest").importorskip("openai")
    from agent import lm_studio_client as lc
    c = lc.AgentClient.__new__(lc.AgentClient)
    c.messages, sizes = [], []
    for i in range(60):
        c.set_system("rules")
        c.messages += [{"role": "user", "content": str(i)}, {"role": "assistant", "content": "a"}]
        sizes.append(len(c.messages))
    cuts = sum(b < a for a, b in zip(sizes, sizes[1:]))
    assert max(sizes) <= 3 * c.MAX_HISTORY + 3 and 1 <= cuts <= 3
