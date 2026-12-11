"""Split a molecule plate (several tiles: an embedded molecule drawing plus its caption lines) into pages
that are readable in the 1280x720 video.  The app keeps the full plate; only the video pages it.

    pages, info = paginate(svg_text, seconds)   # pages: list of SVG strings (one item = no paging needed)

A tile is one embedded <svg x y width height viewBox> plus the <text> lines that follow it (and a tint <rect>
just before it).  Text size in the frame is checked for the captions and for the atom labels inside the
molecule drawing (ACS mode: label font ~0.69 x bond length).
"""
import math, re

MIN_PX = 17.6            # target for planning pages (the checker passes 17 px; the approved ORG-21 figure has 17.4)
BOXES = {"wide": (1200, 314), "tall": (784, 442)}
GAP = 14
PAD = 12          # outer margin of a page (line caps and highlight discs reach past a drawing's box)

_NUM = lambda s, k: float(re.search(k + r'="([-\d.]+)"', s).group(1))


def box_for(w, h):
    return BOXES["wide"] if w / max(h, 1) >= 1.9 else BOXES["tall"]


def frame_scale(w, h):
    bw, bh = box_for(w, h)
    return min(bw / w, bh / h)


def _is_dot(d, xs, ys):
    """RDKit draws a radical electron as a small closed circle (one contour, many segments), class atom-N."""
    if d.count("M") != 1 or d.count("L") < 16 or not xs or not ys: return False
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    return h > 0 and 0.8 < w / h < 1.25


def _mol_font(nested):
    """Atom-label font of an embedded RDKit drawing, in plate units: label glyphs are paths class='atom-N';
    font ~ glyph height / 0.72 (same estimate as figcheck).  None if the drawing has no atom labels."""
    head = re.match(r'<svg\b[^>]*>', nested).group(0)
    vb = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', head)
    k = _NUM(head, "width") / float(vb.group(1)) if vb else 1.0
    hs = {}
    for cls, d in re.findall(r"<path class='(atom-\d+)' d='([^']*)'", nested):
        nums = [float(v) for v in re.findall(r"-?\d+\.?\d*", d)]
        xs, ys = nums[0::2], nums[1::2]
        if _is_dot(d, xs, ys): continue                     # radical dot, not a letter

        if ys: hs[cls] = max(hs.get(cls, 0), max(ys) - min(ys))
    if not hs: return None
    return min(hs.values()) / 0.72 * k


def tiles_of(svg):
    m = re.match(r'\s*(<svg\b[^>]*>)(.*)</svg>\s*$', svg, re.S)
    if not m: return None
    head, body = m.groups()
    # a plate is only tiles and captions: a drawing that merely embeds molecules (schemes, notes) is not paged
    if re.search(r'<(?:line|path|polyline|polygon|circle|ellipse)\b', re.sub(r'<svg\b.*?</svg>', '', body, flags=re.S)):
        return None
    parts = re.findall(r'<svg\b.*?</svg>|<text\b.*?</text>|<rect\b[^>]*/>|<[a-z]+\b[^>]*/>', body, re.S)
    tiles, loose, pending = [], [], []
    for p in parts:
        if p.startswith("<svg"):
            cx, cy = _NUM(p, "x") + _NUM(p, "width") / 2, _NUM(p, "y") + _NUM(p, "height") / 2
            inside = lambda r: _NUM(r, "x") <= cx <= _NUM(r, "x") + _NUM(r, "width") and _NUM(r, "y") <= cy <= _NUM(r, "y") + _NUM(r, "height")
            loose += [r for r in pending if not inside(r)]; pending = [r for r in pending if inside(r)]
            t = {"els": pending + [p], "x0": _NUM(p, "x"), "y0": _NUM(p, "y"), "w": _NUM(p, "width"), "h": _NUM(p, "height"),
                 "fonts": [], "mol": _mol_font(p)}
            t["x1"], t["y1"] = t["x0"] + t["w"], t["y0"] + t["h"]
            for r in pending:
                t["x0"], t["y0"] = min(t["x0"], _NUM(r, "x")), min(t["y0"], _NUM(r, "y"))
                t["x1"] = max(t["x1"], _NUM(r, "x") + _NUM(r, "width")); t["y1"] = max(t["y1"], _NUM(r, "y") + _NUM(r, "height"))
            pending = []
            tiles.append(t)
        elif p.startswith("<rect") and 'fk-band' in p and tiles is not None:
            pending.append(p)            # tint behind the next tile
        elif p.startswith("<text") and tiles and _NUM(p, "y") > tiles[-1]["y0"] and not pending:
            t = tiles[-1]; fs = _NUM(p, "font-size"); x, y = _NUM(p, "x"), _NUM(p, "y")
            txt = re.sub(r"<[^>]+>", "", p)
            hw = 0.3 * fs * len(txt)
            t["els"].append(p); t["fonts"].append(fs)
            t["x0"], t["x1"] = min(t["x0"], x - hw), max(t["x1"], x + hw)
            t["y1"] = max(t["y1"], y + 0.3 * fs)
        else:
            loose.append(p)
    loose += pending
    if len(tiles) < 2: return None
    # a plate captions every tile centred under it; a scheme that embeds molecules does not
    for t in tiles:
        svg_el = next(e for e in t["els"] if e.startswith("<svg"))
        cx = _NUM(svg_el, "x") + _NUM(svg_el, "width") / 2
        if not any(e.startswith("<text") and abs(_NUM(e, "x") - cx) < 2 for e in t["els"]): return None
    heads = [r for r in loose if r.startswith("<rect") and 'fk-band' in r and _NUM(r, "y") + _NUM(r, "height") <= min(t["y0"] for t in tiles) + 1]
    htext = [p for p in loose if p.startswith("<text")]
    return {"tiles": tiles, "heads": heads, "htext": htext}


def _layout(tiles, k, c):
    cw = max(t["x1"] - t["x0"] for t in tiles) + GAP
    ch = max(t["y1"] - t["y0"] for t in tiles) + GAP
    r = math.ceil(k / c)
    return c * cw + 2 * PAD, r * ch + 2 * PAD, cw, ch


def _min_font(tiles):
    f = [x for t in tiles for x in t["fonts"]] + [t["mol"] for t in tiles if t["mol"]]
    return min(f) if f else 99


def plan(tiles, seconds):
    """Choose tiles per page k and columns c: the fewest pages whose text is at least MIN_PX in the frame,
    but no page shorter than about 4.5 s.  Falls back to the most readable plan the time allows."""
    n = len(tiles); fmin = _min_font(tiles)
    max_pages = max(1, min(n, int(seconds // 4.5)))
    best = None
    for pages in range(1, max_pages + 1):
        k = math.ceil(n / pages)
        for c in range(1, k + 1):
            W, H, _, _ = _layout(tiles, k, c)
            px = fmin * frame_scale(W, H)
            if best is None or px > best[0] + 0.01: best = (px, pages, k, c)
            if px >= MIN_PX: return dict(px=px, pages=pages, k=k, c=c)
    return dict(px=best[0], pages=best[1], k=best[2], c=best[3])


def _shift(el, dx, dy):
    """Move one element (only its own opening tag: x/y of text, rect and embedded svg).  No <g transform>,
    so the engine's reveal animation still sees every element on its own."""
    m = re.match(r'<[^>]*>', el); tag = m.group(0)
    tag2 = re.sub(r'\b(x|y)="([-\d.]+)"', lambda g: f'{g.group(1)}="{float(g.group(2)) + (dx if g.group(1) == "x" else dy):.1f}"', tag)
    return tag2 + el[len(tag):]


def _page_svg(tiles, k, c, ref=None):
    W, H, cw, ch = _layout(ref or tiles, k, c)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" role="img" style="font-family:inherit">']
    for i, t in enumerate(tiles):
        r, cc = divmod(i, c)
        dx = PAD + cc * cw + GAP / 2 + (cw - GAP - (t["x1"] - t["x0"])) / 2 - t["x0"]
        dy = PAD + r * ch + GAP / 2 - t["y0"]
        out.append("".join(_shift(e, dx, dy) for e in t["els"]))
    out.append("</svg>")
    return "\n".join(out)


def _column_pages(svg, heads, W, H, seconds, fmin):
    """Plates with column heads: page by whole columns (crop the viewBox), so every column keeps its head."""
    cols = sorted((_NUM(r, "x"), _NUM(r, "x") + _NUM(r, "width")) for r in heads)
    n = len(cols); best = None
    for pages in range(1, max(1, min(n, int(seconds // 4.5))) + 1):
        k = math.ceil(n / pages)
        groups = [cols[i:i + k] for i in range(0, n, k)]
        w = max(g[-1][1] - g[0][0] for g in groups) + 12
        px = fmin * frame_scale(w, H)
        if best is None or px > best[0] + 0.01: best = (px, pages, groups, w)
        if px >= MIN_PX: break
    px, pages, groups, w = best
    if pages == 1: return [svg], dict(px=px, pages=1)
    out = []
    for g in groups:
        x0 = g[0][0] - 6
        out.append(re.sub(r'viewBox="[^"]*"', f'viewBox="{x0:.0f} 0 {w:.0f} {H:.0f}"', svg, count=1))
    return out, dict(px=px, pages=pages, k=len(groups[0]), c="cols")


def _head_pages(tt, seconds):
    """Plates with column heads: one page per column (or two columns), the head on top and that column's tiles
    in a row under it, so each level keeps its title."""
    cols = []
    for r in sorted(tt["heads"], key=lambda r: _NUM(r, "x")):
        x0, x1, y0, y1 = _NUM(r, "x"), _NUM(r, "x") + _NUM(r, "width"), _NUM(r, "y"), _NUM(r, "y") + _NUM(r, "height")
        txt = [p for p in tt["htext"] if x0 <= _NUM(p, "x") <= x1 and y0 <= _NUM(p, "y") <= y1]
        mem = [t for t in tt["tiles"] if x0 <= (t["x0"] + t["x1"]) / 2 <= x1]
        cols.append(dict(head=[r] + txt, hx=x0, hy=y0, hw=x1 - x0, hh=y1 - y0, tiles=mem,
                         fonts=[_NUM(p, "font-size") for p in txt]))
    fmin = min([_min_font(tt["tiles"])] + [f for c in cols for f in c["fonts"]])
    k = max(len(c["tiles"]) for c in cols)
    hh = max(c["hh"] for c in cols) + GAP
    best = None; ok = None
    for per in range(1, len(cols) + 1):
        npg = math.ceil(len(cols) / per)
        if npg > max(1, int(seconds // 3.5)): continue
        for c_ in range(1, k + 1):
            Wc, Hc, _, _ = _layout([t for c in cols for t in c["tiles"]], k, c_)
            W, H = Wc * per + GAP * (per - 1), Hc + hh
            px = fmin * frame_scale(W, H)
            if best is None or px > best[0] + 0.01: best = (px, per, c_, W, H, Wc, hh)
            if px >= MIN_PX and (ok is None or px > ok[0]): ok = (px, per, c_, W, H, Wc, hh)
        if ok: break
    best = ok or best
    px, per, c_, W, H, Wc, hh = best
    pages = []
    for i in range(0, len(cols), per):
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" role="img" style="font-family:inherit">']
        for j, col in enumerate(cols[i:i + per]):
            ox = j * (Wc + GAP)
            sc = Wc / col["hw"] if col["hw"] > Wc else 1.0
            out.append("".join(_shift(e, ox + (Wc - col["hw"]) / 2 - col["hx"], -col["hy"]) for e in col["head"]))
            ref = [t for c in cols for t in c["tiles"]]
            _, _, cw, ch = _layout(ref, k, c_)
            for i, t in enumerate(col["tiles"]):
                r, cc = divmod(i, c_)
                dx = ox + PAD + cc * cw + GAP / 2 + (cw - GAP - (t["x1"] - t["x0"])) / 2 - t["x0"]
                dy = hh + PAD + r * ch + GAP / 2 - t["y0"]
                out.append("".join(_shift(e, dx, dy) for e in t["els"]))
        out.append('</svg>')
        pages.append("\n".join(out))
    return pages, dict(px=px, pages=len(pages), k=per, c=c_)


def paginate(svg, seconds=20.0):
    tt = tiles_of(svg)
    if not tt:
        return [svg], None
    tiles = tt["tiles"]
    # already readable as one plate?  keep the original drawing (title, column heads and all)
    m = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg[:400])
    W, H = float(m.group(1)), float(m.group(2))
    whole = _min_font(tiles) * frame_scale(W, H)
    if whole >= MIN_PX:
        return [svg], dict(px=whole, pages=1)
    if len(tt["heads"]) >= 2:
        return _head_pages(tt, seconds)
    p = plan(tiles, seconds)
    if p["pages"] == 1 and p["k"] == len(tiles) and p["px"] <= whole:
        return [svg], dict(px=whole, pages=1)
    pages = [_page_svg(tiles[i:i + p["k"]], p["k"], p["c"]) for i in range(0, len(tiles), p["k"])]
    return pages, p


if __name__ == "__main__":
    import sys, glob, os
    for a in sys.argv[1:]:
        for f in (sorted(glob.glob(a + "/*.svg")) if os.path.isdir(a) else [a]):
            pg, info = paginate(open(f).read())
            if info: print(f"{os.path.basename(f):34s} pages={info['pages']} text={info['px']:.1f}px" + (f" k={info.get('k')} cols={info.get('c')}" if 'k' in info else ""))
