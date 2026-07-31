#!/bin/zsh
set -euo pipefail

cutoff="${TEACHME_AUTORUN_CUTOFF:-202609110000}"

is_past_cutoff() {
  [[ "$(/bin/date +%Y%m%d%H%M)" -ge "$cutoff" ]]
}

while true; do
  if is_past_cutoff; then
    exit 0
  fi

  if /usr/sbin/lsof -iTCP:11434 -sTCP:LISTEN >/dev/null 2>&1; then
    /bin/sleep 30
    continue
  fi

  /Applications/Ollama.app/Contents/Resources/ollama serve &
  child_pid=$!

  while /bin/kill -0 "$child_pid" >/dev/null 2>&1; do
    if is_past_cutoff; then
      /bin/kill "$child_pid" >/dev/null 2>&1 || true
      /bin/wait "$child_pid" >/dev/null 2>&1 || true
      exit 0
    fi
    /bin/sleep 10
  done

  /bin/wait "$child_pid" >/dev/null 2>&1 || true
  /bin/sleep 3
done
