"""Export all chapters into the offline app bundle.
usage: python3 scripts/export_app.py app/www
Writes data/catalog.js, data/search.js and data/ch/<ID>.js (each calls APP.put(...)).
Lesson HTML is rendered with the same block renderer as the published lessons (build_lesson.py)."""
import json, os, re, sys, runpy, html, contextlib, io
sys.path.insert(0, os.path.dirname(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else "app/www"
os.makedirs(f"{OUT}/data/ch", exist_ok=True)
E = html.escape
BR = [("ORG", "Organic chemistry", "कार्बनिक रसायन", "p"), ("INO", "Inorganic chemistry", "अकार्बनिक रसायन", "d"),
      ("OMC", "Organometallic chemistry", "Organometallic रसायन", "f"), ("SPC", "Spectroscopy", "Spectroscopy (स्पेक्ट्रोस्कोपी)", "s")]
STOP = {"and", "the", "of", "in", "to", "a", "an", "i", "ii", "iii", "iv", "v", "with", "from", "by", "for", "on", "groups", "group"}

def symbol(title, used):
    words = [w for w in re.findall(r"[A-Za-z]+", title) if w.lower() not in STOP]
    cands = []
    for w in words:
        cands.append(w[0].upper() + w[1].lower() if len(w) > 1 else w.upper())
    for w in words:
        for c in w[2:]:
            cands.append(w[0].upper() + c.lower())
    for c in cands:
        if c not in used:
            used.add(c); return c
    return title[:2]

SYM = {"ORG": "Fg Mo Dl Nu pK Sd Ca Om Ac Im Kn St Cf Sn El Ea En Ar Cj Cs Rg Ak Ad Si Rs Hr Hs Sh Cy Ds Da Sg Rr Rd Cb Me As Bo Ox Re".split(),
       "INO": "At Vs Sy Mo Ab Is Bd Hs B C N O X Cx Lf Ts Rx Ti Cr Fe Cu Ln An Nc".split(),
       "OMC": "Om Pd Tm CO Ph η Ca Cl Hy Ct Fc Bi Li Sm Ox Lg hν Pc".split(),
       "SPC": "MS IR ¹³C ¹H Sv UV T₁ 2D Xn ³¹P ¹¹B ¹⁹F Tm Rt Vb El PE Ls".split()}

UI_EN = [('<span class="hi">मुख्य बात</span>', '<span class="hi">Key idea</span>'),
         ('<span class="hi">Worked example (हल किया हुआ उदाहरण)</span>', '<span class="hi">Worked example</span>'),
         ('<span class="hi">हल देखें</span>', '<span class="hi">Show solution</span>')]
def ui_en(h):
    for a, b in UI_EN: h = h.replace(a, b)
    return h

def strip_tags(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()

y = json.load(open("syllabus_index.json"))
catalog = {"branches": []}
search = []
for code, en, hi, block_ in BR:
    used = set(); chs = []
    order = sorted(y["branches"][code]["chapters"], key=lambda c: c.get("order", 0))
    for sy in order:
        cid = sy["id"]; d = f"content/{cid}"
        if not os.path.isdir(d): continue
        sys.argv = ["build_lesson.py", d, "/tmp/_app_tmp.html"]
        with contextlib.redirect_stdout(io.StringIO()):
            g = runpy.run_path("scripts/build_lesson.py", run_name="bl")
        bi, block, question, mols, ch, C, Q, A, L = (g[k] for k in ("bi", "block", "question", "mols", "ch", "C", "Q", "A", "L"))
        g["figno"][0] = 0
        chip = lambda s: ui_en(re.sub(r'<a class="chip" href="#[^"]*"', '<span class="chip"', s).replace("</a>", "</span>"))
        intro = "".join(block(b) for b in L["intro"])
        topics = []; nfig = 0
        for i, t in enumerate(ch["topics"], 1):
            tid = t["id"]
            body = "".join(block(b) for b in L["topics"].get(tid, []))
            cs = [c for c in C if c["topic"] == tid]
            rec = "".join(f'<div class="cc" id="{c["id"]}"><div class="cct">{bi(c["title"])}</div>{bi(c["summary"], "p")}'
                          + ("<ul>" + "".join(f"<li>{bi(k)}</li>" for k in c.get("key_points", [])) + "</ul>" if c.get("key_points") else "") + "</div>" for c in cs)
            figs = re.findall(r'<figure class="fig" id="([^"]+)"', body)
            caps = re.findall(r'<figcaption><b>[^<]*</b> <span class="en">(.*?)</span>', body)
            topics.append({"id": tid, "n": i, "t": t["title"], "html": chip(body), "rec": rec, "nfig": len(figs),
                           "nq": sum(1 for q in Q if q["id"].startswith(tid))})
            nfig += len(figs)
            search.append(["t", cid, tid, t["title"]["en"], t["title"].get("hi", ""), ""])
            for c in cs: search.append(["c", cid, tid, c["title"]["en"], c["title"].get("hi", ""), c["summary"]["en"][:140]])
            for cap in caps: search.append(["f", cid, tid, html.unescape(strip_tags(cap))[:140], "", ""])
        qs = []
        for n, q in enumerate(Q, 1):
            tid = next((t["id"] for t in ch["topics"] if q["id"].startswith(t["id"])), ch["topics"][0]["id"])
            steps = "".join(f"<li>{bi(s)}</li>" for s in q["solution_steps"])
            qs.append({"id": q["id"], "tp": tid, "ty": q["type"], "lv": q["level"], "tags": q["exam_tags"], "a": str(q["answer"]),
                       "stem": bi(q["stem"], "p", "stem"), "st": mols(q["structures"]) if q.get("structures") else "",
                       "o": [{"k": o["key"], "h": bi(o)} for o in q.get("options") or []],
                       "steps": steps, "why": bi(q["why_not"], "p") if q.get("why_not") else "",
                       "mis": bi(q["common_mistake"], "p") if q.get("common_mistake") else ""})
            search.append(["q", cid, q["id"], strip_tags(q["stem"]["en"])[:150], "", ""])
        summ = "".join(f"<li>{bi(s)}</li>" for s in L["summary"])
        apps = "".join(f'<article class="app"><span class="tag">{E(a["field"])}</span><h3>{bi(a["title"])}</h3>{bi(a["body"], "p")}{mols(a["structures"]) if a.get("structures") else ""}</article>' for a in A)
        vid = open(f'{d}/video_{cid}-V01.md').read()
        rows = [l for l in vid.splitlines() if l.startswith("| ") and not l.startswith("| #")]
        vt = "".join("<tr>" + "".join(f"<td>{E(c.strip())}</td>" for c in r.strip("|").split(" | ")) + "</tr>" for r in rows)
        video = f'<div class="tw"><table class="stack vid"><thead><tr><th>#</th><th>Visual</th><th>English</th><th>Hindi</th></tr></thead><tbody>{vt}</tbody></table></div>'
        hero = open(f'{d}/figures/{ch.get("hero")}.svg').read() if ch.get("hero") and os.path.exists(f'{d}/figures/{ch.get("hero")}.svg') else ""
        data = {"id": cid, "t": ch["title"], "src": g["SRCS"], "intro": chip(intro), "topics": topics, "q": qs,
                "summ": summ, "apps": apps, "video": video, "hero": hero}
        js = "APP.put(" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ");\n"
        open(f"{OUT}/data/ch/{cid}.js", "w").write(js)
        num = int(cid[-2:])
        chs.append({"id": cid, "n": num, "sym": SYM[code][num - 1], "t": ch["title"],
                    "tp": [{"id": t["id"], "t": t["t"], "nq": t["nq"]} for t in topics], "nq": len(Q), "nf": nfig, "kb": len(js) // 1024})
        search.append(["h", cid, "", ch["title"]["en"], ch["title"].get("hi", ""), ""])
        print(cid, len(js) // 1024, "KB", flush=True)
    catalog["branches"].append({"code": code, "t": {"en": en, "hi": hi}, "block": block_, "ch": chs})
open(f"{OUT}/data/catalog.js", "w").write("APP.catalog=" + json.dumps(catalog, ensure_ascii=False, separators=(",", ":")) + ";\n")
open(f"{OUT}/data/search.js", "w").write("APP.index=" + json.dumps(search, ensure_ascii=False, separators=(",", ":")) + ";\n")
from figkit import CSS as FIGCSS
open(f"{OUT}/data/fig.css", "w").write(FIGCSS)
print("chapters", sum(len(b["ch"]) for b in catalog["branches"]), "index", len(search))
