"""Bilingual video script builder: write each line once in English and once in Hindi, get two VIDEO dicts.

Hindi narration rule (Asif): technical terms are spoken as English words written in Devanagari
(स्लो स्टेप, ट्रांज़िशन स्टेट, बैरियर); everything else in Hindi. On-screen text is Hinglish.
"""
import os as _os
FIG = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "figures") + "/"   # figures/<chapter>/<file>.svg

LAB = {"en": {"next": "NEXT TOPIC", "quick": "Quick question", "ex": "Worked example {i} of {n}"},
       "hi": {"next": "अगला टॉपिक", "quick": "छोटा सवाल", "ex": "हल किया उदाहरण {i} / {n}"}}

def S(en, hi): return {"en": en, "hi": hi}

def title(kicker, t, sub, say): return {"kind": "title", "kicker": kicker, "title": t, "sub": sub, "say": say}
def concept(heading, beats, fig=None, wide=True, fig_beats=(0, None), big=None):
    """beats: list of (say_en, say_hi, [(kind, show_en, show_hi), ...])"""
    return {"kind": "concept", "heading": heading, "beats": beats, "fig": fig, "wide": wide, "fig_beats": fig_beats, "big": big}
def example(q, intro, steps, ans, mols=None, tag=""):
    """q = (en, hi); intro = (say_en, say_hi); steps = [(show_en, show_hi, say_en, say_hi)]; ans = same 4-tuple"""
    return {"kind": "example", "q": q, "intro": intro, "steps": steps, "ans": ans, "mols": mols or [], "tag": tag}
def recap(heading, cards):
    """cards = [(title, text_en, text_hi, colour, say_en, say_hi)]"""
    return {"kind": "recap", "heading": heading, "cards": cards}
def quiz(q, opts, answer, say_q, say_a, hold=3.0):
    return {"kind": "quiz", "q": q, "opts": opts, "answer": answer, "say_q": say_q, "say_a": say_a, "hold": hold}
def end(t, sub, say): return {"kind": "end", "title": t, "sub": sub, "say": say}

COL = ["#3B3FB0", "#9C36B5", "#E64980"]

# ---------------------------------------------------------------- minimum length (Asif: every video at least 5 min)
MIN_SEC = 318          # estimated English length to reach; Hindi always runs longer
DATA = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data") + "/"
# seconds ≈ a·words + b·beats + c·scenes + d + holds, fitted on the 26 published ORG-14..18 videos (±7 s)
FIT = {"en": (0.2677, 2.004, -1.028, 2.65), "hi": (0.3225, 2.668, -2.359, 7.29)}

def estimate(video, lang):
    from speech import clean
    a, b, c, d = FIT[lang]; w = n = h = 0
    for sc in video["scenes"]:
        for bt in sc["beats"]:
            n += 1; h += bt.get("hold", 0)
            if "say" in bt: w += len(clean(bt["say"]).split())
    return a * w + b * n + c * len(video["scenes"]) + d + h

def _key(t):
    import re
    return set(re.findall(r"[a-z0-9]{3,}", t.lower()))

def _similar(a, b):
    A, B = _key(a), _key(b)
    return bool(A and B) and len(A & B) / min(len(A), len(B)) > 0.6

def _extra_scenes(tid, chapter, scenes):
    """Worked examples and practice questions from the chapter content (video/data/<chapter>.json),
    skipping any already in the hand-written script. Alternates example, practice, example, ..."""
    import json
    p = DATA + tid.rsplit("-", 1)[0] + ".json"
    if not _os.path.exists(p): return []
    T = json.load(open(p, encoding="utf-8"))["topics"].get(tid, {})
    en = lambda x: x["en"] if isinstance(x, dict) else x[0]
    have = [en(s["q"]) for s in scenes if s["kind"] in ("example", "quiz")]
    exs, prs = [], []
    def _canon(smi):
        try:
            from rdkit import Chem
            m = Chem.MolFromSmiles(smi); return Chem.MolToSmiles(m) if m else smi
        except Exception: return smi
    shown = {_canon(m[0]) for s in scenes if s["kind"] == "example" for m in (s.get("mols") or [])[-1:]}
    shown_ans = [s["ans"][0] for s in scenes if s["kind"] == "example" and s.get("ans")]
    for e in T.get("examples", []):
        if any(_similar(e["q"]["en"], h) for h in have): continue
        last = (e.get("mols") or [])[-1:]
        if last and _canon(last[0][0]) in shown: continue                 # same product as a scripted example
        if any(_similar(e["a"]["en"], a) for a in shown_ans): continue
        steps = [(st["en"], st["hi"], st["en"], st["hi"]) for st in e["steps"]]
        exs.append(example(S(e["q"]["en"], e["q"]["hi"]),
                           S("Let's work through another example. " + e["q"]["en"], "एक और example हल करते हैं। " + e["q"]["hi"]),
                           steps, (e["a"]["en"], e["a"]["hi"], "So, the answer: " + e["a"]["en"], "तो answer है: " + e["a"]["hi"]),
                           mols=[tuple(m) for m in e.get("mols", [])]))
        have.append(e["q"]["en"])
    have = [en(s["q"]) for s in scenes if s["kind"] in ("example", "quiz")]     # practice: compare with the script only
    for q in T.get("questions", []):
        if any(_similar(q["stem"]["en"], h) for h in have): continue
        sol_en = " ".join(st["en"] for st in q["steps"]); sol_hi = " ".join(st["hi"] for st in q["steps"])
        if q.get("why_not"): sol_en += " Why not the others? " + q["why_not"]["en"]; sol_hi += " बाकी options क्यों नहीं? " + q["why_not"]["hi"]
        if q.get("mistake"): sol_en += " A common mistake: " + q["mistake"]["en"]; sol_hi += " एक common mistake: " + q["mistake"]["hi"]
        if q.get("options") and isinstance(q["answer"], str) and len(q["options"]) <= 4:
            keys = "ABCD"; i = keys.index(q["answer"]) if q["answer"] in keys else 0
            o = q["options"]
            read_en = " ".join(f"Option {keys[j]}: {x['en']}." for j, x in enumerate(o))
            read_hi = " ".join(f"Option {keys[j]}: {x['hi']}।" for j, x in enumerate(o))
            prs.append(quiz({"en": q["stem"]["en"], "hi": q["stem"]["hi"]}, o, i,
                            {"en": "Practice question. " + q["stem"]["en"] + " " + read_en + " Pause the video and pick your answer.",
                             "hi": "Practice सवाल। " + q["stem"]["hi"] + " " + read_hi + " वीडियो रोककर अपना answer चुनिए।"},
                            {"en": f"The answer is {keys[i]}. {o[i]['en']}. {sol_en}",
                             "hi": f"सही answer है {keys[i]}। {o[i]['hi']}। {sol_hi}"}, hold=3.0))
        elif q["steps"]:
            ans = q["answer"] if isinstance(q["answer"], dict) else {"en": str(q["answer"]), "hi": str(q["answer"])}
            steps = [(st["en"], st["hi"], st["en"], st["hi"]) for st in q["steps"]]
            prs.append(example(S(q["stem"]["en"], q["stem"]["hi"]),
                               S("Now a practice problem. " + q["stem"]["en"] + " Try it yourself first.",
                                "अब एक practice problem। " + q["stem"]["hi"] + " पहले खुद try कीजिए।"),
                               steps, (ans["en"], q.get("answer_hi") or ans["hi"], "Answer: " + ans["en"], "Answer: " + ans["hi"]), tag="Practice"))
        have.append(q["stem"]["en"])
    out = []
    while exs or prs:
        if exs: out.append(exs.pop(0))
        if prs: out.append(prs.pop(0))
    return out

def _sentences(text, lang):
    """Split a paragraph into narration beats that each fit in two caption lines (about 30 words)."""
    import re
    parts = [p for p in re.split(r"(?<=[.!?।])\s+", text.strip()) if p]
    pieces = []
    for p in parts:                       # break very long sentences at a semicolon or comma near the middle
        while len(p.split()) > 32:
            w = p.split(); mid = len(w) // 2
            cut = next((i for d in range(mid) for i in (mid - d, mid + d) if 0 < i < len(w) and w[i - 1][-1:] in ";,:"), mid)
            pieces.append(" ".join(w[:cut])); p = " ".join(w[cut:])
        pieces.append(p)
    beats, cur = [], ""
    for p in pieces:                      # join short sentences, up to ~30 words per beat
        if cur and len((cur + " " + p).split()) > 30:
            beats.append(cur); cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur: beats.append(cur)
    return beats

def _lesson_scenes(tid, used=()):
    """The written lesson read aloud, section by section: heading, the lesson figure, the key point on screen."""
    import json
    cid = tid.rsplit("-", 1)[0]; p = DATA + cid + ".json"
    if not _os.path.exists(p): return []
    out = []
    for sec in json.load(open(p, encoding="utf-8"))["topics"].get(tid, {}).get("lesson", []):
        en = [b for para in sec["paras"] for b in _sentences(para["en"], "en")]
        hi = [b for para in sec["paras"] for b in _sentences(para["hi"], "hi")]
        n = max(len(en), len(hi))
        en += [""] * (n - len(en)); hi += [""] * (n - len(hi))
        # merge into equal beat counts; key point appears on the last beat
        def _pt(x, lim=110):
            x = x.strip()
            return x if len(x) <= lim else x[:lim].rsplit(" ", 1)[0] + " …"
        beats = [(en[i] or ".", hi[i] or "।", [("pt", _pt(en[i]), _pt(hi[i]))] if (en[i] or hi[i]) else []) for i in range(n)]
        if sec.get("key"):
            beats.append(("Key point. " + sec["key"]["en"], "Key point। " + sec["key"]["hi"], [("key", sec["key"]["en"], sec["key"]["hi"])]))
        cands = [FIG + cid + "/" + f + ".svg" for f in sec.get("figs", [])]
        cands = [c for c in cands if _os.path.exists(c)]
        fresh = [c for c in cands if _os.path.basename(c) not in used]     # prefer figures the video has not shown
        order = fresh + [c for c in cands if c not in fresh]
        parts = [beats[i:i + 3] for i in range(0, len(beats), 3)]          # short parts, so the screen moves on
        if len(parts) > 1 and len(parts[-1]) == 1: last = parts.pop(); parts[-1] += last
        group = []
        for j, pb in enumerate(parts):
            fig = order[j] if j < len(order) else None       # each figure once; later parts show the text large
            if fig: used = set(used) | {_os.path.basename(fig)}
            h = sec["heading"]
            head = S(h["en"] + (f" ({j + 1}/{len(parts)})" if len(parts) > 1 else ""), h["hi"] + (f" ({j + 1}/{len(parts)})" if len(parts) > 1 else ""))
            group.append(concept(head, pb, fig=fig, wide=True, fig_beats=(0, None)))
        out.append(group)          # one section = a group of scenes, added together
    return out

def build(tid, chapter, topic_label, scenes, fill=True):
    """fill: add examples and practice questions from the chapter content until the video is at least MIN_SEC long."""
    if fill:
        scenes = list(scenes)
        at = next((i for i, s in enumerate(scenes) if s["kind"] in ("recap", "end")), len(scenes))
        extra = _extra_scenes(tid, chapter, scenes)
        at0 = at
        while extra and estimate(_build(tid, chapter, topic_label, scenes)["en"], "en") < MIN_SEC:
            scenes.insert(at, extra.pop(0)); at += 1
        lesson = _lesson_scenes(tid, {_os.path.basename(s["fig"]) for s in scenes if s.get("fig")})     # still short: read the written lesson, before the extra examples
        parts = [sc for group in lesson for sc in group]      # one part at a time: stop as soon as the video is long enough
        while parts and estimate(_build(tid, chapter, topic_label, scenes)["en"], "en") < MIN_SEC:
            scenes.insert(at0, parts.pop(0)); at0 += 1
    return _build(tid, chapter, topic_label, scenes)

def _build(tid, chapter, topic_label, scenes):
    out = {}
    nex = sum(1 for s in scenes if s["kind"] == "example")
    for lang in ("en", "hi"):
        L = LAB[lang]; k = 0 if lang == "en" else 1; V = []; ei = 0
        for s in scenes:
            kd = s["kind"]
            if kd in ("title", "end"):
                V.append({"kind": kd, "kicker": s.get("kicker", ""), "title": s["title"][lang], "sub": s["sub"][lang],
                          "beats": [{"say": s["say"][lang]}]})
            elif kd == "concept":
                beats = [{"say": b[k], "show": [(it[0], it[1 + k]) for it in (b[2] if len(b) > 2 else [])]} for b in s["beats"]]
                d = {"kind": "concept", "heading": s["heading"][lang], "beats": beats, "wide": s["wide"], "fig_beats": s["fig_beats"]}
                if s["fig"]: d["fig"] = s["fig"]
                if s["big"]: d["big"] = s["big"]
                V.append(d)
            elif kd == "example":
                ei += 1
                lab = L["ex"].format(i=ei, n=nex) + (f" · {s['tag']}" if s["tag"] else "")
                beats = [{"say": s["intro"][lang]}]
                for st in s["steps"]:
                    beats.append({"say": st[2 + k], "show": [("step", st[k])]})
                a = s["ans"]; beats.append({"say": a[2 + k], "show": [("ans", a[k])]})
                V.append({"kind": "example", "label": lab, "q": s["q"][lang], "mols": s["mols"], "beats": beats})
            elif kd == "recap":
                V.append({"kind": "recap", "heading": s["heading"][lang],
                          "beats": [{"say": c[4 + k], "show": [(c[0], c[1 + k], c[3])]} for c in s["cards"]]})
            elif kd == "quiz":
                V.append({"kind": "quiz", "q": s["q"][lang], "opts": [o[lang] for o in s["opts"]], "answer": s["answer"],
                          "think_beat": 1, "reveal_beat": 2,
                          "beats": [{"say": s["say_q"][lang]}, {"hold": min(s["hold"], 3.0)}, {"say": s["say_a"][lang]}]})
        out[lang] = {"id": f"{tid}_{lang}", "lang": lang, "chapter": chapter, "topic_label": topic_label,
                     "labels": {"next": L["next"], "quick": L["quick"]}, "scenes": V}
    return out


def lengthen(tid, videos):
    """For older scripts written as two finished VIDEO dicts: add the same extra examples, practice questions and
    lesson read-through as build(fill=True), before the recap, until the English estimate reaches MIN_SEC."""
    en_v, hi_v = videos["en"], videos["hi"]
    fake = [{"kind": "example", "q": {"en": s.get("q", "")}} for s in en_v["scenes"] if s["kind"] in ("example", "quiz")]
    pool = _extra_scenes(tid, en_v["chapter"], fake)
    lesson = [sc for g in _lesson_scenes(tid, {_os.path.basename(s["fig"]) for s in en_v["scenes"] if s.get("fig")}) for sc in g]
    at = next((i for i, s in enumerate(en_v["scenes"]) if s["kind"] in ("recap", "end")), len(en_v["scenes"]))
    nex = sum(1 for s in en_v["scenes"] if s["kind"] == "example")
    while (pool or lesson) and estimate(en_v, "en") < MIN_SEC:
        group = [pool.pop(0)] if pool else [lesson.pop(0)]
        b = _build(tid, en_v["chapter"], en_v["topic_label"], group)
        for j, sc in enumerate(group):
            for lang, V in (("en", en_v), ("hi", hi_v)):
                new = b[lang]["scenes"][j]
                if new["kind"] == "example" and sc.get("tag"): new["label"] = "x · Practice"
                V["scenes"].insert(at, new)
            at += 1
    for lang, V in (("en", en_v), ("hi", hi_v)):          # renumber "Worked example i of n", keeping any " · tag"
        exs = [s for s in V["scenes"] if s["kind"] == "example"]
        for i, s in enumerate(exs, 1):
            tag = s.get("label", "").split(" · ", 1)[1] if " · " in s.get("label", "") else ""
            s["label"] = LAB[lang]["ex"].format(i=i, n=len(exs)) + (f" · {tag}" if tag else "")
    return videos
