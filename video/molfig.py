"""Publication-style molecule drawings (RDKit ACS 1996 mode) composed into vector SVG plates.

acs_svg(smiles, ...)  -> (svg_string, width, height)   tight, auto-sized, ink = currentColor
plate(tiles, cols, ...) -> svg_string                  tiles of equal size, wrapped captions, optional panel titles
Highlight colours are soft and readable in light and dark themes.
"""
import re, math
from rdkit import Chem
from rdkit.Chem import rdDepictor
from rdkit.Chem.Draw import rdMolDraw2D
from PIL import ImageFont

rdDepictor.SetPreferCoordGen(True)
try:
    _FONT = ImageFont.truetype("DejaVuSans.ttf", 13)
except Exception:
    _FONT = ImageFont.load_default()

HL = {"blue": (0.33, 0.58, 0.95, 0.42), "orange": (0.98, 0.58, 0.20, 0.42), "green": (0.25, 0.75, 0.40, 0.42), "red": (0.95, 0.30, 0.33, 0.42), "purple": (0.65, 0.45, 0.95, 0.42)}

def _mol(smiles, explicitH=False):
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        raise ValueError("bad SMILES " + smiles)
    if explicitH:
        m = Chem.AddHs(m)
    rdDepictor.Compute2DCoords(m)
    # CoordGen sometimes stretches bonds in crowded polycycles; fall back to RDKit's own layout
    import numpy as _np
    p = m.GetConformer().GetPositions()
    L = [_np.linalg.norm(p[b.GetBeginAtomIdx()] - p[b.GetEndAtomIdx()]) for b in m.GetBonds()]
    if L and max(L) > 1.5 * float(_np.median(L)):
        prev = rdDepictor.GetPreferCoordGen(); rdDepictor.SetPreferCoordGen(False)
        rdDepictor.Compute2DCoords(m); rdDepictor.SetPreferCoordGen(prev)
    return m

def acs_svg(smiles, highlight=None, color="blue", notes=None, explicitH=False, smarts=None, scale=1.0, flip=False, rotate=0, groups=None, first_only=False, atom_colors=None, cip=False, labels=None):
    """highlight: list of atom indices; smarts: pattern whose first match is highlighted; notes: {atom_idx: text}."""
    m = _mol(smiles, explicitH)
    if labels:  # labels: {atom map number: display label, e.g. 'PPh<sub>2</sub>'} for [*:n] pseudo-atoms
        for a in m.GetAtoms():
            n = a.GetAtomMapNum()
            if n in labels:
                a.SetProp("atomLabel", labels[n]); a.SetAtomMapNum(0)
    if rotate or flip:
        from rdkit.Chem import rdMolTransforms
        conf = m.GetConformer()
        import numpy as np
        t = math.radians(rotate)
        R = np.array([[math.cos(t), -math.sin(t), 0, 0], [math.sin(t), math.cos(t), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
        if flip: R = R @ np.diag([-1, 1, 1, 1])
        rdMolTransforms.TransformConformer(conf, R)
    hat, hb = [], []
    if smarts:
        patt = Chem.MolFromSmarts(smarts)
        match = m.GetSubstructMatch(patt)
        hat = list(match[:1]) if first_only else list(match)
    if highlight:
        hat = list(highlight)
    col = {i: HL[color] for i in hat}
    for i, cname in (atom_colors or {}).items():
        col[i] = HL[cname]; hat.append(i)
    for g_smarts, g_col in (groups or []):
        for match in m.GetSubstructMatches(Chem.MolFromSmarts(g_smarts)):
            for i in match:
                if i not in col: col[i] = HL[g_col]; hat.append(i)
    bcol = {}
    for b in m.GetBonds():
        a1, a2 = b.GetBeginAtomIdx(), b.GetEndAtomIdx()
        if a1 in col and a2 in col and col[a1] == col[a2]:
            hb.append(b.GetIdx()); bcol[b.GetIdx()] = col[a1]
    for i, t in (notes or {}).items():
        m.GetAtomWithIdx(i).SetProp("atomNote", t)
    d = rdMolDraw2D.MolDraw2DSVG(-1, -1)
    o = d.drawOptions()
    rdMolDraw2D.SetACS1996Mode(o, (rdMolDraw2D.MeanBondLength(m) if m.GetNumBonds() else 1.5) * scale)
    o.useBWAtomPalette()
    o.clearBackground = False
    o.annotationFontScale = 0.75
    if cip:
        from rdkit.Chem import rdCIPLabeler
        rdCIPLabeler.AssignCIPLabels(m)
        o.addStereoAnnotation = True
    o.fillHighlights = True
    o.highlightRadius = 0.32
    o.setHighlightColour(HL[color])
    rdMolDraw2D.PrepareAndDrawMolecule(d, m, highlightAtoms=hat, highlightBonds=hb, highlightAtomColors=col, highlightBondColors=bcol)
    d.FinishDrawing()
    svg = d.GetDrawingText()
    svg = svg[svg.find("<svg"):]
    w = float(re.search(r"width='([\d.]+)px'", svg).group(1)); h = float(re.search(r"height='([\d.]+)px'", svg).group(1))
    svg = re.sub(r"(fill|stroke):#000000", r"\1:currentColor", svg)
    svg = re.sub(r"(fill|stroke)='#000000'", r"\1='currentColor'", svg)
    svg = re.sub(r"<rect style='opacity:1.0;fill:#FFFFFF;stroke:none'[^>]*>\s*</rect>", "", svg)
    svg = re.sub(r"<path[^>]*style='fill:none;stroke:#FF0000;stroke-width:0.6px[^>]*/>", "", svg)  # RDKit unknown-stereo boxes
    return svg, w, h

def wrap(text, width_px):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if _FONT.getlength(t) <= width_px or not cur:
            cur = t
        else:
            lines.append(cur); cur = wd
    if cur: lines.append(cur)
    return lines

def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def plate(tiles, cols=4, tile_w=190, tile_h=None, title=None, gap=12, cap_size=13, max_scale=1.6, panels=None, col_heads=None, heads_h=46):
    """tiles: list of dict(svg=(svg,w,h), cap='text', sub='optional second line in muted colour').
    All molecules share one scale (true relative size) unless that makes the largest overflow a tile."""
    n = len(tiles)
    rows = math.ceil(n / cols)
    real = [t for t in tiles if t]
    maxw = max(t["svg"][1] for t in real); maxh = max(t["svg"][2] for t in real)
    s = min(max_scale, (tile_w - 12) / maxw)
    if tile_h is None:
        tile_h = maxh * s + 10
    caplines = [wrap(t.get("cap", ""), tile_w - 8) if t else [] for t in tiles]
    sublines = [wrap(t.get("sub", ""), tile_w - 8) if t and t.get("sub") else [] for t in tiles]
    caph = max(len(a) + len(b) for a, b in zip(caplines, sublines)) * (cap_size + 4) + 10
    top = (34 if title else 6) + (heads_h if col_heads else 0)
    W = cols * tile_w + (cols - 1) * gap + 12
    H = top + rows * (tile_h + caph) + (rows - 1) * gap + 10
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-label="{_esc(title or "molecule plate")}" style="font-family:inherit">']
    if title:
        out.append(f'<text x="6" y="22" font-size="15" font-weight="600" class="fk-ink fk-t">{_esc(title)}</text>')
    if col_heads:
        for c, (h1, h2) in enumerate(col_heads):
            x0 = 6 + c * (tile_w + gap); yh = (34 if title else 6)
            out.append(f'<rect x="{x0}" y="{yh}" width="{tile_w}" height="{heads_h - 8}" rx="8" class="fk-band"/>')
            out.append(f'<text x="{x0 + tile_w / 2:.1f}" y="{yh + 17}" font-size="13.5" font-weight="600" text-anchor="middle" class="fk-acc fk-t">{_esc(h1)}</text>')
            out.append(f'<text x="{x0 + tile_w / 2:.1f}" y="{yh + 32}" font-size="12" text-anchor="middle" class="fk-mut fk-t">{_esc(h2)}</text>')
    for i, t in enumerate(tiles):
        if not t: continue
        r, c = divmod(i, cols)
        x0 = 6 + c * (tile_w + gap); y0 = top + r * (tile_h + caph + gap)
        svg, w, h = t["svg"]
        dw, dh = w * s, h * s
        inner = re.sub(r"<svg[^>]*>", "", svg, count=1).replace("</svg>", "")
        tint = t.get("tint")
        if tint:
            out.append(f'<rect x="{x0}" y="{y0}" width="{tile_w}" height="{tile_h + caph - 4}" rx="10" class="fk-band"/>')
        out.append(f'<svg x="{x0 + (tile_w - dw) / 2:.1f}" y="{y0 + (tile_h - dh) / 2:.1f}" width="{dw:.1f}" height="{dh:.1f}" viewBox="0 0 {w:.1f} {h:.1f}" class="mol-ink">{inner}</svg>')
        yy = y0 + tile_h + cap_size + 2
        for ln in caplines[i]:
            out.append(f'<text x="{x0 + tile_w / 2:.1f}" y="{yy:.1f}" font-size="{cap_size}" text-anchor="middle" font-weight="600" class="fk-ink fk-t">{_esc(ln)}</text>'); yy += cap_size + 4
        for ln in sublines[i]:
            out.append(f'<text x="{x0 + tile_w / 2:.1f}" y="{yy:.1f}" font-size="{cap_size - 1}" text-anchor="middle" class="fk-mut fk-t">{_esc(ln)}</text>'); yy += cap_size + 4
    out.append("</svg>")
    return "\n".join(out)
