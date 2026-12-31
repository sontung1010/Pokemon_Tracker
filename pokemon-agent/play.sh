#!/usr/bin/env bash
# ./play.sh my-team.sav   play from a save (the original file is never changed)
# ./play.sh new           start a new game
# ./play.sh resume        carry on from where the last run stopped
# ./play.sh window        only open the window again
# While it plays, agent-saves/ always has its progress as a normal .sav with the name of your file, to play on yourself.
# The game plays only while you have pressed "Continue" and the window is open.
# Closing the window saves and ends everything: the game, the model and the window's server.
set -e
here="$(dirname "$(readlink -f "$0")")"; agent="$here/player"; url=http://127.0.0.1:8765
feed="/dev/shm/pokemon-agent-$(id -u)"
launching() { curl -sf -m 5 -X POST -H "X-Pokemon-Agent: 1" "$url/launching" >/dev/null || true; }      # do not end everything while this starts
window() {
  [ -z "${NO_WINDOW:-}" ] || return 0
  for p in $(pgrep -f "^python3 $here/dashboard/server.py 8765"); do                # its program is newer than it is: replace it
    [ $(($(date +%s) - $(ps -o etimes= -p "$p"))) -ge "$(stat -c %Y "$here/dashboard/server.py")" ] && continue
    kill "$p"; while kill -0 "$p" 2>/dev/null; do sleep 0.1; done
  done
  curl -sf "$url/state" >/dev/null || { nohup setsid python3 "$here/dashboard/server.py" 8765 > "$here/dashboard/server.log" 2>&1 < /dev/null & 
    for _ in $(seq 20); do curl -sf "$url/state" >/dev/null && break; sleep 0.2; done; }
  launching
  if wmctrl -l 2>/dev/null | grep -q "Pokémon agent$"; then return 0; fi          # it is open already
  if command -v google-chrome >/dev/null; then nohup setsid google-chrome --app="$url" --window-size=1400,960 >/dev/null 2>&1 < /dev/null &
  else xdg-open "$url" >/dev/null 2>&1 & fi
}
running() { for p in $(pgrep -f 'python main\.py'); do [ "$(readlink "/proc/$p/cwd")" = "$agent" ] && return 0; done; return 1; }
[ "${1:-}" = window ] && { window; exit 0; }
launching
if running; then echo "The agent is already running."; window; exit 0; fi
rom="$(sed -n 's/^ROM_PATH="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' "$agent/.env")"
[ -f "$rom" ] || { echo "ROM not found: $rom (set ROM_PATH in $agent/.env)"; exit 1; }
case "${1:-}" in
  new) export START_NEW_GAME=true ;;
  resume) export RESUME=latest ;;
  "") sed -n 2,6p "$0"; exit 1 ;;
  *) [ -f "$1" ] || { echo "No such save: $1"; exit 1; }
     name="$(basename "${1%.*}")"; export START_FROM_SAVE="$agent/saves/$name-$(date +%Y%m%d-%H%M%S).sav"; mkdir -p "$agent/saves"
     cp -- "$1" "$START_FROM_SAVE"; echo "Your file is never changed. The agent's progress: $here/agent-saves/$name.sav" ;;
esac
up() { curl -sf http://127.0.0.1:11434/api/version >/dev/null; }
up || { echo "Starting the model..."; nohup setsid "$here/setup/start-model.sh" > "$here/setup/ollama/serve.log" 2>&1 < /dev/null & for _ in $(seq 30); do up && break; sleep 1; done; }
up || { echo "The model did not start: see $here/setup/ollama/serve.log"; exit 1; }
# After the computer has slept, the NVIDIA driver may refuse CUDA: the model then runs on the CPU, many times slower
if command -v nvidia-smi >/dev/null && ! python3 -c 'import ctypes, sys; sys.exit(ctypes.CDLL("libcuda.so.1").cuInit(0) != 0)' 2>/dev/null; then
  echo "The graphics card cannot be used right now (usually after the computer slept): the agent will be very slow. Fix: sudo rmmod nvidia_uvm && sudo modprobe nvidia_uvm, then restart the model (or restart the computer)."
fi
mkdir -p "$agent/logs"; mkdir -p -m 700 "$feed"
[ -n "${PLAY_NOW:-}" ] || echo '{"paused": true, "fps": 360}' > "$feed/control.json"          # it loads, then waits for "Continue" in the window
cd "$agent"; nohup setsid .venv/bin/python main.py > logs/console.log 2>&1 < /dev/null &
window
[ -n "${NO_WINDOW:-}" ] || echo "Press \"Continue\" in the window to play."
echo "Running. Log: $agent/logs/console.log"
