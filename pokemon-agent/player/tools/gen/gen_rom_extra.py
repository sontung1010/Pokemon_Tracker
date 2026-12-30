"""Regenerate knowledge/data/rom_extra.py: the names, types, level-up moves and evolutions past Kanto, read from the ROM.  Usage: python tools/gen/gen_rom_extra.py ROM"""

import os
import struct
import sys

A = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
D = open(sys.argv[1], "rb").read()
assert D[0xBC] == 1, "this needs LeafGreen v1.1"
# Where LeafGreen v1.1 keeps its tables (gSpeciesNames, gLevelUpLearnsets, gEvolutionTable in pret/pokefirered's symbols)
NAMES, LEARNSETS, EVOLUTIONS = 0x245F2C, 0x25D804, 0x2597A4
CH = {0xBB + i: chr(65 + i) for i in range(26)} | {0: " ", 0xAE: "-", 0xB4: "'"}
name = lambda i: "".join(CH.get(c, "") for c in D[NAMES + i * 11 :][:11].split(b"\xff")[0]).title()


def learn(i):
    a = struct.unpack_from("<I", D, LEARNSETS + 4 * i)[0] - 0x08000000
    r = []
    while (v := struct.unpack_from("<H", D, a)[0]) != 0xFFFF:
        r.append((v >> 9, v & 511))
        a += 2
    return tuple(r)


sys.path.insert(0, A)
from knowledge.data.levelup_learnsets import LEVEL_UP
from knowledge.data.species_data import SPECIES_DATA

ids = [*range(277, 412)]


def evo(i):  # [(level or 0, what it becomes)]: methods 4 and 8-14 go by level
    e = [struct.unpack_from("<HHH", D, EVOLUTIONS + i * 40 + k * 8) for k in range(5)]
    return [(p if m == 4 or 8 <= m <= 14 else 0, t) for m, p, t in e if m and t]


base = {i: LEVEL_UP[i] for i in range(1, 152)}
print("Kanto learnsets that match the ROM:", sum(base[i] == learn(i) for i in base), "of 151")
out = (
    '"""Names and level-up moves of every Pokemon past Kanto. Written by tools/gen/gen_rom_extra.py from the ROM."""\nNAMES = '
    + repr({i: name(i) for i in ids})
    + "\nTYPES = "
    + repr({name(i).upper(): SPECIES_DATA[i][1] for i in ids})
    + "\nMOVES = "
    + repr({i: learn(i) for i in [*range(152, 252), *ids]})
    + "\nEVOLUTIONS = "
    + repr({i: evo(i) for i in range(1, 412) if evo(i)})
    + "\n"
)
T = D.find(bytes([45, 49, 49, 45, 65, 65, 12, 3])) - 28  # the species table, found by Bulbasaur's stats: 28 bytes each, the experience yield at +9
out += "\nEXP_YIELD = " + repr({i: D[T + 28 * i + 9] for i in range(1, 412)}) + "\n"


# The rival's teams that no other table has: gTrainers, 40 bytes each, checked against Brock's and Misty's parties. Without moves of their own they know the last four they learn by their level.
TRAINERS = 0x23EB14
sys.path.insert(0, A)
from game.constants import MOVE_NAMES
from knowledge.data.gym_teams import TRAINER_TEAMS


def trainer(i):
    flags, size, at = D[TRAINERS + 40 * i], D[TRAINERS + 40 * i + 32], struct.unpack_from("<I", D, TRAINERS + 40 * i + 36)[0] - 0x08000000
    team = []
    for k in range(size):
        o = at + k * (16 if flags & 1 else 8)
        _iv, lv, sp = struct.unpack_from("<3H", D, o)
        moves = struct.unpack_from("<4H", D, o + (8 if flags & 2 else 6)) if flags & 1 else list(dict.fromkeys(m for at_lv, m in learn(sp) if at_lv <= lv))[-4:]
        team.append((sp, lv, tuple(MOVE_NAMES[m] for m in moves if m)))
    return team


assert trainer(414) == TRAINER_TEAMS["Brock"] and trainer(415) == TRAINER_TEAMS["Misty"], "the trainer table is somewhere else"
out += "\n# The rival on the S.S. Anne, by the starter he has: his trainer number and his team\nSHIP_RIVAL = " + repr(
    {426: ("Rival on the S.S. Anne (Squirtle)", trainer(426)), 427: ("Rival on the S.S. Anne (Bulbasaur)", trainer(427)), 428: ("Rival on the S.S. Anne (Charmander)", trainer(428))}) + "\n"
open(A + "/knowledge/data/rom_extra.py", "w").write(out)
print({i: name(i) for i in (278, 309, 322, 411)}, learn(309)[:4])
