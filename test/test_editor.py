import glob,json,os,pathlib,shutil
from playwright.sync_api import sync_playwright
R=str(pathlib.Path(__file__).resolve().parent.parent)
fs=sorted(glob.glob(R+'/samples/*.syx'));bad=[]
def ok(n,c,x=''):
    print('PASS' if c else 'FAIL',n,x);c or bad.append(n)
SAME="P.every(p=>sim.s.v[p.t]===S.v[p.t])"
with sync_playwright() as pw:
    exe='/usr/bin/google-chrome'
    b=pw.chromium.launch(**({'executable_path':exe} if os.path.exists(exe) else {'channel':'chrome'}))
    c=b.new_context(viewport={'width':1360,'height':1000},accept_downloads=True);g=c.new_page();er=[]
    g.on('pageerror',lambda e:er.append(str(e)))
    # the simulator tests were timed for the old fast polling; keep that here
    c.add_init_script("localStorage.setItem('crema.load',JSON.stringify({gap:0,quiet:0,rIdle:350,rHot:50,follow:true}))");g.goto('file://'+R+'/crema-editor.html')
    for f in fs:
        d=list(open(f,'rb').read());ok('round trip '+os.path.basename(f),g.evaluate('''d=>{const a=new Asm();let s;const ms=splitSyx(new Uint8Array(d));for(const m of ms)s=a.feed(m)||s;const o=packets(s,ms[0][3],ms[0][5]).flat();return o.length===d.length&&o.every((x,i)=>x===d[i])}''',d))
    g.set_input_files('#file',fs);g.wait_for_timeout(200)
    g.select_option('#port','sim');g.wait_for_timeout(900);ok('connect loads the sound',g.input_value('#name')=='Simulator')
    # Crema to editor
    g.evaluate("sim.s.v.txvr=5;S.v.txvr=5;render()");g.wait_for_timeout(500)
    g.evaluate("sim.panel('wtp3',.77)");g.wait_for_timeout(700);ok('panel knob shows in editor',g.evaluate("Math.abs(S.v.wtp3-.77)<1e-6") and '0.77' in g.inner_text('.k[data-id=wtp3]'),g.inner_text('#stat'))
    g.evaluate("sim.panel('txvr',20)");g.wait_for_timeout(700);ok('type change redraws the panel',g.locator('.k[data-id=fmo4]').count()==1)
    g.click('#undo');g.wait_for_timeout(500);ok('undo covers panel moves',g.evaluate("sim.s.v.txvr")==5)
    # both sides at once
    g.evaluate('''async()=>{for(let i=0;i<120;i++){sim.panel('ani3',i/120);setV('wtp3',(i%50)/50);await sleep(12)}}''');g.wait_for_timeout(900)
    ok('both sides at once settle equal',g.evaluate(SAME) and g.evaluate("Math.abs(S.v.ani3-119/120)<1e-6&&Math.abs(S.v.wtp3-19/50)<1e-6"))
    bx=g.locator('.k[data-id=lav3]').bounding_box();g.mouse.move(bx['x']+40,bx['y']+30);g.mouse.down()
    for i in range(20):
        g.mouse.move(bx['x']+40,bx['y']+30+i*3);g.evaluate("i=>sim.panel('pvol',i/40)",i);g.wait_for_timeout(20)
    g.mouse.up();g.wait_for_timeout(800);ok('drag while the panel moves',g.evaluate(SAME) and g.evaluate("S.v.lav3<.8"))
    bx=g.locator('.k[data-id=txvr]').bounding_box();g.mouse.move(bx['x']+40,bx['y']+30);g.mouse.down();g.mouse.move(bx['x']+40,bx['y']-120,steps=30);g.mouse.up();g.wait_for_timeout(500);ok('Type knob drags across engines',g.evaluate("S.v.txvr>=20&&sim.s.v.txvr===S.v.txvr"))
    g.evaluate("sim.s=structuredClone(sim.lib[3])");g.wait_for_timeout(900);ok('preset change on the Crema',g.input_value('#name')=='Sim preset 4')
    g.evaluate("sim.cnt=77");g.evaluate("setV('cut3',.33)");g.wait_for_timeout(700);ok('recovers from lost sync',g.evaluate(SAME))
    g.uncheck('#live');g.evaluate("setV('cut3',.5);sim.panel('res3',.4)");g.wait_for_timeout(600);ok('Live off isolates both sides',g.evaluate("S.v.res3!==sim.s.v.res3&&Math.abs(sim.s.v.cut3-.33)<1e-6"))
    g.check('#live');g.wait_for_timeout(700);ok('Live on sends offline edits',g.evaluate(SAME) and g.evaluate("S.v.cut3===.5"))
    # librarian
    g.click('nav button:text("Librarian")');g.click('text=Read presets');g.wait_for_timeout(700)
    L=lambda i:g.locator('[data-lib]').nth(i);D=lambda i:g.locator(f'[data-slot="{i}"]')
    L(0).click();L(2).click(modifiers=['Shift']);L(0).drag_to(D(7));ok('drag three sounds onto slots',g.evaluate("[7,8,9].map(i=>view(i)?.name).join()")=='7th Planet,AZ Bassss,Add Harm Pad',g.inner_text('#stat'))
    D(0).click();D(0).drag_to(D(3));ok('slot onto slot swaps',g.evaluate("view(0).name+view(3).name")=='Sim preset 4Sim preset 1')
    D(5).click();g.click('text=Clear slot');ok('nothing written yet',g.evaluate("sim.lib[7]===null&&sim.lib[5]!==null&&sim.lib[0].name==='Sim preset 1'"))
    g.locator('.chip').drag_to(D(11));ok('editor sound onto a slot',g.evaluate("view(11).name")=='Sim preset 4')
    n=g.locator('[data-lib]').count();D(1).drag_to(L(1));g.wait_for_timeout(500);ok('slot into library',g.locator('[data-lib]').count()==n+1 and g.evaluate("LIB[1].s.name")=='Sim preset 2')
    # fail half way, then retry
    g.evaluate("window._rx=sim.rx.bind(sim);window._n=0;sim.rx=m=>{if(m[4]===0x13&&++_n===9)return;_rx(m)};0")
    g.click('text=/Write \\d+ changes/')
    with g.expect_download() as dl:g.click('text=/Press again/')
    g.wait_for_timeout(2500);ok('failed write is reported',"Stopped" in g.inner_text('#stat'),g.inner_text('#stat'));ok('originals were backed up',os.path.getsize(dl.value.path())==3*3596)
    g.evaluate("sim.rx=_rx;0");left=g.evaluate("plan.size");g.click('text=/Write \\d+ change/');g.click('text=/Press again/');g.wait_for_timeout(3000)
    ok('retry completes the plan',g.evaluate("plan.size")==0 and g.evaluate("[0,3,5,7,8,9,11].map(i=>sim.lib[i]?.name??'-').join()")=='Sim preset 4,Sim preset 1,-,7th Planet,AZ Bassss,Add Harm Pad,Sim preset 4',f'{left} left')
    g.evaluate('''d=>{const t=new DataTransfer();t.items.add(new File([new Uint8Array(d)],'x.syx'));document.querySelector('[data-slot="20"]').dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:t}))}''',list(open(fs[-1],'rb').read()));g.wait_for_timeout(200);ok('file dropped on a slot',g.evaluate("view(20)?.name")==g.evaluate("LIB.at(-1).s.name"))
    D(20).click();g.fill('[placeholder="New name"]','Renamed');g.click('text="Rename"');ok('rename a slot',g.evaluate("view(20).name")=='Renamed')
    n=g.evaluate("LIB.length");g.click('nav button:text("Settings")');g.wait_for_timeout(600);ok('display mirror draws',g.evaluate("(()=>{const d=scr.getContext('2d').getImageData(0,0,1,1).data;return d[0]>200})()"));ok('still in sync after screen reads',g.evaluate("setV('dec3',.25),1") and (g.wait_for_timeout(700) or g.evaluate(SAME)))
    g.reload();g.wait_for_timeout(300);ok('library survives a reload',g.evaluate("LIB.length")==n)
    ok('no page errors',not er,er);b.close()
print('\nFAILED: '+', '.join(bad) if bad else '\nAll passed')
