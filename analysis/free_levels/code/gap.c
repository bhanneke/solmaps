/* Two-sided limits for the least number of proposals with freely chosen output days, one pair per file.
   A(k,b): earliest arrival, never earlier for a later day k, never later for a larger allowance b.  M = unreachable.
   A proposal at (i,c) reaches all (k,b) with k<=i, b>=c.  Two queries q,q' fit one proposal exactly when the cell
   (later day, smaller allowance) is reachable and its arrival is <= min(A(q),A(q'))+2d.
   LOWER: queries of which no two fit one proposal, picked in one pass from the last day to the first:
     G[b]  smallest arrival of a picked query with allowance <= b        (then the common cell is the picked query itself)
     E[b]  arrival at (day of a picked query with larger allowance, b), if that cell can still serve the picked query
     a new query (k,b) with arrival a fits together with a picked one  <=>  min(G[b],E[b]) <= a+2d
   UPPER: explicit proposals, also in one pass.  Both are repeated with days and allowances swapped.
   usage: gap N S M "d d .." threads [-w folder] files...    file: uint16 triples (day, allowance, arrival), days falling, allowances rising */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <pthread.h>
#include <stdatomic.h>
typedef struct{uint16_t k,c,a;}T;
static int N,S,M,D[8],nd,nf;static char**fl,*wd;static atomic_int nx;static pthread_mutex_t mu=PTHREAD_MUTEX_INITIALIZER;
static inline void put(uint16_t*r,int n,int c,uint16_t a){for(;c<n&&r[c]>a;c++)r[c]=a;}
static int first(const uint16_t*r,int n,int x){int l=0,h=n-1;while(l<h){int m=(l+h)/2;if(r[m]<=x)h=m;else l=m+1;}return l;}
static long low(const T*t,long n,int W,int w,int rev,uint16_t*H,uint16_t*G,uint16_t*E,T*o){long q=0;for(int b=0;b<W;b++){H[b]=M;G[b]=E[b]=65535;}
  for(long i=0;i<n;){long e=i;int k=t[i].k;while(e<n&&t[e].k==k){put(H,W,t[e].c,t[e].a);e++;}
    for(long s=0;s<e-i;s++){T x=t[rev?e-1-s:i+s];int c=x.c,y=x.a+w;if(G[c]<=y||E[c]<=y)continue;
      int z=first(H,W,y<M?y:M-1);if(z<c)memcpy(E+z,H+z,2ul*(c-z));put(G,W,c,x.a);if(o)o[q]=x;q++;}
    i=e;}return q;}
static long up(const T*t,long n,int W,int w,int rev,uint16_t*H,uint16_t*G,T*o){long q=0;for(int b=0;b<W;b++){H[b]=M;G[b]=65535;}
  for(long i=0;i<n;){long e=i;int k=t[i].k;while(e<n&&t[e].k==k){put(H,W,t[e].c,t[e].a);e++;}
    for(long s=0;s<e-i;s++){T x=t[rev?e-1-s:i+s];int y=x.a+w;if(G[x.c]<=y)continue;int z=rev?first(H,W,y<M?y:M-1):x.c;
      put(G,W,z,H[z]);if(o)o[q]=(T){k,z,H[z]};q++;}
    i=e;}return q;}
static void save(const char*f,const char*s,int d,const T*o,long n,int tr){char p[900];const char*b=strrchr(f,'/');snprintf(p,900,"%s/%s_%s_%d.bin",wd,b?b+1:f,s,d);FILE*g=fopen(p,"wb");
  for(long i=0;i<n;i++){T x=o[i];if(tr)x=(T){N-1-o[i].c,S-1-o[i].k,o[i].a};fwrite(&x,6,1,g);}fclose(g);}
static void*work(void*v){(void)v;int W=N>S?N:S,f;uint16_t*H=malloc(2*W),*G=malloc(2*W),*E=malloc(2*W);
  while((f=atomic_fetch_add(&nx,1))<nf){FILE*g=fopen(fl[f],"rb");if(!g){perror(fl[f]);exit(2);}fseek(g,0,SEEK_END);long n=ftell(g)/6;rewind(g);
    T*t=malloc(6*n+6),*s=malloc(6*n+6),*o=wd?malloc(6*n+6):0;if(fread(t,6,n,g)!=(size_t)n)exit(3);fclose(g);long*at=calloc(S+1,sizeof(long));
    for(long i=0;i<n;i++){t[i].c&=32767;at[t[i].c+1]++;if(i&&!(t[i].k<t[i-1].k||(t[i].k==t[i-1].k&&t[i].c>t[i-1].c))){fprintf(stderr,"order %s\n",fl[f]);exit(4);}}
    for(int b=0;b<S;b++)at[b+1]+=at[b];for(long i=0;i<n;i++)s[at[t[i].c]++]=(T){S-1-t[i].c,N-1-t[i].k,t[i].a};
    char line[900];int l=snprintf(line,900,"%s %ld",strrchr(fl[f],'/')?strrchr(fl[f],'/')+1:fl[f],n);
    for(int i=0;i<nd;i++){int w=2*D[i];long r[8];for(int j=0;j<4;j++){int tr=j>>1;char m[8];r[j]=low(tr?s:t,n,tr?N:S,w,j&1,H,G,E,o);if(o){sprintf(m,"L%d",j);save(fl[f],m,D[i],o,r[j],tr);}
        r[4+j]=up(tr?s:t,n,tr?N:S,w,j&1,H,G,o);if(o){sprintf(m,"U%d",j);save(fl[f],m,D[i],o,r[4+j],tr);}}
      l+=snprintf(line+l,900-l," | %d",D[i]);for(int j=0;j<8;j++)l+=snprintf(line+l,900-l," %ld",r[j]);}
    pthread_mutex_lock(&mu);puts(line);fflush(stdout);pthread_mutex_unlock(&mu);free(t);free(s);free(o);free(at);}
  return 0;}
int main(int c,char**a){N=atoi(a[1]);S=atoi(a[2]);M=atoi(a[3]);for(char*s=strtok(strdup(a[4])," ,");s;s=strtok(0," ,"))D[nd++]=atoi(s);int th=atoi(a[5]),i=6;
  if(!strcmp(a[i],"-w")){wd=a[i+1];i+=2;}fl=a+i;nf=c-i;pthread_t p[32];for(int j=0;j<th;j++)pthread_create(p+j,0,work,0);for(int j=0;j<th;j++)pthread_join(p[j],0);return 0;}
