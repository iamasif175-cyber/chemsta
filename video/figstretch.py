"""Stretch a drawn figure vertically (for the video): every y coordinate is multiplied by sy,
text sizes and circle radii stay the same, so stacked labels get more room.  Not for molecule plates."""
import re

def _num(v, k): return f"{float(v) * k:.1f}"

def _path(d, sy):
    out, toks = [], re.findall(r"[A-Za-z]|-?\d*\.?\d+(?:e-?\d+)?", d)
    cmd, i, vals = None, 0, []
    res = []
    j = 0
    while j < len(toks):
        t = toks[j]
        if re.match(r"[A-Za-z]", t):
            cmd = t; res.append(t); j += 1; continue
        c = cmd.upper()
        if c in "MLTCSQ":
            n = {"M": 2, "L": 2, "T": 2, "C": 6, "S": 4, "Q": 4}[c]
            grp = toks[j:j + n]
            res.append(" ".join(f"{float(v) * (sy if k % 2 else 1):.1f}" for k, v in enumerate(grp))); j += n
        elif c == "H":
            res.append(toks[j]); j += 1
        elif c == "V":
            res.append(_num(toks[j], sy)); j += 1
        elif c == "A":
            g = toks[j:j + 7]
            g[1] = _num(g[1], sy); g[6] = _num(g[6], sy)
            res.append(" ".join(g)); j += 7
        else:
            res.append(t); j += 1
    return " ".join(res)

def vstretch(svg, sy):
    if "<svg" in svg[10:]:          # nested svg (molecules): leave alone
        return svg
    def vb(m):
        a = m.group(1).split(); a[3] = f"{float(a[3]) * sy:.0f}"; return f'viewBox="{" ".join(a)}"'
    svg = re.sub(r'viewBox="([^"]+)"', vb, svg, count=1)
    svg = re.sub(r'\b(y|y1|y2|cy|height)="(-?[\d.]+)"', lambda m: f'{m.group(1)}="{_num(m.group(2), sy)}"', svg)
    svg = re.sub(r'points="([^"]+)"', lambda m: 'points="' + " ".join(f"{p.split(',')[0]},{float(p.split(',')[1]) * sy:.1f}" for p in m.group(1).split()) + '"', svg)
    svg = re.sub(r'\bd="([^"]+)"', lambda m: f'd="{_path(m.group(1), sy)}"', svg)
    svg = re.sub(r'rotate\((-?[\d.]+) (-?[\d.]+) (-?[\d.]+)\)', lambda m: f"rotate({m.group(1)} {m.group(2)} {float(m.group(3)) * sy:.1f})", svg)
    return svg


def frame_scale(w, h):
    """Video frame scale: wide box 1200x314 when w/h >= 1.9, else tall box 784x442."""
    return min(1200 / w, 314 / h) if w / h >= 1.9 else min(784 / w, 442 / h)


def maybe(svg, w, h, target=480):
    """Stretch vertically to `target` only when that gives a larger frame scale (keeps drawings undistorted otherwise)."""
    if h < target and frame_scale(w, target) > frame_scale(w, h) * 1.02:
        return vstretch(svg, target / h)
    return svg


def auto(fn, cap=1.6, base=12):
    """Draw fn() for the video: pick TEXT_SCALE so `base`-size text reaches ~18 px in the frame
    (capped at `cap`), stretch only when that helps. Plates (fn returns a string) pass through."""
    import math, figkit
    figkit.TEXT_SCALE, figkit.INK_TEXT = 1.0, False
    g = fn()
    if isinstance(g, str):
        return g
    fs = frame_scale(g.w, g.h)
    pad_h = g.w / 1.87                      # a wide-but-tall figure: declare a taller canvas (no stretch) so the
    padded = g.w / g.h >= 1.9 and frame_scale(g.w, pad_h) > fs * 1.03   # video uses the tall box; it crops to content anyway
    if padded: fs = frame_scale(g.w, pad_h)
    ts = min(cap, max(1.0, math.ceil(18.2 / (base * fs) * 20) / 20))
    figkit.TEXT_SCALE, figkit.INK_TEXT = ts, True
    r = fn(); w, h = r.w, r.h; r = r.svg()
    if padded:
        import re as _re
        r = _re.sub(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', lambda m: f'viewBox="0 0 {m.group(1)} {pad_h:.0f}"', r, count=1)
    elif ts >= cap:
        r = maybe(r, w, h)
    figkit.TEXT_SCALE, figkit.INK_TEXT = 1.0, False
    return r
