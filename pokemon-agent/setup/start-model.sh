#!/usr/bin/env bash
# Starts the local model server. Leave this window open while the agent plays; Ctrl+C stops it.
cd "$(dirname "$(readlink -f "$0")")"
export OLLAMA_MODELS="$PWD/models" OLLAMA_HOST=127.0.0.1:11434 OLLAMA_CONTEXT_LENGTH=32768
export OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 OLLAMA_NUM_PARALLEL=1 OLLAMA_KEEP_ALIVE=30m
# The model lives in normal memory; the graphics card only helps to read prompts. GPU_LAYERS = how many of its layers go to the card instead.
# Measured on an RTX 4060 laptop: 0 = 0.5 GB of the card, 5 tokens/s | 16 = 3.5 GB, 10/s | 24 = 4.6 GB, 15/s | 99 (all) = 5.8 GB, 27/s
export LLAMA_ARG_N_GPU_LAYERS="${GPU_LAYERS:-0}" LLAMA_ARG_MMPROJ_OFFLOAD=0          # the second: the part that sees pictures, which the agent does not use
exec ./ollama/bin/ollama serve
