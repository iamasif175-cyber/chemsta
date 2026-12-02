"""Add a chapter's finished videos to the app's video index (android/.../www/data/videos.js).

    python3 video/update_index.py ORG-15 <dir with ORG-15-01_en.mp4, ORG-15-01_hi.mp4, ...>

Only topics that have both an English and a Hindi file are listed; durations come from ffprobe.
Topics already in the index keep their entry unless a new file replaces them.
"""
import glob, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
JS = os.path.join(HERE, "..", "android/app/src/main/assets/www/data/videos.js")
BASE = "https://github.com/iamasif175-cyber/chemsta/releases/download"


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return round(float(out))


def main():
    cid, d = sys.argv[1], sys.argv[2]
    idx = {"base": BASE, "ch": {}}
    if os.path.exists(JS):
        txt = open(JS, encoding="utf-8").read()
        idx = json.loads(txt[txt.index("=") + 1:].rstrip().rstrip(";"))
    found = {}
    for f in glob.glob(os.path.join(d, "**", cid + "-*_*.mp4"), recursive=True):
        m = re.match(r"(.+)_(en|hi)\.mp4$", os.path.basename(f))
        if m:
            found.setdefault(m.group(1), {})[m.group(2)] = duration(f)
    ch = idx["ch"].setdefault(cid, {"tag": "v-" + cid, "t": {}})
    for t, v in found.items():
        if set(v) == {"en", "hi"}:
            ch["t"][t] = v
    ch["t"] = dict(sorted(ch["t"].items()))
    with open(JS, "w", encoding="utf-8") as f:
        f.write("/* Lesson videos streamed from GitHub releases. Written by video/update_index.py. */\n")
        f.write("APP.videos=" + json.dumps(idx, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(cid, "topics in index:", ", ".join(ch["t"]))


if __name__ == "__main__":
    main()
