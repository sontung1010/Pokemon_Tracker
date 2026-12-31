#!/usr/bin/env bash
# Sets up everything that is not on GitHub: mGBA, the Python packages, Ollama, the model, the .env file.
# setup/setup.sh   run it as often as you like: it skips what is already there.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"; here="$PWD"; root="$(dirname "$here")"
MGBA=0.10.5
OLLAMA=0.40.26
MODEL=mimo-v2.6:9b
MODEL_SHA=8f367423ee68d5712710ceda6a21a840ee6b4ff507065aebad155ce92789ccbc    # model-q4_K_M.gguf, 5.6 GB
# The full original of this model, needed for training: https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B (revision 1f09ddcc1a0ea45751ae0dfe2af20d533168c46f)

need() { for c in "$@"; do command -v "$c" >/dev/null || { echo "Missing command: $c (install it, then run this again)"; exit 1; }; done; }
need uv git curl gcc
tmp="$(mktemp -d)"; server=""
trap 'rm -rf "$tmp"; [ -z "$server" ] || kill "$server" 2>/dev/null || true' EXIT

if [ ! -e mgba/lib/libmgba.so ]; then
  echo "== Build mGBA $MGBA"; need cmake make
  git -c advice.detachedHead=false clone -q --depth 1 --branch "$MGBA" "${MGBA_SOURCE:-https://github.com/mgba-emu/mgba.git}" "$tmp/src"
  cmake -S "$tmp/src" -B "$tmp/build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$here/mgba" -DCMAKE_INSTALL_LIBDIR=lib -DBUILD_SHARED=ON -DBUILD_STATIC=OFF \
    -DBUILD_QT=OFF -DBUILD_SDL=OFF -DBUILD_GL=OFF -DBUILD_GLES2=OFF -DBUILD_GLES3=OFF -DUSE_EPOXY=OFF -DUSE_FFMPEG=OFF -DUSE_DISCORD_RPC=OFF -DENABLE_SCRIPTING=OFF > "$tmp/log" 2>&1 || { tail -30 "$tmp/log"; exit 1; }
  cmake --build "$tmp/build" -j"$(nproc)" >> "$tmp/log" 2>&1 || { tail -30 "$tmp/log"; exit 1; }
  cmake --install "$tmp/build" >> "$tmp/log"
  rm -rf mgba/share          # shaders and documents of the version with a window
fi

if ! "$root/player/.venv/bin/python" -c 'import cffi, dotenv, openai, pygame, pytest, rich, xdist' >/dev/null 2>&1; then       # missing, or the last install was cut off halfway
  echo "== Python packages"
  [ -x "$root/player/.venv/bin/python" ] || uv venv -q --clear --python 3.12 "$root/player/.venv"
  uv pip install -q --python "$root/player/.venv/bin/python" -r "$root/player/requirements.txt" -r "$root/player/requirements-test.txt"
fi
if ! ls "$root"/player/game/_mgba_native*.so >/dev/null 2>&1; then
  echo "== Python binding for mGBA"
  (cd "$root/player"; .venv/bin/python -m game._mgba_build >/dev/null)
fi

if [ ! -x ollama/bin/ollama ]; then
  echo "== Ollama $OLLAMA"; need zstd
  # The package has the libraries for both CUDA 12 and 13, more than 1 GB each: take only the set this machine uses. Cards older than Turing (below 7.5) cannot run CUDA 13.
  skip='cuda_v1[23]'           # no NVIDIA card
  if command -v nvidia-smi >/dev/null; then
    cuda="$(nvidia-smi | sed -n 's/.*CUDA Version: \([0-9]*\).*/\1/p')"; chip="$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | sort -V | head -1)"
    if [ "${cuda:-0}" -ge 13 ] && [ "$(printf '7.5\n%s\n' "$chip" | sort -V | head -1)" = 7.5 ]; then skip=cuda_v12; else skip=cuda_v13; fi
  fi
  rm -rf ollama.part; mkdir ollama.part          # becomes ollama/ only when the download is complete
  curl -fL "https://github.com/ollama/ollama/releases/download/v$OLLAMA/ollama-linux-amd64.tar.zst" | zstd -d | tar -x -C ollama.part --exclude="*/$skip"
  rm -rf ollama; mv ollama.part ollama
fi
if [ ! -e "models/blobs/sha256-$MODEL_SHA" ]; then
  echo "== Model $MODEL"
  curl -sf http://127.0.0.1:11434/api/version >/dev/null || {
    ./start-model.sh > ollama/serve.log 2>&1 & server=$!
    for _ in $(seq 30); do curl -sf http://127.0.0.1:11434/api/version >/dev/null && break; sleep 0.5; done; }
  ./ollama/bin/ollama pull "$MODEL"
  [ -e "models/blobs/sha256-$MODEL_SHA" ] || echo "Note: $MODEL has changed online and is no longer the exact version used here."
fi

if [ ! -e "$root/player/.env" ]; then
  rom="$(find "$root/roms" -name '*.gba' | head -1)"
  sed "s#^ROM_PATH=.*#ROM_PATH=\"$rom\"#" "$root/player/.env.example" > "$root/player/.env"
  [ -n "$rom" ] || echo "Copy your LeafGreen ROM (US, v1.1) into roms/, then write its path in ROM_PATH in player/.env."
fi
echo "Done. Run: ./play.sh <file .sav>  or  ./play.sh new"
