"""The numbers the README states are checked against the code."""
import re
from pathlib import Path

from agent.tools import TOOLS
from knowledge.story_beats import BEATS

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text()


def test_the_readme_counts_the_tools_and_the_quest_beats():
    assert f"{len(TOOLS)} high-level tools" in README
    required = sum(1 for b in BEATS if not b.optional)
    assert f"{len(BEATS)} quest beats — {required} on the road to the Elite Four and {len(BEATS) - required} optional" in README


def test_the_readme_test_counts_are_not_left_behind():
    """It said 255 live tests when there were nearly 400. A parametrized test counts more than once, so the functions are a floor: a stated number below it is stale."""
    for folder, stated in (("tests", r"[Aa]bout ([\d,]+),? hardware-free"), ("tests/live", r"live suite\*{0,2} (?:of|\()\s?about ([\d,]+) tests")):
        floor = sum(len(re.findall(r"^ *def test_", f.read_text(), re.M)) for f in (ROOT / folder).glob("*.py"))
        numbers = [int(n.replace(",", "")) for n in re.findall(stated, README)]
        assert len(numbers) == 2 and len(set(numbers)) == 1, (folder, numbers)                        # the table and the testing section agree
        assert floor <= numbers[0] <= 2 * floor, f"README says {numbers[0]} tests in {folder}, which has {floor} test functions"
