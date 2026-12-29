#!/usr/bin/env bash
# Starts the local model server. Leave this window open while the agent plays; Ctrl+C stops it.
cd "$(dirname "$(readlink -f "$0")")"
export OLLAMA_MODELS="$PWD/models" OLLAMA_HOST=127.0.0.1:11434 OLLAMA_CONTEXT_LENGTH=24576          # the same as CONTEXT_TOKENS in ../player/.env
export OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 OLLAMA_NUM_PARALLEL=1 OLLAMA_KEEP_ALIVE=30m
# VRAM_MB = the most graphics memory it may take; the rest of the model stays in normal memory. When less is free, it takes less.
# Measured on an RTX 4060 laptop: 5000 = 22 tokens/s | 4200 = 16 | 3300 = 12 | 2200 = 9 | 0 = 6 (0.4 GB, only to read prompts) | 6000 (everything) = 27
limit="${VRAM_MB:-5000}"
free="$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits 2>/dev/null | head -1 || true)"
[[ "$free" =~ ^[0-9]+$ ]] || free=0
[ "$limit" -le $((free - 300)) ] || limit=$((free - 300))
layers=$(((limit - 1130) / 138)); [ "$layers" -ge 0 ] || layers=0          # the first layer takes 1.2 GB, every other one 138 MB
echo "Graphics memory: at most $limit MB, $layers of 33 layers"
export LLAMA_ARG_N_GPU_LAYERS="$layers" LLAMA_ARG_MMPROJ_OFFLOAD=0          # the second: the part that sees pictures, which the agent does not use
exec ./ollama/bin/ollama serve
