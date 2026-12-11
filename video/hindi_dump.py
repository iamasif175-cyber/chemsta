"""List the Hindi narration lines of a chapter's videos, in order, for rewriting into natural spoken Hindi.
    python3 hindi_dump.py ORG-01            -> hindi/ORG-01.todo.json  {line: ""} (lines already in hindi/ORG-01.json are kept)
"""
import sys, os, json, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "scripts"))
import engine
ch = sys.argv[1]
done = json.load(open(f"{HERE}/hindi/{ch}.json", encoding="utf-8")) if os.path.exists(f"{HERE}/hindi/{ch}.json") else {}
lines = {}
for sc in sorted(glob.glob(f"{HERE}/scripts/{ch}-[0-9][0-9].py")):
    m = engine.load.__wrapped__(sc, "hi") if hasattr(engine.load, "__wrapped__") else None
    import importlib.util
    spec = importlib.util.spec_from_file_location("v", sc); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    V = mod.VIDEOS["hi"] if hasattr(mod, "VIDEOS") else mod.VIDEO
    for s in V["scenes"]:
        for b in s.get("beats", []):
            t = (b.get("say") or "").strip()
            if t and t not in done: lines.setdefault(t, "")
json.dump(lines, open(f"{HERE}/hindi/{ch}.todo.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(len(lines), "lines to write;", len(done), "already done")
