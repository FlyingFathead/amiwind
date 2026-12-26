/* SPDX-License-Identifier: GPL-2.0-or-later
 * The camera marks file line (aw_cam.h, docs/CAMERA_MARKS.md):
 *
 *   NAME|PLACE|POSITION|VIEW|TIME|HEADLAMP|FOG|NOTE
 *
 * PLACE "global": POSITION is "X Y" or "X Y Z" in original Morrowind
 * coordinates and the shot travels as dbg tp X Y [Z] does; PLACE a map name:
 * POSITION is "X Y Z" in that map's local units, the camera placed exactly
 * there (noclip). VIEW "YAW PITCH"; TIME HHMM or "-"; HEADLAMP on/off/-; FOG
 * 100..4096 or "-"; NOTE free printable text without "|". Lines starting with
 * "#" and empty lines are comments. No engine dependencies: host-tested
 * (tests/aga_cam_test.c), the same rules as tools/camera_marks.py.
 * Also the camera shots' timeline (dbg cam pan, dbg cam track; the end of the file).
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_format.h"
#include "aw_cam.h"
#include "aw_ease.h"
#include "aw_look.h"   /* a mark's pitch: the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */

static int lower(int c){return c>='A' && c<='Z'?c-'A'+'a':c;}
int AW_CamValidName(const char *name) {
    int n=0;
    if(!name || !*name)return 0;
    for(;*name;name++,n++){
        char c=*name;
        if(n>=AW_CAM_NAME-1 || !((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') ||
                                 c=='_' || c=='-' || c=='.'))return 0;
    }
    return 1;
}
int AW_CamSameName(const char *a,const char *b) {
    while(*a && *b && lower((unsigned char)*a)==lower((unsigned char)*b)){a++;b++;}
    return !*a && !*b;
}
static int valid_map(const char *map) {
    int n=0;
    if(!*map)return 0;
    for(;*map;map++,n++)if(n>=AW_CAM_MAP-1 || !((*map>='a' && *map<='z') || (*map>='0' && *map<='9') || *map=='_'))return 0;
    return 1;
}
/* One number of a space-separated list: digits, sign and point only. */
static int number(const char **text,double low,double high,float *out) {
    char token[24],*end;int n=0;double value;const char *p=*text;
    while(*p && *p!=' '){
        if(n>=(int)sizeof(token)-1 || !((*p>='0' && *p<='9') || *p=='-' || *p=='+' || *p=='.'))return 0;
        token[n++]=*p++;
    }
    token[n]=0;if(!n)return 0;
    value=Q_strtod(token,&end);
    if(end==token || *end || !(value>=low && value<=high))return 0;
    *out=(float)value;
    if(*p==' '){p++;if(!*p || *p==' ')return 0;}
    *text=p;return 1;
}
static int numbers(const char *text,float *out,int most,double bound) {
    int n=0;
    while(*text){if(n>=most || !number(&text,-bound,bound,&out[n]))return -1;n++;}
    return n;
}
static int split(char *line,char **field) {
    int i;char *p;
    field[0]=line;
    for(i=1;i<8;i++){p=strchr(field[i-1],'|');if(!p)return 0;*p=0;field[i]=p+1;}
    return !strchr(field[7],'|');
}
int AW_CamParse(const char *text,aw_cam_mark_t *m) {
    char line[AW_CAM_LINE],*field[8];const char *p;int n,i;float view[2],value;
    memset(m,0,sizeof(*m));
    n=(int)strlen(text);
    if(!n || text[0]=='#')return 0;
    if(n>=AW_CAM_LINE)return -1;
    for(p=text;*p;p++)if((unsigned char)*p<32 || (unsigned char)*p>126)return -1;
    strcpy(line,text);
    if(!split(line,field) || !AW_CamValidName(field[0]))return -1;
    strcpy(m->name,field[0]);
    if(!strcmp(field[1],"global")){
        m->global=1;
        n=numbers(field[2],m->point,3,AW_CAM_GLOBAL_BOUND);
        if(n<2)return -1;
        m->has_z=n==3;
    }else{
        if(!valid_map(field[1]))return -1;
        strcpy(m->map,field[1]);
        if(numbers(field[2],m->point,3,AW_CAM_LOCAL_BOUND)!=3)return -1;
        m->has_z=1;
    }
    /* the pitch: the player's look range (aw_look.h, PLAYER-LOOK-RANGE-ORIGINAL-76; -80..80 before, still read) */
    if(numbers(field[3],view,2,360)!=2 || !(view[0]>=0 && view[0]<360) || !AW_LOOK_WITHIN(view[1]))return -1;
    m->yaw=view[0];m->pitch=view[1];
    if(!strcmp(field[4],"-"))m->time=-1;
    else{
        if(strlen(field[4])!=4)return -1;
        for(i=0;i<4;i++)if(field[4][i]<'0' || field[4][i]>'9')return -1;
        m->time=atoi(field[4]);
        if(m->time/100>23 || m->time%100>59)return -1;
    }
    if(!strcmp(field[5],"on"))m->headlamp=1;
    else if(!strcmp(field[5],"off"))m->headlamp=0;
    else if(!strcmp(field[5],"-"))m->headlamp=-1;
    else return -1;
    if(!strcmp(field[6],"-"))m->fog=-1;
    else{
        n=(int)strlen(field[6]);if(n<3 || n>4)return -1;
        for(i=0;i<n;i++)if(field[6][i]<'0' || field[6][i]>'9')return -1;
        if(numbers(field[6],&value,1,4096)!=1 || value<100)return -1;
        m->fog=(int)value;
    }
    if(strlen(field[7])>=AW_CAM_NOTE)return -1;
    strcpy(m->note,field[7]);
    return 1;
}
/* Two decimals, trailing zeros dropped ("-20088", "-64.7", "0"). */
static int put_number(char *out,int size,float value) {
    char text[32];int n;
    if(!(fabs(value)<AW_CAM_GLOBAL_BOUND+1))return 0;
    n=snprintf(text,sizeof(text),"%.2f",(double)value);
    if(n<1 || n>=(int)sizeof(text))return 0;
    while(n>1 && text[n-1]=='0')text[--n]=0;
    if(text[n-1]=='.')text[--n]=0;
    if(!strcmp(text,"-0"))strcpy(text,"0");
    if(n>=size)return 0;
    strcpy(out,text);return n;
}
int AW_CamFormat(const aw_cam_mark_t *m,char *out,int size) {
    char numbers_text[3][32],view[2][32],line[AW_CAM_LINE+8],time[16],fog[16];int i,count=m->global && !m->has_z?2:3,n;
    aw_cam_mark_t check;
    for(i=0;i<count;i++)if(!put_number(numbers_text[i],sizeof(numbers_text[i]),m->point[i]))return 0;
    if(!put_number(view[0],sizeof(view[0]),m->yaw) || !put_number(view[1],sizeof(view[1]),m->pitch))return 0;
    if(m->time<0)strcpy(time,"-");else snprintf(time,sizeof(time),"%04d",m->time);
    if(m->fog<0)strcpy(fog,"-");else snprintf(fog,sizeof(fog),"%d",m->fog);
    n=snprintf(line,sizeof(line),"%s|%s|%s %s%s%s|%s %s|%s|%s|%s|%s",m->name,m->global?"global":m->map,
               numbers_text[0],numbers_text[1],count==3?" ":"",count==3?numbers_text[2]:"",view[0],view[1],time,
               m->headlamp<0?"-":m->headlamp?"on":"off",fog,m->note);
    if(n<1 || n>=AW_CAM_LINE || n>=size || AW_CamParse(line,&check)!=1)return 0;
    strcpy(out,line);return n;
}

/* ---- camera shots (aw_cam.h: dbg cam pan, dbg cam track) ----
 * The timeline: [0, hold) the opening frame; the move for AW_CamShotMoveSeconds; then the closing frame for hold.
 * The move: the speed rises along the smoothstep from 0 to SPEED over EASE seconds (the distance covered is the
 * curve's area, SPEED * EASE / 2), stays at SPEED, and falls the same way, ending exactly at DISTANCE; so the move
 * lasts DISTANCE / SPEED + EASE. A move too short for two full ramps (DISTANCE / SPEED < AW_CAM_SHOT_EASE) eases over
 * DISTANCE / SPEED seconds at each end, with no constant middle. */
int AW_CamShotBegin(aw_cam_shot_t *s,float distance,float speed,float hold) {
    if(!s || !(distance>0) || !(distance<1e6f) || !(speed>0) || !(speed<1e5f) || !(hold>=0) || !(hold<=AW_CAM_SHOT_HOLD_MAX))
        return 0;
    s->distance=distance;s->speed=speed;s->hold=hold;s->clock=0;
    s->ease=distance/speed<AW_CAM_SHOT_EASE?distance/speed:AW_CAM_SHOT_EASE;
    return 1;
}
float AW_CamShotMoveSeconds(const aw_cam_shot_t *s) {return s->distance/s->speed+s->ease;}
float AW_CamShotSeconds(const aw_cam_shot_t *s) {return 2*s->hold+AW_CamShotMoveSeconds(s);}
void AW_CamShotStep(aw_cam_shot_t *s,float dt) {
    float total=AW_CamShotSeconds(s);
    if(!(dt>0))return;                     /* also not a number */
    if(dt>AW_CAM_SHOT_MAX_DT)dt=AW_CAM_SHOT_MAX_DT;
    s->clock+=dt;
    if(s->clock>total)s->clock=total;
}
float AW_CamShotTravel(const aw_cam_shot_t *s) {
    float t=s->clock-s->hold,move=AW_CamShotMoveSeconds(s),e=s->ease,v=s->speed,d;
    if(!(t>0))return 0;                    /* the opening frame */
    if(t>=move)return s->distance;         /* the closing frame */
    if(t<e)d=v*e*AW_EaseSmoothArea(t/e);   /* easing in */
    else if(t<=move-e)d=v*e/2+v*(t-e);     /* the constant middle */
    else d=s->distance-v*e*AW_EaseSmoothArea((move-t)/e);   /* easing out: the start mirrored */
    if(d<0)d=0;
    if(d>s->distance)d=s->distance;
    return d;
}
int AW_CamShotDone(const aw_cam_shot_t *s) {return s->clock>=AW_CamShotSeconds(s);}
float AW_CamPanSpeed(float fov_x) {
    float speed;
    if(!(fov_x>=10 && fov_x<=170))fov_x=90;   /* the fov setting's own range (screen.c) */
    speed=fov_x/AW_CAM_PAN_CROSS;
    return speed>AW_CAM_PAN_SPEED_MAX?AW_CAM_PAN_SPEED_MAX:speed;
}
float AW_CamTurn(float from,float to) {
    double d=(double)to-(double)from;
    if(!(fabs(d)<1e6))return 0;
    d-=360.0*floor(d/360.0);               /* 0..<360 */
    if(d>180)d-=360;                       /* -180 < turn <= 180 */
    return (float)d;
}
/* dbg cam orbit's + and - (aw_view.c orbit_key), the model gallery's - and + (aw_gallery.c): one step, held in range
 * (a speed that is not a number starts again from the default) */
float AW_CamOrbitStep(float rate,int faster) {
    if(!(rate>=-AW_CAM_ORBIT_RATE_MAX && rate<=AW_CAM_ORBIT_RATE_MAX))rate=AW_CAM_ORBIT_RATE;
    rate+=faster?AW_CAM_ORBIT_STEP:-AW_CAM_ORBIT_STEP;
    if(rate>AW_CAM_ORBIT_RATE_MAX)rate=AW_CAM_ORBIT_RATE_MAX;
    if(rate<-AW_CAM_ORBIT_RATE_MAX)rate=-AW_CAM_ORBIT_RATE_MAX;
    return rate;
}
/* The model gallery's turn framing (aw_cam.h, NPCGALLERY-TURN-FRAMING-70): a sphere of radius R seen from distance D
 * fills a cone of half angle A with sin A = R / D, so the whole sphere, and the box inside it, is in the picture from
 * every side when A is at most half the narrower field of view, whose tangent is T: D = R / sin A = R sqrt(1 + 1/T^2)
 * (1 / sin = sqrt(1 + cot^2)), and the margin on top. A square root is all it takes. */
static int tangent_ok(float t){return t>=AW_CAM_FRAME_TAN_MIN && t<=AW_CAM_FRAME_TAN_MAX;}
float AW_CamFrameDistance(const float half[3],float tan_x,float tan_y) {
    double r=0,t,d;int i;
    for(i=0;i<3;i++){
        if(!(half[i]>=0 && half[i]<1e5f))return 0;      /* also not a number */
        r+=(double)half[i]*half[i];
    }
    r=sqrt(r);
    if(!tangent_ok(tan_x))tan_x=tan_y;
    if(!tangent_ok(tan_y))tan_y=tan_x;
    if(!tangent_ok(tan_x))tan_x=tan_y=1;
    t=tan_x<tan_y?tan_x:tan_y;
    d=AW_CAM_FRAME_MARGIN*r*sqrt(1+1/(t*t));
    if(d<AW_CAM_FRAME_MIN)d=AW_CAM_FRAME_MIN;
    if(d>AW_CAM_FRAME_MAX)d=AW_CAM_FRAME_MAX;
    return (float)d;
}
/* dbg cam fight (aw_cam.h, DBG-COMBAT-CAMERA-73): the goal of a frame and the ease toward it */
static int finite_in(float v,float bound){return v>-bound && v<bound;}   /* also not a number: 0 */
static float yaw_wrap(double yaw){yaw-=360.0*floor(yaw/360.0);return yaw>=360?0:(float)yaw;}
int AW_CamFightGoal(const float player[3],const float *enemy,float line_yaw,float r_player,float r_enemy,int side,
                    float min_distance,float tan_x,float tan_y,aw_cam_fight_t *out) {
    float half[3],gap[3],radius,distance;double sq=0;int i;
    if(!player || !out || !finite_in(line_yaw,1e6f) || !(r_player>=0 && r_player<1e5f))return 0;
    if(enemy && !(r_enemy>=0 && r_enemy<1e5f))return 0;
    for(i=0;i<3;i++){
        if(!finite_in(player[i],1e6f) || (enemy && !finite_in(enemy[i],1e6f)))return 0;
        gap[i]=enemy?enemy[i]-player[i]:0;sq+=(double)gap[i]*gap[i];
    }
    if(!(min_distance>=8 && min_distance<=AW_CAM_FIGHT_DISTANCE_MAX))min_distance=AW_CAM_FIGHT_DISTANCE;
    /* the sphere around both: from the middle, half the gap and the larger of the two halves */
    radius=(float)(sqrt(sq)/2)+(enemy && r_enemy>r_player?r_enemy:r_player);
    half[0]=radius;half[1]=half[2]=0;
    distance=AW_CamFrameDistance(half,tan_x,tan_y);
    if(distance<min_distance)distance=min_distance;
    for(i=0;i<3;i++)out->focal[i]=player[i]+gap[i]/2;
    out->yaw=enemy?yaw_wrap((double)line_yaw+(side>0?AW_CAM_FIGHT_SIDE:-AW_CAM_FIGHT_SIDE)):yaw_wrap(line_yaw);
    out->pitch=AW_CAM_FIGHT_PITCH;out->distance=distance;
    return 1;
}
void AW_CamFightFollow(aw_cam_fight_t *now,const aw_cam_fight_t *goal,float dt) {
    float k;int i;
    if(!(dt>0))return;                     /* also not a number */
    if(dt>AW_CAM_SHOT_MAX_DT)dt=AW_CAM_SHOT_MAX_DT;
    k=dt/(AW_CAM_FIGHT_FOLLOW+dt);
    for(i=0;i<3;i++)now->focal[i]+=(goal->focal[i]-now->focal[i])*k;
    now->yaw=yaw_wrap((double)now->yaw+AW_CamTurn(now->yaw,goal->yaw)*k);
    now->pitch+=(goal->pitch-now->pitch)*k;
    now->distance+=(goal->distance-now->distance)*k;
}
