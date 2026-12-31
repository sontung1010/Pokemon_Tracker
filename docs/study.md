# A 9B model plays Pokémon LeafGreen: a case study

> **Abstract.** We let a 9-billion-parameter language model, running on a laptop, play Pokémon LeafGreen through a harness that turns the game's memory into text and the model's tool calls into button presses. In 7.9 hours of logged play and 2,171 model calls it earned three of eight badges. Two failures dominated the early logs: the model called moves its Pokémon did not know, and it thought in circles until its token limit. Both became much rarer after changes to what the harness shows and when it interrupts, with the model left as it was. This is one playthrough, watched and repaired by its developer. It shows what went wrong and what was tried; it does not measure how good the model is.

[1. Question](#1-question) · [2. Setup](#2-setup) · [3. What is measured](#3-what-is-measured) · [4. Results](#4-results) · [5. Two changes to the harness](#5-two-changes-to-the-harness) · [6. What this cannot tell](#6-what-this-cannot-tell) · [7. Compute it again](#7-compute-it-again) · [8. Related work](#8-related-work)

Every number in sections 4 and 5.2 can be computed again from the logs in this repository (section 7).

## 1. Question

Published agents that finish a Pokémon game use large models behind an API. We ask a smaller question: **what does ordinary code have to do so that a small local model makes progress in a long game?**

## 2. Setup

| Part | What was used |
|---|---|
| Model | MiMo-V2.6-Distill-Qwen-9B, Q4_K_M, not fine-tuned, temperature 0.6, thinking on, no vision |
| Context | 24,576 tokens, of which at most 2,560 for one answer |
| Machine | laptop with an RTX 4060 (8 GB), at most 5 GB of it for the model |
| Game | Pokémon LeafGreen in mGBA 0.10.5, started from a save with six level 1 Pokémon |
| Harness | [`pokemon-agent/player`](../pokemon-agent/player), which grew out of [agent-indigo](https://github.com/haggyroth/agent-indigo) |

**Who decides what.** The harness reads the state from memory and offers about 40 tools. The model picks destinations, moves, switches and the order of training. Path finding, menus and the checking of results are code. So are some rules of the player: a level cap, no items in battle, a fixed team. In battle the prompt lists each move with its type multiplier and names the one that the code estimates to be best.

**The game file.** The ROM used is a modified one: its SHA-1 is `a1326c335721d5fd8818b91a9aedcd62253eff3f`, that of the original US v1.1 is `7862c67b…6ed5e`. We have not listed every difference. Of the 105 wild encounters in the logs, 104 are species that the original game has on that map; the last one was logged after the agent had already left the map.

## 3. What is measured

- **Hours** are wall-clock time from the start of a run to its end, pauses included. **Waiting** is the time between a model call and the event before it.
- **A cut-off thought** is an answer that hit the token limit, or that the harness ended because half of its last 150 words were repeated phrases.
- **An unknown move** is a `use_move` call for a move the active Pokémon does not have. The harness refuses it, and no turn is lost.
- **The highest type multiplier** compares the attack the model chose with the attacks in the list it had been shown. Status moves are left out.
- **Taken back**: when a battle lifts a Pokémon over the level cap, the harness loads the moment before it. Such battles still count as won in the tables.

Intervals are 95% Wilson intervals. They treat decisions as independent. Decisions of one game are not, so the real uncertainty is larger.

## 4. Results

### 4.1 Progress

| Badge | Hours of play | Model calls |
|---|--:|--:|
| Boulder (Brock) | 1.07 | 322 |
| Cascade (Misty) | 2.50 | 759 |
| Thunder (Lt. Surge) | 7.66 | 2,108 |

It won 91 of 96 trainer battles, but 24 battles were taken back because of the level cap. About 2.8 of the 5.2 hours before the third badge lie between the first and the last of these battles in the three runs concerned: the same fights were won, undone and fought again until the harness learned to keep capped Pokémon out of them. That is mostly a cost of our rules and our code, not a weakness of the model.

### 4.2 Time

| Measure | Value |
|---|--:|
| Time spent waiting for the model | 77.3% |
| Wait for one call, median / 90th percentile | 3.8 s / 22.9 s |
| Tokens written per call, median / mean | 44 / 114 |

Most calls are short. The slowest fifth of them makes up 62% of the waiting.

### 4.3 Decisions

| Measure | Count | Share | 95% interval |
|---|--:|--:|--:|
| Attacks with the highest type multiplier available | 926 of 938 | 98.7% | 97.8–99.3% |
| The same, only where the attacks differ in multiplier | 211 of 223 | 94.6% | 90.8–96.9% |
| Attacks that follow the code's suggestion | 743 of 812 | 91.5% | 89.4–93.2% |

> [!IMPORTANT]
> **These numbers do not show that the model knows the type chart.** The multipliers are in its prompt, so they show that it reads them. Where a prompt gave none, after a Pokémon had fainted, we saw it reason from wrong matchups, for example that Peck is super effective against Pidgeotto. We have not counted those cases.

## 5. Two changes to the harness

> [!NOTE]
> Both compare earlier runs with later ones. The later runs also differ in other code, in the team's level and in the place in the game, so the changes are a likely cause and not a proven one.

### 5.1 Show the real moves whenever the fight changes

After a switch the model saw the new Pokémon's name but not its moves, and guessed them from the species. Since commit `0f4616c` the list is sent again at every change.

| Runs | Unknown moves | Share | 95% interval |
|---|--:|--:|--:|
| Before (9 runs, of earlier games) | 13 of 168 | 7.7% | 4.6–12.8% |
| After (7 runs) | 13 of 1,094 | 1.2% | 0.7–2.0% |

### 5.2 End a thought that goes in circles

Since commit `9dadc08` the harness reads the answer while it is written, ends it when it repeats itself, and then asks once for a single action.

| Runs | Calls | Cut off | Share of the waiting spent on them |
|---|--:|--:|--:|
| Before (4 runs) | 131 | 7 | 39% |
| After (6 runs) | 2,115 | 26 | 10% |

## 6. What this cannot tell

- **One playthrough.** There is no second game, no other model and no error bar for progress.
- **The developer was in the loop.** The code changed between the runs, often because the agent was stuck. This is a record of a human and a harness improving together, not of an agent on its own.
- **No ablation.** We never ran the same stretch with one change switched off.
- **The model may know the game.** Pokémon guides are surely in its training data.
- **Much is done by code.** The result belongs to the whole system. A scripted chain without any model can also play this game ([performance metrics](../pokemon-agent/player/docs/performance-metrics.md)), so progress alone says little about the model.

The most useful next step would be the same stretch, from the same save, several times, with one change on and off.

## 7. Compute it again

```sh
cd pokemon-agent/player
.venv/bin/python -m tools.study --until 20261231-022749     # sections 4 and 5; without --until: every run so far
```

[`tools/study.py`](../pokemon-agent/player/tools/study.py) reads `run.jsonl` and `decisions.jsonl`, which hold every prompt, thought and answer word for word. The logs of the earlier games are in the history, for example `git show caca041:pokemon-agent/player/logs/runs/20261229-003841/run.jsonl`. The "after" row of 5.2 leaves out the run `20261229-235741`, which started before the change.

## 8. Related work

- **Whole games.** Gemini Plays Pokémon completed Pokémon Blue, Yellow Legacy and Crystal with a harness refined by people between attempts. *Continual Harness* lets the agent refine its own harness [1]. The *PokéAgent Challenge* offers a benchmark with a speedrunning track in Pokémon Emerald [2]. Our loop is the human one, with a much smaller model.
- **Battles only.** *PokéLLMon* [3] and *PokéChamp* [4] play competitive battles; the second puts a language model inside a minimax search. In our harness the code gives an estimate and the model decides.
- **Without a language model.** Pleines et al. train an agent for Pokémon Red by reinforcement learning, up to Cerulean City [5].
- **Reasoning with tools.** The loop of observing, thinking and acting follows *ReAct* [6]. *Voyager* [7] lets the model write its own skills in Minecraft; ours are written by hand.

1. S. Karten, J. Zhang, T. Upaa et al. *Continual Harness: Online Adaptation for Self-Improving Foundation Agents.* 2026. [arXiv:2605.09998](https://arxiv.org/abs/2605.09998)
2. S. Karten, J. Grigsby, T. Upaa et al. *The PokeAgent Challenge: Competitive and Long-Context Learning at Scale.* 2026. [arXiv:2603.15563](https://arxiv.org/abs/2603.15563)
3. S. Hu, T. Huang, L. Liu. *PokéLLMon: A Human-Parity Agent for Pokémon Battles with Large Language Models.* 2024. [arXiv:2402.01118](https://arxiv.org/abs/2402.01118)
4. S. Karten, A. L. Nguyen, C. Jin. *PokéChamp: an Expert-level Minimax Language Agent.* 2025. [arXiv:2503.04094](https://arxiv.org/abs/2503.04094)
5. M. Pleines, D. Addis, D. Rubinstein et al. *Pokemon Red via Reinforcement Learning.* 2025. [arXiv:2502.19920](https://arxiv.org/abs/2502.19920)
6. S. Yao, J. Zhao, D. Yu et al. *ReAct: Synergizing Reasoning and Acting in Language Models.* 2022. [arXiv:2210.03629](https://arxiv.org/abs/2210.03629)
7. G. Wang, Y. Xie, Y. Jiang et al. *Voyager: An Open-Ended Embodied Agent with Large Language Models.* 2023. [arXiv:2305.16291](https://arxiv.org/abs/2305.16291)

To cite this repository, use [`CITATION.cff`](../CITATION.cff) or the "Cite this repository" button on GitHub.
