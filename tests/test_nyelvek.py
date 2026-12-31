#!/usr/bin/env python3
"""A nyelvváltás gátja: python3 tests/test_nyelvek.py [képmappa] [--resz 375|1024|1440|jovo]  (rész nélkül minden; Playwright + Chromium kell).
Méri: nincs lefordítatlan szöveg, a számok mindhárom nyelven azonosak, a kijelölés túléli
a váltást, nincs vízszintes kilógás 3 képernyőméreten, a 2027-es hetek feliratai nem fednek át."""
import functools, http.server, json, pathlib, re, sys, threading
from playwright.sync_api import sync_playwright
G = pathlib.Path(__file__).resolve().parent.parent / "dashboard"
A = sys.argv[1:]
RESZ = A.pop(A.index("--resz") + 1) if "--resz" in A else None
A = [a for a in A if a != "--resz"]
KEP = pathlib.Path(A[0]) if A else None
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(G)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{srv.server_port}/index.html"
D = json.loads((G / "data.json").read_text())
hiba = []
def ok(f, m):
    if not f: hiba.append(m); print("ROSSZ", m)
HU = re.compile(r"[őű]|\b(hét|hó|év|tojás|árjegyzés|egység|törlés|csibe|csirke|frissül|adatpont|tartás)", re.I)
RO = re.compile(r"[țșăâî]|\b(ouă|săpt|cotați|lună|luni|zile|unit[aă]ți|pui)\b", re.I)
EN = re.compile(r"\b(eggs?|weeks?|quotations?|updated|price|chicks|barn|white|brown|period)\b", re.I)
IDEGEN = {"hu": [RO, EN], "ro": [HU, EN], "en": [HU, RO]}
def szoveg(g):   # az eredeti (holland/német) nevek és a nyelvváltó nélkül
    return g.evaluate("(()=>{const b=document.body.cloneNode(true);b.querySelectorAll('.orig,#langs,script').forEach(e=>e.remove());return b.innerText+' '+[...b.querySelectorAll('[title]')].map(e=>e.title).join(' ')})()")
def szamok(g): return g.evaluate("[...document.querySelectorAll('.card .pr,.card .ch')].map(e=>e.childNodes[0].textContent.replace(',', '.').replace(/[^0-9.+-]/g,''))")
with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        for w, h in ((375, 740), (1024, 768), (1440, 900)):
            if RESZ not in (None, str(w)): continue
            c = b.new_context(viewport={"width": w, "height": h}); g = c.new_page(); er = []
            g.on("pageerror", lambda e: er.append(str(e))); g.goto(U); g.wait_for_selector(".card")
            ok(g.evaluate("document.documentElement.lang") == "hu", "az alapnyelv nem magyar")
            for i, k in enumerate(D["categories"]):
                g.click(f'#tabs button[data-k="{k["key"]}"]'); vart = None
                g.evaluate("document.querySelectorAll('.grp .gh input').forEach(()=>{})")
                for l in ("hu", "ro", "en"):
                    g.click(f'#langs button[data-lang="{l}"]'); g.wait_for_timeout(180); t = szoveg(g)
                    for r in IDEGEN[l]:
                        m = r.search(re.sub(r"Dashboard|pluimveebeurs\S*|The ", "", t)); ok(not m, f"{w} {k['key']} {l}: idegen szó: {m and t[max(0,m.start()-30):m.end()+30]!r}")
                    ok("undefined" not in t and "NaN" not in t and "[object" not in t, f"{k['key']} {l}: undefined/NaN")
                    s = szamok(g); vart = vart or s; ok(s and s == vart, f"{k['key']} {l}: eltérő számok {s} != {vart}")
                    kl = g.evaluate("document.documentElement.scrollWidth-innerWidth"); ok(kl <= 0, f"{w} {k['key']} {l}: kilóg {kl}px")
                    x = g.evaluate("[...document.querySelectorAll('#chart text[text-anchor=middle]')].map(e=>e.getBoundingClientRect()).map(r=>[r.left,r.right]).sort((a,b)=>a[0]-b[0])")
                    ok(all(a[1] <= z[0] for a, z in zip(x, x[1:])), f"{w} {k['key']} {l}: tengelyfeliratok átfednek")
                    if KEP and i in (0, 2): g.screenshot(path=str(KEP / f"d-{w}-{k['key']}-{l}.png"), full_page=w < 500)
            # minden adatsornak van fordítása (új forrásnál ez szól)
            hianyzo = g.evaluate("Object.keys(L).flatMap(l=>CATS.flatMap(c=>[...(L[l].cats[c.key]?[]:[l+':'+c.key]),...(L[l].desc[c.key]?[]:[l+':desc:'+c.key]),...c.series.flatMap(s=>[...(L[l].unitNames[s.unit]?[]:[l+':'+s.unit]),...(L[l].names[s.key.split('__')[0]]||c.key==='napos_csibe'?[]:[l+':'+s.key])])]))")
            ok(not hianyzo, f"hiányzó fordítás: {hianyzo}")
            ok(g.evaluate("(()=>{const k=(o,p='')=>Object.entries(o).flatMap(([a,v])=>v&&typeof v==='object'&&!Array.isArray(v)?k(v,p+a+'.'):[p+a]).sort().join();return k(L.hu)===k(L.ro)&&k(L.hu)===k(L.en)})()"), "a három szótár kulcsai eltérnek")
            # állapot megmarad; a választás újratöltés után is
            g.click('#tabs button[data-k="etkezesi"]'); g.click('#rangeSeg button[data-r="26"]'); g.click("#clearAll"); g.locator(".grp .gh input").first.check()
            e = g.evaluate("[CAT,UNIT,RANGE,[...SEL].join()].join('|')"); g.click('#langs button[data-lang="ro"]'); ok(g.evaluate("[CAT,UNIT,RANGE,[...SEL].join()].join('|')") == e, "a kijelölés elveszett váltáskor")
            g.reload(); g.wait_for_selector(".card"); ok(g.evaluate("LANG") == "ro", "a választott nyelv nem maradt meg")
            g.goto(U); g.wait_for_selector(".card"); ok(g.evaluate("LANG") == "ro", "a nyelv ?lang= nélkül nem maradt meg")
            g.goto(U + "?lang=en"); g.wait_for_selector(".card"); ok(g.evaluate("LANG") == "en", "?lang=en nem hat")
            g.goto(U + "?lang=constructor"); g.wait_for_selector(".card"); ok(g.evaluate("LANG") in ("ro", "en"), "hibás ?lang= eltöri")
            g.hover("#cap"); g.wait_for_timeout(150); ok(g.is_visible("#tip"), "nincs buborék"); ok(not er, f"JS-hiba {er}"); c.close()
        # jövő: 2027-es hetek + elavult sorozat + betöltési hiba
        J = json.loads(json.dumps(D))
        for k in J["categories"]:
            for s in k["series"]:
                s["points"] += [{"week": f"2027-W{n:02}", "date": f"2027-01-{n*6:02}", "price": s["points"][-1]["price"], "change": 0.1} for n in range(1, 5)]
        J["freshness"]["series_stale"] = [{"key": "kruisem__L__wit", "label": "x", "reason": "age", "days_since_update": 23}, {"key": "ross_308", "label": "y", "reason": "delivery", "days_since_delivery": 1}]
        for l in ("hu", "ro", "en") if RESZ in (None, "jovo") else ():
            for w in (375, 1440):
                c = b.new_context(viewport={"width": w, "height": 800}); g = c.new_page(); g.route("**/data.json", lambda r: r.fulfill(json=J)); g.goto(U + f"?lang={l}"); g.wait_for_selector(".card")
                x = g.evaluate("[...document.querySelectorAll('#chart text[text-anchor=middle]')].map(e=>e.getBoundingClientRect()).map(r=>[r.left,r.right]).sort((a,b)=>a[0]-b[0])")
                ok(len(x) > 1 and all(a[1] <= z[0] for a, z in zip(x, x[1:])), f"2027 {w} {l}: átfedés"); 
                if w == 375: print(l, "|", g.inner_text("#freshwarn"), "|", g.inner_text("#chRange"))
                c.close()
            c = b.new_context(); g = c.new_page(); g.route("**/data.json", lambda r: r.abort()); g.goto(U + f"?lang={l}"); g.wait_for_timeout(300); ok("❌" in g.inner_text("#sub"), f"{l}: nincs hibaüzenet"); c.close()
    finally: b.close(); srv.shutdown()
print("HIBA" if hiba else "RENDBEN", len(hiba)); sys.exit(bool(hiba))
