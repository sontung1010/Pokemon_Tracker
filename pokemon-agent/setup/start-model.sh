#!/usr/bin/env bash
# Starts the local model server. Leave this window open while the agent plays; Ctrl+C stops it.
cd "$(dirname "$(readlink -f "$0")")"
export OLLAMA_MODELS="$PWD/models" OLLAMA_HOST=127.0.0.1:11434 OLLAMA_CONTEXT_LENGTH=32768
export OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 OLLAMA_NUM_PARALLEL=1 OLLAMA_KEEP_ALIVE=30m
exec ./ollama/bin/ollama serve
