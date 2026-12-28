#!/usr/bin/env bash
# Dựng mọi thứ không có trên GitHub: mGBA, thư viện Python, Ollama, model, file .env.
# setup/setup.sh   chạy lại bao nhiêu lần cũng được: phần nào có rồi thì bỏ qua.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"; here="$PWD"; root="$(dirname "$here")"
MGBA=0.10.5
OLLAMA=0.40.26
MODEL=mimo-v2.6:9b
MODEL_SHA=8f367423ee68d5712710ceda6a21a840ee6b4ff507065aebad155ce92789ccbc    # model-q4_K_M.gguf, 5.6 GB
# Bản gốc đầy đủ của model này, dùng khi train: https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B (revision 1f09ddcc1a0ea45751ae0dfe2af20d533168c46f)

need() { for c in "$@"; do command -v "$c" >/dev/null || { echo "Thiếu lệnh: $c (cài rồi chạy lại)"; exit 1; }; done; }
need uv git curl gcc

if [ ! -e mgba/lib/libmgba.so ]; then
  echo "== Build mGBA $MGBA"; need cmake make
  tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
  git -c advice.detachedHead=false clone -q --depth 1 --branch "$MGBA" "${MGBA_SOURCE:-https://github.com/mgba-emu/mgba.git}" "$tmp/src"
  cmake -S "$tmp/src" -B "$tmp/build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$here/mgba" -DCMAKE_INSTALL_LIBDIR=lib -DBUILD_SHARED=ON -DBUILD_STATIC=OFF \
    -DBUILD_QT=OFF -DBUILD_SDL=OFF -DBUILD_GL=OFF -DBUILD_GLES2=OFF -DBUILD_GLES3=OFF -DUSE_EPOXY=OFF -DUSE_FFMPEG=OFF -DUSE_DISCORD_RPC=OFF -DENABLE_SCRIPTING=OFF > "$tmp/log" 2>&1 || { tail -30 "$tmp/log"; exit 1; }
  cmake --build "$tmp/build" -j"$(nproc)" >> "$tmp/log" 2>&1 || { tail -30 "$tmp/log"; exit 1; }
  cmake --install "$tmp/build" >> "$tmp/log"
fi

if [ ! -x "$root/player/.venv/bin/python" ]; then
  echo "== Thư viện Python"
  uv venv -q --python 3.12 "$root/player/.venv"
  uv pip install -q --python "$root/player/.venv/bin/python" -r "$root/player/requirements.txt" -r "$root/player/requirements-test.txt"
fi
if ! ls "$root"/player/game/_mgba_native*.so >/dev/null 2>&1; then
  echo "== Cầu nối Python với mGBA"
  (cd "$root/player"; .venv/bin/python -m game._mgba_build >/dev/null)
fi

if [ ! -x ollama/bin/ollama ]; then
  echo "== Ollama $OLLAMA"; need zstd
  mkdir -p ollama; curl -fL "https://github.com/ollama/ollama/releases/download/v$OLLAMA/ollama-linux-amd64.tar.zst" | zstd -d | tar -x -C ollama
fi
if [ ! -e "models/blobs/sha256-$MODEL_SHA" ]; then
  echo "== Model $MODEL"
  curl -sf http://127.0.0.1:11434/api/version >/dev/null || { ./start-model.sh > ollama/serve.log 2>&1 & server=$!; sleep 3; }
  ./ollama/bin/ollama pull "$MODEL"
  [ -z "${server:-}" ] || kill "$server"
  [ -e "models/blobs/sha256-$MODEL_SHA" ] || echo "Lưu ý: $MODEL trên mạng đã đổi, không còn đúng bản từng dùng ở đây."
fi

if [ ! -e "$root/player/.env" ]; then
  rom="$(find "$root/roms" -name '*.gba' | head -1)"
  sed "s#^ROM_PATH=.*#ROM_PATH=\"$rom\"#" "$root/player/.env.example" > "$root/player/.env"
  [ -n "$rom" ] || echo "Chép ROM LeafGreen (US, v1.1) vào roms/ rồi ghi đường dẫn vào ROM_PATH trong player/.env."
fi
echo "Xong. Chạy: ./play.sh <file .sav>  hoặc  ./play.sh new"
