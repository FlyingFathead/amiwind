/* SPDX-License-Identifier: GPL-3.0-only
 * NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: the bounded trace of one reference's script runs (aw_mwvm.c AW_MwvmTrace,
 * the console's "chim actors ambient trace"), through the real interpreter on a file the builder's own compiler and
 * writer made (tests/test_mwvm_trace_native.py). The script is a travel watch as Mehra Milo's is: it returns in menu
 * mode or once done; while GetCurrentAIPackage reads 1 it sets travelNow and, once GetAIPackageDone reads 1 or GetPos Y
 * is past 1730, travelDone. Two placements of it: only the traced one's runs are written. The host's answers come from
 * the schedule below (no engine): a Wander before the travel with Y already past the line (no success outside the
 * travel), then the travel: its end, Y in game units, menu mode, the player far away for two ticks.
 * Each tick's locals of both placements are written as "S" lines, the trace's lines as "T" lines; the Python side runs
 * it with the trace on, off and on a small budget, and checks that the S lines never differ (a readout only).
 *
 * Usage: aga_mwvm_trace_test OUT FILE.awm TRACED_REF OTHER_REF LINES */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_mwvm.h"

static unsigned char buf[1 << 20];
static long nbuf;
static FILE *out;
static uint32_t traced,other;
static int tick,menu,package=-1,done;static float y;
static void warn(const char *what,int script){fprintf(out,"warn %s %d\n",what,script);}
static int menu_mode(void){return menu;}
static uint32_t reference_of(int instance){aw_mwvm_instance_t *in=AW_MwvmInstance(instance);return in?in->reference:0;}
static int32_t ai_package(int instance,int target,int verb){
    (void)target;
    if(reference_of(instance)!=traced)return verb?0:-1;   /* the other placement: no package */
    return verb?done:package;
}
static float position(int instance,int target,int axis){
    (void)target;
    return reference_of(instance)==traced && axis==1?y:0.0f;
}
static void trace_out(const char *line){fprintf(out,"T %d %s\n",tick,line);}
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
static int local_int(uint32_t ref,int slot){
    int script;aw_mwcell_t v;
    return AW_MwvmLocalGet(ref,slot,&script,&v)?(int)v.i:-99;
}
int main(int argc,char **argv){
    FILE *f;int lines;float near[3]={0,0,0},far[3]={1.0e6f,0,0};
    static aw_mwvm_host_t host;
    if(argc<6){printf("usage: OUT FILE TRACED OTHER LINES\n");return 2;}
    if(!(out=fopen(argv[1],"w")))return 2;
    if(!(f=fopen(argv[2],"rb")))return 2;
    nbuf=(long)fread(buf,1,sizeof(buf),f);fclose(f);
    traced=(uint32_t)strtoul(argv[3],NULL,10);other=(uint32_t)strtoul(argv[4],NULL,10);lines=atoi(argv[5]);
    host.warn=warn;host.menu_mode=menu_mode;host.ai_package=ai_package;host.position=position;
    if(!AW_MwvmLoad(buf,(unsigned long)nbuf,&host)){fprintf(out,"load failed\n");return 1;}
    AW_MwvmBeginMap();
    fprintf(out,"attached %d\n",attach());
    AW_MwvmTrace(traced,lines,trace_out);
    for(tick=0;tick<43;tick++){
        /* the schedule: a Wander past the line (ticks 0-2), then the travel (t from 0): walking north (0-4), standing
         * short of the line (5-14), a menu (15-17), the player far (18-19), at 1729 and 1730 (20-21), past the line
         * (22), then done and returning (23-39) */
        int t=tick-3;
        package=t<0?0:1;done=0;menu=t>=15 && t<=17;
        y=t<0?1735.0f:t<=4?1700.0f+5.0f*t:t<=19?1725.0f:t==20?1729.0f:t==21?1730.0f:1731.0f;
        AW_MwvmTick(0.25f,t==18 || t==19?far:near);
        fprintf(out,"S %d traced %d %d other %d %d\n",tick,local_int(traced,0),local_int(traced,1),local_int(other,0),
                local_int(other,1));
    }
    AW_MwvmTrace(0,0,NULL);   /* off: a pending "the same again" count goes out first */
    fprintf(out,"done\n");
    fclose(out);
    return 0;
}
