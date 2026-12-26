# Jarvis 4.0

## Run on Windows 10
1. Install Python 3 and Ollama, then run: ollama pull llama3.2:1b
2. Double-click run-windows.bat

## Run on the Pi
bash install.sh  (Hailo first: sudo apt install dkms hailo-all)

## Knowledge
- Online: Settings > Learn. Type topics; Jarvis saves Wikipedia pages and related ones.
- Offline: chat as normal. It searches what it saved.
- Your files: put .txt .md .pdf in my_docs/ and restart.
- Optional Kiwix: pip install libzim, then put .zim files in library/.

Chat, memory and tasks need no API keys. Not yet tested with mic, camera or Hailo.
