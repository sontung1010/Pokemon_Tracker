"""The window's strip of key battles and the journal speak of the same fights."""
import re
from pathlib import Path

from game.constants import Addr
from knowledge import cap_plan, story_bosses
from knowledge.key_fights import BY_TRAINER, FIGHTS, beaten

PAGE = (Path(__file__).resolve().parents[2] / "dashboard" / "app.js").read_text()
TRAINERS = Path(__file__).resolve().parents[3] / "team-tracker" / "art" / "tr"


def _tiles():
    block = PAGE.split("const FIGHTS = [\n")[1].split("];")[0]
    return [[a or b for a, b in re.findall(r"""'([^']*)'|"([^"]*)\"""", line)] for line in block.splitlines()]


def test_the_page_shows_the_same_fights_in_the_same_order():
    assert [row[0] for row in _tiles()] == list(FIGHTS)


def test_every_picture_of_the_strip_is_there():
    assert all((TRAINERS / f"{row[-1]}-gen3.png").exists() for row in _tiles() if row[-1])


def test_no_trainer_counts_for_two_fights_and_the_known_bosses_are_all_in():
    ids = [t for trainers in FIGHTS.values() for t in trainers]
    assert len(ids) == len(set(ids)) and max(ids) < Addr.TRAINER_COUNT
    known = {*cap_plan.LEADER_IDS.values(), *cap_plan.CHAMPION_IDS, *(t for s in story_bosses.STAGES for t in (*s.foes, *s.also))}
    assert known <= set(ids)
    assert all(BY_TRAINER[number] == name for name, number in cap_plan.LEADER_IDS.items())


def test_one_of_the_rivals_teams_is_enough():
    assert beaten({334, 414}.__contains__) == ["Brock", "Rival, Route 24"]
