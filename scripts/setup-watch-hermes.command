#!/bin/bash
# Interactive Mac launcher for both current and older Watch builds.
set -eu
cd "$(dirname "$0")"
runtime_dir=${CRONICLE_HERMES_AGENT_HOME:-"$HOME/.hermes/hermes-agent"}
if [[ ! -x "$runtime_dir/venv/bin/python" ]]; then
    echo "Hermes is needed on this Mac. Install Hermes, or set CRONICLE_HERMES_AGENT_HOME to its source directory."
    echo "https://github.com/NousResearch/hermes-agent"
    exit 1
fi

echo "Open Voice on your Watch. Which setup screen do you see?"
echo "1. Connect OpenAI, or a URL and access code after recording"
echo "2. Connect voice with a Setup invitation field"
read -r -p "Choose 1 or 2 [1]: " screen
case "${screen:-1}" in
    1) setup_option=--watch-settings ;;
    2) setup_option=--pair-watch ;;
    *) echo "Run setup again and choose the screen on your Watch."; exit 1 ;;
esac

echo "Use the HTTPS address that reaches this Mac's Cronicle gateway."
echo "If you use Tailscale, 'tailscale serve status' shows existing routes."
echo "With an unused HTTPS listener and a Watch route into your tailnet, run this in a second terminal:"
echo "  tailscale serve --bg http://127.0.0.1:8765"
read -r -p "Gateway hostname or HTTPS address: " address
host=${address#https://}
host=${host%/}
host=${host%/ambient}
if [[ -z "$host" || "$host" == *"/"* ]]; then
    echo "Enter an HTTPS gateway hostname, optionally followed by /ambient."
    exit 1
fi

venv="$(dirname "$PWD")/.venv-ambient"
if [[ ! -x "$venv/bin/python" ]]; then
    python3 -m venv "$venv"
fi
if ! "$venv/bin/python" -c 'import faster_whisper' >/dev/null 2>&1; then
    "$venv/bin/python" -m pip install faster-whisper
fi
exec "$venv/bin/python" ambient-gateway.py --backend hermes "$setup_option" "$host"
