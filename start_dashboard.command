#!/bin/bash
# Mac or Linux: double-click, or run  bash start_dashboard.command
# The Python packages go to a folder in the home directory, because iCloud can move files out of Documents and then nothing starts.
cd "$(dirname "$0")" || exit 1
V="$HOME/.usd-eur-website"
echo "USD/EUR website is starting..."
if [ ! -f "$V/ready" ]; then
  P=""
  for v in python3.13 python3.12 python3; do
    if command -v "$v" >/dev/null && "$v" -c 'import sys; sys.exit(sys.version_info < (3, 12))'; then P="$v"; break; fi
  done
  if [ -z "$P" ]; then echo "Python 3.12 or newer is missing. Install it from https://www.python.org/downloads/ and start again."; exit 1; fi
  FREE=$(df -Pm "$HOME" | awk 'NR==2 {print $4}')
  echo "Free disk space: $FREE MB"
  if [ "$FREE" -lt 1000 ]; then echo "Not enough space. Free at least 1000 MB (empty the Trash, delete large files) and start again."; exit 1; fi
  echo "First start: installing with $P. This takes a few minutes, you will see the progress below."
  rm -rf "$V"
  "$P" -m venv "$V" && "$V/bin/python" -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt && touch "$V/ready" || { echo "Installation failed. Check the internet connection and start again."; exit 1; }
fi
echo "Loading..."
exec "$V/bin/python" live/server.py
