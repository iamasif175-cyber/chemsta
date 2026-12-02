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
def quiz(q, opts, answer, say_q, say_a, hold=5.0):
    return {"kind": "quiz", "q": q, "opts": opts, "answer": answer, "say_q": say_q, "say_a": say_a, "hold": hold}
def end(t, sub, say): return {"kind": "end", "title": t, "sub": sub, "say": say}

COL = ["#3B3FB0", "#9C36B5", "#E64980"]

def build(tid, chapter, topic_label, scenes):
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
                          "beats": [{"say": s["say_q"][lang]}, {"hold": s["hold"]}, {"say": s["say_a"][lang]}]})
        out[lang] = {"id": f"{tid}_{lang}", "lang": lang, "chapter": chapter, "topic_label": topic_label,
                     "labels": {"next": L["next"], "quick": L["quick"]}, "scenes": V}
    return out
