"""The next story step, for the prompt and the dashboard."""
FLAG_SNORLAX_12 = 0x253                 # the Snorlax on Route 12 is out of the way: the road to Route 15, where the aide with the Exp. Share stands


def hm_done(reader, ltm, party) -> dict:
    """Which HM beats of the story are done. Cut / Surf count only once TAUGHT, and Cut also when the helper that has it waits in the PC: every trip that needs it fetches it (with only the party
    looked at, STORY NEXT sent the player back to the S.S. Anne, which had sailed)."""
    from agent.skills.hm_helper import helper_ready
    moves = {m for p in party for m in (p.move_ids or [])}
    return {"cut": 15 in moves or helper_ready(reader, ltm, "Cut"), "surf": 57 in moves or bool(reader.read_flag(0x239)), "strength": 70 in moves or bool(reader.read_flag(0x23A))}


def next_step(reader, ltm) -> str:
    """The quest() call that moves the story on ('' when unknown). A small model wanders without it."""
    try:
        from agent.story import story_status
        from knowledge.story_beats import next_beats
        status = story_status(reader, ltm, hm_done(reader, ltm, reader.read_party()))
        return next((b.key for b in next_beats(status) if b.driver), "")
    except Exception:
        return ""


def boosters(reader, ltm) -> str:
    """The one experience / money item that can be fetched NOW ('' when none): Exp. Share, Amulet Coin, VS Seeker."""
    from knowledge import gifts, rematches
    from knowledge.house_rules import level_rule
    from agent.skills.errands import FLAG_GOT_EXP_SHARE
    if not level_rule():
        return ""
    if back := _skipped(reader, ltm):
        return back
    try:
        caught, beaten = len(reader.read_dex_national_ids()), set(ltm.data.get("gyms_beaten", []))
        coin = gifts.BY_KEY["amulet_coin"]
        if caught >= 50 and reader.read_flag(FLAG_SNORLAX_12) and not reader.read_flag(FLAG_GOT_EXP_SHARE):
            return "- FETCH NOW, before more training: quest('exp_share'). The holder gets half of every battle's experience."
        if caught >= coin.owned and "Lt. Surge" in beaten and not gifts.collected(coin, reader.read_flag, reader.read_var):
            return "- FETCH NOW: quest('amulet_coin'), then give it to the Pokémon that leads. It doubles prize money: buy TMs with it."
        if "Misty" in beaten and not reader.read_flag(rematches.VS_SEEKER_FLAG):
            return "- FETCH NOW: quest('vs_seeker'), free in Vermilion's Pokémon Center. Beaten trainers fight again: experience and money."
    except Exception:
        return ""
    return ""


def _skipped(reader, ltm) -> str:
    """The trainers walked round on the way to the last gym ('' while the team is near the cap again)."""
    from knowledge.house_rules import gym_run
    from knowledge.sweeps import AREAS
    waiting = {f for f in ltm.data.get("skipped_trainers", ()) if not reader.read_flag(f)}
    if not waiting or not ltm.data.get("gyms_beaten") or gym_run(ltm, reader.read_party()):
        return ""
    left = [(len(waiting & set(d["trainers"])), area) for area, d in AREAS.items() if waiting & set(d["trainers"]) and not area.endswith("Gym")]
    return f"- GO BACK FIRST for the trainers you walked round: quest('sweep {max(left)[1]}') ({max(left)[0]} left). Experience and money." if left else ""


def species_caught(reader):
    """How many species are registered as caught (None: unreadable)."""
    try:
        return len(reader.read_dex_national_ids())
    except Exception:
        return None
