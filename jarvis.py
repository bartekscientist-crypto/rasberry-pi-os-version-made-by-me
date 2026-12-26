#!/usr/bin/env python3
"""JARVIS: offline voice assistant for Raspberry Pi OS."""
import json, os, queue, re, subprocess, sys, tempfile, threading, time, urllib.request, webbrowser
from datetime import datetime
import sounddevice as sd
from vosk import Model, KaldiRecognizer

WIN = os.name == "nt"
BASE = os.getenv("JARVIS_HOME", "/opt/jarvis")
VOICE = f"{BASE}/voices/en_GB-alan-medium.onnx"
OLLAMA_MODEL = os.getenv("JARVIS_OLLAMA_MODEL", "")  # optional local AI
audio = queue.Queue()
speak_lock = threading.Lock()
muted = threading.Event()

def say(text):
    print("JARVIS:", text, flush=True)
    with speak_lock, tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "say.wav")
        muted.set()  # don't listen to ourselves
        subprocess.run([sys.executable, "-m", "piper", "-m", VOICE, "-f", wav],
                       input=text, text=True)
        if WIN:
            import winsound
            winsound.PlaySound(wav, winsound.SND_FILENAME)
        else:
            subprocess.run(["aplay", "-q", wav])
        time.sleep(0.3)
        muted.clear()

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "app")
URL = "http://127.0.0.1:8000"

def start_brain():
    exe = os.path.join(APP, "venv", "Scripts" if WIN else "bin", "python.exe" if WIN else "python")
    return subprocess.Popen([exe, "-m", "uvicorn", "backend.main:app",
                             "--host", "127.0.0.1", "--port", "8000"], cwd=APP)

def ask_ai(prompt):
    body = json.dumps({"message": prompt}).encode()
    try:
        req = urllib.request.Request(URL + "/api/chat", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)["reply"].split("Looked at:")[0]
    except Exception:
        return "My AI is not ready yet, sir."

def open_mode():
    browser = "chromium"
    if WIN:
        browser = os.path.join(os.environ["ProgramFiles(x86)"], "Microsoft", "Edge", "Application", "msedge.exe")
    profile = os.path.join(tempfile.gettempdir(), "jarvis-mode")
    args = [browser, "--app=" + URL, "--start-fullscreen", "--no-first-run", "--user-data-dir=" + profile]
    if not WIN:
        args.append("--enable-speech-dispatcher")
    return subprocess.Popen(args)

mode = None  # the running Jarvis mode window
pending = None  # shutdown or reboot awaiting confirmation

def handle(cmd):
    global pending, mode
    if pending:
        action, pending = pending, None
        if cmd in ("yes", "confirm"):
            say("Very good, sir.")
            subprocess.run(["systemctl", action])
        else:
            say("Cancelled.")
        return
    running = mode is not None and mode.poll() is None
    if "jarvis mode" in cmd or cmd in ("ok", "okay"):
        if any(w in cmd for w in ("exit", "stop", "close", "leave")):
            if running:
                mode.terminate()
            say("Leaving Jarvis mode.")
        elif not running:
            say("Jarvis mode activated.")
            mode = open_mode()
        return
    timer = re.search(r"timer for (\w+) (minute|second)", cmd)
    words = "one two three four five six seven eight nine ten".split()
    if timer and timer[1] in words:
        secs = (words.index(timer[1]) + 1) * (60 if timer[2] == "minute" else 1)
        threading.Timer(secs, say, ["Your timer is finished."]).start()
        say("Timer started.")
    elif "time" in cmd:
        say(datetime.now().strftime("It is %H:%M."))
    elif "date" in cmd or "what day" in cmd:
        say(datetime.now().strftime("It is %A, %d %B."))
    elif WIN and any(w in cmd for w in ("temperature", "volume", "shut", "reboot", "restart")):
        say("That only works on the Raspberry Pi.")
    elif "temperature" in cmd:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            say(f"My processor is at {int(f.read()) // 1000} degrees.")
    elif "open browser" in cmd or "open the browser" in cmd:
        webbrowser.open("https://www.google.com")
        say("Opening the browser.")
    elif "volume up" in cmd or "volume down" in cmd:
        step = "10%+" if "up" in cmd else "10%-"
        subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", step])
        say("Done.")
    elif "shut down" in cmd or "shutdown" in cmd:
        pending = "poweroff"; say("Shall I shut down? Say yes to confirm.")
    elif "reboot" in cmd or "restart" in cmd:
        pending = "reboot"; say("Shall I restart? Say yes to confirm.")
    else:
        say(ask_ai(cmd))

def callback(data, frames, t, status):
    if not muted.is_set():
        audio.put(bytes(data))

def main():
    rec = KaldiRecognizer(Model(f"{BASE}/model"), 16000)
    awake_until = 0
    with sd.RawInputStream(samplerate=16000, blocksize=4000, dtype="int16",
                           channels=1, callback=callback):
        say("Jarvis online.")
        while True:
            if not rec.AcceptWaveform(audio.get()):
                continue
            text = json.loads(rec.Result())["text"]
            if not text:
                continue
            print("Heard:", text, flush=True)
            if "jarvis mode" in text:
                cmd = text  # keep the whole phrase
            elif "jarvis" in text:
                cmd = text.split("jarvis", 1)[1].strip()
                if not cmd:
                    say("Yes, sir?"); awake_until = time.time() + 8; continue
            elif time.time() < awake_until or pending:
                cmd = text
            else:
                continue
            awake_until = 0
            if mode is not None and mode.poll() is None and "jarvis mode" not in cmd:
                continue
            handle(cmd)

if __name__ == "__main__":
    main()
