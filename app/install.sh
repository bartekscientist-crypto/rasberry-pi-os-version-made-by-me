#!/usr/bin/env bash
# On the Pi: bash install.sh   (Hailo first: sudo apt install dkms hailo-all)
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
sudo apt update
sudo apt install -y python3-venv python3-picamera2 python3-opencv speech-dispatcher espeak-ng curl
python3 -m venv --system-site-packages "$D/venv"
"$D/venv/bin/pip" install -r "$D/requirements.txt"
"$D/venv/bin/python" -c 'from faster_whisper import WhisperModel; WhisperModel("base.en", compute_type="int8")'
command -v ollama >/dev/null || curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2:1b
cat > "$D/start.sh" <<S
#!/usr/bin/env bash
cd "$D"
venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000 &
until curl -s http://127.0.0.1:8000/api/status >/dev/null; do sleep 1; done
chromium --enable-speech-dispatcher --app=http://127.0.0.1:8000 --start-fullscreen
S
chmod +x "$D/start.sh"
mkdir -p "$HOME/.config/autostart"
printf '[Desktop Entry]\nType=Application\nName=Jarvis\nExec="%s/start.sh"\n' "$D" > "$HOME/.config/autostart/jarvis.desktop"
echo "Done. Reboot to start Jarvis."
