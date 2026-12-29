import json
import pathlib;R=pathlib.Path(__file__).parent.parent;h=open(R/'re/editor.tpl.html').read()
P=json.load(open(R/'crema-params.json'));O=json.load(open(R/'re/order.json'))
C="Uncategorized Synth Pad Keys Lead Bass Organ Brass Mallets Percussive Drum Gated Atmo Vocal Noise FX Arp Sequence Chord".split()
for k,v in(('__PARAMS__',P),('__ORDER__',O),('__CATS__',C)):h=h.replace(k,json.dumps(v,ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
open(R/'crema-editor.html','w').write(h);print(len(h))
