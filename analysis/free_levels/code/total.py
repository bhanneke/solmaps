# Brings the limits together (870 pairs, 30 days) and compares them with limits_30.csv.
import csv,os
r=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/';C=list(csv.DictReader(open(r+'limits_30.csv')));L={};U0={};n={}
for l in open(r+'logs/full_30.txt'):w=l.split();v=[int(x) for x in w[4:12]];L[w[0]]=max(v[:4]);U0[w[0]]=min(v[4:]);n[w[0]]=int(w[1])
G={}
for f in 'abc':
    try:
        for l in open(r+f'logs/tight_{f}.txt'):w=l.split();G[w[0]]=int(w[4])
    except FileNotFoundError:pass
F={f"{int(x['origin']):02d}_{int(x['target']):02d}.bin":int(x['fixed_grid_30']) for x in C}
K=sorted(G);lo=sum(L[k] for k in K);hi=sum(min(G[k],U0[k]) for k in K);fx=sum(F[k] for k in K)
print(len(K),'pairs | corners',sum(n[k] for k in K),'| fixed grid',fx,'| at least',lo,'| at most',hi,f'| gap {100*(hi/lo-1):.2f}% | saving between {100*(1-hi/fx):.1f}% and {100*(1-lo/fx):.1f}%')
print('simple method better than greedy in',sum(U0[k]<G[k] for k in K),'pairs; limits meet exactly in',sum(L[k]==min(G[k],U0[k]) for k in K))
g=sorted((min(G[k],U0[k])/L[k]-1,k) for k in K);print('gap per pair: smallest %.3f%% middle %.2f%% largest %.2f%% (%s)'%(100*g[0][0],100*g[len(g)//2][0],100*g[-1][0],g[-1][1]));assert all(L[k]<=min(G[k],U0[k])<=F[k] for k in K)
assert [[int(v) for v in x.values()] for x in C]==[[int(k[:2]),int(k[3:5]),n[k],F[k],L[k],min(G[k],U0[k])] for k in K]
print('limits_30.csv agrees with the logs')
