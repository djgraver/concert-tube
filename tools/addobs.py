# usage: python3 addobs.py < lines   (each line a python tuple, trailing comma ok)
import sys
p='/home/user/concert-tube/tools/yt_observed.py'
s=open(p).read().rstrip(); assert s.endswith(']')
lines=[l.strip() for l in sys.stdin if l.strip()]
lines=[' '+(l if l.endswith(',') else l+',') for l in lines]
open(p,'w').write(s[:-1].rstrip()+"\n"+"\n".join(lines)+"\n]\n")
ns={}; exec(open(p).read(),ns); print(len(ns['OBS']))
