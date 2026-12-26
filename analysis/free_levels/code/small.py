# Random small tables: exact minimum by search, all sets checked from the definitions, limits compared.
import random,subprocess,sys,os,array,glob
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));from check import check
seed=int(sys.argv[1]);random.seed(seed);root=f'small/{seed}';os.makedirs(root,exist_ok=True)
def exact(A,n,p,m,w):
    P=[(k,b) for k in range(n) for b in range(p) if A[k][b]<m];S=set()
    for i,c in P:S.add(frozenset((k,b) for k,b in P if k<=i and b>=c and A[i][c]<=A[k][b]+w))
    S=[s for s in S if not any(s<t for t in S)];best=[len(P)+1]
    def go(rest,u):
        if not rest:best[0]=min(best[0],u);return
        if u+1>=best[0]:return
        x=min(rest,key=lambda q:sum(q in s for s in S))
        for s in sorted((s for s in S if x in s),key=lambda s:-len(s&rest)):go(rest-s,u+1)
    go(frozenset(P),0);return best[0] if P else 0
tot=[0]*5;cases=0
for shape in range(24):
    n,p,d=random.randint(2,6),random.randint(2,6),random.randint(1,4);m=n+random.randint(3,30);files=[];tabs=[]
    for i in range(14):
        A=[[0]*p for _ in range(n)];q=random.random()
        for k in range(n-1,-1,-1):
            for b in range(p):
                hi=min(A[k+1][b] if k+1<n else m,A[k][b-1] if b else m);A[k][b]=hi if random.random()<q*.7 else random.randint(min(k+1,hi),hi)
        t=array.array('H')
        for k in range(n-1,-1,-1):
            for b in range(p):
                a=A[k][b]
                if a<m and (k+1==n or a<A[k+1][b]) and (b==0 or a<A[k][b-1]):t.extend((k,b,a))
        f=f'{root}/{shape}_{i}';open(f,'wb').write(t.tobytes());files.append(f);tabs.append(A)
    out=subprocess.run(['./gap',str(n),str(p),str(m),str(d),'1','-w',root]+files,capture_output=True,text=True,check=True).stdout.splitlines()
    r={l.split()[0]:[int(x) for x in l.split('|')[1].split()[1:]] for l in out}
    for f,A in zip(files,tabs):
        g=os.path.basename(f);v=r[g];c=check(n,p,m,d,A,root,g);assert [x for x,_ in c]+[y for _,y in c]==v
        o=exact(A,n,p,m,2*d);assert max(v[:4])<=o<=min(v[4:]),(A,v,o);cases+=1;tot=[tot[0]+max(v[:4]),tot[1]+o,tot[2]+min(v[4:]),tot[3]+(max(v[:4])==o),tot[4]+(min(v[4:])==o)]
print('seed',seed,'tables',cases,'sum of lower limits',tot[0],'exact',tot[1],'upper limits',tot[2],'| lower limit exact in',tot[3],'upper in',tot[4])
