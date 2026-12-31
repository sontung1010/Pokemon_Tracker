# Third-party material

The [MIT License](LICENSE) covers the code written for this project. It does not cover the material below, which belongs to others and keeps its own terms.

[Code](#code) · [Data](#data) · [Images and fonts](#images-and-fonts)

> [!IMPORTANT]
> **Pokémon.** Pokémon, its characters, names, sprites, music, maps and texts are the property of Nintendo, Creatures Inc., GAME FREAK inc. and The Pokémon Company. This is an unofficial hobby project, not affiliated with or endorsed by any of them. No ROM and no save file is included. If you hold rights to something here and want it removed, please open an issue.

## Code

| Where | From | Terms |
|---|---|---|
| `pokemon-agent/player/` | grew out of [agent-indigo](https://github.com/haggyroth/agent-indigo) by haggyroth (commit 6b1e4d1) | MIT, [notice](pokemon-agent/player/LICENSE) |
| `pokesprite/` (submodule) | [PokéSprite](https://github.com/msikma/pokesprite) | MIT for code and data; the images belong to the owners of Pokémon |

`setup.sh` downloads [mGBA](https://github.com/mgba-emu/mgba) (MPL-2.0), [Ollama](https://github.com/ollama/ollama) (MIT) and the model [MiMo-V2.6-Distill-Qwen-9B](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B) (MIT). They are not part of this repository.

`team-tracker/pkhex/` holds small tools that use [PKHeX.Core](https://github.com/kwsch/PKHeX) (GPL-3.0) as a package. PKHeX.Core is not included. A program built from them contains it, so the GPL applies to that program.

## Data

| Where | From | Terms |
|---|---|---|
| `team-tracker/pokeapi/`, and what is built from it in `dex.json` and `details.json` | [PokeAPI](https://github.com/PokeAPI/pokeapi) | BSD 3-Clause, [notice](licenses/PokeAPI-BSD-3-Clause.md) |
| `team-tracker/places/`, and the place names built from it in `details.json` | text lists of [PKHeX](https://github.com/kwsch/PKHeX), unchanged | GPL-3.0, [text](licenses/PKHeX-GPL-3.0.txt) |
| `team-tracker/pk/` | made with PKHeX.Core by the tools in `team-tracker/pkhex/` | see above |
| `team-tracker/pkhex/moveflags.json`, `abilityrates.json` | [Pokémon Showdown](https://github.com/smogon/pokemon-showdown) | MIT, [notice](licenses/Pokemon-Showdown-MIT.txt) |
| `team-tracker/league.json` | facts from [Pokémon Database](https://pokemondb.net), checked against the [pret](https://github.com/pret) disassemblies | |
| `team-tracker/milestones.js` | battles picked with the help of pokemonpostgame.com | |
| `pokemon-agent/player/knowledge/data/` | generated from [pret/pokefirered](https://github.com/pret/pokefirered), which states no license; `ra_set.py` from the [RetroAchievements](https://retroachievements.org) API | |
| `pokemon-agent/player/docs/reference/ram-map.md` | [Data Crystal](https://datacrystal.tcrf.net), sources named in the file | the terms of that wiki |

## Images and fonts

| Where | From |
|---|---|
| `team-tracker/art/f`, `art/fs`, and the `front*.png` sheets | [PokeAPI/sprites](https://github.com/PokeAPI/sprites) |
| `team-tracker/art/tr`, `trainers.png` | [Pokémon Showdown](https://play.pokemonshowdown.com/sprites/trainers/) and the games |
| `team-tracker/art/bd`, `badges.png` | badges; many come from the [Bulbagarden Archives](https://archives.bulbagarden.net), and those files name their page in their metadata |
| `team-tracker/sprites.png`, `shiny.png`, `items.png`, `unown.png`, `egg.png`, `art/bx` | PokéSprite, [notice](licenses/PokeSprite-MIT.md) |
| `team-tracker/bg/` | put together from map tiles of the games, by way of the pret projects, and backdrops of Pokémon Showdown |
| `docs/*.png`, `docs/*.gif` | recordings of this project's own windows |
| `pokemon-agent/dashboard/jersey15.ttf` | [Jersey 15](https://github.com/scfried/soft-type-jersey), SIL Open Font License, [text](pokemon-agent/dashboard/jersey15-license.txt) |

All pictures of Pokémon, trainers, badges, items and places remain the property of the owners named at the top.
