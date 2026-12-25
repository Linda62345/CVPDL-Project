#include <algorithm>
#include <cmath>
extern "C" void mesh(int w,int h,const float* xyz,const float* rgb,const unsigned char* use,
                     float jump,float* result,float* zbuf) {
  const int corners[2][3]={{0,1,2},{1,3,2}};
  for(int y=0;y<h-1;y++)for(int x=0;x<w-1;x++){
    const int ids[]={y*w+x,y*w+x+1,(y+1)*w+x,(y+1)*w+x+1};
    for(auto & tri : corners){
      int a=ids[tri[0]],b=ids[tri[1]],c=ids[tri[2]];
      if(!use[a]||!use[b]||!use[c])continue;
      const float *p=xyz+3*a,*q=xyz+3*b,*r=xyz+3*c;
      float zmin=std::min({p[2],q[2],r[2]}),zmax=std::max({p[2],q[2],r[2]});
      if(!(zmin>0)||!std::isfinite(zmax)||zmax-zmin>jump*zmin)continue;
      float area=(q[1]-r[1])*(p[0]-r[0])+(r[0]-q[0])*(p[1]-r[1]);
      if(!std::isfinite(area)||std::abs(area)<1e-6||std::abs(area)>500)continue;
      int x0=int(std::max(0.f,std::ceil(std::min({p[0],q[0],r[0]}))));
      int x1=int(std::min(float(w-1),std::floor(std::max({p[0],q[0],r[0]}))));
      int y0=int(std::max(0.f,std::ceil(std::min({p[1],q[1],r[1]}))));
      int y1=int(std::min(float(h-1),std::floor(std::max({p[1],q[1],r[1]}))));
      for(int v=y0;v<=y1;v++)for(int u=x0;u<=x1;u++){
        float s=((q[1]-r[1])*(u-r[0])+(r[0]-q[0])*(v-r[1]))/area;
        float t=((r[1]-p[1])*(u-r[0])+(p[0]-r[0])*(v-r[1]))/area;
        float l=1-s-t;
        if(std::min({s,t,l})<-0.0001f)continue;
        s/=p[2];t/=q[2];l/=r[2];
        float depth=1/(s+t+l);
        int index=v*w+u;
        if(depth>=zbuf[index])continue;
        zbuf[index]=depth;
        for(int k=0;k<3;k++)result[3*index+k]=(s*rgb[3*a+k]+t*rgb[3*b+k]+l*rgb[3*c+k])*depth;
      }
    }
  }
}
