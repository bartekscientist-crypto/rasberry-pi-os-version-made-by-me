"""Offline library (SQLite full-text search) plus online learning from Wikipedia."""
import re, sqlite3, threading, time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "knowledge.db"
DOCS = ROOT / "my_docs"       # your .txt .md .pdf files
ZIMS = ROOT / "library"       # optional Kiwix .zim files
API = "https://en.wikipedia.org/w/api.php"
STOP = set("a an the is are was were be do does did how what why when where who which of in on to "
           "for and or my me i you can could should would it this that with about tell please jarvis "
           "give some explain".split())
state = {"learning": False, "message": "idle"}

def db():
    return sqlite3.connect(DB, timeout=30)

def add(source, text):
    words = text.split()
    with db() as c:
        c.execute("DELETE FROM pages WHERE source=?", (source,))
        c.executemany("INSERT INTO pages(source,body) VALUES(?,?)",
                      [(source, " ".join(words[i:i + 150])) for i in range(0, len(words), 120)])

def index_docs():
    for f in DOCS.rglob("*"):
        try:
            if f.suffix.lower() in (".txt", ".md"):
                add(f.name, f.read_text("utf-8", errors="ignore"))
            elif f.suffix.lower() == ".pdf":
                from pypdf import PdfReader
                add(f.name, " ".join(p.extract_text() or "" for p in PdfReader(f).pages))
        except Exception as e:
            print(f"Could not read {f.name}: {e}")

def keywords(q):
    return [w for w in re.findall(r"\w+", q.lower()) if w not in STOP and len(w) > 1][:8]

def _zim_passages(words):
    """Only used if you install libzim and put .zim files in library/."""
    files = list(ZIMS.glob("*.zim"))
    if not files:
        return []
    try:
        from libzim.reader import Archive
        from libzim.search import Query, Searcher
        found = []
        for f in files:
            z = Archive(f)
            for path in Searcher(z).search(Query().set_query(" ".join(words))).getResults(0, 2):
                e = z.get_entry_by_path(path)
                if e.is_redirect:
                    e = e.get_redirect_entry()
                html = bytes(e.get_item().content).decode("utf-8", "ignore")
                text = re.sub(r"<(script|style|table)[^>]*>.*?</\1>|<[^>]+>", " ", html, flags=re.S)
                found.append((f"{f.stem}: {e.title}", " ".join(text.split()[:150])))
        return found
    except Exception as e:
        print(f"ZIM search failed: {e}")
        return []

def search(question, top=3):
    words = keywords(question)
    if not words:
        return []
    with db() as c:
        rows = c.execute("SELECT source, body FROM pages WHERE pages MATCH ? ORDER BY rank LIMIT 30",
                         (" OR ".join(f'"{w}"' for w in words),)).fetchall()
    need = min(2, len(words))     # ignore passages that only match by chance
    good = [(s, b) for s, b in rows
            if sum(w in (s + " " + b).lower() for w in words) >= need]
    return (good + _zim_passages(words))[:top]

def _wiki(client, **params):
    r = client.get(API, params={"action": "query", "format": "json", **params})
    r.raise_for_status()
    return r.json().get("query", {})

def _learn(topics, limit):
    saved, seen = 0, set()
    queue = list(topics)
    try:
        with httpx.Client(timeout=30, headers={"User-Agent": "Jarvis/4.0 (personal library)"}) as h:
            while queue and saved < limit:
                hits = _wiki(h, list="search", srsearch=queue.pop(0), srlimit=1).get("search", [])
                if not hits or hits[0]["title"] in seen:
                    continue
                title = hits[0]["title"]
                seen.add(title)
                pages = _wiki(h, prop="extracts", explaintext=1, titles=title).get("pages", {})
                text = next(iter(pages.values()), {}).get("extract", "")
                if not text:
                    continue
                add(f"Wikipedia: {title}", text)
                saved += 1
                state["message"] = f"learned {saved}/{limit}: {title}"
                # explore: queue a couple of related articles
                related = _wiki(h, list="search", srsearch=f"morelike:{title}", srlimit=2)
                queue += [x["title"] for x in related.get("search", [])]
                time.sleep(1)     # be polite to Wikipedia
        state["message"] = f"done, {saved} pages saved"
    except Exception as e:
        state["message"] = f"stopped after {saved} pages (are you online?) {str(e)[:80]}"
    finally:
        state["learning"] = False

def learn(topics, limit=10):
    if state["learning"]:
        return False
    state.update(learning=True, message="starting...")
    threading.Thread(target=_learn, args=(topics, max(1, min(limit, 100))), daemon=True).start()
    return True

DOCS.mkdir(exist_ok=True)
ZIMS.mkdir(exist_ok=True)
with db() as c:
    c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(source, body)")
index_docs()
