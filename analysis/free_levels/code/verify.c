/* Checks saved sets from the definitions, shares no code with gap.c and tight.c.
   (1) proposals: on every day and every allowance the answer exists exactly when the arrival exists and lies in [A, A+2d]
   (2) picked queries: for every two of them the cell (later day, smaller allowance) is unreachable or later than min(arrivals)+2d
   usage: verify N S M d threads "corner files folder" "proposal pattern" "query pattern" names...   (patterns with %s) */
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <string>
#include <thread>
#include <atomic>
#include <mutex>
using namespace std;struct Q{unsigned short day,al,arr;};
static vector<Q> rd(const string&p){FILE*f=fopen(p.c_str(),"rb");if(!f){perror(p.c_str());exit(2);}vector<Q>v;Q q;while(fread(&q,6,1,f)==1){q.al&=32767;v.push_back(q);}fclose(f);return v;}
static string pat(const char*p,const string&n){char b[900];snprintf(b,900,p,n.c_str());return b;}
int main(int c,char**a){int N=atoi(a[1]),S=atoi(a[2]),M=atoi(a[3]),d=atoi(a[4]),th=atoi(a[5]);string dir=a[6];const char*pp=a[7],*pq=a[8];vector<string>nm(a+9,a+c);atomic<size_t>nx{0};mutex mu;
  auto job=[&]{size_t f;while((f=nx++)<nm.size()){auto C=rd(dir+"/"+nm[f]),U=rd(pat(pp,nm[f])),L=rd(pat(pq,nm[f]));
      vector<vector<Q>>bc(N),bu(N),bl(N);for(auto&q:C)bc[q.day].push_back(q);for(auto&q:U)bu[q.day].push_back(q);for(auto&q:L)bl[q.day].push_back(q);
      const int INF=1<<30;vector<int>A(S,INF),G(S,INF),lb,la;long bad=0,badq=0,pairs=0;
      vector<Q>early;for(int k=0;k<N;k++)for(auto&q:bl[k]){early.push_back(q);}   /* days rising: the first `cnt` entries have day <= k */
      size_t cnt=early.size();lb.resize(cnt);la.resize(cnt);for(size_t i=0;i<cnt;i++){lb[i]=early[i].al;la[i]=early[i].arr;}
      for(int k=N-1;k>=0;k--){for(auto&q:bc[k])for(int b=q.al;b<S;b++)A[b]=min(A[b],(int)q.arr);for(auto&q:bu[k])for(int b=q.al;b<S;b++)G[b]=min(G[b],(int)q.arr);
        int e=0;for(int b=0;b<S;b++)e+=((A[b]==INF)!=(G[b]==INF))|((A[b]!=INF)&((G[b]<A[b])|(G[b]>A[b]+2*d)));bad+=e;
        while(cnt&&early[cnt-1].day==k){size_t i=--cnt;int b1=lb[i],a1=la[i];if(A[b1]!=a1||a1>=M)badq++;int t=0;   /* against every query not later in this order */
          for(size_t j=0;j<i;j++){int y=A[lb[j]<b1?lb[j]:b1],m=la[j]<a1?la[j]:a1;t+=y<=m+2*d;}badq+=t;pairs+=i;}}
      lock_guard<mutex>g(mu);printf("%s proposals %zu wrong_cells %ld queries %zu compared %ld fit_together %ld\n",nm[f].c_str(),U.size(),bad,L.size(),pairs,badq);fflush(stdout);}};
  vector<thread>T;for(int i=0;i<th;i++)T.emplace_back(job);for(auto&t:T)t.join();}
