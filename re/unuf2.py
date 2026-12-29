import sys,struct,collections
d=open(sys.argv[1],'rb').read();out={};fam=collections.Counter()
for i in range(0,len(d)-511,512):
    m0,m1,fl,ad,n,bn,tot,f=struct.unpack('<8I',d[i:i+32])
    if m0!=0x0A324655: print('bad',i);continue
    fam[(hex(f),hex(fl),n,tot)]+=1; out[ad]=d[i+32:i+32+n]
print(fam); lo=min(out);hi=max(out);print(hex(lo),hex(hi),len(out))
b=bytearray(b'\xff'*(hi+len(out[hi])-lo))
for a,x in out.items(): b[a-lo:a-lo+len(x)]=x
print(b[:32].hex()); segs=b[1];o=24
for s in range(segs):
    a,l=struct.unpack('<II',b[o:o+8]);print('seg',s,hex(a),hex(l),'file',hex(o+8));o+=8+l
end=(o//16+1)*16; print('end',hex(end),'hash flag',b[23])
import hashlib;print(hashlib.sha256(b[:end]).hexdigest()==b[end:end+32].hex())
print('desc',bytes(b[32:32+200]))
t=b[end+32:].rstrip(b'\xff'); print('trailing',len(t),t[:64].hex())
open(sys.argv[2],'wb').write(b)
