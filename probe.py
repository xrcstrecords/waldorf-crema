#!/usr/bin/env python3
"""Check the Crema SysEx protocol on real hardware. Never writes or deletes stored presets.
  python3 probe.py                 version, current sound, preset names (read only)
  python3 probe.py --backup        also dump every stored preset to crema-backup.syx (read only)
  python3 probe.py --edit          also change the EDIT BUFFER, read it back, then restore it
  python3 probe.py --sim           run against a built-in simulator, no hardware
Needs: pip install python-rtmidi"""
import argparse, json, pathlib, queue, struct, sys, time
HERE = pathlib.Path(__file__).parent
P = {p['t']: p for p in json.loads((HERE/'crema-params.json').read_text())}
ERR = {0:'ok',2:'bad slot',3:'checksum',4:'wrong ref id',5:'wrong sequence',6:'bad range'}
def frame(*b):
    m=[0xF0,0x3E,0x30,*b]; return m+[sum(m[1:])&127,0xF7]
def e35(u): return [u>>28&15,u>>21&127,u>>14&127,u>>7&127,u&127]
def d35(b): return (b[0]<<28|b[1]<<21|b[2]<<14|b[3]<<7|b[4])&0xffffffff
def f2u(f): return struct.unpack('>I',struct.pack('>f',f))[0]
def u2f(u): return struct.unpack('>f',struct.pack('>I',u))[0]
def enc(items): return [x for t,v in items for x in e35(int.from_bytes(t.encode(),'big'))+e35(f2u(v))]
def dec(b): return [(d35(b[i:i+5]).to_bytes(4,'big').decode('latin1'),u2f(d35(b[i+5:i+10]))) for i in range(0,len(b)//10*10,10)]
def packets(s,ref,dev=0x7F):
    it=list(s['v'].items()); n=(len(it)+97)//98
    return [frame(dev,0x10,ref,n,i+1,*(s['head'] if i==0 else []),*enc(it[i*98:i*98+98])) for i in range(n)]
class Crema:
    def __init__(s,sim=False):
        s.q=queue.Queue(); s.ref=0; s.seq=0
        if sim: s.out=Sim(s.q.put); return
        import rtmidi
        s.o,s.i=rtmidi.MidiOut(),rtmidi.MidiIn()
        def find(d):
            n=d.get_ports(); k=[j for j,x in enumerate(n) if 'crema' in x.lower()]
            if not k: sys.exit(f'No Crema port. Ports seen: {n}')
            return k[0]
        s.o.open_port(find(s.o)); s.i.ignore_types(sysex=False); s.i.open_port(find(s.i))
        s.i.set_callback(lambda e,_:s.q.put(list(e[0]))); s.out=s.o.send_message
    def next(s): s.ref=s.ref%126+1; return s.ref
    def wait(s,ids,t=2.5):
        end=time.time()+t
        while time.time()<end:
            try: m=s.q.get(timeout=max(.01,end-time.time()))
            except queue.Empty: break
            if m[:3]==[0xF0,0x3E,0x30] and m[4] in ids: return m
        raise TimeoutError(f'no reply with id {[hex(i) for i in ids]}')
    def ask(s,*b): s.out(frame(0x7F,b[0],s.next(),*b[1:]))
    def dump(s):
        r=None
        while True:
            m=s.wait((0x10,0x0F))
            if m[4]==0x0F:
                c=m[6]<<7|m[7]
                if c: raise RuntimeError('refused: '+ERR.get(c,str(c)))
                continue
            assert sum(m[1:-2])&127==m[-2],'bad checksum from device'
            i=8
            if m[7]==1: r=dict(head=m[8:34],v={}); i=34
            r['v'].update(dec(m[i:-2]))
            if m[6]==m[7]: return r
    def get(s): s.ask(0x11); return s.dump()
    def preset(s,n): s.ask(0x12,n>>7,n&127); return s.dump()
    def names(s):
        s.ask(0x20,0,0,360>>7,360&127); o={}; k=0
        while True:
            m=s.wait((0x21,)); a=m[8]<<7|m[9]
            for j in range(10,len(m)-33,32):
                n=bytes(m[j:j+24]).split(b'\0')[0].decode('latin1')
                if n:o[a+(j-10)//32]=(n,m[j+24])
            k+=1
            if k==m[6]: return o
    def ack(s): m=s.wait((0x0F,)); return m[6]<<7|m[7]
    def full(s,snd):
        r=s.next()
        for p in packets(snd,r):
            s.out(p); c=s.ack()
            if c: return c
        s.seq=4; return 0
    def delta(s,items):
        s.seq+=1; s.out(frame(0x7F,0x10,s.ref,s.seq,s.seq,*enc(items))); return s.ack()
def name(s): return bytes(s['head'][2:]).split(b'\0')[0].decode('latin1')
def diff(a,b): return [(t,a['v'][t],b['v'].get(t)) for t in a['v'] if a['v'][t]!=b['v'].get(t)]
class Sim:
    def __init__(s,put): s.put=put; s.ref=s.cnt=0; s.s=dict(head=[12,2,*b'Sim'.ljust(24,b'\0')],v={t:u2f(f2u(p['d'])) for t,p in P.items()})
    def __call__(s,m):
        i=m[4]; a=lambda c:s.put(frame(0,0x0F,s.ref,c>>7,c&127,0,0,0,0,0))
        if i==0x10:
            if m[7]==1: s.ref=m[5];s.cnt=0;s.s=dict(head=m[8:34],v={t:u2f(f2u(p['d'])) for t,p in P.items()})
            if m[5]!=s.ref: return a(4)
            s.cnt+=1
            if m[7]!=s.cnt: return a(5)
            s.s['v'].update(dec(m[34 if m[7]==1 else 8:-2])); return a(0)
        s.ref=m[5]
        if i in(0x11,0x12): [s.put(p) for p in packets(s.s,9,0)]
        if i==0x40: s.put(frame(0,0x41,1,*b'0.90'.ljust(12,b'\0')))
        if i==0x20: s.put(frame(0,0x21,1,1,1,0,0,*b'Sim'.ljust(24,b'\0'),2,*[0]*7))
def main():
    a=argparse.ArgumentParser(); [a.add_argument(x,action='store_true') for x in('--sim','--edit','--backup')]; a=a.parse_args()
    c=Crema(a.sim); c.ask(0x40); print('firmware  ',bytes(c.wait((0x41,))[6:18]).split(b'\0')[0].decode())
    s=c.get(); unk=set(s['v'])-set(P); print('sound     ',repr(name(s)),len(s['v']),'params',('UNKNOWN TAGS '+str(unk)) if unk else ''); assert len(s['v'])==353,'expected 353'
    (HERE/'edit-buffer.syx').write_bytes(bytes(x for p in packets(s,1,0) for x in p)); print('saved      edit-buffer.syx')
    n=c.names(); print('presets   ',len(n),[f'{k+1}:{v[0]}' for k,v in list(n.items())[:5]],'...')
    if a.backup:
        with open(HERE/'crema-backup.syx','wb') as f:
            for k in n: f.write(bytes(x for p in packets(c.preset(k),k%126+1,0) for x in p))
        print('saved      crema-backup.syx')
    if a.edit:
        try:
            r=c.full(s); print('full dump ',ERR.get(r,r)); d=diff(s,c.get()); print('  readback ','identical' if not d else d[:8])
            c.full(s); old=s['v']['pvol']; new=u2f(f2u(.5 if old!=.5 else .6))
            t=time.time(); r=c.delta([('pvol',new)]); print('delta     ',ERR.get(r,r),f'{(time.time()-t)*1000:.0f} ms')
            d=diff(s,c.get()); print('  readback ','PASS: only pvol changed' if d==[('pvol',old,new)] else f'FAIL: {len(d)} differences {d[:8]}')
        finally: print('restore   ',ERR.get(c.full(s)))
if __name__=='__main__': main()
