/* Better upper limit: greedy covering.  Anchors and queries are the strict corners (enough: any other anchor or query can be moved to a
   corner with the same arrival that covers more / is harder to cover).  Anchor y covers corner x when day x <= day y, allowance x >= allowance y
   and arrival y <= arrival x + 2d.  Repeatedly take the anchor with most uncovered corners, then drop anchors that became superfluous.
   usage: tight N S M d threads maxmillion [-w folder] files...   -> name corners incidences greedy after_dropping seconds */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>
typedef struct{uint16_t k,c,a;}T;
static int N,S,M,D,nf;static long lim;static char**fl,*wd;static atomic_int nx;static pthread_mutex_t mu=PTHREAD_MUTEX_INITIALIZER;
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static inline void put(uint16_t*r,int n,int c,uint16_t a){for(;c<n&&r[c]>a;c++)r[c]=a;}
static long walk(const T*t,int n,uint16_t*H,int*act,long*st,int*X){  /* all pairs (anchor y, corner x); X==0: count only */
  int w=2*D,na=0;long tot=0;for(int b=0;b<S;b++)H[b]=M;
  for(int i=0;i<n;){int e=i,k=t[i].k;while(e<n&&t[e].k==k){put(H,S,t[e].c,t[e].a);e++;}
    int m=0;for(int j=0;j<na;j++){int y=act[j];if(H[t[y].c]+w>=t[y].a)act[m++]=y;}na=m;for(int y=i;y<e;y++)act[na++]=y;
    int lo=t[e-1].a+w,cx=t[e-1].c;(void)lo;
    for(int j=0;j<na;j++){int y=act[j],c=t[y].c,a=t[y].a-w;if(c>cx)continue;int l=i,h=e;while(l<h){int q=(l+h)/2;if(t[q].c<c)l=q+1;else h=q;}
      if(X){long p=st[y];for(;l<e&&t[l].a>=a;l++)X[p++]=l;st[y]=p;}else{int s=l;while(l<e&&t[l].a>=a)l++;st[y+1]+=l-s;tot+=l-s;}}
    i=e;}
  return tot;}
static void*work(void*v){(void)v;uint16_t*H=malloc(2*S);int f;
  while((f=atomic_fetch_add(&nx,1))<nf){double t0=now();FILE*g=fopen(fl[f],"rb");if(!g){perror(fl[f]);exit(2);}fseek(g,0,SEEK_END);int n=ftell(g)/6;rewind(g);
    T*t=malloc(6l*n+6);if(fread(t,6,n,g)!=(size_t)n)exit(3);fclose(g);for(int i=0;i<n;i++)t[i].c&=32767;
    const char*nm=strrchr(fl[f],'/');nm=nm?nm+1:fl[f];long*st=calloc(n+2,sizeof(long));int*act=malloc(4l*(n+1));long tot=walk(t,n,H,act,st,0);
    if(tot>lim*1000000){pthread_mutex_lock(&mu);printf("%s %d %ld toolarge\n",nm,n,tot);fflush(stdout);pthread_mutex_unlock(&mu);free(t);free(st);free(act);continue;}
    for(int i=0;i<n;i++)st[i+1]+=st[i];int*X=malloc(4*tot+4);walk(t,n,H,act,st,X);for(int i=n;i>0;i--)st[i]=st[i-1];st[0]=0;
    int mx=0;for(int i=0;i<n;i++){int c=st[i+1]-st[i];if(c>mx)mx=c;}
    int*hd=malloc(4l*(mx+1)),*nxt=malloc(4l*(n+1)),*pick=act,np=0,left=n;for(int i=0;i<=mx;i++)hd[i]=-1;uint8_t*cov=calloc(n+1,1);
    for(int y=n-1;y>=0;y--){int c=st[y+1]-st[y];nxt[y]=hd[c];hd[c]=y;}
    for(int c=mx;c>0&&left;){int y=hd[c];if(y<0){c--;continue;}hd[c]=nxt[y];int r=0;for(long p=st[y];p<st[y+1];p++)r+=!cov[X[p]];
      if(r<c){nxt[y]=hd[r];hd[r]=y;continue;}
      for(long p=st[y];p<st[y+1];p++)cov[X[p]]=1;left-=r;pick[np++]=y;}
    if(left){fprintf(stderr,"uncovered %s\n",nm);exit(5);}
    uint32_t*q=calloc(n+1,4);for(int i=0;i<np;i++)for(long p=st[pick[i]];p<st[pick[i]+1];p++)q[X[p]]++;
    int g0=np,m=np;for(int i=np-1;i>=0;i--){int y=pick[i],ok=1;for(long p=st[y];p<st[y+1]&&ok;p++)ok=q[X[p]]>1;if(ok){for(long p=st[y];p<st[y+1];p++)q[X[p]]--;pick[i]=-1;m--;}}
    if(wd){char p[900];snprintf(p,900,"%s/%s_G_%d.bin",wd,nm,D);FILE*o=fopen(p,"wb");for(int i=0;i<n;i++)nxt[i]=0;for(int i=0;i<g0;i++)if(pick[i]>=0)nxt[pick[i]]=1;for(int i=0;i<n;i++)if(nxt[i])fwrite(t+i,6,1,o);fclose(o);}
    pthread_mutex_lock(&mu);printf("%s %d %ld %d %d %.1f\n",nm,n,tot,g0,m,now()-t0);fflush(stdout);pthread_mutex_unlock(&mu);
    free(t);free(st);free(act);free(X);free(hd);free(nxt);free(cov);free(q);}
  return 0;}
int main(int c,char**a){N=atoi(a[1]);S=atoi(a[2]);M=atoi(a[3]);D=atoi(a[4]);int th=atoi(a[5]),i=7;lim=atol(a[6]);if(!strcmp(a[i],"-w")){wd=a[i+1];i+=2;}fl=a+i;nf=c-i;
  pthread_t p[32];for(int j=0;j<th;j++)pthread_create(p+j,0,work,0);for(int j=0;j<th;j++)pthread_join(p[j],0);return 0;}
