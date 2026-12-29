import sys,struct,re,pickle,os
import capstone as C
import pathlib
p=pathlib.Path(sys.argv[1]).read_bytes()
segs=[(0x3c060020,0x20,0x4fcb8),(0x3fc9e100,0x4fce0,0x338),(0x42000020,0x50020,0x5f030),(0x3fc9e438,0xaf058,0x5de8),(0x40378000,0xb4e48,0x160d8)]
def fo(v):
    for a,o,l in segs:
        if a<=v<a+l:return v-a+o
def cs(v):
    o=fo(v)
    if o is None:return None
    s=p[o:p.find(b'\0',o,o+200)]
    return s.decode('latin1') if all(32<=c<127 or c>127 for c in s) else None
mode=getattr(C,'CS_MODE_XTENSA_ESP32S3',getattr(C,'CS_MODE_XTENSA_ESP32',0))
md=C.Cs(C.CS_ARCH_XTENSA,mode)
def u32(v):
    o=fo(v);return struct.unpack('<I',p[o:o+4])[0] if o is not None else None
def dis(a,n):
    o=fo(a);out=[];end=a+n
    while a<end:
        b=p[o:o+4];x=next(md.disasm(b,a,1),None)
        if x is None:
            sz=2 if b[0]&0xf>=8 and b[0]&0xf<14 else 3
            out.append((a,'??',b[:sz].hex(),sz))
        else: sz=x.size;out.append((a,x.mnemonic,x.op_str,sz))
        a+=sz;o+=sz
    return out
def l32r(a):
    o=fo(a);b=p[o:o+3]
    if b[0]&0xf!=1:return None
    imm=b[1]|b[2]<<8;return ((a+3)&~3)+((imm-0x10000)<<2)
def ref(v):
    # l32r sites loading value v
    base,off,l=segs[2];r=[]
    for a in range(base,base+l-3):
        if p[off+a-base]&0xf==1:
            t=l32r(a)
            if t and fo(t) and u32(t)==v:r.append(a)
    return r
def sva(s):
    return [m.start()-0x20+0x3c060020 for m in re.finditer(re.escape(s),p[:0x4fce0])]
def show(a,n):
    for x in dis(a,n):
        ex=''
        if x[1]=='l32r':
            t=l32r(x[0]);v=u32(t) if t and fo(t) else None
            if v is not None: ex='=%x %s'%(v,(cs(v) or '')[:90].replace('\x1b','') if v>0x3c000000 and fo(v) else '')
        print('%x %-8s %s %s'%(x[0],x[1],x[2],ex))
if __name__=='__main__': show(int(sys.argv[2],16),int(sys.argv[3],16))
