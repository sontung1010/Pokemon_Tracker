<h1 align="center">Pokémon Agent</h1>

<p align="center"><b>A small local LLM plays Pokémon LeafGreen by your rules</b></p>

<p align="center">
  <a href="LICENSE"><img alt="license: MIT" src="https://img.shields.io/badge/license-MIT-3b7d3b"></a>
  <img alt="model: 9B, local" src="https://img.shields.io/badge/model-9B,%20local-2f6db5">
  <img alt="runs on: Ollama" src="https://img.shields.io/badge/runs%20on-Ollama-444444">
  <img alt="python: 3.12" src="https://img.shields.io/badge/python-3.12-3776ab">
  <img alt="platform: Linux x86-64" src="https://img.shields.io/badge/platform-Linux%20x86--64-c98a1b">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#make-it-yours">Make it yours</a> ·
  <a href="docs/study.md">Case study</a> ·
  <a href="#contributing">Contributing</a>
</p>

Pick six Pokémon, write your rules in a text file, press **Continue**, and watch a 9B model play Pokémon LeafGreen on your own computer. No API key, no cloud, no cost per token.

![The agent's window during a battle: the game on the left, the team on the right, the model's thoughts below](docs/agent.gif)

*A real battle in Lt. Surge's gym, every choice made by the model; only the waiting is cut short ([still picture](docs/pokemon-agent.png)). It is not its finest hour: Magnemite beats three of its Pokémon before it thinks of Cubone, whose Ground move was the answer all along.*

## Where it stands

| Boulder | Cascade | Thunder | Rainbow | Soul | Marsh | Volcano | Earth |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| ✅ | ✅ | ✅ | next | | | | |

The agent started with six level 1 Pokémon, lost its first fight against Brock, trained in Viridian Forest, and came back to beat him with a level 10 Bulbasaur. That took about an hour on a laptop RTX 4060. It has since beaten Misty and Lt. Surge, so it holds three badges, and it is on Route 10 on the way to Erika. Nobody has seen it finish the game yet. This is a hobby project in progress, and ideas are welcome.

> [!NOTE]
> **For researchers:** [a case study](docs/study.md) with method, numbers, limits and related work. Every prompt, thought and answer behind it is in this repository, and one command computes the numbers again.

## How it works

```mermaid
flowchart LR
    G[Game memory] -->|read by code| O[Observe]
    O -->|state and your rules, as text| D[Decide: the 9B model]
    D -->|one tool call| A[Act: ordinary code]
    A -->|button presses| G
```

The model never presses buttons blindly and never has to read the screen. It decides *what* to do, and ordinary code does it.

1. **Observe.** The code reads the game's memory: map, party, moves and PP, the foe, badges.
2. **Decide.** The model gets that as text, together with your rules, and calls a tool such as `go_to("Pewter City")`, `use_move("Vine Whip")` or `heal()`.
3. **Act.** The tool finds the path, works the menus, checks the result in memory and reports back.

The model chooses the moves in battle itself. The code only steps in where nothing is left to decide, for example when nobody has an attack left.

## Quick start

You need:

- Linux on x86-64 with a browser, `python3`, `git`, `curl`, `gcc`, `cmake`, `make`, `zstd` and [`uv`](https://docs.astral.sh/uv/)
- about 8 GB of disk space for the model and its server
- **your own** ROM of Pokémon LeafGreen, **US version 1.1**
- ideally an NVIDIA card. Without one it should run too, but much slower; that is not tested yet

> [!IMPORTANT]
> The memory addresses are those of US version 1.1, so other versions will not work. No ROM is included, so please don't ask for one.

```sh
git clone --recurse-submodules https://github.com/sontung1010/Pokemon_Tracker.git
cd Pokemon_Tracker/pokemon-agent
cp /path/to/your/leafgreen.gba roms/
./setup/setup.sh              # once: builds mGBA, fetches Ollama and the model
./play.sh my-team.sav         # plays on a copy of your save
```

A window opens. Press **Continue** and the agent plays. Close the window and the game is saved, then the model leaves your graphics card.

| Command | What it does |
|---|---|
| `./play.sh my-team.sav` | start from a save, which is never changed |
| `./play.sh new` | start a new game |
| `./play.sh resume` | go on where the last run stopped |
| `./play.sh window` | only open the window again |

**Want to play on yourself?** `agent-saves/my-team.sav` is the agent's progress as a normal save file, under the name of the save you gave it. It is updated about once a minute and when you close the window; open it in any GBA emulator. A game cannot be saved during a battle, so if you close in one, the file is from just before it. If you played on that file, or start a second game from the same save, the older file is renamed and never overwritten.

> [!TIP]
> **Starting a new game?** Set `LOCK_TEAM=false` in `player/.env` first and change the `TEAM` rule in `rules.md`. The defaults are made for a save that already has its six Pokémon, and they stop the agent from adding more.

### Speed and graphics memory

The model takes at most 5 GB of graphics memory by default, and the rest stays in normal memory. Change the limit when you start it: `VRAM_MB=3000 ./play.sh resume`.

Measured on a laptop RTX 4060:

| Graphics memory | Tokens per second |
|---|--:|
| 6000 MB (the whole model) | 27 |
| 5000 MB (default) | 22 |
| 3300 MB | 12 |
| 0.4 GB (`VRAM_MB=0`) | 6 |

The game keeps running while the model thinks. The speed buttons (1× to Max) change the game, not the thinking.

## Make it yours

**[`rules.md`](pokemon-agent/rules.md)** is the heart of it: one rule per line, in plain English. The agent reads it again before every decision, so an edit works at once. Mine say, among other things:

- the same six Pokémon from start to finish
- nobody goes above the level of the next gym leader's best Pokémon; whoever gets there waits in the PC while the others train
- no items in battle, and Set mode
- after a loss, train first, starting with the Pokémon that can beat that gym at the lowest level

A small model forgets things, so the most important rules are also enforced in code. Their switches (`LOCK_TEAM`, `LEVEL_CAP`, `BATTLE_ITEMS` and more) are in `player/.env`.

**[`experience.md`](pokemon-agent/experience.md)** holds tips rather than rules, such as "Leech Seed, then poison, then hold on".

**Another model:** any OpenAI-compatible server with tool calling should work. Set `LLM_BASE_URL` and `MODEL_NAME` in `player/.env`, and read [the notes on models](pokemon-agent/player/docs/models.md) first, above all if you pay per token.

## What a 9B model taught us

The question behind this project: **what does ordinary code have to do so that a small local model makes progress in a long game?** Most of the answer so far lies in what the model gets to see. These problems came out of the run logs:

| What went wrong | Why | What helped | Before → after |
|---|---|---|---|
| It called moves its Pokémon didn't know | After a switch it saw the new Pokémon's name but not its moves, so it guessed from the species | List the real moves whenever the fight changes | 13 of 168 calls (7.7%) → 13 of 1,094 (1.2%) |
| It thought until the token limit and then did nothing | It repeated one plan and one doubt: "Switch to Goldeen. Wait, let me reconsider…" | End a thought once half of its last 150 words are repeated phrases, then ask for one action | 39% → 10% of the waiting time |
| It took a level 8 Goldeen for level 27 | The party list said `GOLDEEN 27/27`, which was its HP | Write `GOLDEEN L8 HP 27/27` | not counted |
| It walked straight back into the gym it had just lost to | The navigation text still named the gym as the next step | Keep the gym shut until the team can win, and say whom to train | not counted |

> [!NOTE]
> These are observations from one playthrough, in which the code changed between the runs. They are not a benchmark or a controlled experiment; [the case study](docs/study.md#6-what-this-cannot-tell) says what they cannot show.

```sh
cd pokemon-agent/player && .venv/bin/python -m tools.study     # the same measures over every run so far
```

Every decision is logged word for word in `player/logs/runs/`, with the prompt, the thinking and the result, and [`tools/export_training.py`](pokemon-agent/player/tools/export_training.py) turns the logs into training examples.

## What is in this repository

| Folder | What it holds |
|---|---|
| [`pokemon-agent/`](pokemon-agent) | The agent, its window and the setup. [Technical guide](pokemon-agent/player/README.md) · [Folders, model and training data](pokemon-agent/README.md) |
| [`team-tracker/`](team-tracker) | A web page that rolls a random team for any main series game and exports it for PKHeX |
| `pokesprite/` | Pokémon icons, as a submodule |

![The team tracker with a random HeartGold team](docs/team-tracker.png)

To try the team tracker, run this in the main folder and open <http://localhost:8000>:

```sh
python3 -m http.server 8000 --directory team-tracker
```

Run this way it can roll and export teams, but it doesn't keep your journal after a reload.

## Known limits

- Tested on one Linux computer, with one model and LeafGreen US 1.1 only.
- The first answer after a start is slow, because the model has to be loaded and read its instructions. In one run it took 97 seconds.
- The model still makes poor choices, and sometimes needs several tries for an easy fight.

## Contributing

Bug reports, ideas and pull requests are welcome. Useful things to try:

- another model or another graphics card: how far does it get, and how fast?
- your own `rules.md`: which rules does a small model follow, and which does it forget?
- an ablation: the same stretch from the same save, several times, with one change on and off
- setup on another Linux system

For a bug, please add the last lines of `run.jsonl` from the newest folder in `player/logs/runs/`. Your home folder is written as `~` there, but have a look before you post them. Never attach a ROM.

Run the tests from `pokemon-agent/player`. They need neither a ROM nor a model:

```sh
.venv/bin/python -m pytest -q
```

## Credits

- [agent-indigo](https://github.com/haggyroth/agent-indigo) by haggyroth (MIT): `player/` grew out of it, and it did much of the hard part
- [mGBA](https://mgba.io), the emulator, and [Ollama](https://ollama.com), which runs the model
- [MiMo-V2.6-Distill-Qwen-9B](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B) by Xiaomi, the model
- [pret](https://github.com/pret), whose decompilations explain how the games work
- [PokéSprite](https://github.com/msikma/pokesprite), [PokeAPI](https://pokeapi.co), [PKHeX](https://github.com/kwsch/PKHeX) and [Pokémon Showdown](https://pokemonshowdown.com) for sprites and data
- [Jersey 15](https://github.com/scfried/soft-type-jersey), the font (OFL)

[THIRD_PARTY.md](THIRD_PARTY.md) lists what came from where, and under which terms.

## License

The code is under the [MIT License](LICENSE); `pokemon-agent/player` also keeps the [notice of agent-indigo](pokemon-agent/player/LICENSE), which it grew out of. The license does not cover sprites, data and fonts: they belong to their owners and keep [their own terms](THIRD_PARTY.md).

This is an unofficial fan project. It is not affiliated with or endorsed by Nintendo, Game Freak, Creatures or The Pokémon Company. Pokémon and all related names and images are their property.
