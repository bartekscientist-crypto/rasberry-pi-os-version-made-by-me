

#!/usr/bin/env bash
# JarvisOS installer
set -euo pipefail

D="$(cd "$(dirname "$0")" && pwd)"

echo "Installing system packages..."

sudo apt update
sudo apt install -y \
    python3-venv \
    python3-picamera2 \
    python3-opencv \
    speech-dispatcher \
    espeak-ng \
    curl

echo "Setting up Python..."

python3 -m venv --system-site-packages "$D/venv"

"$D/venv/bin/pip" install -r "$D/app/requirements.txt"

"$D/venv/bin/python" -c \
'from faster_whisper import WhisperModel; WhisperModel("base.en", compute_type="int8")'

echo "Installing Ollama..."

if ! command -v ollama >/dev/null 2>&1; then
    curl -fsSL https://ollama.com/install.sh | sh
fi

echo "Creating Jarvis startup script..."

cat > "$D/start.sh" <<S
#!/usr/bin/env bash
set -e

cd "$D/app"

# Start Ollama if it isn't already running
if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
    ollama serve > "$D/ollama.log" 2>&1 &
fi

# Wait for Ollama
until curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; do
    sleep 2
done

# Download the model if necessary
if ! ollama show llama3.2:1b >/dev/null 2>&1; then
    ollama pull llama3.2:1b
fi

# Start Jarvis backend
"$D/venv/bin/uvicorn" backend.main:app --host 127.0.0.1 --port 8000 &

# Wait for Jarvis
until curl -fsS http://127.0.0.1:8000/api/status >/dev/null 2>&1; do
    sleep 1
done

# Open Jarvis interface
chromium --enable-speech-dispatcher --app=http://127.0.0.1:8000 --start-fullscreen
S

chmod +x "$D/start.sh"

echo "Setting up automatic startup..."

mkdir -p "$HOME/.config/autostart"

printf '[Desktop Entry]\nType=Application\nName=Jarvis\nExec="%s/start.sh"\n' "$D" \
> "$HOME/.config/autostart/jarvis.desktop"

echo "JarvisOS installation complete!"
