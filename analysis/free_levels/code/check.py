# Independent check of saved sets, straight from the definitions on the dense table.  usage: check.py N S M d file.bin outfolder
import sys,array,os
def tri(p):
    x=array.array('H');x.frombytes(open(p,'rb').read());return list(zip(x[0::3],x[1::3],x[2::3]))
def table(N,S,M,t):
    A=[None]*N;by={}
    for k,c,a in t:by.setdefault(k,[]).append((c&32767,a))
    r=[M]*S
    for k in range(N-1,-1,-1):
        if k in by:
            r=r[:]
            for c,a in by[k]:
                for b in range(c,S):
                    if r[b]>a:r[b]=a
        A[k]=r
    return A
def check(N,S,M,d,A,folder,name):
    res=[]
    for j in range(4):
        Q=tri(f'{folder}/{name}_L{j}_{d}.bin')
        for k,b,a in Q:assert A[k][b]==a<M
        for i,(k,b,a) in enumerate(Q):
            for k2,b2,a2 in Q[:i]:
                y=A[max(k,k2)][min(b,b2)];assert y==M or y>min(a,a2)+2*d,('two picked queries fit one proposal',name,j,(k,b,a),(k2,b2,a2))
        U=tri(f'{folder}/{name}_U{j}_{d}.bin');by={}
        for k,b,a in U:by.setdefault(k,[]).append((b,a))
        g=[None]*S
        for k in range(N-1,-1,-1):
            for c,a in by.get(k,()):
                for b in range(c,S):
                    if g[b] is None or g[b]>a:g[b]=a
            for b in range(S):
                x=A[k][b];assert (g[b] is None) if x==M else (g[b] is not None and x<=g[b]<=x+2*d),('proposal set breaks the promise',name,j,k,b)
        res.append((len(Q),len(U)))
    return res
if __name__=='__main__':
    N,S,M,d=map(int,sys.argv[1:5]);f=sys.argv[5];A=table(N,S,M,tri(f));print(os.path.basename(f),check(N,S,M,d,A,sys.argv[6],os.path.basename(f)))
