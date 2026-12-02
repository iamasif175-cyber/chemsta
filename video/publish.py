"""Publish a chapter's finished lesson videos to the app.

    python3 publish.py ORG-14 [--push]

1. Collects every out/<topic>_<lang>/<topic>_<lang>.mp4 for the chapter.
2. Writes the durations into the app's data/videos.js (only topics that have both languages).
3. With --push: commits the videos to a short-lived branch videos/<chapter>; the
   publish-videos workflow attaches them to the release v-<chapter> and deletes the branch.
"""
import glob, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
JS = os.path.join(REPO, "android/app/src/main/assets/www/data/videos.js")
BASE = "https://github.com/iamasif175-cyber/chemsta/releases/download"
CATALOG = os.path.join(REPO, "android/app/src/main/assets/www/data/catalog.js")


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return round(float(out))


def load_index():
    if os.path.exists(JS):
        txt = open(JS, encoding="utf-8").read()
        return json.loads(txt[txt.index("=") + 1:].rstrip().rstrip(";"))
    return {"base": BASE, "ch": {}}


def save_index(idx):
    with open(JS, "w", encoding="utf-8") as f:
        f.write("/* Lesson videos streamed from GitHub releases. Written by chemapp/video/publish.py. */\n")
        f.write("APP.videos=" + json.dumps(idx, ensure_ascii=False, separators=(",", ":")) + ";\n")


def chapter_title(cid):
    txt = open(CATALOG, encoding="utf-8").read()
    m = re.search(r'"id":"%s","n":\d+,"sym":"[^"]*","t":\{"en":"([^"]+)"' % re.escape(cid), txt)
    return m.group(1) if m else cid


def main():
    cid = sys.argv[1]
    files = sorted(glob.glob(os.path.join(HERE, "out", cid + "-*_*", cid + "-*_*.mp4")))
    topics = {}
    for f in files:
        m = re.match(r"(.+)_(en|hi)\.mp4$", os.path.basename(f))
        topics.setdefault(m.group(1), {})[m.group(2)] = f
    ready = {t: v for t, v in topics.items() if set(v) == {"en", "hi"}}
    if not ready:
        sys.exit("no topic has both languages yet")
    idx = load_index()
    tag = "v-" + cid
    idx["ch"][cid] = {"tag": tag, "t": {t: {l: duration(p) for l, p in v.items()} for t, v in sorted(ready.items())}}
    save_index(idx)
    print(f"{cid}: {len(ready)} topics in videos.js ->", ", ".join(sorted(ready)))

    if "--push" in sys.argv:
        tmp = tempfile.mkdtemp()
        url = subprocess.run(["git", "-C", REPO, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
        run = lambda *a: subprocess.run(a, cwd=tmp, check=True)
        run("git", "init", "-q", "-b", f"videos/{cid}")
        os.makedirs(os.path.join(tmp, "upload"))
        open(os.path.join(tmp, "upload/TAG"), "w").write(tag + "\n")
        open(os.path.join(tmp, "upload/TITLE"), "w").write(f"Lesson videos: {cid} {chapter_title(cid)}\n")
        for v in ready.values():
            for p in v.values():
                shutil.copy(p, os.path.join(tmp, "upload"))
        # A tiny workflow copy so the branch (which has no history in common with main) still triggers it.
        os.makedirs(os.path.join(tmp, ".github/workflows"))
        shutil.copy(os.path.join(REPO, ".github/workflows/publish-videos.yml"), os.path.join(tmp, ".github/workflows/"))
        run("git", "add", "-A")
        run("git", "-c", "user.name=Chemsta bot", "-c", "user.email=bot@chemsta.in", "commit", "-q", "-m", f"Upload {cid} lesson videos")
        run("git", "push", "-f", url, f"videos/{cid}")
        shutil.rmtree(tmp)
        print("pushed branch", f"videos/{cid}")


if __name__ == "__main__":
    main()
