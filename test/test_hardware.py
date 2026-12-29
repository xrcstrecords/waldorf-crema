"""Run the editor in Chrome against a real Crema over Web MIDI.

Changes only the edit buffer and restores the starting sound at the end.
Never stores or deletes presets. Usage: .venv/bin/python test/test_hardware.py [--headed]
"""
import functools, http.server, json, pathlib, sys, threading, time
from playwright.sync_api import sync_playwright
R = pathlib.Path(__file__).resolve().parent.parent
OUT = R / 'test' / 'hw-out'; OUT.mkdir(exist_ok=True)
bad = []
# Web MIDI permissions need a real origin, so serve the folder on localhost.
H = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(R)))
threading.Thread(target=H.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{H.server_port}'
def ok(n, c, x=''):
    print('PASS' if c else 'FAIL', n, x); c or bad.append(n)

SAME = "(s=>P.filter(p=>s.v[p.t]!==S.v[p.t]).map(p=>p.t))"
READ = "lock(()=>readQuiet(2500))"  # one read of the Crema's edit buffer, under the editor's lock

with sync_playwright() as pw:
    b = pw.chromium.launch(channel='chrome', headless='--headed' not in sys.argv)
    c = b.new_context(viewport={'width': 1360, 'height': 1000}, accept_downloads=True)
    c.grant_permissions(['midi', 'midi-sysex'], origin=URL)
    g = c.new_page(); er = []
    g.on('pageerror', lambda e: er.append(str(e)))
    g.goto(URL + '/crema-editor.html')
    g.click('#conn'); g.wait_for_timeout(2500)
    ports = g.eval_on_selector_all('#port option', 'o=>o.map(x=>x.textContent)')
    ok('Crema port found', any('Crema' in p for p in ports), ports)
    ok('sound loaded', g.input_value('#name') != '', repr(g.input_value('#name')) + ' / ' + g.inner_text('#stat'))
    g.evaluate("window.ORIG=structuredClone(S)")
    try:
        # 1. editor to Crema, fast mode
        n0 = g.evaluate("logs.length")
        t = time.time()
        g.evaluate("setV('pvol', S.v.pvol===.5?.6:.5)")
        g.wait_for_function("!L.dirty.size&&!pumping&&!L.busy", timeout=5000)
        dt = (time.time() - t) * 1000
        sent = g.evaluate(f"logs.slice({n0}).filter(l=>l.startsWith('→ f0 3e 30')&&l.split(' ')[5]==='10').map(l=>l.split(' ').slice(6,9).join(' '))")
        ok('first edit after loading is a full dump', len(sent) == 4, f'{sent} {dt:.0f} ms')
        n0 = g.evaluate("logs.length"); t = time.time()
        g.evaluate("setV('pvol', S.v.pvol===.5?.6:.5)")
        g.wait_for_function("!L.dirty.size&&!pumping&&!L.busy", timeout=5000)
        dt = (time.time() - t) * 1000
        sent = g.evaluate(f"logs.slice({n0}).filter(l=>l.startsWith('→ f0 3e 30')&&l.split(' ')[5]==='10').map(l=>l.split(' ').slice(6,9).join(' '))")
        ok('next edit is one delta packet', len(sent) == 1 and sent[0].split()[1] not in ('01', '02', '03', '04'), f'{sent} {dt:.0f} ms')
        diff = g.evaluate(f"{READ}.then(s=>s?{SAME}(s):'no reply')")
        ok('Crema holds the edit (readback equal)', diff == [], diff)
        # 2. burst of edits, like a mouse drag
        n0 = g.evaluate("logs.length")
        g.evaluate("(async()=>{for(let i=0;i<60;i++){setV('cut3',i/60);setV('res3',(60-i)/60);await sleep(10)}})()")
        g.wait_for_timeout(1200); g.wait_for_function("!L.dirty.size&&!pumping", timeout=5000)
        diff = g.evaluate(f"{READ}.then(s=>s?{SAME}(s):'no reply')")
        ok('burst of 120 edits arrives', diff == [], diff)
        seqs = g.evaluate(f"logs.slice({n0}).filter(l=>l.startsWith('→ f0 3e 30')&&l.split(' ')[5]==='10').map(l=>l.split(' ')[8])")
        print('     burst packets', len(seqs), 'full dumps', seqs.count('01'))
        ok('no lost-sync recovery needed', 'not received' not in g.inner_text('#stat'), g.inner_text('#stat'))
        # 3. full-dump mode (Fast off)
        g.evaluate("L.fast=false"); g.evaluate("setV('pvol',.42)")
        g.wait_for_function("!L.dirty.size&&!pumping&&!L.busy", timeout=5000)
        diff = g.evaluate(f"{READ}.then(s=>s?{SAME}(s):'no reply')")
        ok('full-dump mode edit arrives', diff == [], diff); g.evaluate("L.fast=true")
        # 4. follow loop timing: how long a quiet read takes
        ts = g.evaluate("(async()=>{const r=[];for(let i=0;i<10;i++){const t=performance.now();await lock(()=>readQuiet(2500));r.push(Math.round(performance.now()-t))}return r})()")
        ok('read of the edit buffer', max(ts) < 1500, f'{ts} ms')
        # 5. librarian names
        g.click('nav button:text("Librarian")'); g.click('text=Read presets'); g.wait_for_timeout(6000)
        nm = g.evaluate("names.filter(Boolean).map(x=>x.name||x)")
        (OUT / 'names.json').write_text(json.dumps(g.evaluate("names"), indent=0))
        ok('preset names read', len(nm) == 139, f'{len(nm)}: {nm[:4]}')
        g.screenshot(path=str(OUT / 'librarian.png'))
        # 6. display mirror
        g.click('nav button:text("Settings")'); g.wait_for_timeout(3000)
        g.locator('#scr').screenshot(path=str(OUT / 'display.png'))
        ok('display copy drawn', g.evaluate("(()=>{const d=$('scr').getContext('2d').getImageData(0,0,128,64).data;let n=0;for(let i=0;i<d.length;i+=4)n+=d[i]>128;return n})()") > 50)
        g.click('nav button:text("Panel")'); g.wait_for_timeout(500); g.screenshot(path=str(OUT / 'panel.png'))
    finally:
        g.evaluate("S=structuredClone(ORIG)")
        r = g.evaluate("lock(()=>sendFull(S))")
        diff = g.evaluate(f"{READ}.then(s=>s?{SAME}(s):'no reply')")
        ok('starting sound restored', r == 0 and diff == [], f'code {r} {diff}')
        (OUT / 'protocol-log.txt').write_text(g.evaluate("logs.join('\\n')"))
    ok('no page errors', not er, er[:3])
    b.close()
print('ALL PASS' if not bad else f'{len(bad)} FAILED: {bad}')
