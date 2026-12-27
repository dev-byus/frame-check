#!/usr/bin/env python3
"""Check every frame of an HTML animation for things that cover each other.

The page must define window.seek(t) and window.duration (seconds) and mark
elements with data-check="name". See SKILL.md for the details.
"""
import argparse
import functools
import http.server
import pathlib
import sys
import threading

from playwright.sync_api import sync_playwright

JS = r"""
window.__fc = (() => {
  const visible = e => {
    for (let n = e; n && n.nodeType === 1; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < 0.05) return false;
    }
    return true;
  };
  const quad = e => {
    if (e instanceof SVGGraphicsElement && !(e instanceof SVGSVGElement)) {
      const b = e.getBBox(), m = e.getScreenCTM();
      return [[b.x, b.y], [b.x + b.width, b.y], [b.x + b.width, b.y + b.height], [b.x, b.y + b.height]]
        .map(([x, y]) => { const p = new DOMPoint(x, y).matrixTransform(m); return [p.x + scrollX, p.y + scrollY]; });
    }
    if (!(e instanceof HTMLElement)) {
      const r = e.getBoundingClientRect();
      return [[r.left, r.top], [r.right, r.top], [r.right, r.bottom], [r.left, r.bottom]].map(([x, y]) => [x + scrollX, y + scrollY]);
    }
    const w = e.offsetWidth, h = e.offsetHeight;
    let p = [[0, 0], [w, 0], [w, h], [0, h]];
    for (let n = e; n instanceof HTMLElement; n = n.offsetParent) {
      const s = getComputedStyle(n);
      let m = new DOMMatrix();
      if (s.translate !== 'none') { const [a, b = '0'] = s.translate.split(' '); m = m.translate(parseFloat(a), parseFloat(b)); }
      if (s.rotate !== 'none') m = m.rotate(parseFloat(s.rotate));
      if (s.scale !== 'none') { const [a, b = a] = s.scale.split(' '); m = m.scale(+a, +b); }
      if (s.transform !== 'none') m = m.multiply(new DOMMatrix(s.transform));
      const [ox, oy] = s.transformOrigin.split(' ').map(parseFloat);
      p = p.map(([x, y]) => { const q = m.transformPoint(new DOMPoint(x - ox, y - oy)); return [q.x + ox + n.offsetLeft, q.y + oy + n.offsetTop]; });
      if (n.offsetParent && n.offsetParent !== document.body) p = p.map(([x, y]) => [x + n.offsetParent.clientLeft - n.offsetParent.scrollLeft, y + n.offsetParent.clientTop - n.offsetParent.scrollTop]);
    }
    return p;
  };
  const area = p => p.reduce((s, [x, y], i) => { const [a, b] = p[(i + 1) % p.length]; return s + x * b - a * y; }, 0) / 2;
  const ccw = p => area(p) < 0 ? [...p].reverse() : p;
  const clip = (a, b) => {
    let out = a;
    for (let i = 0; i < b.length && out.length; i++) {
      const [x1, y1] = b[i], [x2, y2] = b[(i + 1) % b.length], inp = out;
      const side = ([x, y]) => (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1);
      out = [];
      inp.forEach((p, k) => {
        const q = inp[(k + 1) % inp.length], sp = side(p), sq = side(q);
        if (sp >= 0) out.push(p);
        if ((sp >= 0) !== (sq >= 0)) { const t = sp / (sp - sq); out.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]); }
      });
    }
    return out.length > 2 ? Math.abs(area(out)) : 0;
  };
  return async (t, minArea) => {
    await window.seek(t);
    const L = [...document.querySelectorAll('[data-check]')].filter(visible).map(e => ({ e, name: e.dataset.check, allow: (e.dataset.allow || '').split(',').map(s => s.trim()), p: ccw(quad(e)) }));
    if (window.boxes) window.boxes().forEach(b => L.push({ name: b.name, allow: b.allow || [], p: ccw(b.points) }));
    const hits = [];
    L.forEach((a, i) => L.slice(i + 1).forEach(b => {
      if (a.allow.includes(b.name) || b.allow.includes(a.name)) return;
      if (a.e && b.e && (a.e.contains(b.e) || b.e.contains(a.e))) return;
      const s = clip(a.p, b.p);
      if (s >= minArea) hits.push([a.name + ' x ' + b.name, Math.round(s)]);
    }));
    return { hits, seen: L.map(x => x.name) };
  };
})();
"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("page", help="HTML file or http(s) address")
    ap.add_argument("--size", default="1080x1920", help="width x height (default 1080x1920)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--min-area", type=float, default=50, help="smallest overlap to report, in square pixels")
    ap.add_argument("--save", help="folder for a picture of the worst frame of each overlap")
    ap.add_argument("--browser", help="path to Chrome or Chromium, if Playwright has none")
    a = ap.parse_args()
    w, h = map(int, a.size.lower().split("x"))

    url = a.page
    if not url.startswith(("http://", "https://")):
        f = pathlib.Path(url).resolve()
        if not f.is_file():
            sys.exit(f"File not found: {f}")
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(f.parent)))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_port}/{f.name}"

    found, seen = {}, set()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=a.browser, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        pg = b.new_page(viewport={"width": w, "height": h})
        pg.goto(url)
        try:
            pg.wait_for_function("typeof window.seek === 'function' && window.duration > 0", timeout=30000)
        except Exception:
            sys.exit("The page has to define window.seek(t) and window.duration. See SKILL.md.")
        pg.evaluate("document.fonts.ready.then(() => 1)")
        pg.evaluate(JS + ";1")
        n = round(pg.evaluate("window.duration") * a.fps)
        for i in range(n):
            r = pg.evaluate("([t, m]) => window.__fc(t, m)", [i / a.fps, a.min_area])
            seen.update(r["seen"])
            for name, s in r["hits"]:
                runs = found.setdefault(name, [])
                if runs and runs[-1][1] == i - 1:
                    runs[-1][1] = i
                    if s > runs[-1][2]:
                        runs[-1][2:] = [s, i]
                else:
                    runs.append([i, i, s, i])
        print(f"{n} frames checked, {len(seen)} things: {', '.join(sorted(seen)) or 'none'}")
        if not seen:
            sys.exit('Nothing to check. Mark elements with data-check="name".')
        rows = sorted((r[0], r[1], r[2], r[3], k) for k, v in found.items() for r in v)
        for start, end, s, worst, k in rows:
            c = end - start + 1
            print(f"OVERLAP  {start / a.fps:.2f}-{end / a.fps:.2f} s  {c:4d} {'frame ' if c == 1 else 'frames'}  {k}  (worst at {worst / a.fps:.2f} s, {s} px)")
            if a.save:
                out = pathlib.Path(a.save)
                out.mkdir(parents=True, exist_ok=True)
                pg.evaluate("async t => { await window.seek(t); }", worst / a.fps)
                pg.screenshot(path=str(out / f"overlap-{worst:05d}.png"))
        b.close()
    print("No overlaps found. Now watch it yourself." if not rows else f"{len(rows)} overlap{'s' * (len(rows) > 1)} found.")
    sys.exit(1 if rows else 0)


if __name__ == "__main__":
    main()
