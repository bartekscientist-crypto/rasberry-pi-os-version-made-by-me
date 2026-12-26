@echo off
cd /d "%~dp0"
set "JARVIS_HOME=%~dp0win"
if not exist win\venv py -m venv win\venv || goto fail
win\venv\Scripts\python -m pip install vosk sounddevice piper-tts || goto fail
if not exist win\voices mkdir win\voices
if not exist win\model (
  curl -fL -o win\model.zip https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip || goto fail
  tar -xf win\model.zip -C win || goto fail
  ren win\vosk-model-small-en-us-0.15 model
)
win\venv\Scripts\python -m piper.download_voices en_GB-alan-medium --data-dir win\voices || goto fail
if not exist app\venv py -m venv app\venv || goto fail
app\venv\Scripts\python -m pip install -r app\requirements.txt || goto fail
win\venv\Scripts\python window.py
:fail
pause
