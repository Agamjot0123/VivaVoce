#!/usr/bin/env bash
# Turn the local VivaVoce site on/off. Usage: scripts/site.sh [on|off|toggle|status]
# "on" runs `make dev` in the foreground (API :8000 + web :3000); "off" frees both ports.
cd "$(dirname "$0")/.."
# Windows-launched shells skip .bashrc, so load nvm's Node 24 instead of /usr/bin/node.
[ -s "$HOME/.nvm/nvm.sh" ] && . "$HOME/.nvm/nvm.sh" >/dev/null
up() { fuser 3000/tcp 8000/tcp >/dev/null 2>&1; }

case "${1:-toggle}" in
  on)     up && { echo "Already running: http://localhost:3000"; exit 0; }
          exec make dev ;;
  off)    fuser -k -TERM 3000/tcp 8000/tcp >/dev/null 2>&1; pkill -f 'next dev' ; echo "VivaVoce stopped." ;;
  status) up && echo on || echo off ;;
  toggle) up && exec "$0" off || exec "$0" on ;;
  *)      echo "usage: $0 [on|off|toggle|status]"; exit 1 ;;
esac
