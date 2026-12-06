/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Object tracks: the reader and sampler of the 'AWTK' records (aw_track.h, tools/object_movers.py). */
#include <math.h>
#include <string.h>
#include "aw_track.h"

static unsigned u16(const unsigned char *p) {return (unsigned)p[0]<<8|p[1];}
static int s16(const unsigned char *p) {int v=(int)u16(p);return v>=32768?v-65536:v;}
static float f32(const unsigned char *p) {
    unsigned long v=(unsigned long)p[0]<<24|(unsigned long)p[1]<<16|(unsigned long)p[2]<<8|p[3];float f;
    unsigned int w=(unsigned int)v;
    memcpy(&f,&w,4);
    return f;
}

int AW_TrackParse(const unsigned char *data,int bytes,aw_track_t *t) {
    long need;
    memset(t,0,sizeof(*t));
    if(!data || bytes<AW_TRACK_HEAD || memcmp(data,AW_TRACK_MAGIC,4) || u16(data+4)!=AW_TRACK_VERSION)return 0;
    t->movers=(int)u16(data+6);t->frames=(int)u16(data+8);t->rate=(float)u16(data+10)/16.f;t->unit=f32(data+12);
    t->sounds=(int)u16(data+16);
    if(t->movers<1 || t->movers>AW_TRACK_MAX_MOVERS || t->frames<2 || !(t->rate>0) || !(t->unit>0))return 0;
    t->names_at=AW_TRACK_HEAD;
    t->sounds_at=t->names_at+t->movers*AW_TRACK_MOVER;
    t->frames_at=t->sounds_at+t->sounds*AW_TRACK_SOUND;
    need=(long)t->frames_at+(long)t->movers*t->frames*AW_TRACK_FRAME;
    if(need!=bytes)return 0;
    t->data=data;t->bytes=bytes;
    return 1;
}

float AW_TrackSeconds(const aw_track_t *t) {return t && t->data?(float)(t->frames-1)/t->rate:0.f;}

int AW_TrackMover(const aw_track_t *t,int m,char *name,int size) {
    const unsigned char *p;int k;
    if(!t || !t->data || m<0 || m>=t->movers)return -1;
    p=t->data+t->names_at+m*AW_TRACK_MOVER;
    if(name && size>0){
        for(k=0;k<size-1 && k<AW_TRACK_NAME-1 && p[4+k];k++)name[k]=(char)p[4+k];
        name[k]=0;
    }
    return (int)u16(p);
}

static void frame_of(const aw_track_t *t,int m,int f,float pos[3],float q[4]) {
    const unsigned char *p=t->data+t->frames_at+((long)m*t->frames+f)*AW_TRACK_FRAME;int k;
    for(k=0;k<3;k++)pos[k]=(float)s16(p+2*k)*t->unit;
    for(k=0;k<4;k++)q[k]=(float)s16(p+6+2*k)/32767.f;
}

int AW_TrackSample(const aw_track_t *t,int m,float seconds,float pos[3],float quat[4]) {
    float at,u,p0[3],p1[3],q0[4],q1[4],dot=0,len=0;int f,k;
    if(!t || !t->data || m<0 || m>=t->movers)return 0;
    at=seconds*t->rate;
    if(!(at>0))at=0;                         /* before the start (and NaN): the first frame */
    if(at>=(float)(t->frames-1)){frame_of(t,m,t->frames-1,pos,quat);return 1;}
    f=(int)at;u=at-(float)f;
    frame_of(t,m,f,p0,q0);frame_of(t,m,f+1,p1,q1);
    for(k=0;k<4;k++)dot+=q0[k]*q1[k];
    if(dot<0)for(k=0;k<4;k++)q1[k]=-q1[k];   /* the shorter arc */
    for(k=0;k<3;k++)pos[k]=p0[k]+(p1[k]-p0[k])*u;
    for(k=0;k<4;k++){quat[k]=q0[k]+(q1[k]-q0[k])*u;len+=quat[k]*quat[k];}
    len=(float)sqrt(len);
    if(len>0)for(k=0;k<4;k++)quat[k]/=len;
    return 1;
}

int AW_TrackSoundsBetween(const aw_track_t *t,float from,float to,char (*out)[AW_TRACK_SOUND_NAME],int max) {
    int i,n=0,k;
    if(!t || !t->data)return 0;
    for(i=0;i<t->sounds && n<max;i++){
        const unsigned char *p=t->data+t->sounds_at+i*AW_TRACK_SOUND;
        float s=(float)u16(p)/t->rate;
        if(!(s<=to) || (from>=0 && !(s>from)))continue;
        for(k=0;k<AW_TRACK_SOUND_NAME-1 && p[2+k];k++)out[n][k]=(char)p[2+k];
        out[n][k]=0;n++;
    }
    return n;
}

#define TRACK_DEG (3.14159265358979f/180.f)
#define TRACK_PI 3.14159265358979323846

/* Sine, cosine and arc tangent with multiplies and adds only: the C library's sin, cos, asin and atan2 reach
 * instructions a 68040 does not implement (mathlib.c Q_SinCosDeg and Q_atan2 do the same; kept here so the track
 * code builds alone in its native tests). The angle is reduced to a quarter turn and its quadrant; the series to the
 * 15th power is exact to float rounding there. */
static void track_sincos(float degrees,float *s,float *c) {
    double t=degrees/90.0,x,x2,sn,cs,term;int i,k;
    i=(int)t;
    if(t<(double)i)i--;
    x=(t-(double)i)*(TRACK_PI/2);
    x2=x*x;
    sn=term=x;
    for(k=2;k<16;k+=2){term*=-x2/(double)(k*(k+1));sn+=term;}
    cs=term=1;
    for(k=1;k<16;k+=2){term*=-x2/(double)(k*(k+1));cs+=term;}
    switch(i&3){
    case 0:*s=(float)sn;*c=(float)cs;break;
    case 1:*s=(float)cs;*c=(float)-sn;break;
    case 2:*s=(float)-sn;*c=(float)-cs;break;
    default:*s=(float)-cs;*c=(float)sn;break;
    }
}

static double track_atan01(double t) {
    double z,z2,term,sum;int k,shifted;
    if(t==1)return TRACK_PI/4;
    shifted=t>0.26794919243112270;
    z=shifted?(t*1.7320508075688772-1)/(t+1.7320508075688772):t;
    z2=z*z;
    term=sum=z;
    for(k=3;k<=23;k+=2){term*=-z2;sum+=term/k;}
    return shifted?TRACK_PI/6+sum:sum;
}

/* in degrees */
static float track_atan2(double y,double x) {
    double ax=x<0?-x:x,ay=y<0?-y:y,r;
    if(ay==0)r=x<0?TRACK_PI:0;
    else if(ax==0)r=TRACK_PI/2;
    else{
        r=ay<=ax?track_atan01(ay/ax):TRACK_PI/2-track_atan01(ax/ay);
        if(x<0)r=TRACK_PI-r;
    }
    return (float)((y<0?-r:r)*(180.0/TRACK_PI));
}

void AW_TrackBasis(const float a[3],float m[3][3]) {
    /* mathlib.c AngleVectors: forward, right, up of PITCH 0, YAW 1, ROLL 2 */
    float sp,cp,sy,cy,sr,cr;
    float f[3],r[3],u[3];int i;
    track_sincos(a[0],&sp,&cp);track_sincos(a[1],&sy,&cy);track_sincos(a[2],&sr,&cr);
    f[0]=cp*cy;f[1]=cp*sy;f[2]=-sp;
    r[0]=-sr*sp*cy+cr*sy;r[1]=-sr*sp*sy-cr*cy;r[2]=-sr*cp;
    u[0]=cr*sp*cy+sr*sy;u[1]=cr*sp*sy-sr*cy;u[2]=cr*cp;
    for(i=0;i<3;i++){m[i][0]=f[i];m[i][1]=-r[i];m[i][2]=u[i];}
}

void AW_TrackAngles(const float m[3][3],float a[3]) {
    float fz=m[2][0],cp;
    if(fz>1)fz=1;
    if(fz<-1)fz=-1;
    cp=(float)sqrt(1-fz*fz);
    a[0]=track_atan2(-fz,cp);                /* asin(-fz): its cosine is cp >= 0 */
    if(cp>1e-5f){
        a[1]=track_atan2(m[1][0],m[0][0]);
        /* left z = sr*cp (left = -right), up z = cr*cp */
        a[2]=track_atan2(m[2][1],m[2][2]);
    }else{
        /* straight up or down: the roll folds into the yaw */
        a[1]=track_atan2(-m[0][1],m[1][1]);
        a[2]=0;
    }
}

static void quat_column(const float q[4],float r[3][3]) {
    float w=q[0],x=q[1],y=q[2],z=q[3];
    r[0][0]=1-2*(y*y+z*z);r[0][1]=2*(x*y-w*z);r[0][2]=2*(x*z+w*y);
    r[1][0]=2*(x*y+w*z);r[1][1]=1-2*(x*x+z*z);r[1][2]=2*(y*z-w*x);
    r[2][0]=2*(x*z-w*y);r[2][1]=2*(y*z+w*x);r[2][2]=1-2*(x*x+y*y);
}
static void mat_mul(const float a[3][3],const float b[3][3],float o[3][3]) {
    int i,j;
    for(i=0;i<3;i++)for(j=0;j<3;j++)o[i][j]=a[i][0]*b[0][j]+a[i][1]*b[1][j]+a[i][2]*b[2][j];
}
static void mat_vec(const float a[3][3],const float v[3],float o[3]) {
    int i;
    for(i=0;i<3;i++)o[i]=a[i][0]*v[0]+a[i][1]*v[1]+a[i][2]*v[2];
}
static void mat_t(const float a[3][3],float o[3][3]) {int i,j;for(i=0;i<3;i++)for(j=0;j<3;j++)o[i][j]=a[j][i];}

void AW_TrackPose(const float O[3],const float M[3][3],const float dq[4],const float dt[3],
                  const float o0[3],const float Me[3][3],float oo[3],float Mo[3][3]) {
    float D[3][3],Mt[3][3],t1[3][3],t2[3][3],v[3],w[3],x[3];int k;
    quat_column(dq,D);mat_t(M,Mt);
    mat_mul(M,D,t1);mat_mul(t1,Mt,t2);mat_mul(t2,Me,Mo);
    for(k=0;k<3;k++)v[k]=o0[k]-O[k];
    mat_vec(Mt,v,w);mat_vec(D,w,x);
    for(k=0;k<3;k++)x[k]+=dt[k];
    mat_vec(M,x,w);
    for(k=0;k<3;k++)oo[k]=O[k]+w[k];
}

void AW_TrackMatrix(const float q[4],float m[3][3]) {
    float w=q[0],x=q[1],y=q[2],z=q[3];
    /* the column-form rotation R, written transposed (row vectors: p' = p * R^T) */
    float r[3][3];int i,j;
    r[0][0]=1-2*(y*y+z*z);r[0][1]=2*(x*y-w*z);r[0][2]=2*(x*z+w*y);
    r[1][0]=2*(x*y+w*z);r[1][1]=1-2*(x*x+z*z);r[1][2]=2*(y*z-w*x);
    r[2][0]=2*(x*z-w*y);r[2][1]=2*(y*z+w*x);r[2][2]=1-2*(x*x+y*y);
    for(i=0;i<3;i++)for(j=0;j<3;j++)m[i][j]=r[j][i];
}
