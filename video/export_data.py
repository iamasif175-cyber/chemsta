"""Copy a chapter's worked examples and questions into video/data/<chapter>.json for the video builder.

    python3 video/export_data.py /home/claude/chemapp/content ORG-18 [ORG-19 ...]

The video builder adds these to each topic video (extra narrated examples and practice questions)
so every video reaches the minimum length. Run it again after the chapter's content changes.
"""
import glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TAG = re.compile(r"<[^>]+>")


def clean(s):
    return TAG.sub("", s or "").strip()


def bi(d):
    if isinstance(d, dict):
        return {"en": clean(d.get("en", "")), "hi": clean(d.get("hi") or d.get("en", ""))}
    return {"en": clean(str(d)), "hi": clean(str(d))}


def main():
    root, cids = sys.argv[1], sys.argv[2:]
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    for cid in cids:
        topics = {}
        for f in sorted(glob.glob(os.path.join(root, cid, "lesson_part*.json"))):
            for tid, blocks in json.load(open(f, encoding="utf-8"))["topics"].items():
                T = topics.setdefault(tid, {"examples": [], "questions": [], "lesson": []})
                sec = "start"          # "start": before any heading; None: inside a worked-examples section
                for b in blocks:
                    t = b.get("t")
                    if t == "ex":
                        if b.get("steps"):
                            T["examples"].append({"q": bi(b["q"]), "steps": [bi(s) for s in b["steps"]], "a": bi(b["a"]),
                                                  "mols": [[m["smiles"], m.get("label", "")] for m in b.get("mols", [])][:3]})
                        continue
                    if t == "h":
                        sec = None if b["en"].lower().startswith("worked example") else {"heading": bi(b), "paras": [], "fig": None, "key": None}
                        if sec: T["lesson"].append(sec)
                        continue
                    if sec == "start" and t in ("p", "fig", "key"):
                        sec = {"heading": {"en": "The idea", "hi": "मूल idea"}, "paras": [], "fig": None, "key": None}
                        T["lesson"].append(sec)
                    if not isinstance(sec, dict):
                        continue
                    if t == "p":
                        sec["paras"].append(bi(b))
                    elif t == "fig":
                        sec.setdefault("figs", []).append(b["id"])
                        sec["fig"] = sec["fig"] or b["id"]
                    elif t == "key":
                        sec["key"] = bi(b)
        qs = json.load(open(os.path.join(root, cid, "questions.json"), encoding="utf-8"))
        qs = qs if isinstance(qs, list) else qs["questions"]
        for q in qs:
            tid = (q.get("concepts") or [q["id"]])[0][:len(cid) + 3]
            if tid not in topics:
                continue
            item = {"type": q["type"], "stem": bi(q["stem"]), "answer": q["answer"] if isinstance(q["answer"], str) else bi(q["answer"]), "answer_hi": q.get("answer_hi", ""),
                    "steps": [bi(s) for s in q.get("solution_steps", [])]}
            for k in ("why_not", "mistake"):
                if q.get(k): item[k] = bi(q[k])
            if q.get("options"):
                item["options"] = [bi(o) for o in q["options"]]
            topics[tid]["questions"].append(item)
        out = os.path.join(HERE, "data", cid + ".json")
        json.dump({"chapter": cid, "topics": topics}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        for v in topics.values():
            v["lesson"] = [x for x in v["lesson"] if x["paras"]]
        print(cid, {t: (len(v["examples"]), len(v["questions"]), len(v["lesson"])) for t, v in topics.items()})


if __name__ == "__main__":
    main()
