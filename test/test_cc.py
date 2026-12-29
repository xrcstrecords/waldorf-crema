"""CC path against the real Crema: needs CC 20 mapped to Texture Type on the unit.
Sends Type changes as CC, checks the readback, then restores the starting sound."""
import functools, http.server, pathlib, threading
from playwright.sync_api import sync_playwright
R = pathlib.Path(__file__).resolve().parent.parent
H = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(R)))
threading.Thread(target=H.serve_forever, daemon=True).start(); URL = f'http://127.0.0.1:{H.server_port}'
bad = []
def ok(n, c, x=''): print('PASS' if c else 'FAIL', n, x); c or bad.append(n)
with sync_playwright() as pw:
    b = pw.chromium.launch(channel='chrome'); c = b.new_context(); c.grant_permissions(['midi', 'midi-sysex'], origin=URL)
    c.add_init_script("localStorage.setItem('crema.cc',JSON.stringify({txvr:20}))")
    g = c.new_page(); er = []; g.on('pageerror', lambda e: er.append(str(e)))
    g.goto(URL + '/crema-editor.html'); g.click('#conn'); g.wait_for_timeout(2500)
    g.evaluate("window.ORIG=structuredClone(S)")
    try:
        for v in (5, 12, 23, 0):
            n0 = g.evaluate("logs.length"); g.evaluate(f"setV('txvr',{v})"); g.wait_for_timeout(1500)
            sent = g.evaluate(f"logs.slice({n0}).filter(l=>l.startsWith('→')).filter(l=>!/^→ f0 3e 30 7f 11 /.test(l)).map(l=>l.slice(2,10))")
            got = g.evaluate("lock(()=>readQuiet(2500)).then(s=>s&&s.v.txvr)")
            ok(f'Type {v} sent as CC only', all(x.startswith('b0') for x in sent) and len(sent) >= 1, sent)
            ok(f'Crema has Type {v}', got == v, got)
    finally:
        g.evaluate("S=structuredClone(ORIG)"); r = g.evaluate("lock(()=>sendFull(S))")
        d = g.evaluate("lock(()=>readQuiet(2500)).then(s=>s?P.filter(p=>s.v[p.t]!==S.v[p.t]).map(p=>p.t):'no reply')")
        ok('starting sound restored', r == 0 and d == [], d)
    ok('no page errors', not er, er[:3]); b.close()
print('ALL PASS' if not bad else f'FAILED: {bad}')
