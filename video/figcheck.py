"""Layout check for figure SVGs (run after building any figure; a figure must pass before use).

    python3 scripts/figcheck.py <svg files or folders> [--json out.json]

Checks, in the rendered figure (same CSS as the video, figure scaled to 1000 px wide):
  overlap  : two labels overlap (more than 12 % of the smaller one)
  through  : a bond, line or curly arrow passes through a label
  clipped  : a label runs past the edge of the figure
  small    : a label is smaller than 20 px at 1000 px figure width (too small for phone video)
"""
import asyncio, glob, json, os, sys
from playwright.async_api import async_playwright

CSS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "chemsta", "video", "fig.css")).read() \
      if os.path.exists("/home/claude/chemsta/video/fig.css") else ""
JS = r"""() => {
  const svg = document.querySelector('svg'); const R = svg.getBoundingClientRect();
  const scale = 1000 / R.width;                         // report sizes at 1000 px width
  const rect = e => { const r = e.getBoundingClientRect(); return {x: r.left - R.left, y: r.top - R.top, w: r.width, h: r.height}; };
  const texts = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim() && getComputedStyle(t).display !== 'none' && !t.closest('svg svg'));
  const T = texts.map(t => ({s: t.textContent.trim().slice(0, 40), r: rect(t), fs: parseFloat(getComputedStyle(t).fontSize) * scale}));
  const out = [];
  const inter = (a, b) => Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  for (let i = 0; i < T.length; i++) {
    const a = T[i];
    if (a.fs < 19.5) out.push({k: 'small', s: a.s, v: +a.fs.toFixed(1)});
    if (a.r.x < -1 || a.r.y < -1 || a.r.x + a.r.w > R.width + 1 || a.r.y + a.r.h > R.height + 1) out.push({k: 'clipped', s: a.s});
    for (let j = i + 1; j < T.length; j++) {
      const b = T[j], ov = inter(a.r, b.r), m = Math.min(a.r.w * a.r.h, b.r.w * b.r.h);
      if (m && ov / m > 0.12) out.push({k: 'overlap', s: a.s + ' | ' + b.s});
    }
  }
  // strokes through labels: sample points along every line / path / polyline
  const shrink = r => ({x: r.x + r.w * 0.18, y: r.y + r.h * 0.22, w: r.w * 0.64, h: r.h * 0.5});
  const boxes = T.map(t => ({s: t.s, r: shrink(t.r)}));
  const M = svg.getScreenCTM();
  const pt = (x, y) => { const p = svg.createSVGPoint(); p.x = x; p.y = y; const q = p.matrixTransform(M); return [q.x - R.left, q.y - R.top]; };
  const strokes = [...svg.querySelectorAll('line, path, polyline')].filter(e => !e.closest('svg svg') && getComputedStyle(e).stroke !== 'none');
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

async def check(files):
    res = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(**({"executable_path": "/usr/bin/google-chrome"} if os.path.exists("/usr/bin/google-chrome") else {}))
        pg = await b.new_page(viewport={"width": 1000, "height": 900})
        for f in files:
            svg = open(f).read()
            await pg.set_content(f"<html><head><style>{CSS} body{{margin:0}} svg{{width:1000px;height:auto;display:block}}</style></head><body>{svg}</body></html>")
            try: res[f] = await pg.evaluate(JS)
            except Exception as e: res[f] = [{"k": "error", "s": str(e)[:80]}]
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
