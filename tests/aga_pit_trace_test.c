/* SPDX-License-Identifier: GPL-2.0-or-later
 * Native fixture with real engine types, mock scene and CHIM room selection. */
#include "quakedef.h"
#include "aw_pit_trace.h"
#include "aw_duel_host.h"
#include <assert.h>

server_t sv;
static edict_t body;
static const char *room="vai000";
static int blind,ledge,no_floor,solid;
int ChimRoom_Loaded(char *name,int size,unsigned long *serial) {
    if(!room)return 0;
    if(serial)*serial=1;
    assert(size>(int)strlen(room));strcpy(name,room);
    return 1;
}
/* Floor at -116, wall at x=50, optional drop past y=155. */
trace_t SV_Move(vec3_t a,vec3_t mins,vec3_t maxs,vec3_t b,int type,edict_t *p) {
    trace_t tr;
    memset(&tr,0,sizeof(tr));tr.fraction=1;memcpy(tr.endpos,b,sizeof(tr.endpos));
    assert(p==&body && type==MOVE_NOBODIES);
    if(solid){tr.startsolid=1;return tr;}
    if(!maxs[0]){
        assert(a[2]==-92 && b[2]==-92);
        if(blind)tr.fraction=.5f;
        return tr;
    }
    assert(mins[2]==-12 && maxs[2]==21.25f);
    if(a[2]>b[2] && b[2]+mins[2]<-116 && !no_floor && !(ledge && a[1]>155)){
        assert(a[2]>=-104);tr.fraction=(a[2]+104)/(a[2]-b[2]);
        tr.endpos[2]=-104;tr.plane.normal[2]=1;
    }
    if(a[0]<=50 && b[0]>50){
        tr.fraction=(50-a[0])/(b[0]-a[0]);
        tr.endpos[0]=50;
    }
    return tr;
}

int main(void) {
    float feet[2][3],out[2][3],d[2][3]={{0}},speed[2]={64,64};
    unsigned short yaw[2];
    int i,clear;
    aw_duel_input_t in[2]={{0}};
    aw_combat_settings_t rules;
    aw_duel_host_t h;
    aw_fighter_t f[2];
    memset(f,0,sizeof(f));memset(&rules,0,sizeof(rules));
    body.v.mins[0]=-7.32f;body.v.mins[1]=-7.12f;body.v.mins[2]=-12;
    body.v.maxs[0]=7.32f;body.v.maxs[1]=7.12f;body.v.maxs[2]=21.25f;
    sv.active=1;strcpy(sv.name,"charplane");
    assert(!AW_PitSpawns(&body,feet,yaw));strcpy(sv.name,"vai000");
    room=NULL;assert(!AW_PitSpawns(&body,feet,yaw));
    room="vai000t9";assert(!AW_PitSpawns(&body,feet,yaw));
    room="vai000t0";assert(AW_PitSpawns(&body,feet,yaw));
    room="vai000t1";assert(AW_PitSpawns(&body,feet,yaw));
    room="vai000";no_floor=1;assert(!AW_PitSpawns(&body,feet,yaw));no_floor=0;
    assert(AW_PitSpawns(&body,feet,yaw));
    assert(feet[0][1]==-150 && feet[1][1]==150 && feet[0][2]==-116 && feet[1][2]==-116);
    assert(yaw[0]==16384 && yaw[1]==49152);
    ledge=1;d[1][1]=10;d[0][0]=60;blind=1;
    assert(AW_PitTrace(&body,feet,d,out,&clear));
    assert(!clear && out[1][1]==150 && out[0][0]==50);ledge=blind=0;
    solid=1;assert(!AW_PitTrace(&body,feet,d,out,&clear));solid=0;
    d[0][0]=0;d[0][1]=180;d[1][1]=-180;
    assert(AW_PitTrace(&body,feet,d,out,&clear) && clear);
    assert(out[1][1]-out[0][1]>=14.64f && out[1][1]-out[0][1]<14.70f);
    rules.fCombatDistance=128;rules.fCombatAngleXY=45;rules.fCombatAngleZ=45;
    rules.fFatigueBase=1;rules.fDamageStrengthBase=1;
    for(i=0;i<2;i++){
        f[i].weapon=2;f[i].weapon_skill=AW_SK_LONG;f[i].reach=1;
        f[i].skills[AW_SK_LONG]=100;f[i].health=f[i].health_max=10;
        f[i].fatigue=f[i].fatigue_max=50;memset(f[i].damage,10,sizeof(f[i].damage));
        in[i].yaw=yaw[i];in[i].forward=127;
    }
    assert(AW_DuelHostStart(&h,"vai000",&rules,f,feet,yaw,speed,47,AW_PitTrace,&body));
    for(i=0;i<100;i++)assert(AW_DuelHostStep(&h,in));
    assert(h.state.tick==100 && h.state.phase==AW_DUEL_PLAY);
    assert(h.state.player[1].pos[1]-h.state.player[0].pos[1]>=14.64f);
    assert(h.state.player[1].pos[1]-h.state.player[0].pos[1]<14.70f);
    in[0].forward=in[1].forward=-127;assert(AW_DuelHostStep(&h,in));
    assert(h.state.player[1].pos[1]-h.state.player[0].pos[1]>20);
    in[0].forward=in[1].forward=127;in[0].held=AW_DUEL_ATTACK;
    for(i=0;i<13;i++)assert(AW_DuelHostStep(&h,in));
    assert(h.state.phase==AW_DUEL_P0);
    puts("PASS Pit adapter / stub SV_Move & ChimRoom_Loaded / head-on, retreat, rejoin, lethal blow");
    return 0;
}
