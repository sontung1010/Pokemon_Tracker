"""The battles worth remembering: the window's strip shows them in the order of the story, and our levels before each one are kept in the journal (pure data).

Names are also the keys in the journal (`boss_levels`) and in FIGHTS of ../dashboard/app.js, which has the pictures and the levels; tests/test_key_fights.py keeps the two in step."""

# name -> trainer numbers, one is enough (the rival has one per starter). Gym leaders and the champion have their own records: game.dashboard_feed.
FIGHTS: dict[str, tuple[int, ...]] = {
    "Rival, Oak's Lab": (326, 327, 328),
    "Rival, Route 22": (329, 330, 331),
    "Brock": (414,),
    "Rival, Route 24": (332, 333, 334),
    "Misty": (415,),
    "Rival, S.S. Anne": (426, 427, 428),
    "Lt. Surge": (416,),
    "Giovanni, Rocket Hideout": (348,),
    "Erika": (417,),
    "Rival, Pokémon Tower": (429, 430, 431),
    "Koichi": (317,),
    "Rival, Silph Co.": (432, 433, 434),
    "Giovanni, Silph Co.": (349,),
    "Koga": (418,),
    "Sabrina": (420,),
    "Blaine": (419,),
    "Giovanni": (350,),
    "Rival, before the League": (435, 436, 437),
    "Lorelei": (410,),
    "Bruno": (411,),
    "Agatha": (412,),
    "Lance": (413,),
    "Champion Blue": (438, 439, 440),
    "Rocket Admin, Warehouse": (543,),
    "Rocket Admin II, Warehouse": (544,),
    "Lorelei (rematch)": (735,),
    "Bruno (rematch)": (736,),
    "Agatha (rematch)": (737,),
    "Lance (rematch)": (738,),
    "Champion Blue (rematch)": (739, 740, 741),
}
BY_TRAINER = {t: name for name, trainers in FIGHTS.items() for t in trainers}


def beaten(won) -> list[str]:
    """`won(trainer number) -> bool`"""
    return [name for name, trainers in FIGHTS.items() if any(won(t) for t in trainers)]
