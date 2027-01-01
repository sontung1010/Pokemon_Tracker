# pokemon-agent

An AI agent that plays Pokémon LeafGreen with your team and by your rules, while you sit back and watch. The model runs on your own computer and costs nothing to use.

[Run it](#run-it) · [Folders](#folders) · [Model](#model) · [Data for training](#data-for-training) · [Origin](#origin) · [Back to the main page](../README.md)

## Run it

```sh
./setup/setup.sh          # once on a new machine: mGBA, the Python packages, Ollama, the model
./play.sh my-team.sav     # play from a save (the original is never changed, the agent plays on a copy)
./play.sh new             # a new game
./play.sh resume          # go on where the last run stopped
./play.sh window          # only open the window again
```

The game only runs once you have pressed **Continue** and while the window is open. About 15 seconds after you close the window everything shuts down: the game is saved and the model gives the graphics memory back. Go on with `./play.sh resume`.

> [!TIP]
> **Want to play on yourself?** Take `agent-saves/my-team.sav`: the agent's progress as a normal save file, under the name of the original, which opens in any GBA emulator. It is updated about once a minute and when you close the window. The game cannot be saved during a battle, so if you close in one, the file is from just before it. If you played on that file, or started another game from the same original, the older file is renamed and never overwritten.

## Folders

| Where | What it is |
|---|---|
| [`rules.md`](rules.md) | The **rules** for the agent. Read again before every decision, so an edit works at once |
| [`experience.md`](experience.md) | **Tips** from playing, used in every run and kept for training later |
| `player/` | The agent: decision loop, skills, game knowledge, emulator. Technical guide in [player/README.md](player/README.md) |
| `player/.env` | The switches: model, locked team, level cap and more. The template is `player/.env.example` |
| `player/logs/` | The data of every run (see below) |
| `dashboard/` | The window with the game, the chosen six, the journal and, in a battle, both teams side by side (point at a Pokémon for its details). Its colors and scenery come from `../team-tracker` (`themes.js`, `bg/`) and change with the place in the game. The font is Jersey 15, under the OFL license in `jersey15-license.txt` |
| `roms/`, `saves/` | Copy your ROM and your saves into these. GitHub only keeps the empty folders |
| `agent-saves/` | The `.sav` files the agent has played, apart from your own in `saves/`. Made while playing, never put on GitHub |
| `setup/` | Installs and starts the model. `setup.sh` makes `models/`, `ollama/` and `mgba/` in here; GitHub does not keep those three |

> [!IMPORTANT]
> The ROM must be **LeafGreen, US version 1.1**.

## Model

`mimo-v2.6:9b` (MiMo-V2.6-Distill-Qwen-9B, MIT license, quantized to Q4_K_M) runs on Ollama 0.40.26. The file is 5.6 GB, too large for GitHub. `setup.sh` holds the hash of the exact version in use and a link to the full original, which is the one you need for training.

The model takes at most 5 GB of graphics memory, and the rest stays in normal memory. If the card is busy, it takes less by itself. To change the limit, set it when you start, for example `VRAM_MB=3000 ./play.sh resume` (`0` uses almost only normal memory). The speed at each setting is written in `setup/start-model.sh`.

## Data for training

Every run is in `player/logs/runs/<time>/`:

| File | What it holds |
|---|---|
| `decisions.jsonl` | every decision, word for word: the prompt, the tools on offer, all of the thinking and the answer |
| `run.jsonl` | what happened next: the result of each command, battles, badges |
| `meta.json` | the model, the settings and the overall result |

The battle journals, one per save, are in `player/logs/journals/`. To put all decisions into one file for training:

```sh
cd player && .venv/bin/python -m tools.export_training ../train.jsonl
```

> [!NOTE]
> Runs from before 2026-12-28 only have `run.jsonl`: their thinking is cut at 1,500 characters and there is no prompt.

## Origin

`player/` grew out of [agent-indigo](https://github.com/haggyroth/agent-indigo) by haggyroth (commit 6b1e4d1, MIT license). The original copyright notice is kept in [player/LICENSE](player/LICENSE).

The code of this repository is under the [MIT License](../LICENSE). Images, data and fonts of others keep their own terms, see [THIRD_PARTY.md](../THIRD_PARTY.md).
