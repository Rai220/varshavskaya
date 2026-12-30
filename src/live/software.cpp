// Self-contained software rasterizer for browsers without a WebGL context.
// The WASM module has no imports, filesystem or system calls. Pixels go to Canvas2D.
using u8=unsigned char;using i8=signed char;using u16=unsigned short;using u32=unsigned int;
#define FN extern "C" __attribute__((visibility("default")))
constexpr float TAU=6.283185307f;
static inline float maxv(float a,float b){return __builtin_fmaxf(a,b);}
static inline float minv(float a,float b){return __builtin_fminf(a,b);}
static inline float sat(float x){return minv(1,maxv(x,0));}
static inline float modp(float x,float k){return x-__builtin_floorf(x/k)*k;}
static inline float absf(float x){return __builtin_fabsf(x);}
static inline float sq(float x){return x*x;}
static inline float root(float x){return __builtin_sqrtf(x);}
static inline int byte(float v){return (int)minv(255,maxv(0,v));}
static inline float sn(float x){
 x-=TAU*__builtin_floorf(x/TAU+.5f);
 float a=x*(1.27323954f-.40528473f*absf(x));
 return a*(.775f+.225f*absf(a));
}
struct V{float x,y,z;V operator+(V a)const{return {x+a.x,y+a.y,z+a.z};}
 V operator-(V a)const{return {x-a.x,y-a.y,z-a.z};}V operator*(float a)const{return {x*a,y*a,z*a};}
 float dot(V a)const{return x*a.x+y*a.y+z*a.z;}};
struct Vert{int x,y,z;i8 nx,ny,nz;u8 m;u16 u,v;};
static_assert(sizeof(Vert)==20);
struct Material{float r,g,b,mode,er,eg,eb,rough,metal,base,gain,start;};
struct Stem{V a,b;float r,q,m,type;};
struct Ball{V c;float radius,mat,rib;};
struct Light{V c,color;float r,power;};
struct LED{V c;float r,mat;};
struct Point{float x,y,z,u,v;}; // x,y in camera-pixels times distance, z in metres
struct Screen{float x,y,iz,uz,vz;};
struct Picture{u32 *p;int w,h;};
struct MaterialColor{u32 base;u8 tone[256];int tex;};
static Picture images[8][6];
static MaterialColor palette[256];
static u8 tone[8192];static float linear[256];
static u32 seed=45236;
static inline float rand01(){seed=seed*1664525u+1013904223u;return (seed>>8)*.000000059604645f;}
static inline u32 pack(int r,int g,int b){return r|(g<<8)|(b<<16)|0xff000000u;}
static inline int red(u32 p){return p&255;}
static inline int green(u32 p){return (p>>8)&255;}
static inline int blue(u32 p){return (p>>16)&255;}
static inline u32 blend(u32 a,u32 b,int x){
 const u32 m=0xff00ff;
 u32 rb=((a&m)+((((b&m)-(a&m))*x)>>8))&m;
 u32 g=((a&0xff00)+((((b&0xff00)-(a&0xff00))*x)>>8))&0xff00;
 return 0xff000000u|rb|g;
}
static inline u32 scaled(u32 a,float x){return pack(byte(red(a)*x),byte(green(a)*x),byte(blue(a)*x));}
static inline u32 plus(u32 a,u32 b,float x){return pack(byte(red(a)+red(b)*x),byte(green(a)+green(b)*x),byte(blue(a)+blue(b)*x));}
static inline int film(float a){return tone[(int)minv(8191,maxv(0,1024*a))];}
static inline u32 grade(float r,float g,float b){return pack(film(r),film(g),film(b));}
static u32 *pixels,*cache;
static float *depth,*depthCache;
static Vert *vertices;static u32 *indices;static Material *materials;static u8 *field;
static Stem* stems;static Ball* balls;static Light* lights;static LED* leds;
static int width,height;static float hw,hh,focal;static V eye,rightV,upV,dirV;
static float timeS,windX,windY,driftX,driftY,snow,wind;
static int quality=1;
static constexpr int HAZE=0xff736f6b;
static inline u32 fog(u32 c,float d){return blend(c,HAZE,(int)minv(144,d*.48f));}
static inline u32 sample(const Picture &tex,float x,float y){
 x=minv((float)tex.w-1.0001f,maxv(x,0));y=minv((float)tex.h-1.0001f,maxv(y,0));
 int a=(int)x,b=(int)y,i=(int)((x-a)*256),j=(int)((y-b)*256);
 const u32 *s=tex.p+b*tex.w+a;
 return blend(blend(s[0],s[1],i),blend(s[tex.w],s[tex.w+1],i),j);
}
static inline float ground(float x,float y){
 int xx=(int)maxv(0,minv(1152,(x+48)*12+.5f)),yy=(int)maxv(0,minv(1728,(y+48)*12+.5f));
 return field[4*(yy*1153+xx)+3]*(1.36f/255);
}
static inline V camera(V p){
 V v=p-eye;return {rightV.dot(v),upV.dot(v),dirV.dot(v)};
}
static inline Point transform(V p,float u=0,float v=0){
 V a=camera(p);return {a.x*focal,-a.y*focal,a.z,u,v};
}
static inline Screen screen(Point i){
 float q=1.f/i.z;return {hw+i.x*q,hh+i.y*q,q,i.u*q,i.v*q};
}
static inline bool behind(V p,float r){
 return p.z<=.07f || absf(p.x)*focal>p.z*(hw+r)||absf(p.y)*focal>p.z*(hh+r);
}
FN void bindData(Vert*v,u32*i,Material*m,u8*f,Stem*s,Ball*b,LED*e,Light*l,int nm,const u8 *lut){
 vertices=v;indices=i;materials=m;field=f;stems=s;balls=b;leds=e;lights=l;
 u8 *bytes=(u8*)linear;for(int i=0;i<1024;i++)bytes[i]=lut[i];
 for(int i=0;i<8192;i++)tone[i]=lut[1024+i];
 for(int i=0;i<nm;i++){
  Material a=m[i];MaterialColor &c=palette[i];
  c.base=grade(a.r*.375f+a.er,a.g*.38f+a.eg,a.b*.39f+a.eb);
  c.tex=(a.mode==5||a.mode==13)?1:(a.mode>0&&a.mode<=6?0:-1);
  if(c.tex<0)continue;
  for(int j=0;j<256;j++){
   float y=linear[j];
   if(a.mode==5||a.mode==6||a.mode==13)y*=4;
   else if(a.mode==3)y*=.75f;
   else y*=a.base+.043f+a.gain*maxv(0,y-a.start);
   c.tone[j]=film(y);
  }
 }
}
FN void texture(int k,int l,u32* p,int w,int h){
 images[k][l]={p,w,h};
 if(l==0)return;
 const Picture &src=images[k][l-1];
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  const u32 *q=src.p+(y*src.w+x)*2;
  p[y*w+x]=blend(blend(q[0],q[1],128),blend(q[src.w],q[src.w+1],128),128);
 }
}
FN void bakeGround(){
 const Picture &detail=images[4][0],&illum=images[3][0],&t=images[2][0];
 int W=t.w,H=t.h;
 for(int y=0;y<H;y++){
  for(int x=0;x<W;x++){
   float px=(x+.5f)*96/W-48,py=(y+.5f)*144/H-48;
   int ix=(int)((px+48)*12+.5f),iy=(int)((py+48)*12+.5f);
   u8 *mask=field+4*(iy*1153+ix);
   float u=modp(px,6)/6,v=1-modp(py,12)/12;
   float r=red(sample(detail,u*detail.w*.333333f,v*detail.h))*.003921569f;
   float b=red(sample(detail,(1+u)*detail.w*.333333f,v*detail.h))*.003921569f;
   float coverage=sat((mask[1]*.00498f-.92f*b-.33f)*2.42f);
   float m=mask[0]*.003921569f;
   u32 lit=sample(illum,(x+.5f)*illum.w/W,(H-y-.5f)*illum.h/H);
   float snowTint=(1-m)*(.82f+.115f*(b-.5f))+m*maxv(.054f,r*(.65f+.49f*r));
   float slab=.07f+mask[2]*.00113f;
   float reflect=4.77f*((1-coverage)*snowTint+coverage*slab);
   u32 col=grade(linear[red(lit)]*reflect,linear[green(lit)]*reflect*(1-.046f*coverage),linear[blue(lit)]*reflect*(1.06f-.09f*m-.19f*coverage));
   t.p[y*W+x]=col;
  }
 }
}
FN void output(u32*p,float*d,u32*c,float*cd,int w,int h,int high){
 pixels=p;depth=d;cache=c;depthCache=cd;width=w;height=h;hw=w*.5f;hh=h*.5f;quality=high;
}
FN void setView(float *v){
 eye={v[0],v[1],v[2]};rightV={v[3],v[4],v[5]};upV={v[6],v[7],v[8]};dirV={v[9],v[10],v[11]};
 focal=v[12];timeS=v[13];windX=v[14];windY=v[15];driftX=v[16];driftY=v[17];wind=v[18];snow=v[19];
}
FN void clear(){
 for(int i=0;i<width*height;i++)depth[i]=0;
}
FN void background(int save){
 if(save){
  for(int i=0;i<width*height;i++){
   depthCache[i]=depth[i];cache[i]=pixels[i];
  }
 }else{
  for(int i=0;i<width*height;i++){
   depth[i]=depthCache[i];pixels[i]=cache[i];
  }
 }
}
static inline Point between(Point a,Point b){
 float k=(.065f-a.z)/(b.z-a.z);
 return {a.x+(b.x-a.x)*k,a.y+(b.y-a.y)*k,.065f,a.u+(b.u-a.u)*k,a.v+(b.v-a.v)*k};
}
static inline void swap(Screen&a,Screen&b){Screen c=a;a=b;b=c;}
static inline void raster(Screen a,Screen b,Screen c,u32 solid,int tex,int mat,int mist){
 if(b.y<a.y)swap(a,b);if(c.y<a.y)swap(a,c);if(c.y<b.y)swap(b,c);
 if(c.y<=0||a.y>=height||c.y-a.y<.0001f)return;
 float e1=b.x-a.x,e2=c.x-a.x,f1=b.y-a.y,f2=c.y-a.y;
 float area=e1*f2-e2*f1;
 if(absf(area)<.024f)return;
 int y0=(int)maxv(0,a.y+.5f),y2=(int)minv(height,c.y+.5f);
 if(y0>=y2)return;
 float q=1.f/area;
 float dz=((b.iz-a.iz)*f2-(c.iz-a.iz)*f1)*q;
 float du=((b.uz-a.uz)*f2-(c.uz-a.uz)*f1)*q;
 float dv=((b.vz-a.vz)*f2-(c.vz-a.vz)*f1)*q;
 float full=1.f/f2;
 float lx=e2*full,rx=e1/(f1+.000001f),bx=(c.x-b.x)/(c.y-b.y+.000001f);
 float jz=(c.iz-a.iz)*full,ju=(c.uz-a.uz)*full,jv=(c.vz-a.vz)*full;
 int lod=0;
 if(tex>=0){
  float ia=1.f/a.iz,ib=1.f/b.iz,ic=1.f/c.iz;
  float u1=b.uz*ib-a.uz*ia,u2=c.uz*ic-a.uz*ia,v1=b.vz*ib-a.vz*ia,v2=c.vz*ic-a.vz*ia;
  float footprint=absf((u1*v2-u2*v1)*q)*images[tex][0].w*images[tex][0].h;
  lod=(footprint>3.74f)+(footprint>15.33f)+(footprint>64.f)+(footprint>270.f)+(footprint>1012.f);
 }
 const Picture &t=images[tex<0?0:tex][lod];const u8 *tm=palette[mat].tone;
 for(int y=y0;y<y2;y++){
  float dy=y+.5f-a.y,L=a.x+lx*dy,R=dy<f1?a.x+rx*dy:b.x+bx*(dy-f1);
  int from=(int)maxv(0,minv(L,R)+.5f),to=(int)minv(width,maxv(L,R)+.5f);
  if(from>=to)continue;
  float add=from+.5f-L;
  float zz=a.iz+jz*dy+dz*add,u=a.uz+ju*dy+du*add,v=a.vz+jv*dy+dv*add;
  int ind=y*width+from;
  if(tex<0){
   for(int x=from;x<to;++x,++ind,zz+=dz)if(zz>=depth[ind]){
    pixels[ind]=solid;depth[ind]=zz;
   }
  }else{
   for(int x=from;x<to;++x,++ind,zz+=dz,u+=du,v+=dv)if(zz>=depth[ind]){
    float z=1.f/zz;
    u32 p=sample(t,u*z*t.w-.5f,v*z*t.h-.5f);
    if(tex<2)p=pack(tm[red(p)],tm[green(p)],tm[blue(p)]);
    pixels[ind]=mist?blend(p,HAZE,mist):p;depth[ind]=zz;
   }
  }
 }
}
static inline void triangle(Point a,Point b,Point c,u32 color,int tex=-1,int m=0,int fog=0){
 if(a.z<=.065f&&b.z<=.065f&&c.z<=.065f)return;
 if((a.x>hw*a.z&&b.x>hw*b.z&&c.x>hw*c.z)||(a.x< -hw*a.z&&b.x< -hw*b.z&&c.x< -hw*c.z))return;
 if((a.y>hh*a.z&&b.y>hh*b.z&&c.y>hh*c.z)||(a.y< -hh*a.z&&b.y< -hh*b.z&&c.y< -hh*c.z))return;
 if(a.z>=.065f&&b.z>=.065f&&c.z>=.065f){
  raster(screen(a),screen(b),screen(c),color,tex,m,fog);return;
 }
 Point list[3]={a,b,c};Screen dst[5];int n=0;
 for(int i=0,j=2;i<3;j=i++){
  const Point &p=list[i],&q=list[j];
  if((p.z>=.065f)!=(q.z>=.065f))dst[n++]=screen(between(q,p));
  if(p.z>=.065f)dst[n++]=screen(p);
 }
 for(int i=1;i+1<n;i++)raster(dst[0],dst[i],dst[i+1],color,tex,m,fog);
}
static inline V world(const Vert&a,const float*t){
 V p={a.x/4096.f,a.y/4096.f,a.z/4096.f};
 if(!t)return p;
 return {p.x*t[0]+p.y*t[1]+p.z*t[2]+t[3],p.x*t[4]+p.y*t[5]+p.z*t[6]+t[7],p.x*t[8]+p.y*t[9]+p.z*t[10]+t[11]};
}
FN void draw(int begin,int count,float* model,int paint,int distant){
 for(int ii=begin,end=begin+count;ii<end;ii+=3){
  const Vert&a=vertices[indices[ii]],&b=vertices[indices[ii+1]],&c=vertices[indices[ii+2]];
  V p=world(a,model),q=world(b,model),r=world(c,model);
  Point A=transform(p),B=transform(q),C=transform(r);
  if(A.z<.065f&&B.z<.065f&&C.z<.065f)continue;
  if(A.z>.06f&&B.z>.06f&&C.z>.06f){
   float area=((B.x*A.z-A.x*B.z)*(C.y*A.z-A.y*C.z)-(C.x*A.z-A.x*C.z)*(B.y*A.z-A.y*B.z));
   if(area>(distant?0.f:.00001f)||absf(area)<(distant?.12f:.016f)*A.z*A.z*B.z*C.z)continue;
  }
  int m=a.m;if(model&&paint==m)m=(int)model[12];
  const MaterialColor &col=palette[m];
  float avg=(A.z+B.z+C.z)*.33333f;
  int mist=(int)minv(130,maxv(0,avg*.44f-2));
  if(col.tex!=-1){
   A.u=a.u/65535.f;A.v=a.v/65535.f;B.u=b.u/65535.f;B.v=b.v/65535.f;C.u=c.u/65535.f;C.v=c.v/65535.f;
   triangle(A,B,C,0,col.tex,m,mist);
  }else{
   float factor=.94f+.00256f*a.nz+.00087f*a.nx-.00055f*a.ny;
   if(materials[m].er>1)factor=1.0f;
   u32 rgb=col.base;
   if(materials[m].metal>.5f)rgb=blend(rgb,0xffd9d3cb,23);
   rgb=scaled(rgb,factor);
   triangle(A,B,C,blend(rgb,HAZE,mist));
  }
 }
}
static inline Point soil(float x,float y){
 float z=ground(x,y);
 return transform({x,y,z},(x+48)/96.f,(y+48)/144.f);
}
FN void tile(float x,float y,int size,int cuts){
 Point prev[74];float step=(float)size/cuts;
 bool inside=x>=-48&&x<48&&y>=-48&&y<96;
 int tex=inside?2:-1;
 u32 c=inside?0xffcecbd0:0xffb5b5b8;
 for(int i=0;i<=cuts;i++)prev[i]=soil(x+step*i,y);
 for(int j=1;j<=cuts;j++){
  Point left=soil(x,y+step*j);
  for(int i=1;i<=cuts;i++){
   Point next=soil(x+step*i,y+step*j);
   triangle(prev[i-1],prev[i],next,c,tex);
   triangle(prev[i-1],next,left,c,tex);
   prev[i-1]=left;left=next;
  }
  prev[cuts]=left;
 }
 // Overlap tile borders vertically, so the different mesh resolutions never show sky.
 if(inside){
  for(int k=0;k<4;k++){
   Point prev,lower;
   for(int i=0;i<=cuts;i++){
    Point a=soil(x+(k<2?i*step:(k-2)*size),y+(k<2?k*size:i*step));
    Point b=a;b.x-=.57f*rightV.z*focal;b.y+=.57f*upV.z*focal;b.z-=.57f*dirV.z;
    if(i){triangle(prev,a,b,c,tex);triangle(prev,b,lower,c,tex);}
    prev=a;lower=b;
   }
  }
 }
}
static inline float noise(float x,float y){
 const Picture&t=images[5][0];
 return red(t.p[((int)x&255)+(((int)y&255)<<8)])/255.f;
}
FN void skyFill(){
 for(int y=0;y<height;y++){
  V L=dirV+upV*((hh-y)/focal)-rightV*(hw/focal);
  V step=rightV*(1.f/focal);
  for(int x=0,i=width*y;x<width;x++,i++,L=L+step)if(depth[i]<=0){
   float a=L.z*1.f/root(1.f+sq((x-hw)/focal)+sq((y-hh)/focal));
   float shadow=1.f-sat(a*1.43f);
   float nx=128*L.x/(.44f+absf(L.z)),ny=128*L.y/(.44f+absf(L.z));
   float n=noise(nx-driftX*.29f,ny+driftY*.23f);
   float l=65+shadow*32+n*21;
   pixels[i]=pack(byte(l+5),byte(l*.979f),byte(l*.963f));
  }
 }
}
static inline void pixel(int x,int y,float iz,u32 col,int alpha=256,bool write=true){
 if((u32)x>=(u32)width||(u32)y>=(u32)height)return;
 int i=y*width+x;
 if(iz<depth[i])return;
 pixels[i]=alpha>=256?col:blend(pixels[i],col,alpha);
 if(write)depth[i]=iz;
}
static inline V bend(V a,float kind){
 float h=kind==2?.013*sat(a.z*.17f):kind==1?sq(sat(a.z*1.2f))*.105f:sq(sat(a.z*.205f))*.152f;
 float s=h*(.62f+.26f*sn(a.x*.37f-timeS*1.56f)+.19f*sn(a.z+a.y*.48f+timeS*2.14f));
 a.x+=windX*s;a.y+=windY*s;return a;
}
FN void twigs(int begin,int count,int lod){
 for(int j=begin;j<begin+count;j+=lod){
  const Stem&s=stems[j];
  V a=camera(bend(s.a,s.type)),b=camera(bend(s.b,s.type));
  if(a.z<.087f||b.z<.087f||(behind(a,8)&&behind(b,8)))continue;
  float scale=focal/a.z,scaleB=focal/b.z;
  float x=hw+scale*a.x,y=hh-scale*a.y;
  float dx=(hw+scaleB*b.x)-x,dy=(hh-scaleB*b.y)-y;
  int n=(int)minv(720,maxv(absf(dx),absf(dy))+1);
  if(n<1)continue;
  u32 color=palette[(int)s.m].base;
  if(s.type==2){
    color=blend(color,0xff1d311b,113);
    color=scaled(color,.94f+.74f*rand01());
   }
  const float inn=1.f/n;
  float iz=1.f/a.z,dz=(1.f/b.z-iz)*inn;
  float r=scale*s.r,dr=(scaleB*s.q-r)*inn;
  dx*=inn;dy*=inn;
  for(int k=0;k<=n;++k,x+=dx,y+=dy,iz+=dz,r+=dr){
   float radius=s.type==2?scale*.025f*(.34f+rand01()*.95f):r;
   if(radius<.82f){
    pixel((int)x,(int)y,iz,color,byte(256*(radius+.19f)));
   }else{
    int cap=(int)minv(radius,42);
    if(absf(dx)>absf(dy)){
     for(int i=-cap;i<=cap;i++)pixel((int)x,(int)y+i,iz,color,242);
    }else{
     for(int i=-cap;i<=cap;i++)pixel((int)x+i,(int)y,iz,color,243);
    }
   }
  }
 }
}
static void halo(float x,float y,float z,float r,u32 color,float intensity,bool fade){
 int X=(int)x,Y=(int)y;
 if(X<0||X>=width||Y<0||Y>=height||depth[Y*width+X]*(z-.087f)>1.f)return;
 r=minv(r,117);
 int x0=(int)maxv(0,x-r),x1=(int)minv(width,x+r+1),y0=(int)maxv(0,y-r),y1=(int)minv(height,y+r+1);
 float scale=1.f/(r*r);
 for(int py=y0;py<y1;py++){
  float v=sq(py-y+.5f);
  for(int px=x0;px<x1;px++){
   float dd=(sq(px-x+.5f)+v)*scale;
   if(dd>1)continue;
   float value=sq(1-dd)/(1.f+dd*(fade?18:8));
   int i=py*width+px;
   pixels[i]=plus(pixels[i],color,value*intensity);
  }
 }
}
FN void decorations(int nb,int nl,int ng){
 for(int j=0;j<nb;j++){
  const Ball&b=balls[j];V c=camera(bend(b.c,2));if(behind(c,50))continue;
  const Material&m=materials[(int)b.mat];
  float f=focal/c.z,sx=hw+c.x*f,sy=hh-c.y*f,r=maxv(.68f,b.radius*f);
  int X=(int)maxv(0,sx-r),Y=(int)maxv(0,sy-r);
  int x1=(int)minv(width,sx+r+1),y1=(int)minv(height,sy+r+1);
  for(int y=Y;y<y1;y++)for(int x=X;x<x1;x++){
   float dx=(x-sx+.5f)/r,dy=(y-sy+.5f)/r,rr=dx*dx+dy*dy;
   if(rr>=1)continue;
   float z=root(1-rr),side=.29f+.76f*absf(dy-.033f)+.28f*rr;
   float spark=sat(1-2.42f*root(sq(dx+.37f)+sq(dy+.45f)));
   spark=4*spark*spark+.67f*sat(1-6.9f*root(sq(dx-.52f)+sq(dy-.32f)));
   float sheen=.22f*sq(sn(9*dx-7*dy+j))+.63f*sq(sn(7*dy+6*dx+j));
   float k=(side*side*.99f+.16f*sheen+spark*.79f);
   float add=.054f*rr*rr+.17f*sq(sq(sheen))+.02f;
   pixel(x,y,1.f/(c.z-z*b.radius),grade(m.r*k+add+.69f*spark,m.g*k+add+.6f*spark,m.b*k+add+.48f*spark));
  }
 }
 for(int j=0;j<nl;j++){
  const LED&b=leds[j];V c=camera(bend(b.c,2));if(behind(c,7))continue;
  float f=focal/c.z,sx=hw+c.x*f,sy=hh-c.y*f;
  u32 color=(int)b.mat%7==0?0xfffff9dc:0xff89daff;
  float k=1.08f+.42f*sn(j*11.62f+timeS*1.3f)+.34f*sn(j*11.2f+timeS*.86f);
  float size=minv(13,maxv(2.64f,f*b.r*5.1f));
  halo(sx,sy,c.z,size,color,k*minv(1.66f,f*b.r*2.64f+.22f),false);
  if(f*b.r>.142f)pixel((int)sx,(int)sy,1.f/c.z,0xffd9faff,byte(k*349));
 }
 V star=camera({.656f,-.767f,5.87f});
 if(!behind(star,0))halo(hw+star.x*focal/star.z,hh-star.y*focal/star.z,star.z-.13f,.625f*focal/star.z,0xff76dcff,1.64f,true);
 for(int j=0;j<ng;j++){
  Light l=lights[j];V c=camera(l.c);if(behind(c,0))continue;
  float f=focal/c.z,sx=hw+c.x*f,sy=hh-c.y*f;
  u32 warm=pack(byte(255*root(l.color.x)),byte(255*root(l.color.y)),byte(255*root(l.color.z)));
  float k=minv(1.04f,f*l.r*.174f);
  halo(sx,sy,c.z,maxv(5.5f,f*l.r*5.8f),warm,k*.77f,true);
  halo(sx,sy,c.z,maxv(2,f*l.r*1.02f),warm,k,false);
 }
}
FN void snowfall(){
 seed=4382965;
 for(int j=0;j<25600;j++){
  float px=rand01(),py=rand01(),pz=rand01(),k=rand01(),variant=rand01(),density=rand01();
  if(density>snow*.55f)continue;
  float side=j<5500?15.f:j<16400?39.f:82.f;
  float ceiling=side==15?12.f:side==39?22.f:42.f;
  float phase=TAU*k+timeS*(.92f+variant*.613f);
  float xd=modp((side*px-eye.x)+driftX*(.76f+.36f*variant)+.15f*sn(phase),side)-.5f*side;
  float yd=modp((side*py-eye.y)+driftY*(.76f+.36f*variant)+.17f*sn(phase*.84f),side)-.5f*side;
  float speed=.66f+.81f*k;
  float z=modp(pz*ceiling-speed*timeS,ceiling);
  V world={eye.x+xd,eye.y+yd,z};
  float edge=maxv(absf(xd),absf(yd))/side;
  if(j<1725&&wind>.79f&&variant<.7f){
    z=ground(world.x,world.y)+.07f+.3f*variant+.058f*sn(phase);world.z=z;
   }
   if(edge>.48f||z<ground(world.x,world.y))continue;
  if(z<5.9f&&absf(world.x)>8.23f&&absf(world.x)<26.f&&world.y>-.5f&&world.y<51.77f)continue;
  V a=camera(world);if(behind(a,4)||a.z<.41f)continue;
  if(side==39.f&&a.z<6.f)continue;
  if(side==82.f&&a.z<12.f)continue;
  float f=focal/a.z,sx=hw+f*a.x,sy=hh-f*a.y;
  float r=minv(6.43f,maxv(.76f,f*(.0031f+.00565f*variant)));
  float strength=sat((.48f-edge)*12.f)*(.53f+.53f*variant)*sat(a.z-.33f)*sat(2*snow);
  V vel={windX,windY,-speed};
  float dx=vel.dot(rightV)*f*.008f,dy=-vel.dot(upV)*f*.008f;
  int steps=(int)minv(7,maxv(1,maxv(absf(dx),absf(dy))));
  int radius=(int)r;
  float iz=1.f/a.z;
  for(int q=0;q<steps;q++){
   int x=(int)(sx+dx*q/steps),y=(int)(sy+dy*q/steps);
   if(radius<1){pixel(x,y,iz,0xfffffaf5,byte(strength*224),false);continue;}
   for(int i=-radius;i<=radius;i++)for(int k=-radius;k<=radius;k++){
    float falloff=sat(1.f-(i*i+k*k)/(r*r));
    pixel(x+i,y+k,iz,0xfffff9ed,byte(falloff*strength*216.f/root(steps)),false);
   }
  }
 }
}
static inline float oval(float x,float y,float a,float b){return (root(sq(x/a)+sq(y/b))-1)*minv(a,b);}
// A boot or a paw pressed into the snow. Every pixel is taken back to the ground, so prints follow the relief.
FN void tracks(float x,float y,float yaw,int paw){
 const float s=sn(yaw),c=sn(yaw+TAU*.25f),level=ground(x,y);
 const V a=camera({x,y,level});
 if(a.z>24.f||behind(a,60))return;
 float hx=x-eye.x,hy=y-eye.y;const float hl=.19f/maxv(.01f,root(hx*hx+hy*hy));hx*=hl;hy*=hl;
 const V n=camera({x-hx,y-hy,level}),m=camera({x+hx,y+hy,level});
 if(n.z<.09f||m.z<.09f)return;
 const float f=focal/a.z,sx=hw+a.x*f,ya=hh-n.y*focal/n.z,yb=hh-m.y*focal/m.z,r=.2f*focal/n.z,inv=1.f/focal;
 const int x0=(int)maxv(0,sx-r),x1=(int)minv(width,sx+r+1),y0=(int)maxv(0,minv(ya,yb)-2),y1=(int)minv(height,maxv(ya,yb)+3);
 const float soft=1.f/(.010f+a.z*inv*.8f);
 for(int j=y0;j<y1;j++){
  const V ray=dirV+upV*((hh-j-.5f)*inv);
  for(int i=x0,k=j*width+x0;i<x1;i++,k++){
   const float iz=depth[k];if(iz<=0)continue;
   const float z=1.f/iz,u=(i+.5f-hw)*inv,dx=eye.x+(ray.x+rightV.x*u)*z-x,dy=eye.y+(ray.y+rightV.y*u)*z-y;
   if(dx*dx+dy*dy>.034f||absf(eye.z+ray.z*z-level)>.14f)continue;
   const float px=absf(dx*c-dy*s),py=dx*s+dy*c;
   float d,tread=1;
   if(paw){
    d=oval(px,py+.022f,.052f,.042f);
    d=minv(d,minv(oval(px-.0191f,py-.0553f,.017f,.021f),oval(px-.0522f,py-.0349f,.017f,.021f)));
   }else{
    d=minv(oval(px,py-.055f,.050f,.094f),oval(px,py+.092f,.041f,.050f));
    d=minv(d,maxv(px-.030f,absf(py+.035f)-.055f));
    if(a.z<5.f)tread=.72f+.28f*sat(absf(modp((py+px*.35f)/.021f,1)-.5f)*6-1);
   }
   const float inside=sat(.5f-d*soft);
   if(inside>0)pixels[k]=scaled(pixels[k],1-.29f*inside*tread);
  }
 }
}
FN void reset(){seed=2847775;}
/* SberKot. The far level of his mesh, two joints per vertex, lit per vertex in linear light with the
   same terms as cat_gl.js. Between vertices only the finished colour is interpolated. */
struct Fur{short x,y,z;u8 style,share;i8 nx,ny,nz;u8 a,r,g,b,j;};
static_assert(sizeof(Fur)==16);
struct Row{V x;float t;};
struct Coat{float x,y,iz,r,g,b,u,v;};
struct CatState{float x,y,s,c,foot[2][4];V key,light;float blink,talk,z,flashFall;V flash,burst;float lips[5];float bulk[7][4];};
static Fur *furs;static u32 *furTris;static Coat *coats;static int furCount,furSize;
FN void catMesh(Fur*v,u32*i,Coat*o,int n,int size){furs=v;furTris=i;coats=o;furCount=n;furSize=size;}
static inline float ramp(float a,float b,float x){x=sat((x-a)/(b-a));return x*x*(3-2*x);}
static inline float fade(float x){x=maxv(0,1-x*.125f);x*=x;x*=x;return x*x;} // close to exp(-x)
static inline V had(V a,V b){return {a.x*b.x,a.y*b.y,a.z*b.z};}
static inline V glare(float x,float y){
 const Picture&t=images[3][0];
 u32 c=sample(t,(x+48)*t.w/96.f,(96-y)*t.h/144.f);
 return {linear[red(c)]*4,linear[green(c)]*4,linear[blue(c)]*4};
}
// Paw contacts, a patch under the body and a faint shadow away from the lamp.
static inline float catShade(const CatState&q,float x,float y){
 x-=q.x;y-=q.y;const float rr=x*x+y*y;
 float s=1-.42f*fade(rr*9.f);
 for(int i=0;i<2;i++){
  const float fx=x+q.x-q.foot[i][0],fy=y+q.y-q.foot[i][1],lift=maxv(q.foot[i][2],0);
  const float a=fx*q.c-fy*q.s,b=fx*q.s+fy*q.c-.02f;
  s*=1-.70f*fade((a*a*1.82f+b*b*.81f)/(.0072f+lift*.05f))/(1+lift*14.f);
 }
 const float k=-1.05f/maxv(q.key.z,.42f),ax=q.key.x*k,ay=q.key.y*k;
 const float t=sat((x*ax+y*ay)/maxv(ax*ax+ay*ay,.0001f)),w=.13f+.17f*t;
 return s*(1-.36f*(1-.6f*t)*fade((sq(x-ax*t)+sq(y-ay*t))/(w*w)*1.4f));
}
static void catShadow(const CatState&q){
 float x0=1e9f,x1=-1e9f,y0=1e9f,y1=-1e9f;
 for(int i=0;i<8;i++){
  V c=camera({q.x+(i&1?.9f:-.9f),q.y+(i&2?.9f:-.9f),q.z+(i&4?.2f:-.2f)});
  if(c.z<.1f){x0=y0=0;x1=width;y1=height;break;}
  const float f=focal/c.z,sx=hw+c.x*f,sy=hh-c.y*f;
  x0=minv(x0,sx);x1=maxv(x1,sx);y0=minv(y0,sy);y1=maxv(y1,sy);
 }
 const int a=(int)maxv(0,x0),b=(int)minv(width,x1+1),c=(int)maxv(0,y0),d=(int)minv(height,y1+1);
 const float inv=1.f/focal;
 // The shadow is soft, one value serves two by two pixels of the same surface.
 for(int y=c;y<d;y+=2){
  const V ray=dirV+upV*((hh-y-1)*inv);
  for(int x=a;x<b;x+=2){
   const int i=y*width+x;const float iz=depth[i];
   if(iz<=0)continue;
   // The visible surface itself gives the place, so banks and prints bend the shadow.
   const float z=1.f/iz,k=(x+1-hw)*inv;
   const float dz=eye.z+ray.z*z-q.z; // no roll in this mode, a row keeps its height
   if(absf(dz)>.3f)continue;
   const float wx=eye.x+(ray.x+rightV.x*k)*z,wy=eye.y+(ray.y+rightV.y*k)*z;
   if(sq(wx-q.x)+sq(wy-q.y)>.88f)continue;
   const int m=(int)((1-catShade(q,wx,wy))*(1-absf(dz)*2.2f)*205);
   if(m<=0)continue;
   for(int v=0;v<2&&y+v<d;v++)for(int u=0;u<2&&x+u<b;u++){
    const int j=i+v*width+u;
    if(absf(depth[j]-iz)<iz*.03f)pixels[j]=blend(pixels[j],0xff231d1b,m);
   }
  }
 }
}
// The outline takes a share of what is behind it. The untouched copy of the street tells it apart.
static void softEdge(int x0,int y0,int x1,int y1){
 for(int y=y0;y<y1;y++){
  const float *d=depth+y*width,*b=depthCache+y*width;u32*p=pixels+y*width;
  for(int x=x0;x<x1;x++)if(d[x]!=b[x]){
   const bool l=d[x-1]==b[x-1],r=d[x+1]==b[x+1],u=d[x-width]==b[x-width],v=d[x+width]==b[x+width];
   if(!(l|r|u|v))continue;
   u32 c=p[x];
   if(l)c=blend(c,p[x-1],58);if(r)c=blend(c,p[x+1],58);
   if(u)c=blend(c,p[x-width],58);if(v)c=blend(c,p[x+width],58);
   p[x]=c;
  }
 }
}
static inline void coatRaster(Coat a,Coat b,Coat c,float grain){
 if(b.y<a.y){Coat t=a;a=b;b=t;}if(c.y<a.y){Coat t=a;a=c;c=t;}if(c.y<b.y){Coat t=b;b=c;c=t;}
 const int y0=(int)maxv(0,a.y+.5f),y2=(int)minv(height,c.y+.5f);
 if(y0>=y2)return;
 const float e1=b.x-a.x,e2=c.x-a.x,f1=b.y-a.y,f2=c.y-a.y,area=e1*f2-e2*f1;
 if(absf(area)<.0005f)return;
 const float q=1.f/area,full=1.f/f2;
 float dx[6],dy[6],at[6];const float *A=&a.iz,*B=&b.iz,*C=&c.iz;
 for(int k=0;k<6;k++){dx[k]=((B[k]-A[k])*f2-(C[k]-A[k])*f1)*q;dy[k]=(C[k]-A[k])*full;}
 const float lx=e2*full,rx=e1/(f1+.000001f),bx=(c.x-b.x)/(c.y-b.y+.000001f);
 const Picture&fuzz=images[5][0];
 for(int y=y0;y<y2;y++){
  const float d=y+.5f-a.y,L=a.x+lx*d,R=d<f1?a.x+rx*d:b.x+bx*(d-f1);
  const int from=(int)maxv(0,minv(L,R)+.5f),to=(int)minv(width,maxv(L,R)+.5f);
  if(from>=to)continue;
  const float add=from+.5f-L;
  for(int k=0;k<6;k++)at[k]=A[k]+dy[k]*d+dx[k]*add;
  float iz=at[0],r=at[1],g=at[2],b=at[3],tu=at[4],tv=at[5];
  float*z=depth+y*width+from;u32*p=pixels+y*width+from,*stop=pixels+y*width+to;
  for(;p<stop;p++,z++,iz+=dx[0],r+=dx[1],g+=dx[2],b+=dx[3],tu+=dx[4],tv+=dx[5])if(iz>=*z){
   const float k=grain>0?1+grain*(red(fuzz.p[((int)tu&255)+(((int)tv&255)<<8)])-128):1;
   *z=iz;*p=pack(byte(r*k),byte(g*k),byte(b*k));
  }
 }
}
FN void sberkot(const Row*rig,const CatState*state){
 const CatState &q=*state;
 catShadow(q);
 V body=camera({q.x,q.y,q.z+.65f});
 if(!furs||body.z<-.5f||absf(body.x)*focal>maxv(body.z,.1f)*hw+1.6f*focal||absf(body.y)*focal>maxv(body.z,.1f)*hh+1.6f*focal)return;
 // Light around him: the mean of the lamplight on the snow and its slope along both axes.
 V mean={0,0,0},gx=mean,gy=mean;
 for(int i=0;i<16;i++){
  const float a=TAU*i/16.f,r=i&1?1.9f:1.1f,c=sn(a+TAU*.25f),s=sn(a);
  V l=glare(q.x+c*r,q.y+s*r);l={minv(l.x,2),minv(l.y,2),minv(l.z,2)};
  mean=mean+l*.0625f;gx=gx+l*(c*.125f);gy=gy+l*(s*.125f);
 }
 const float px=maxv(body.z,.6f)/focal,fine=1-sat((px-.0022f)*150.f);
 float x0=1e9f,x1=-1e9f,y0=1e9f,y1=-1e9f;
 for(int k=0;k<furCount;k++){
  const Fur&f=furs[k];const int mode=f.style;
  V p={f.x*(1/16384.f),f.y*(1/16384.f),f.z*(1/16384.f)},n={f.nx*(1/127.f),f.ny*(1/127.f),f.nz*(1/127.f)};
  if(mode==2||mode==3){p.z+=(1.024f+(1.024f-p.z)*.004f-p.z)*q.blink;p.y-=.012f*q.blink;}
  if(mode==7&&absf(p.x)<.08f)n=n+V{0,0,3*ramp(1.18f,1.225f,p.z)}; // the forelock takes the light of the crown
  if(mode==8){
   const float d=(q.lips[0]+q.lips[1]*p.x*p.x-p.z)*(1-q.talk);
   p.z+=d;p.y+=q.lips[2]*d-q.lips[3]*(1-ramp(0,q.lips[4],q.talk));
  }
  const Row*A=rig+f.a*3,*B=rig+f.j*3;const float w=f.share*(1/255.f);
  V wp,N;
  for(int l=0;l<3;l++){
   const V r=A[l].x*(1-w)+B[l].x*w;
   (&wp.x)[l]=r.dot(p)+A[l].t*(1-w)+B[l].t*w;(&N.x)[l]=r.dot(n);
  }
  N=N*(1.f/root(maxv(N.dot(N),.0001f)));
  Coat&o=coats[k];
  const V cam=camera(wp);
  if(cam.z<.07f){o.iz=0;continue;}
  o.iz=1.f/cam.z;o.x=hw+cam.x*focal*o.iz;o.y=hh-cam.y*focal*o.iz;
  x0=minv(x0,o.x);x1=maxv(x1,o.x);y0=minv(y0,o.y);y1=maxv(y1,o.y);
  o.u=(p.x*1.15f+p.y*.55f)*430.f;o.v=(p.z+p.y*.3f)*190.f;
  float open=1,lit=1;
  for(int i=0;i<7;i++){
   const float*b=q.bulk[i];const V d={b[0]-wp.x,b[1]-wp.y,b[2]-wp.z};
   const float l=d.dot(d),r2=b[3]*b[3],nd=N.dot(d);
   if(nd>0)open*=1-.88f*sat(nd*1.15f/root(l))*minv(1,r2/l);
   const float s=d.dot(q.key);
   if(s>0)lit*=1-(1-ramp(.45f,1.5f,(l-s*s)/r2))*sat(s/b[3]-.35f);
  }
  if(mode==5)open*=1-.38f*ramp(.69f,.755f,p.z)*ramp(-.02f,.04f,p.y);
  open*=.42f+.58f*ramp(-.01f,.085f,wp.z-ground(wp.x,wp.y));
  const float up=.5f+.5f*N.z,high=ramp(0,.9f,p.z);
  V side=mean+gx*N.x+gy*N.y;
  V soft=V{.105f,.125f,.165f}*(.35f+.65f*up)+side*(.13f+.17f*(1-absf(N.z)))+had(mean,{.94f,.98f,1.06f})*((1-up)*(.26f-.10f*high));
  const V fir={.656f-wp.x,-.767f-wp.y,1.2f+.8f*p.z-wp.z};const float ff=fir.dot(fir);
  soft=soft+V{1.f,.56f,.20f}*(1.9f*sat(.42f+.58f*N.dot(fir)/root(ff))/(1+ff*.42f)*(1-ramp(60,150,ff)));
  soft=soft*open;
  if(q.burst.x+q.burst.y+q.burst.z>0){
   const V l=q.flash-wp;const float d=l.dot(l);
   soft=soft+q.burst*((.3f+.7f*sat(N.dot(l)/root(d+.01f)))/(1+d*q.flashFall)*(.4f+.6f*open));
  }
  const V lamp=q.light*((.2f+.8f*lit)*(.45f+.55f*open)*.67f);
  V view=eye-wp;view=view*(1.f/root(view.dot(view)));
  V half=view+q.key;half=half*(1.f/root(maxv(half.dot(half),.0001f)));
  const float nl=N.dot(q.key),nh=maxv(0,N.dot(half));float rim=1-maxv(0,N.dot(view));rim=rim*rim*rim;
  V base={linear[f.r],linear[f.g],linear[f.b]},c;
  if(mode==0||mode==6||mode==7||mode==9){
   c=had(base,soft+lamp*sat(nl*.68f+.32f));
   c=c+had(base*.42f+V{.16f,.16f,.16f},soft*.75f+lamp*(.6f*sat(nl*.6f+.5f)))*rim;
  }else if(mode==5){
   // The software film works per channel, without the bleaching of the full one.
   base=had(base,{1.25f,.98f,1.02f});
   c=had(base,soft+lamp*sat(nl*.8f+.2f))+had(base*.55f+V{.022f,.022f,.022f},soft*.8f+lamp*sat(nl+.4f))*rim;
   c=c*(1-.24f*fade(25600.f*sq(p.z-.418f)));
  }else if(mode==2){
   c=had(base,soft*1.05f+lamp*(.3f+.45f*sat(nl))+V{.17f,.17f,.17f})*(1-.42f*ramp(1.026f,1.058f,p.z));
   c=(c+(lamp+V{.12f,.12f,.12f})*(rim*.12f))*(1-.88f*q.blink*q.blink);
  }else if(mode==3)c=V{.95f,.98f,1.04f}*((.75f+.3f*(soft.x+soft.y+soft.z+lamp.x+lamp.y+lamp.z))*(1-q.blink));
  else if(mode==8)c=had(base,soft*.75f+lamp*(.35f*sat(nl+.3f)))*(.4f+.6f*q.talk);
  else{
   float g=nh*nh;g*=g;g*=g;g*=g;
   c=had(base,soft+lamp*sat(nl*.85f+.15f))+lamp*(g*(mode==4?.24f:.04f));
  }
  o.r=film(c.x);o.g=film(c.y);o.b=film(c.z);
 }
 for(int k=0;k<furSize;k+=3){
  const Coat&a=coats[furTris[k]],&b=coats[furTris[k+1]],&c=coats[furTris[k+2]];
  if(a.iz<=0||b.iz<=0||c.iz<=0)continue;
  const Fur&first=furs[furTris[k]];const int style=first.style;
  // Closed parts skip their far side. The hem is open and shows its lining from above.
  if((style==0||style==9||(style==5&&first.z>7600))&&(b.x-a.x)*(c.y-a.y)-(c.x-a.x)*(b.y-a.y)>0)continue;
  const float grain=style==5?.0011f:style==0||style==7||style==9?.0026f:0;
  coatRaster(a,b,c,grain*fine);
 }
 softEdge((int)maxv(1,x0-1),(int)maxv(1,y0-1),(int)minv(width-1,x1+2),(int)minv(height-1,y1+2));
}
// Soft round spot in linear light for snowballs, sparks and hearts. Depth is in metres.
FN void disc(float px,float py,float z,float r,float cr,float cg,float cb,float alpha){
 if(!(z>.07f)||!(r>0))return;
 // Tones per channel fade towards white. Coloured lights get their hue back.
 const float fr=film(cr),fg=film(cg),fb=film(cb),m=maxv(fr,maxv(fg,fb));
 const float iz=1.003f/z,k=1.f/(r*r);const u32 c=pack(byte(fr-(m-fr)*.45f),byte(fg-(m-fg)*.45f),byte(fb-(m-fb)*.45f));
 const int x0=(int)maxv(0,px-r),x1=(int)minv(width,px+r+1),y0=(int)maxv(0,py-r),y1=(int)minv(height,py+r+1);
 if(r<1){ // smaller than a pixel: keep the energy, not the size
  if(px>=0&&py>=0)pixel((int)px,(int)py,iz,c,(int)(256*sat(alpha)*maxv(.25f,r*r)),false);
  return;
 }
 const float edge=minv(r*.5f,2.6f);
 for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){
  const float d=1-(sq(x+.5f-px)+sq(y+.5f-py))*k;
  if(d>0)pixel(x,y,iz,c,(int)(256*sat(alpha)*sat(d*edge)),false);
 }
}
// Quarter-resolution, thresholded bloom in display colour. It keeps the software
// renderer responsive, while linking emission to actual moving highlights.
static u32 blurred[512*320],tmp[512*320];
FN void glow(){
 int w=width>>2,h=height>>2;
 if(w<4||h<4||w*h>512*320)return;
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  int i=y*4*width+x*4;
  int r=0,g=0,b=0;
  for(int u=0;u<4;u++){
   for(int j=0;j<4;j++){
    u32 a=pixels[i+j];
    if((a&0x808080)!=0x808080)continue; // a channel below 160 can never pass
    int k=red(a)+green(a)+blue(a);
    if(k<670)continue;
    int m=k-670;
    r+=m*(int)red(a);g+=m*(int)green(a);b+=m*(int)blue(a);
   }
   i+=width;
  }
  blurred[y*w+x]=pack(r/1536,g/1536,b/1536);
 }
 for(int yy=0;yy<h;yy++){
  for(int x=0;x<w;x++){
   int a=0,b=0,c=0,n=0;
   for(int j=-3;j<=3;j++){
    if((u32)(x+j)>=(u32)w)continue;
    int wt=4-(j<0?-j:j);u32 p=blurred[yy*w+x+j];n+=wt;a+=red(p)*wt;b+=green(p)*wt;c+=blue(p)*wt;
   }
   tmp[yy*w+x]=pack(a/n,b/n,c/n);
  }
 }
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  int a=0,b=0,c=0,n=0;
  for(int j=-3;j<=3;j++){
   if((u32)(y+j)>=(u32)h)continue;
   int wt=4-(j<0?-j:j);u32 p=tmp[(y+j)*w+x];n+=wt;a+=red(p)*wt;b+=green(p)*wt;c+=blue(p)*wt;
  }
  blurred[y*w+x]=pack(a/n,b/n,c/n);
 }
 // Between four empty cells nothing glows, so whole runs of pixels are left alone.
 for(int y=0;y<height;y++){
  float fy=minv(h-1.0001f,maxv(0,(y-1.5f)*.25f));int b=(int)fy,j=(int)((fy-b)*256);
  const u32*s=blurred+b*w;u32*row=pixels+y*width;
  for(int a=0,x=0;x<width;a++,s++){
   int end=a>=w-2?width:4*a+6;if(end>width)end=width;
   if(((s[0]|s[1]|s[w]|s[w+1])&0xffffff)==0){x=end;continue;}
   for(;x<end;x++){
    int i=(int)((minv(w-1.0001f,maxv(0,(x-1.5f)*.25f))-a)*256);
    u32 gl=blend(blend(s[0],s[1],i),blend(s[w],s[w+1],i),j);
    row[x]=plus(row[x],gl,.327f);
   }
  }
 }
}
