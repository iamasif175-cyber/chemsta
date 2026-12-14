"""Chemsta lesson-video engine.

A video is a list of scenes. Each scene has a layout and a list of beats; a beat is one narrated
sentence plus what appears on screen while it is spoken. Narration is made with Piper (offline TTS),
so beat timings come from the real audio lengths. Each scene is an HTML page whose CSS animations are
seeked frame by frame in headless Chromium, encoded per scene with ffmpeg, then joined and muxed.

Usage:  python3 engine.py <script.py> <out_dir>
The script module defines VIDEO = {"lang": "en"|"hi", "id":..., "scenes":[...]}.
"""
import asyncio, json, base64, html, json, math, os, re, subprocess, sys, wave, importlib.util, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # molfig.py lives next to the engine

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
W, H, DSF = 1280, 720, 1.5            # CSS px; output 1920x1080
VOICE = {"en": "voices/en_US-ryan-high.onnx", "hi": "voices/hi_IN-rohan-medium.onnx"}
GAP = 0.65                              # silence between beats (s)
LEAD, TAIL = 0.35, 0.9                  # silence at scene start / end (s)
GRAD = "radial-gradient(circle at 12% 100%, #E64980 0%, #9C36B5 30%, #3B3FB0 60%, #1E2C78 82%, #0B1440 100%)"

def esc(s): return html.escape(s, quote=False)

def _condensed(m):
    """A short unbranched chain written as a condensed formula, e.g. CH2=CH-CH2+ ; None if not suitable."""
    from rdkit import Chem
    if m.GetNumHeavyAtoms() > 4 or any(a.GetDegree() > 2 for a in m.GetAtoms()) or m.GetRingInfo().NumRings():
        return None
    # E/Z or R/S would be lost in a one-line formula: keep the drawing.
    if any(b.GetStereo() != Chem.BondStereo.STEREONONE for b in m.GetBonds()) or \
       any(a.GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED for a in m.GetAtoms()):
        return None
    ends = [a for a in m.GetAtoms() if a.GetDegree() <= 1]
    a = sorted(ends, key=lambda x: (x.GetSymbol() != "C", -x.GetTotalNumHs()))[0]
    seen, out, prev = set(), [], None
    sym = {1.0: "–", 2.0: "=", 3.0: "≡"}
    while a is not None:
        seen.add(a.GetIdx())
        n, q = a.GetTotalNumHs(), a.GetFormalCharge()
        h = ("H" + (f"<sub>{n}</sub>" if n > 1 else "")) if n else ""
        lab = a.GetSymbol() + h
        if q: lab += "<sup>" + ("+" if q > 0 else "−") + "</sup>"
        out.append(lab)
        nxt = [b for b in a.GetBonds() if b.GetOtherAtomIdx(a.GetIdx()) not in seen]
        if nxt:
            out.append(sym.get(nxt[0].GetBondTypeAsDouble(), "–"))
            a = nxt[0].GetOtherAtom(a)
        else:
            a = None
    return "".join(out)


def mol_svg(smi, box_w=360, box_h=150):
    from molfig import acs_svg
    from rdkit import Chem
    m = Chem.MolFromSmiles(smi)
    if m is not None:
        txt = _condensed(m)
        if txt:   # tiny species read best as a condensed formula
            vis = len(re.sub(r"<[^>]+>", "", txt))          # characters actually shown (sub/sup tags removed)
            fs = min(54, box_h * 0.42, box_w * 0.82 / (0.6 * max(4, vis)))
            return f'<div class="condf" style="font:500 {fs:.0f}px/1.1 var(--font, sans-serif);white-space:nowrap;color:#111">{txt}</div>'
    kw = {}
    if m is not None:
        # Charged end carbons (benzyl CH2+) show their hydrogens; RDKit would print a bare C+.
        rw = Chem.RWMol(m); labels = {}
        for a in list(rw.GetAtoms()):
            n, q = a.GetTotalNumHs(), a.GetFormalCharge()
            if a.GetSymbol() == "C" and n and q and a.GetDegree() == 1:
                k = len(labels) + 1
                d = Chem.Atom(0); d.SetAtomMapNum(k); rw.ReplaceAtom(a.GetIdx(), d)
                labels[k] = "CH" + (f"<sub>{n}</sub>" if n > 1 else "") + ("<sup>+</sup>" if q > 0 else "<sup>−</sup>")
        if labels:
            smi = Chem.MolToSmiles(rw); kw["labels"] = labels
    svg, w, h = acs_svg(smi, **kw)
    k = min(4.2, box_w / w, box_h / h)
    return svg.replace("<svg ", f'<svg style="width:{w*k:.0f}px;height:{h*k:.0f}px" ', 1)

# ---------------------------------------------------------------- narration
def tts(text, lang, path):
    if os.path.exists(path): return
    tmp = path + ".tmp.wav"
    from speech import prepare
    text = prepare(text, lang)
    import re as _re
    if not _re.search(r"\w", text.replace("[[", "").replace("]]", "")):   # nothing to say: write 0.6 s of silence
        with wave.open(tmp, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes(b"\0\0" * 13230)
        os.replace(tmp, path); return
    p = subprocess.run([sys.executable, "-m", "piper", "-m", os.path.join(HERE, VOICE[lang]), "-f", tmp,
                        "--length-scale", "1.3" if lang == "en" else "1.12", "--sentence-silence", "0.5", "--noise-w", "0.9"],
                       input=text.encode(), capture_output=True)
    if p.returncode: raise RuntimeError(p.stderr.decode()[-500:])
    os.replace(tmp, path)

def cap_chunks(text, limit=112):
    """Split a narration line into caption pieces of at most two lines each."""
    import re as _re
    text = " ".join(text.split())
    if len(text) <= limit: return [text]
    parts = [p for p in _re.split(r"(?<=[.!?।;:,])\s+", text) if p]
    out, cur = [], ""
    for p in parts:
        while len(p) > limit:
            cut = p[:limit].rsplit(" ", 1)[0] or p[:limit]
            if cur: out.append(cur); cur = ""
            out.append(cut); p = p[len(cut):].strip()
        if cur and len(cur) + 1 + len(p) > limit: out.append(cur); cur = p
        else: cur = (cur + " " + p).strip()
    if cur: out.append(cur)
    return out

def short_cap(text, limit=220):
    """Captions stay within two lines (~110 characters each): keep whole sentences up to `limit`
    characters, else cut at a word boundary with an ellipsis. The narration itself is unchanged;
    long spoken parts (e.g. quiz options read aloud) are already on screen."""
    import re as _re
    if len(text) <= limit: return text
    out = ""
    for sent in _re.split(r"(?<=[.!?।])\s+", text):
        if len((out + " " + sent).strip()) > limit: break
        out = (out + " " + sent).strip()
    if out: return out
    return text[:limit].rsplit(" ", 1)[0] + " …"

def wav_len(path):
    with wave.open(path) as w: return w.getnframes() / w.getframerate()

# ---------------------------------------------------------------- figure build animation
NUM = re.compile(r'(?:x|x1|cx|points|d)="\s*M?\s*([-\d.]+)')
def animate_svg(svg, t0, t_struct, t_arrow):
    """Reveal a figkit SVG: structure elements fade in left to right over [t0, t0+t_struct];
    curly arrows (path.fk-arrow) are drawn along their length starting at t_arrow, heads pop in after."""
    svg = re.sub(r'<\?xml[^>]*>', '', svg).strip()
    m = re.match(r'(<svg[^>]*>)(.*)(</svg>)\s*$', svg, re.S)
    head, body, tail = m.groups()
    body = re.sub(r'<!--.*?-->', '', body, flags=re.S)
    # An embedded molecule (<svg x= y= viewBox=>...</svg>) is one element: its paths only make sense inside it.
    els = re.findall(r'<svg\b[^>]*>.*?</svg>|<(?:text|line|circle|path|polyline|polygon|rect|ellipse|g)\b[^>]*?(?:/>|>.*?</(?:text|g)>)', body, re.S)
    out, struct, arrows, heads = [], [], [], []
    for e in els:
        if 'fk-arrow-fill' in e: heads.append(e)
        elif 'fk-arrow' in e and e.startswith('<path'): arrows.append(e)
        else: struct.append(e)
    def xof(e):
        mm = NUM.search(e); return float(mm.group(1)) if mm else 0.0
    xs = [xof(e) for e in struct]; lo, hi = (min(xs), max(xs)) if xs else (0, 1)
    for e, x in zip(struct, xs):
        d = t0 + (x - lo) / max(1e-6, hi - lo) * t_struct
        tag = e[:e.find('>')]
        anim = "fade .45s" if ' transform=' in tag else "fin .45s"   # CSS transform would wipe a rotate()/translate() attribute
        out.append(_add_style(e, f"animation:{anim} ease-out {d:.3f}s both"))
    for i, e in enumerate(arrows):
        d = t_arrow + i * 0.9
        e = e.replace('<path', '<path pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"', 1)
        out.append(_add_style(e, f"animation:draw .8s ease-in-out {d:.3f}s both"))
    for i, e in enumerate(heads):
        d = t_arrow + min(i, len(arrows) - 1 if arrows else 0) * 0.9 + 0.75
        out.append(_add_style(e, f"animation:fin .2s ease-out {d:.3f}s both"))
    return head + "".join(out) + tail

def _add_style(e, st):
    if ' style="' in e[:e.find('>')]:
        return re.sub(r' style="', f' style="{st};', e, count=1)
    return re.sub(r'^<(\w+)', lambda m: f'<{m.group(1)} style="{st}"', e, count=1)

# ---------------------------------------------------------------- page
CSS = """
@font-face{font-family:"Anek Latin";src:url(fonts/anek-latin.woff2) format("woff2");font-weight:100 800;font-stretch:75% 125%}
@font-face{font-family:"Anek Devanagari";src:url(fonts/anek-devanagari.woff2) format("woff2");font-weight:100 800;font-stretch:75% 125%;unicode-range:U+0900-097F,U+200C-200D,U+25CC}
*{box-sizing:border-box;margin:0}
html,body{width:1280px;height:720px;overflow:hidden}
body{font-family:"Anek Latin","Anek Devanagari",sans-serif;color:#141820;background:#F6F4EF;font-stretch:96%}
:root{--ink:#141820;--mut:#5B6270;--arrow:#D6336C;--acc:#3B3FB0;--good:#1F8A5B;--bad:#C2255C;--band:#ECE8F7}
@keyframes fin{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes draw{to{stroke-dashoffset:0}}
@keyframes pop{0%{opacity:0;transform:scale(.92)}100%{opacity:1;transform:none}}
@keyframes hl{to{background:#DFF5EA;border-color:#1F8A5B}}
@keyframes out{to{opacity:0}}
@keyframes bar{from{transform:scaleX(0)}to{transform:scaleX(1)}}
.rv{animation:fin .5s ease-out both}
body.std{background:radial-gradient(900px 500px at 105% 110%,rgba(156,54,181,.10),transparent 60%),radial-gradient(700px 420px at -10% -20%,rgba(230,73,128,.08),transparent 60%),#F6F4EF}
.dip{position:absolute;inset:0;background:#0B1440;z-index:50;animation:out .45s ease-in .05s forwards;pointer-events:none}
.prog{position:absolute;left:0;right:0;top:64px;height:5px;background:#E9E4F2;z-index:5}
.prog i{position:absolute;left:0;top:0;bottom:0;background:linear-gradient(90deg,#E64980,#9C36B5,#3B3FB0);transform-origin:left}
.molp{position:absolute;left:820px;right:40px;top:300px;display:flex;flex-direction:column;gap:12px}
.mc{background:#fff;border-radius:16px;padding:10px 12px 6px;box-shadow:0 1px 0 #E3E0EA,0 8px 24px rgba(20,24,40,.06);text-align:center}
.mc .ml{font-size:22px;color:#5B6270;font-weight:600;margin-top:2px}
.hexes{position:absolute;inset:0;overflow:hidden;opacity:.18}
.hexes svg{position:absolute}
@keyframes drift{from{transform:translate(0,0) rotate(0deg)}to{transform:translate(-60px,-40px) rotate(40deg)}}
.pt b,.st b{color:#3B3FB0}
.card .num{display:inline-flex;width:52px;height:52px;border-radius:50%;color:#fff;font-weight:800;font-size:26px;align-items:center;justify-content:center;margin-bottom:12px}
.top{position:absolute;left:0;right:0;top:0;height:64px;display:flex;align-items:center;gap:14px;padding:0 32px;background:#fff;border-bottom:1px solid #E3E0EA}
.top svg{width:36px;height:36px}
.top .crumb{font-size:23px;color:#5B6270;font-weight:600;letter-spacing:.01em}
.top .crumb b{color:#141820}
.stitle{position:absolute;left:32px;right:32px;top:78px;font-size:50px;font-weight:800;letter-spacing:-.01em;line-height:1.05;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cap{position:absolute;left:60px;right:60px;bottom:14px;min-height:60px;display:flex;align-items:center;justify-content:center;text-align:center}
.cap span{position:absolute;background:rgba(14,18,34,.88);color:#fff;font-size:34px;line-height:1.25;padding:8px 18px;border-radius:12px;max-width:1160px}
.fig{position:absolute;left:20px;top:136px;width:964px;height:462px;background:#fff;border-radius:18px;box-shadow:0 1px 0 #E3E0EA,0 8px 24px rgba(20,24,40,.06);display:flex;align-items:center;justify-content:center;padding:12px}
.fig svg{width:100%;height:100%}
.fig.wide{width:1232px;height:330px;padding:8px 16px}
.fig.tall{left:20px;top:136px;width:964px;height:462px;padding:8px}
.side{position:absolute;left:1000px;right:20px;top:136px;display:flex;flex-direction:column;gap:12px;font-size:31px;overflow-wrap:anywhere}
.side.tall{left:1000px}
.fig.nf{width:800px}
.side.nf{left:840px;font-size:34px}
.side.row{left:24px;right:24px;top:482px;flex-direction:row;flex-wrap:wrap}
.side.row .pt,.side.row .eqn{flex:1 1 30%}
.swap{position:absolute}
.swap > div{position:absolute;left:0;right:0;top:0}
.pt{background:#fff;border-radius:14px;padding:.45em .6em;font-size:1em;line-height:1.28;border-left:7px solid #9C36B5;box-shadow:0 1px 0 #E3E0EA}
.pt.k{border-left-color:#3B3FB0;background:#EEF0FF;font-weight:700}
.eqn{font-size:1.2em;font-weight:700;text-align:center;background:#141820;color:#fff;border-radius:14px;padding:.4em .6em;font-variant-numeric:lining-nums}
.eqbig{position:absolute;left:32px;right:32px;top:150px;text-align:center;font-size:60px;font-weight:800}
.below{position:absolute;left:32px;right:32px;top:156px;display:flex;flex-direction:column;gap:16px;align-items:center;font-size:42px}
.below .pt{width:1180px}
.below.swap > div{left:0;right:0;margin:0 auto}
.exw{position:absolute;left:32px;top:136px;display:flex;flex-direction:column;gap:16px;font-size:38px}
.q{position:relative;background:#fff;border-radius:18px;padding:.6em .8em;font-size:1.06em;line-height:1.3;box-shadow:0 1px 0 #E3E0EA;border-top:6px solid #3B3FB0}
.q .lab{font-size:.62em;font-weight:800;letter-spacing:.08em;color:#3B3FB0;text-transform:uppercase;margin-bottom:4px}
.steps{display:flex;flex-direction:column;gap:12px}
.st{display:flex;gap:14px;align-items:flex-start;font-size:1em;line-height:1.28}
.st .n{flex:none;width:1.35em;height:1.35em;border-radius:50%;background:#3B3FB0;color:#fff;font-weight:800;display:flex;align-items:center;justify-content:center;font-size:.8em;margin-top:.1em}
.ans{background:#DFF5EA;border:2px solid #1F8A5B;border-radius:14px;padding:.4em .6em;font-size:1.06em;font-weight:800;color:#0F5E3C}
.cards{position:absolute;left:32px;right:32px;top:150px;display:grid;grid-template-columns:repeat(3,1fr);gap:18px;font-size:34px}
.card{background:#fff;border-radius:18px;padding:22px;font-size:1em;line-height:1.3;box-shadow:0 1px 0 #E3E0EA,0 8px 24px rgba(20,24,40,.06);border-top:8px solid #9C36B5;min-height:300px}
.card h3{font-size:1.25em;margin-bottom:8px;line-height:1.1}
.qz{position:absolute;left:32px;right:32px;top:140px;display:flex;flex-direction:column;gap:16px;font-size:38px}
.opts{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.opt{background:#fff;border:2px solid #E3E0EA;border-radius:14px;padding:.4em .6em;font-size:1em;line-height:1.25}
.opt b{display:inline-block;width:1.3em;color:#3B3FB0}
.timer{position:absolute;right:24px;top:20px;width:180px;height:10px;border-radius:6px;background:#E3E0EA;overflow:hidden}
.timer i{display:block;height:100%;background:#9C36B5;transform-origin:left}
.hero{position:absolute;inset:0;background:__GRAD__;color:#fff;display:flex;flex-direction:column;justify-content:center;padding:0 110px}
.hero .mark{width:120px;height:120px;margin-bottom:34px}
.hero .kick{font-size:28px;font-weight:700;opacity:.85;letter-spacing:.04em}
.hero h1{font-size:74px;line-height:1.04;margin:10px 0 18px;font-weight:800;max-width:1060px}
.hero p{font-size:34px;opacity:.9;max-width:980px;line-height:1.3}
""".replace("__GRAD__", GRAD)

def icon_svg():
    s = open(os.path.join(HERE, "chemsta_icon.svg")).read()
    return re.sub(r'<svg[^>]*>', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">', s, count=1)

def topbar(V):
    return f'<div class="top">{icon_svg()}<div class="crumb">chemsta · <b>{esc(V["chapter"])}</b> · {esc(V["topic_label"])}</div></div>'

def an(d, kind="fin .5s ease-out"):
    return f'style="animation:{kind} {d:.3f}s both"'

HEXES = "".join(
    f'<svg viewBox="0 0 100 100" style="left:{x}px;top:{y}px;width:{w}px;height:{w}px;animation:drift {d}s linear -{o}s both">'
    f'<polygon points="50,6 88,28 88,72 50,94 12,72 12,28" fill="none" stroke="#fff" stroke-width="3"/>'
    f'<circle cx="50" cy="50" r="22" fill="none" stroke="#fff" stroke-width="3"/></svg>'
    for x, y, w, d, o in [(980, 60, 210, 40, 3), (1110, 380, 150, 34, 9), (860, 470, 110, 30, 14), (1010, 250, 80, 26, 5), (60, 560, 120, 38, 11)])

PAGE_TIMES = []          # stills mode: extra moments to capture (one per figure page but the last)

def build_scene(V, sc, starts, durs, total, offset=0.0, vtotal=1.0):
    PAGE_TIMES.clear()
    """Return the body HTML of one scene; starts[i] = start time of beat i (s)."""
    k = sc["kind"]; b = []
    lab = V["labels"]
    b.append('<div class="dip"></div>')
    if k == "title":
        b.append(f'<div class="hero"><div class="hexes">{HEXES}</div><div class="mark rv" {an(0.0)}>{icon_svg()}</div>'
                 f'<div class="kick" {an(0.3)}>{esc(sc["kicker"])}</div><h1 {an(0.5)}>{esc(sc["title"])}</h1>'
                 f'<p {an(0.9)}>{esc(sc.get("sub",""))}</p></div>')
    elif k == "end":
        b.append(f'<div class="hero"><div class="hexes">{HEXES}</div><div class="mark" {an(0.0)}>{icon_svg()}</div><div class="kick" {an(0.3)}>{esc(lab["next"])}</div>'
                 f'<h1 {an(0.5)}>{esc(sc["title"])}</h1><p {an(0.9)}>{esc(sc.get("sub",""))}</p></div>')
    else:
        b.append(topbar(V))
        b.append('<div class="prog">' + "".join(
            f'<i style="transform:scaleX({(offset + starts[i]) / vtotal:.4f});animation:fade .4s ease-out {starts[i]:.3f}s both"></i>'
            for i in range(len(sc["beats"]))) + '</div>')
        if sc.get("heading"):
            _hl = len(sc["heading"]); _hs = min(50, max(32, int(1840 / (0.72 * _hl))))   # one line: shrink long headings
            b.append(f'<div class="stitle" {an(0.05)[:-1]};font-size:{_hs}px">{esc(sc["heading"])}</div>')
    if k == "concept":
        if sc.get("fig"):
            svg = open(sc["fig"]).read()
            from figpage import paginate              # plates too small for the frame are shown a few tiles at a time
            pages, _pinfo = paginate(svg, max(4.0, total - starts[0]))
            svg = pages[0]
            fb = sc.get("fig_beats", (0, 1))           # beat that builds the structure, beat that draws arrows
            t0 = starts[fb[0]] + 0.1
            span = max(1.2, min(durs[fb[0]] * 0.8, 3.5))
            ta = starts[fb[1]] + 0.4 if fb[1] is not None else t0 + span + 0.3   # no arrow beat: draw arrows once the figure is built
            is_wide = bool(sc.get("wide"))
            mvb = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', svg[:2000])
            if is_wide and mvb and float(mvb.group(1)) / max(float(mvb.group(2)), 1) < 1.9:
                is_wide = False                           # squarish figures (cycles, plates) get the big side-by-side panel
                wide = " tall"
            else:
                wide = " wide" if is_wide else ""
            _its = [it for beat in sc["beats"] for it in beat.get("show", [])]
            _long = max((len(re.sub(r"<[^>]+>", "", str(it[1]))) for it in _its), default=0)
            if not is_wide and _long > 60: wide += " nf"     # long sentences beside it: keep a wider text column
            if len(pages) == 1:
                b.append(f'<div class="fig{wide}" {an(starts[fb[0]], "fade .4s ease-out")}>{animate_svg(svg, t0, span, ta)}</div>')
            else:
                T0 = starts[fb[0]]; step = (total - T0) / len(pages)
                PAGE_TIMES[:] = [T0 + (pi + 0.75) * step for pi in range(len(pages) - 1)]
                for pi, psvg in enumerate(pages):
                    a0 = T0 + pi * step
                    st = f"animation:fade .4s ease-out {a0:.3f}s both" + (f",out .3s ease-in {a0 + step - 0.3:.3f}s forwards" if pi + 1 < len(pages) else "")
                    b.append(f'<div class="fig{wide}" style="{st}">{animate_svg(psvg, a0 + 0.1, min(span, step * 0.5), a0 + 0.2)}</div>')
            items = [(i, it) for i, beat in enumerate(sc["beats"]) for it in beat.get("show", [])]
            swap = len(items) > 2
            if swap:      # one point at a time, big: the point being spoken
                place = "left:24px;right:24px;top:482px" if is_wide else ("left:840px;right:20px;top:136px;font-size:34px" if " nf" in wide else "left:1000px;right:20px;top:136px")
                b.append(f'<div class="side swap" data-fit style="{place}">')
            else:
                b.append(f'<div class="side{" row" if is_wide else ""}{" nf" if " nf" in wide else ""}" data-fit>')
        else:
            items = [(i, it) for i, beat in enumerate(sc["beats"]) for it in beat.get("show", [])]
            swap = len(items) > 3
            b.append(f'<div class="below{" swap" if swap else ""}" data-fit' + (' style="top:270px"' if sc.get("big") else '') + '>')
        for n_, (i, item) in enumerate(items):
            cls = {"pt": "pt", "key": "pt k", "eq": "eqn"}[item[0]]
            if swap and n_ + 1 < len(items):
                nxt = starts[items[n_ + 1][0]]
                st_ = f'style="animation:fin .45s ease-out {starts[i] + 0.15:.3f}s both,out .25s ease-in {max(nxt - 0.1, starts[i] + 0.5):.3f}s forwards"'
            else:
                st_ = an(starts[i] + 0.15)
            b.append(f'<div class="{cls}" {st_}>{item[1]}</div>')
        b.append('</div>')
        if sc.get("big"): b.append(f'<div class="eqbig" {an(starts[0]+0.1)}>{sc["big"]}</div>')
    elif k == "example":
        if sc.get("mols"):
            b.append('<div class="molp" style="top:136px;left:auto;width:340px;right:24px">' + "".join(
                f'<div class="mc" style="animation:pop .45s ease-out {starts[0] + 0.5 + j * 0.35:.3f}s both">{mol_svg(sm, 316, 112 if len(sc["mols"]) > 2 else 150)}<div class="ml">{esc(lb)}</div></div>'
                for j, (sm, lb) in enumerate(sc["mols"][:3])) + '</div>')
        colr = 380 if sc.get("mols") else 32
        b.append(f'<div class="exw" data-fit style="right:{colr}px">')
        b.append(f'<div class="q" {an(starts[0] + 0.1)}><div class="lab">{esc(sc["label"])}</div>{sc["q"]}</div>')
        b.append('<div class="steps">')
        n = 0
        for i, beat in enumerate(sc["beats"]):
            for item in beat.get("show", []):
                if item[0] == "step":
                    n += 1
                    b.append(f'<div class="st" {an(starts[i] + 0.15)}><div class="n">{n}</div><div>{item[1]}</div></div>')
                elif item[0] == "ans":
                    b.append(f'<div class="ans" {an(starts[i] + 0.15, "pop .45s ease-out")}>{item[1]}</div>')
        b.append('</div>')
        b.append('</div>')
    elif k == "recap":
        b.append('<div class="cards" data-fit>')
        for i, beat in enumerate(sc["beats"]):
            for item in beat.get("show", []):
                b.append(f'<div class="card" style="border-top-color:{item[2]};animation:fin .5s ease-out {starts[i]+0.1:.3f}s both">'
                         f'<div class="num" style="background:{item[2]}">{i+1}</div><h3>{item[0]}</h3>{item[1]}</div>')
        b.append('</div>')
    elif k == "quiz":
        tw = sc["think_beat"]; t_think = starts[tw]; d_think = durs[tw]
        timer = f'<div class="timer" {an(t_think, "fade .3s")}><i style="animation:bar {d_think:.2f}s linear {t_think:.3f}s both"></i></div>'
        b.append(f'<div class="qz" data-fit><div class="q" {an(starts[0] + 0.1)}>{timer}<div class="lab">{esc(lab["quick"])}</div>{sc["q"]}</div>')
        b.append('<div class="opts">')
        for j, o in enumerate(sc["opts"]):
            hl = f',hl .5s ease-out {starts[sc["reveal_beat"]] + 0.1:.3f}s forwards' if j == sc["answer"] else ""
            b.append(f'<div class="opt" style="animation:fin .45s ease-out {starts[0] + 0.6 + j*0.25:.3f}s both{hl}"><b>{"ABCD"[j]}</b>{o}</div>')
        b.append('</div></div>')
    # captions: one per beat, fades out at the next beat
    b.append('<div class="cap">')
    for i, beat in enumerate(sc["beats"]):
        if not beat.get("say"): continue
        chunks = cap_chunks(beat.get("cap", beat["say"]))      # long lines: shown piece by piece, timed by length
        tot = sum(len(c) for c in chunks) or 1; t0 = starts[i]
        for ci, c in enumerate(chunks):
            d = durs[i] * len(c) / tot
            end = t0 + d + (GAP * 0.6 if ci == len(chunks) - 1 else -0.05)
            b.append(f'<span style="opacity:0;animation:fade .2s ease-out {t0:.3f}s forwards,out .15s ease-in {end:.3f}s forwards">{esc(c)}</span>')
            t0 += d
    b.append('</div>')
    return "".join(b)

def page(body, lang, std=True):
    from subfix import fix as _subfix
    body = _subfix(body)
    return (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><style>{CSS}</style>'
            f'<style>{open(os.path.join(HERE, "fig.css")).read()}</style></head><body class="{"std" if std else ""}">{body}</body></html>')

# ---------------------------------------------------------------- render
FIT_JS = """document.querySelectorAll('[data-fit]').forEach(el => {
  const lim = 598; let fs = parseFloat(getComputedStyle(el).fontSize);
  const bottom = () => Math.max(el.getBoundingClientRect().bottom, ...[...el.querySelectorAll('*')].map(c => c.getBoundingClientRect().bottom));
  for (let i = 0; i < 30 && bottom() > lim && fs > 19; i++) { fs *= 0.95; el.style.fontSize = fs + 'px'; } });
const _na = document.createElement('style'); _na.textContent = '.fig svg *{animation:none!important}';
document.head.append(_na);   // measure the finished drawing, not the reveal's first frame (elements start 8 units low)
document.querySelectorAll('.fig > svg').forEach(s => {
  try { const b = s.getBBox(); if (!b.width || !b.height) return;
        const p = Math.max(6, 0.02 * Math.max(b.width, b.height));
        s.setAttribute('viewBox', [b.x - p, b.y - p, b.width + 2 * p, b.height + 2 * p].join(' ')); } catch (e) {} });
_na.remove()"""   # figures fill their box

async def render_scene(pw_page, html_path, dur, out_mp4):
    await pw_page.goto("file://" + html_path)
    await pw_page.evaluate("document.fonts.ready")
    await pw_page.evaluate(FIT_JS)
    await pw_page.wait_for_timeout(150)
    await pw_page.evaluate("document.getAnimations().forEach(a=>a.pause())")
    # time windows in which something moves
    wins = await pw_page.evaluate("""document.getAnimations().map(a=>{const t=a.effect.getComputedTiming();
        return [t.delay/1000, (t.delay+t.activeDuration)/1000]})""")
    def moving(t): return any(a - 1/FPS <= t <= b + 1/FPS for a, b in wins)
    n = int(math.ceil(dur * FPS))
    tmp = out_mp4[:-4] + ".part.mp4"
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-r", str(FPS), tmp], stdin=subprocess.PIPE)
    last = None
    for f in range(n):
        t = f / FPS
        if last is None or moving(t):
            await pw_page.evaluate(f"document.getAnimations().forEach(a=>a.currentTime={t*1000:.1f})")
            last = await pw_page.screenshot(type="jpeg", quality=92)
        ff.stdin.write(last)
    ff.stdin.close(); ff.wait()
    if ff.returncode: raise RuntimeError("ffmpeg failed on " + out_mp4)
    os.replace(tmp, out_mp4)

def load(script, lang=None):
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.dirname(os.path.abspath(script)))   # shared per-chapter modules (scripts/_org15_a.py)
    spec = importlib.util.spec_from_file_location("vscript", script)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    V = m.VIDEOS[lang or "en"] if hasattr(m, "VIDEOS") else m.VIDEO
    V = spoken_hindi(V) if V.get("lang") == "hi" else V
    from subfix import nosrc
    for sc in V["scenes"]:
        for b in sc.get("beats", []):
            for k in ("say", "cap"):
                if isinstance(b.get(k), str): b[k] = nosrc(b[k])
    return V

def spoken_hindi(V):
    """Natural spoken Hindi: hindi/<chapter>.json maps a written (translated) narration line to the line a
    teacher would actually say.  Lines without an entry are spoken as written."""
    cid = V["id"].rsplit("_", 1)[0].rsplit("-", 1)[0]
    p = os.path.join(HERE, "hindi", cid + ".json")
    if not os.path.exists(p): return V
    M = json.load(open(p, encoding="utf-8"))
    for sc in V["scenes"]:
        for b in sc.get("beats", []):
            if b.get("say") and b["say"].strip() in M:
                b["say"] = M[b["say"].strip()]
            if b.get("cap") and re.search(r"[A-Za-z]", b["cap"]):
                del b["cap"]          # Hinglish caption (pilot scripts): show the spoken Devanagari line instead
    return V

async def main(script, out_dir, only=None, stills=None, lang=None):
    from playwright.async_api import async_playwright
    V = load(script, lang); lang = V["lang"]; out_dir = os.path.abspath(out_dir)
    if stills: stills = os.path.abspath(stills)
    os.makedirs(out_dir, exist_ok=True)
    work = os.path.join(out_dir, "work"); os.makedirs(work, exist_ok=True)
    for f in ("fonts", "fig.css"):
        dst = os.path.join(work, f)
        if not os.path.exists(dst):
            (shutil.copytree if f == "fonts" else shutil.copy)(os.path.join(HERE, f), dst)
    scenes_out, audio_parts = [], []
    async with async_playwright() as p:
        br = await p.chromium.launch(**({"executable_path": os.environ["CHROME"]} if os.environ.get("CHROME") else {}))
        pg = await br.new_page(viewport={"width": W, "height": H}, device_scale_factor=DSF)
        plan = []
        for si, sc in enumerate(V["scenes"]):
            starts, durs, wavs, t = [], [], [], LEAD
            for bi, beat in enumerate(sc["beats"]):
                if beat.get("say"):
                    w = os.path.join(work, f"s{si:02d}b{bi:02d}.wav")
                    tts(beat["say"], lang, w); d = wav_len(w)
                else:
                    w, d = None, beat.get("hold", 3.0)
                starts.append(t); durs.append(d); wavs.append(w); t += d + GAP
            plan.append((starts, durs, wavs, t - GAP + TAIL))
        vtotal = sum(x[3] for x in plan); offset = 0.0
        for si, sc in enumerate(V["scenes"]):
            starts, durs, wavs, total = plan[si]
            # scene audio = lead silence + beats separated by gaps + tail
            aud = os.path.join(work, f"s{si:02d}.wav")
            parts = [("sil", LEAD)]
            for i, w in enumerate(wavs):
                parts.append(("wav", w) if w else ("sil", durs[i]))
                parts.append(("sil", GAP if i < len(wavs) - 1 else TAIL))
            _concat_audio(parts, aud, total)
            audio_parts.append(aud)
            html_path = os.path.join(work, f"s{si:02d}.html")
            open(html_path, "w").write(page(build_scene(V, sc, starts, durs, total, offset, vtotal), lang))
            offset += total
            mp4 = os.path.join(work, f"s{si:02d}.mp4"); scenes_out.append(mp4)
            if stills is not None:
                await pg.goto("file://" + html_path); await pg.evaluate("document.fonts.ready"); await pg.evaluate(FIT_JS); await pg.wait_for_timeout(150)
                for pj, tt in enumerate(PAGE_TIMES + [total - 0.3]):
                    await pg.evaluate(f"document.getAnimations().forEach(a=>{{a.pause();a.currentTime={tt*1000:.0f}}})")
                    await pg.screenshot(path=os.path.join(stills, f"{V['id']}_s{si:02d}" + (f"p{pj}" if pj < len(PAGE_TIMES) else "") + ".jpg"), type="jpeg", quality=88)
                continue
            if only is not None and si not in only and os.path.exists(mp4): continue
            if not os.path.exists(mp4) or (only is not None and si in only):
                await render_scene(pg, html_path, total, mp4)
            print(f"scene {si}: {total:.1f}s", flush=True)
        await br.close()
    if stills is not None: return
    lst = os.path.join(work, "scenes.txt")
    open(lst, "w").write("".join(f"file '{os.path.basename(m)}'\n" for m in scenes_out))
    alst = os.path.join(work, "audio.txt")
    open(alst, "w").write("".join(f"file '{os.path.basename(a)}'\n" for a in audio_parts))
    vid = os.path.join(work, "video.mp4"); aud = os.path.join(work, "audio.m4a")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid], check=True)
    voice = os.path.join(work, "voice.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", alst, "-c", "copy", voice], check=True)
    bed = os.path.join(work, "bed.wav"); music_bed(wav_len(voice), bed)
    # soft music bed under the narration (about 20 dB below the voice), so pauses never feel dead
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", voice, "-i", bed, "-filter_complex",
                    "[0:a]loudnorm=I=-16:TP=-1.5:LRA=11[v];[1:a]volume=0.09[m];[v][m]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "[a]", "-c:a", "aac", "-b:a", "128k", aud], check=True)
    final = os.path.join(out_dir, V["id"] + ".mp4"); tmp = final[:-4] + ".part.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", vid, "-i", aud, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, final)
    print("done", final)

def music_bed(total, out, sr=22050):
    """A quiet, slowly changing chord pad (synthesized, no samples): Cmaj9 - Am9 - Fmaj9 - G6, 8 s each."""
    import numpy as np
    chords = [[130.81, 196.00, 246.94, 293.66, 329.63], [110.00, 164.81, 196.00, 246.94, 261.63],
              [87.31, 130.81, 164.81, 220.00, 196.00], [98.00, 146.83, 196.00, 246.94, 164.81]]
    seg = 8.0; n = int(total * sr) + sr; t = np.arange(int(seg * sr * 1.25)) / sr
    out_a = np.zeros(n + len(t))
    env = np.minimum(1, t / 2.5) * np.minimum(1, (t[-1] - t) / 2.5)          # slow swell in and out (crossfade)
    k = 0; pos = 0
    while pos < n:
        sig = sum(np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 1.003 * t) + 0.12 * np.sin(4 * np.pi * f * t)
                  for f in chords[k % 4])
        out_a[pos:pos + len(t)] += env * sig
        pos += int(seg * sr); k += 1
    a = out_a[:n]; a = a / (np.abs(a).max() + 1e-9) * 0.5
    fade = np.minimum(1, np.arange(n) / (2 * sr)) * np.minimum(1, (n - np.arange(n)) / (3 * sr))
    a = (a * fade * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(a.tobytes())

def _concat_audio(parts, out, total):
    import numpy as np
    sr = 22050; chunks = []
    for kind, v in parts:
        if kind == "sil": chunks.append(np.zeros(int(v * sr), dtype=np.int16))
        else:
            with wave.open(v) as w:
                assert w.getframerate() == sr, w.getframerate()
                chunks.append(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16))
    a = np.concatenate(chunks)
    need = int(round(total * sr)); a = a[:need] if len(a) >= need else np.concatenate([a, np.zeros(need - len(a), np.int16)])
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(a.tobytes())

if __name__ == "__main__":
    args = sys.argv[1:]
    stills = None; only = None
    if "--stills" in args: i = args.index("--stills"); stills = args[i + 1]; del args[i:i + 2]; os.makedirs(stills, exist_ok=True)
    lang = None
    if "--lang" in args: i = args.index("--lang"); lang = args[i + 1]; del args[i:i + 2]
    if "--only" in args: i = args.index("--only"); only = {int(x) for x in args[i + 1].split(",")}; del args[i:i + 2]
    asyncio.run(main(args[0], args[1], only, stills, lang))
