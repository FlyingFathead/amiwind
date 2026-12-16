/* SPDX-License-Identifier: GPL-3.0-only
 * A follow watch with two ways to its reward, through the real interpreter on a file the builder's own compiler and
 * writer made (tests/test_mwvm_follow_reward_native.py). The script is synthetic, shaped as a quest follower's watch:
 * while GetCurrentAIPackage reads 3 (a follow) it rewards once the follow is done (GetAIPackageDone) and, in a second
 * block after the first, once the player is in the destination room (GetPCCell); each reward block gives a new
 * AIWander and sets the local that makes every later run return. The host's answers come from the schedule of the
 * case named on the command line (no engine): a follow from tick 0, then from tick 1 its end, the player in the room,
 * both, or neither; "order" puts the player in the room at tick 1 and reports the follow ended (package 3, done 1) at
 * tick 2. An AIWander replaces the follow (package 0, not done). Each tick's locals, package and wander count are
 * written as "S" lines.
 *
 * Usage: aga_mwvm_follow_reward_test OUT FILE.awm REF ROOM CASE */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_mwvm.h"

static unsigned char buf[1 << 20];
static long nbuf;
static FILE *out;
static uint32_t ref;
static int room,tick,package=3,done,in_room,wanders;
static void warn(const char *what,int script){fprintf(out,"warn %s %d\n",what,script);}
static int menu_mode(void){return 0;}
static int32_t ai_package(int instance,int target,int verb){
    (void)instance;(void)target;
    return verb?done:package;
}
static int player_cell(int *x,int *y){
    if(in_room){*x=room;*y=0;return 2;}
    *x=0;*y=0;return 1;   /* outdoors, a grid cell no room row holds */
}
static void wander(int instance,int target,const int32_t *values,int count){
    (void)instance;(void)target;
    fprintf(out,"W %d %d values, range %d\n",tick,count,count?(int)values[0]:-1);
    package=0;done=0;wanders++;
}
static uint32_t be32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static int attach(void){
    uint32_t off,rows,bytes,r;int i,n=0;
    if(!AW_MwvmSection("BIND",&off,&rows,&bytes))return 0;
    for(r=0;r<rows;r++){
        const unsigned char *p=buf+off+24*r;float o[3];
        for(i=0;i<3;i++)o[i]=(float)(int32_t)be32(p+12+4*i)*0.25f;
        if(AW_MwvmAttach(be32(p),(p[4]<<8)|p[5],(p[6]<<8)|p[7],-1,o)>=0)n++;
    }
    return n;
}
static int local_int(int slot){
    int script;aw_mwcell_t v;
    return AW_MwvmLocalGet(ref,slot,&script,&v)?(int)v.i:-99;
}
int main(int argc,char **argv){
    FILE *f;const char *c;float near[3]={0,0,0};
    static aw_mwvm_host_t host;
    if(argc<6){printf("usage: OUT FILE REF ROOM CASE\n");return 2;}
    if(!(out=fopen(argv[1],"w")))return 2;
    if(!(f=fopen(argv[2],"rb")))return 2;
    nbuf=(long)fread(buf,1,sizeof(buf),f);fclose(f);
    ref=(uint32_t)strtoul(argv[3],NULL,10);room=atoi(argv[4]);c=argv[5];
    host.warn=warn;host.menu_mode=menu_mode;host.ai_package=ai_package;host.player_cell=player_cell;
    host.wander=wander;
    if(!AW_MwvmLoad(buf,(unsigned long)nbuf,&host)){fprintf(out,"load failed\n");return 1;}
    AW_MwvmBeginMap();
    fprintf(out,"attached %d\n",attach());
    for(tick=0;tick<6;tick++){
        if(tick==1){
            if(!strcmp(c,"done") || !strcmp(c,"both"))done=package==3;
            if(!strcmp(c,"room") || !strcmp(c,"both") || !strcmp(c,"order"))in_room=1;
        }
        if(tick==2 && !strcmp(c,"order")){package=3;done=1;}   /* the follow's end reported a tick later */
        AW_MwvmTick(0.25f,near);
        /* locals in the order the script declares them: rewardDone, followNow, rewards */
        fprintf(out,"S %d %d %d %d package %d wanders %d\n",tick,local_int(0),local_int(1),local_int(2),package,
                wanders);
    }
    fprintf(out,"done\n");
    fclose(out);
    return 0;
}
