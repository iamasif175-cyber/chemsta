"""Layout check for figure SVGs (run after building any figure; a figure must pass before use).

    python3 scripts/figcheck.py <svg files or folders> [--json out.json]

Checks, in the rendered figure (same CSS as the video, figure scaled to 1000 px wide for overlap tests):
  overlap  : two labels overlap (more than 12 % of the smaller one)
  through  : a bond, line or curly arrow passes through a label
  clipped  : a label runs past the edge of the figure
  small    : text smaller than 17 px (atom labels inside molecule drawings: 16.5 px) as shown in the
             1280x720 video frame (engine box: 1200x314 for aspect >= 1.9, else 784x442)
"""
import asyncio, glob, json, os, sys
from playwright.async_api import async_playwright

CSS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "chemsta", "video", "fig.css")).read() \
      if os.path.exists("/home/claude/chemsta/video/fig.css") else ""
JS = r"""() => {
  const svg = document.querySelector('svg'); const R = svg.getBoundingClientRect();
  const vb = svg.viewBox.baseVal, ar = vb.width / vb.height;
  // size as shown in the 1280x720 video: engine puts aspect>=1.9 in a 1200x314 box, others in 784x442
  const bw = ar >= 1.9 ? 1200 : 784, bh = ar >= 1.9 ? 314 : 442;
  const scale = Math.min(bw / vb.width, bh / vb.height), pxScale = scale * vb.width / R.width;   // user units -> frame px; screen px -> frame px
  const rect = e => { const r = e.getBoundingClientRect(); return {x: r.left - R.left, y: r.top - R.top, w: r.width, h: r.height}; };
  const texts = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim() && getComputedStyle(t).display !== 'none' && !t.closest('svg svg'));
  const T = texts.map(t => ({s: t.textContent.trim().slice(0, 40), r: rect(t), fs: parseFloat(getComputedStyle(t).fontSize) * (Math.hypot(t.getScreenCTM().a, t.getScreenCTM().b) / svg.getScreenCTM().a) * scale}));
  // molecule drawings (RDKit): atom labels are glyph paths class atom-N; estimate their font size from glyph height
  const mol = {};
  for (const pth of svg.querySelectorAll('svg svg path[class^="atom-"]')) {
    const k = pth.getAttribute('class') + '@' + [...svg.querySelectorAll('svg svg')].indexOf(pth.closest('svg'));
    const r = pth.getBoundingClientRect(), d = pth.getAttribute('d') || '';
    if ((d.match(/M/g) || []).length === 1 && (d.match(/L/g) || []).length >= 16 && r.height > 0 && r.width / r.height > 0.8 && r.width / r.height < 1.25) continue;  // radical dot
    mol[k] = Math.max(mol[k] || 0, r.height);
  }
  let molMin = 1e9, molN = 0;
  for (const h of Object.values(mol)) { molMin = Math.min(molMin, h / 0.72); molN++; }
  const out = [];
  const inter = (a, b) => Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  for (let i = 0; i < T.length; i++) {
    const a = T[i];
    if (a.fs < (/^[+−\-⊕⊖δ+−]{1,2}$/.test(a.s) ? 13 : 17)) out.push({k: 'small', s: a.s, v: +a.fs.toFixed(1)});   // charge signs may be smaller
    if (a.r.x < -1 || a.r.y < -1 || a.r.x + a.r.w > R.width + 1 || a.r.y + a.r.h > R.height + 1) out.push({k: 'clipped', s: a.s});
    for (let j = i + 1; j < T.length; j++) {
      const b = T[j], ov = inter(a.r, b.r), m = Math.min(a.r.w * a.r.h, b.r.w * b.r.h);
      if (m && ov / m > 0.12) out.push({k: 'overlap', s: a.s + ' | ' + b.s});
    }
  }
  if (molN && molMin * pxScale < 16.5) out.push({k: 'small', s: 'molecule atom labels', v: +(molMin * pxScale).toFixed(1)});
  // strokes through labels: sample points along every line / path / polyline
  const shrink = r => ({x: r.x + r.w * 0.18, y: r.y + r.h * 0.22, w: r.w * 0.64, h: r.h * 0.5});
  const boxes = T.map(t => ({s: t.s, r: shrink(t.r)}));
  const M = svg.getScreenCTM();
  const pt = (x, y) => { const p = svg.createSVGPoint(); p.x = x; p.y = y; const q = p.matrixTransform(M); return [q.x - R.left, q.y - R.top]; };
  const strokes = [...svg.querySelectorAll('line, path, polyline')].filter(e => !e.closest('svg svg') && getComputedStyle(e).stroke !== 'none' && !/\bfk-(a|b|lobe)\b/.test(e.getAttribute('class') || ''));   // orbital lobes are drawn behind atoms on purpose
  const seen = new Set();
  for (const e of strokes) {
    let pts = [];
    if (e.tagName === 'line') { const g = n => +e.getAttribute(n); for (let k = 0; k <= 20; k++) pts.push(pt(g('x1') + (g('x2') - g('x1')) * k / 20, g('y1') + (g('y2') - g('y1')) * k / 20)); }
    else { try { const L = e.getTotalLength(); for (let k = 0; k <= 40; k++) { const p = e.getPointAtLength(L * k / 40); pts.push(pt(p.x, p.y)); } } catch (x) {} }
    const isArrow = (e.getAttribute('class') || '').includes('arrow');
    for (const b of boxes) {
      if (pts.some(([x, y]) => x > b.r.x && x < b.r.x + b.r.w && y > b.r.y && y < b.r.y + b.r.h)) {
        const key = b.s + (isArrow ? ' (arrow)' : ' (line)'); if (!seen.has(key)) { seen.add(key); out.push({k: 'through', s: key}); }
      }
    }
  }
  return out;
}"""

sys.path.insert(0, "/home/claude/chemsta/video")
from figpage import paginate        # the video shows big plates a few tiles at a time: check what the video shows

async def check(files):
    res = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(**({"executable_path": "/usr/bin/google-chrome"} if os.path.exists("/usr/bin/google-chrome") else {}))
        pg = await b.new_page(viewport={"width": 1000, "height": 900})
        for f in files:
            pages, _ = paginate(open(f).read())
            res[f] = []
            for pi, svg in enumerate(pages):
                await pg.set_content(f"<html><head><style>{CSS} body{{margin:0}} svg{{width:1000px;height:auto;display:block}}</style></head><body>{svg}</body></html>")
                try: iss = await pg.evaluate(JS)
                except Exception as e: iss = [{"k": "error", "s": str(e)[:80]}]
                for it in iss:
                    if len(pages) > 1: it["s"] = f"[page {pi + 1}/{len(pages)}] " + it["s"]
                res[f] += iss
        await b.close()
    return res

if __name__ == "__main__":
    args = sys.argv[1:]; out = None
    if "--json" in args: i = args.index("--json"); out = args[i + 1]; del args[i:i + 2]
    files = []
    for a in args: files += sorted(glob.glob(os.path.join(a, "*.svg"))) if os.path.isdir(a) else [a]
    res = asyncio.run(check(files))
    bad = 0
    for f, issues in res.items():
        if issues:
            bad += 1; print(os.path.basename(f))
            for it in issues[:12]: print(f"   {it['k']:8s} {it['s']}" + (f"  ({it['v']} px)" if 'v' in it else ""))
            if len(issues) > 12: print(f"   … {len(issues) - 12} more")
    print(f"{len(files) - bad}/{len(files)} figures pass")
    if out: json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    sys.exit(1 if bad else 0)
