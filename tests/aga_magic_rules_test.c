/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_magic_rules.c alone: the magic effect table (gfx/magic.awm) and the rules aw_magic.c follows.
 * argv[1] (optional): a table written by tools/prepare_magic.py table_text, read line by line as the engine does. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_magic.h"

static int near(float a,float b) {return fabsf(a-b)<.001f;}
static const char *const ramp=" 255 200 100 250 180 90 240 160 80 230 140 70 220 120 60 210 100 50 200 80 40 190 60 30";

static int line(aw_magic_table_t *t,const char *text) {
    char why[64];why[0]=0;
    return AW_MagicLine(t,text,why,sizeof(why));
}
static void read_file(const char *path) {
    static aw_magic_table_t t;FILE *f=fopen(path,"r");char text[600],why[64],name[32],school[32];int first=1,mgef,r,g,b,flags;
    assert(f);
    while(fgets(text,sizeof(text),f)){
        text[strcspn(text,"\r\n")]=0;
        if(first){assert(AW_MagicHeader(&t,text));first=0;continue;}
        if(!AW_MagicLine(&t,text,why,sizeof(why))){fprintf(stderr,"refused: %s (%s)\n",text,why);assert(0);}
        /* ENGINE-FLOAT-INT-STORE-CLOBBER-72: every effect's number, colour and flags as its own line writes them */
        flags=0;
        if(sscanf(text,"fx %31s %d %31s %d %d %d %d",name,&mgef,school,&r,&g,&b,&flags)>=6){
            const aw_magic_effect_t *fx=&t.fx[t.effects-1];
            assert(!strcmp(fx->name,name) && fx->mgef==mgef && fx->flags==flags && AW_MagicSchool(school)==fx->school);
            assert(fx->rgb[0]==r && fx->rgb[1]==g && fx->rgb[2]==b);
        }
    }
    fclose(f);
    assert(AW_MagicCheck(&t,why,sizeof(why)));
    assert(AW_MagicFind(&t,"fire")==0 && t.fx[0].phase[AW_MAGIC_BOLT].present && t.fx[0].phase[AW_MAGIC_CAST].emitters==2);
    /* ENCHANTING-61: the builder's soul trap look, when its table has one, is the hit alone */
    if(AW_MagicSoulTrap(&t)>=0){
        const aw_magic_effect_t *s=&t.fx[AW_MagicSoulTrap(&t)];
        assert(s->mgef==AW_MAGIC_SOUL_TRAP_LOOK && !strcmp(s->name,"soultrap") && s->phase[AW_MAGIC_HIT].present &&
               !s->phase[AW_MAGIC_CAST].present && !s->phase[AW_MAGIC_HIT].sound[0]);
        printf("soul trap look read\n");
    }
}

int main(int argc,char **argv) {
    static aw_magic_table_t t;aw_magic_emitter_t e;char text[600],why[64];float x,d[3];
    float up[3]={0,0,1},side[3]={1,0,0},zero[3]={0,0,0};
    /* numbers without the C library's float parsing */
    assert(AW_MagicNumber("12.5",&x) && near(x,12.5f) && AW_MagicNumber("-0.25",&x) && near(x,-.25f));
    assert(AW_MagicNumber("3",&x) && near(x,3) && !AW_MagicNumber("",&x) && !AW_MagicNumber("1e5",&x));
    assert(!AW_MagicNumber("-",&x) && !AW_MagicNumber("1.2.3",&x) && !AW_MagicNumber("12345678901",&x));
    /* header */
    assert(!AW_MagicHeader(&t,"AWMG2 250") && !AW_MagicHeader(&t,"AWMG1") && !AW_MagicHeader(&t,"AWMG1 0"));
    assert(AW_MagicHeader(&t,"AWMG1 250") && near(t.bolt_speed,250) && t.effects==0);
    /* effects, phases, emitters */
    assert(line(&t,"# comment") && line(&t,""));
    assert(line(&t,"fx fire 14 destruction 253 136 66"));
    assert(!line(&t,"fx fire 14 destruction 253 136 66"));                /* repeated */
    assert(!line(&t,"fx Ice 16 destruction 1 2 3"));                      /* a-z only */
    assert(!line(&t,"fx frost 16 sorcery 1 2 3"));                        /* no such school */
    assert(!line(&t,"fx frost 16 destruction 1 2 300"));                  /* colour */
    assert(line(&t,"fx frost 16 destruction 146 162 239"));
    assert(t.effects==2 && t.fx[0].school==AW_MAGIC_DESTRUCTION && t.fx[0].rgb[1]==136 && t.fx[1].mgef==16);
    /* FLAGS, the 8th field: the record's ContinuousVfx keeps the hit shell for the duration */
    assert(!line(&t,"fx shield 3 alteration 128 0 128 x"));
    assert(line(&t,"fx shield 3 alteration 128 0 128 32") && t.effects==3 &&
           (t.fx[2].flags&AW_MAGIC_CONTINUOUS_VFX) && !t.fx[0].flags);
    /* ENGINE-FLOAT-INT-STORE-CLOBBER-72: the effect number and the flags are whole numbers, read without a float (the
     * 68040 build stored a converted float through a clobbered register: every effect read 0 on the Amiga) */
    assert(t.fx[0].mgef==14 && t.fx[1].mgef==16 && t.fx[2].mgef==3 && t.fx[2].flags==32);
    assert(!line(&t,"fx drain 18.0 destruction 1 2 3") && !line(&t,"fx drain -18 destruction 1 2 3"));
    assert(!line(&t,"fx drain 1001 destruction 1 2 3") && !line(&t,"fx drain 18 destruction 1 2 3 65536"));
    assert(t.effects==3);
    assert(line(&t,"ph shield cast 1 - 6 0 -") && line(&t,"ph shield bubble 1.5 progs/awmx_02.spr 39.6 0 -"));
    assert(t.fx[2].phase[AW_MAGIC_BUBBLE].present && near(t.fx[2].phase[AW_MAGIC_BUBBLE].sprite_size,39.6f));
    assert(line(&t,"ph fire cast 1.033 progs/awmx_00.spr 9.4 0 aw/magic/destruction_cast.wav"));
    assert(!line(&t,"ph fire cast 1 - 4 0 -"));                           /* repeated phase */
    assert(!line(&t,"ph fire glow 1 - 4 0 -"));                           /* no such phase */
    assert(!line(&t,"ph fire bolt 1 ../x.spr 4 0 -"));                    /* unsafe path */
    assert(!line(&t,"ph fire bolt 0 - 4 0 -"));                           /* no length */
    assert(line(&t,"ph fire bolt 1 progs/awmx_01.spr 6 0 -") && line(&t,"ph fire area 1 - 16 10.5 -"));
    assert(t.fx[0].phase[AW_MAGIC_CAST].present && near(t.fx[0].phase[AW_MAGIC_CAST].length,1.033f) &&
           !strcmp(t.fx[0].phase[AW_MAGIC_CAST].sprite,"progs/awmx_00.spr") && !t.fx[0].phase[AW_MAGIC_AREA].sprite[0] &&
           near(t.fx[0].phase[AW_MAGIC_AREA].radius,10.5f) && !t.fx[0].phase[AW_MAGIC_BOLT].sound[0]);
    /* the failed cast: a sound-only phase */
    assert(line(&t,"ph fire fail 1 - 0 0 aw/magic/spell_failure_destruc.wav"));
    assert(t.fx[0].phase[AW_MAGIC_FAIL].present && !t.fx[0].phase[AW_MAGIC_FAIL].sprite[0] &&
           !strcmp(t.fx[0].phase[AW_MAGIC_FAIL].sound,"aw/magic/spell_failure_destruc.wav") &&
           !strcmp(AW_MagicPhaseName(AW_MAGIC_FAIL),"fail"));
    sprintf(text,"em fire cast 20 9.4 0.536 0 3.75 1 0 0 1 0.5 0 0 0.5 1 1 2%s",ramp);
    assert(line(&t,text));
    sprintf(text,"em fire cast 20 9.4 0.536 0 3.75 1 0 0 1 0.5 0 0 0.5 1 1 2%s 7",ramp);
    assert(!line(&t,text));                                                /* field count */
    sprintf(text,"em fire hit 20 9.4 0.536 0 3.75 1 0 0 1 0.5 0 0 0.5 1 1 2%s",ramp);
    assert(!line(&t,text));                                                /* phase not declared */
    sprintf(text,"em fire cast 20 9.4 0.536 0 3.75 1 0 0 1 0.5 0 0.6 0.5 1 1 2%s",ramp);
    assert(!line(&t,text));                                                /* stop before start */
    {
        aw_magic_emitter_t *m=&t.fx[0].phase[AW_MAGIC_CAST].em[0];
        assert(t.fx[0].phase[AW_MAGIC_CAST].emitters==1 && m->count==20 && near(m->speed,3.75f) && near(m->stop,.5f) &&
               near(m->axis[2],1) && near(m->jitter[2],2) && m->ramp[0][0]==255 && m->ramp[7][2]==30);
    }
    assert(!AW_MagicCheck(&t,why,sizeof(why)));                           /* frost has no cast */
    assert(line(&t,"ph frost cast 1 - 6 0 -") && AW_MagicCheck(&t,why,sizeof(why)));
    assert(AW_MagicFind(&t,"FROST")==1 && AW_MagicFind(&t,"shock")<0);
    assert(AW_MagicPhase("area")==AW_MAGIC_AREA && AW_MagicSchool("restoration")==AW_MAGIC_RESTORATION);
    /* emission over the phase: 20 particles over 0..0.5 s */
    memset(&e,0,sizeof(e));e.count=20;e.start=0;e.stop=.5f;e.life=.5f;
    assert(AW_MagicEmitBetween(&e,-1,0,1)==0 && AW_MagicEmitBetween(&e,-1,.25f,1)==10);
    assert(AW_MagicEmitBetween(&e,.25f,.5f,1)==10 && AW_MagicEmitBetween(&e,.5f,2,1)==0);
    {   /* frame by frame the total is the count */
        int n=0;float s;for(s=0;s<1;s+=.02f)n+=AW_MagicEmitBetween(&e,s>0?s:-1,s+.02f,1);
        assert(n==20);
    }
    e.stop=0;assert(AW_MagicEmitBetween(&e,-1,0,1)==20 && AW_MagicEmitBetween(&e,0,1,1)==0);  /* all at start */
    assert(AW_MagicEmitBetween(&e,-1,0,.5f)==10 && AW_MagicEmitBetween(&e,1,0,1)==0);
    e.stop=.5f;assert(near(AW_MagicTrailRate(&e),40));
    /* directions: the axis within its cone; every direction when wide */
    e.axis[0]=0;e.axis[1]=0;e.axis[2]=1;e.spread=0;
    assert(AW_MagicDirection(&e,side,d) && near(d[2],1));
    e.spread=1;assert(AW_MagicDirection(&e,side,d) && near(d[0],.7071f) && near(d[2],.7071f));
    e.spread=50;assert(AW_MagicDirection(&e,side,d) && near(d[0],1) && !AW_MagicDirection(&e,zero,d));
    e.spread=0;assert(AW_MagicDirection(&e,up,d) && near(d[2],1));
    /* fades, area, growth */
    assert(AW_MagicFadeFrame(0,1)==0 && AW_MagicFadeFrame(.3f,1)==1 && AW_MagicFadeFrame(.99f,1)==3 &&
           AW_MagicFadeFrame(5,1)==3 && AW_MagicFadeFrame(1,0)==0);
    assert(near(AW_MagicAreaScale(0),1) && near(AW_MagicAreaScale(10),20));
    assert(near(AW_MagicGrow(10,1.6f,0,1),10) && near(AW_MagicGrow(10,1.6f,1,1),16) && near(AW_MagicGrow(10,1.6f,9,1),16));
    /* MAGIC-SHELL-EGG-STYLE-67, OpenMW's Animation::addEffect fit on a creature (the original's units) */
    {float s,o;
     AW_MagicCreatureFit(29,28.5f,133,0,&s,&o);assert(near(s,1.0390625f) && near(o,0));          /* human-sized: as is */
     AW_MagicCreatureFit(20,30,40,0,&s,&o);assert(near(s,1) && near(o,-88));                      /* small: never shrunk, sunk */
     AW_MagicCreatureFit(20,30,40,1,&s,&o);assert(near(s,1) && near(o,-4.4f));                    /* flying: a twentieth */
     AW_MagicCreatureFit(100,100,250,0,&s,&o);assert(near(s,1.953125f) && near(o,0));            /* tall: by its height */
     AW_MagicCreatureFit(90,180,140,0,&s,&o);assert(near(s,2.8125f) && near(o,-12));             /* long and low: by its length */
    }
    /* POISON-HIT-VISUAL-69: a landing's hit look is left out only where a look already shows that hit: a cast of the same
     * effect still on its way (its own hit is coming) or landed on the same one, a landing's look of the same effect on
     * the same one; never by a failed cast, another effect or another target */
    assert(AW_MagicHitCovered(AW_MAGIC_LOOK_CAST,4,0,0,4,7));       /* the cast's bolt of the same effect still flies */
    assert(AW_MagicHitCovered(AW_MAGIC_LOOK_CAST,4,1,7,4,7));       /* it landed on the same one */
    assert(!AW_MagicHitCovered(AW_MAGIC_LOOK_CAST,4,1,8,4,7));      /* it landed on someone else */
    assert(!AW_MagicHitCovered(AW_MAGIC_LOOK_CAST,5,0,0,4,7));      /* another effect */
    assert(AW_MagicHitCovered(AW_MAGIC_LOOK_HIT,4,1,7,4,7) && !AW_MagicHitCovered(AW_MAGIC_LOOK_HIT,4,1,8,4,7));
    assert(!AW_MagicHitCovered(AW_MAGIC_LOOK_HIT,4,1,0,4,0));       /* no target: nothing to share */
    assert(!AW_MagicHitCovered(AW_MAGIC_LOOK_FAIL,4,0,0,4,7) && !AW_MagicHitCovered(AW_MAGIC_LOOK_CAST,-1,0,0,-1,7));
    /* the landing's shell: held for the effect's seconds when its record keeps the hit model (ContinuousVfx), the
     * fallback when it has none, at most 120 s; else the passing orb (0) */
    assert(near(AW_MagicHitHold(1,30,8),30) && near(AW_MagicHitHold(1,0,8),8) && near(AW_MagicHitHold(1,600,8),120));
    assert(AW_MagicHitHold(0,30,8)==0 && near(AW_MagicHitHold(1,NAN,8),8) && AW_MagicHitHold(1,0,0)==0);
    /* ENCHANTING-61: the soul trap's look (the masters' static VFX_Soul_Trap, OpenMW 0.53 actors.cpp soulTrap): an entry
     * of no magic effect, found by its number; it needs its hit and no cast; a number past it is refused */
    {static aw_magic_table_t s;char w[64];
     assert(AW_MagicHeader(&s,"AWMG1 250") && AW_MagicSoulTrap(&s)<0 && AW_MagicSoulTrap(NULL)<0);
     assert(line(&s,"fx fire 14 destruction 253 136 66 0") && line(&s,"ph fire cast 1 - 6 0 -"));
     assert(line(&s,"fx soultrap 1000 mysticism 127 127 255 0") && AW_MagicSoulTrap(&s)==1);
     assert(!AW_MagicCheck(&s,w,sizeof(w)));                              /* without its hit */
     assert(line(&s,"ph soultrap hit 1.5 - 20 0 -") && AW_MagicCheck(&s,w,sizeof(w)));   /* no cast needed */
     assert(line(&s,"fx frost 16 destruction 1 1 1 0") && !AW_MagicCheck(&s,w,sizeof(w)));   /* the others still do */
     assert(!line(&s,"fx other 1001 mysticism 1 1 1 0"));}
    /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: an effect's own looping rings (Levitate's three bands of
     * e\magic_hit_Levitate.nif): one rg line, each band's width and its middle above the feet; the frames of each band */
    {static aw_magic_table_t s;char w[64];
     assert(AW_MagicHeader(&s,"AWMG1 250") && line(&s,"fx levitate 10 alteration 198 11 244 32") &&
            line(&s,"ph levitate cast 1 - 6 0 -") && s.fx[0].rings.bands==0);
     assert(!line(&s,"rg nosuch progs/awmr_10.spr 1 13.8 -3.89"));             /* no such effect */
     assert(!line(&s,"rg levitate progs/awmr_10.spr 4 1 0 1 0 1 0 1 0"));     /* at most three bands */
     assert(!line(&s,"rg levitate progs/awmr_10.spr 2 13.8 -3.89"));          /* a band without its numbers */
     assert(!line(&s,"rg levitate progs/awmr_10.spr 1 0 -3.89"));             /* no width */
     assert(!line(&s,"rg levitate ../awmr_10.spr 1 13.8 -3.89") && !line(&s,"rg levitate - 1 13.8 -3.89"));
     assert(line(&s,"rg levitate progs/awmr_10.spr 3 14.3 -3.89 11.7 -1.79 9.26 -0.02") && s.fx[0].rings.bands==3);
     assert(near(s.fx[0].rings.size[0],14.3f) && near(s.fx[0].rings.z[0],-3.89f) && near(s.fx[0].rings.z[2],-.02f));
     assert(!strcmp(s.fx[0].rings.sprite,"progs/awmr_10.spr") && AW_MagicCheck(&s,w,sizeof(w)));
     assert(!line(&s,"rg levitate progs/awmr_10.spr 1 13.8 -3.89"));          /* once per effect */
     /* placed as addEffect places the looping model: at the root, at the actor's scale, a creature's lift too */
     assert(near(AW_MagicRingZ(100,0,1,-3.89f),96.11f) && near(AW_MagicRingZ(100,0,1.1f,-4),95.6f));
     assert(near(AW_MagicRingZ(100,2,2,-4),96) && near(AW_MagicRingZ(100,0,0,-4),96));
     assert(AW_MagicRingFrame(0,0)==0 && AW_MagicRingFrame(1,0)==AW_MAGIC_FADE_FRAMES && AW_MagicRingFrame(2,3)==11);
     assert(AW_MagicRingFrame(5,9)==AW_MAGIC_RINGS*AW_MAGIC_FADE_FRAMES-1 && AW_MagicRingFrame(-1,-1)==0);}
    if(argc>1)read_file(argv[1]);
    printf("magic rules ok\n");
    return 0;
}
