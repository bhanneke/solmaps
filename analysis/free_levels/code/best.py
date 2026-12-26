# Picks the largest of the four saved query sets per pair, for verify.c.  usage: best.py folder  (query sets in folder/l, links go to folder/best)
import os,sys
r=os.path.abspath(sys.argv[1]);h=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));os.makedirs(r+'/best',exist_ok=True)
for l in open(h+'/logs/full_30.txt'):
    w=l.split();v=[int(x) for x in w[4:8]];j=v.index(max(v));p=r+'/best/'+w[0]
    if not os.path.lexists(p):os.symlink(r+f'/l/{w[0]}_L{j}_30.bin',p)
print(len(os.listdir(r+'/best')),'query sets chosen')
