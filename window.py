"""JARVIS in its own window."""
import builtins, queue, threading, tkinter as tk
from tkinter.scrolledtext import ScrolledText
import jarvis

lines = queue.Queue()
real_print = builtins.print

def show(*args, **kw):
    lines.put(" ".join(str(a) for a in args))

jarvis.print = show  # send Jarvis's messages to the window

root = tk.Tk()
root.title("JARVIS")
root.geometry("360x220-20-60")  # small, bottom right
if not jarvis.WIN:
    root.protocol("WM_DELETE_WINDOW", root.iconify)  # closing only minimises
log = ScrolledText(root, bg="#06121f", fg="#4fd8ff", font=("Consolas", 10), height=1, state="disabled")
entry = tk.Entry(root, font=("Consolas", 11))
entry.pack(side="bottom", fill="x", padx=6, pady=6)
log.pack(fill="both", expand=True)

def send(event=None):
    cmd = entry.get().lower().strip()
    if "jarvis mode" not in cmd:
        cmd = cmd.removeprefix("jarvis").strip(" ,")
    entry.delete(0, "end")
    if cmd:
        show("You:", cmd)
        threading.Thread(target=jarvis.handle, args=(cmd,), daemon=True).start()

def refresh():
    while not lines.empty():
        log.config(state="normal")
        log.insert("end", lines.get() + "\n")
        log.config(state="disabled")
        log.see("end")
    root.after(100, refresh)

def listen():
    try:
        jarvis.main()
    except Exception as e:
        show("Microphone or voice error:", e)

entry.bind("<Return>", send)
entry.focus()
brain = jarvis.start_brain()
threading.Thread(target=listen, daemon=True).start()
refresh()
root.mainloop()
brain.terminate()
