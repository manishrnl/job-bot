#!/usr/bin/env bash
# One-time setup: virtualenv + dependencies + headless Chromium (used for PDF rendering)
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
./.venv/bin/pip install -q --upgrade pip
./.venv/bin/pip install -q -r requirements.txt
./.venv/bin/python -m playwright install chromium
if [ ! -f .env ]; then cp .env.example .env; fi
./.venv/bin/python -c "from jobbot.config import initialize_settings; initialize_settings()"
chmod +x jb
echo "Done. Next: add API credentials to .env, edit settings/, then run ./jb init /path/to/linkedin_profile.pdf"
