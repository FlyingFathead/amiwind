/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_soundlog_rules.c alone (DBG-SOUND-PLAY-LOG-74): dbg soundlog's words, its filter, who started a sound and its one
 * line (local, the player, the world, an entity by name or without one, a map's fixed loop; within and past its reach,
 * no falloff; the numbers rounded; a short buffer cut, never overrun). */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_soundlog.h"

static int parse(const char *line,int *verb,char *filter,int size){
    static char text[256];char *words[8];int n=0;char *w;
    snprintf(text,sizeof(text),"%s",line);
    for(w=strtok(text," ");w && n<8;w=strtok(NULL," "))words[n++]=w;
    return AW_SoundLogArgs(n,words,verb,filter,size);
}
static void words_checks(void){
    int verb;char f[AW_SL_FILTER];
    assert(parse("",&verb,f,sizeof(f)) && verb==AW_SL_STATUS && !f[0]);
    assert(parse("status",&verb,f,sizeof(f)) && verb==AW_SL_STATUS);
    assert(parse("ON",&verb,f,sizeof(f)) && verb==AW_SL_ON && !f[0]);
    assert(parse("on alchemy",&verb,f,sizeof(f)) && verb==AW_SL_ON && !strcmp(f,"alchemy"));
    assert(parse("Off",&verb,f,sizeof(f)) && verb==AW_SL_OFF);
    /* refused: another word, a word after off or status, three words, a filter too long */
    assert(!parse("loud",&verb,f,sizeof(f)) && !parse("off now",&verb,f,sizeof(f)) &&
           !parse("status all",&verb,f,sizeof(f)) && !parse("on a b",&verb,f,sizeof(f)));
    assert(!parse("on abcdefghijabcdefghijabcdefghijab",&verb,f,sizeof(f)) && verb==AW_SL_STATUS);   /* 32 characters */
    assert(parse("on abcdefghijabcdefghijabcdefghija",&verb,f,sizeof(f)) && strlen(f)==31);
    assert(!AW_SoundLogArgs(1,NULL,&verb,f,sizeof(f)) && !AW_SoundLogArgs(0,NULL,NULL,f,sizeof(f)));
}
static void filter_checks(void){
    assert(AW_SoundLogWanted("fx/item/drink.wav",""));
    assert(AW_SoundLogWanted("fx/item/drink.wav",NULL));
    assert(AW_SoundLogWanted("fx/item/drink.wav","DRINK"));
    assert(AW_SoundLogWanted("Fx/Item/Drink.wav","item/dr"));
    assert(!AW_SoundLogWanted("fx/item/drink.wav","potion"));
    assert(!AW_SoundLogWanted("fx/item/drink.wav","drink.wav2"));
    assert(!AW_SoundLogWanted(NULL,""));
}
static void source_checks(void){
    assert(AW_SoundLogSource(1,1,0,1)==AW_SL_LOCAL);      /* S_LocalSound: the view entity at 0 0 0 */
    assert(AW_SoundLogSource(1,1,0,0)==AW_SL_PLAYER);     /* the player's own, placed */
    assert(AW_SoundLogSource(0,1,0,0)==AW_SL_WORLD);
    assert(AW_SoundLogSource(37,1,0,0)==AW_SL_ENTITY);
    assert(AW_SoundLogSource(37,1,0,1)==AW_SL_ENTITY);
    assert(AW_SoundLogSource(0,1,1,0)==AW_SL_FIXED && AW_SoundLogSource(1,1,1,1)==AW_SL_FIXED);
    assert(AW_SoundLogSource(0,0,0,1)==AW_SL_WORLD);      /* no view entity yet: never local */
}
static void line_checks(void){
    aw_sl_sound_t s;char out[400],small[24];int n;
    memset(&s,0,sizeof(s));
    s.name="fx/item/drink.wav";s.source=AW_SL_LOCAL;s.entnum=1;s.volume=1;s.attenuation=1;
    n=AW_SoundLogLine(&s,out,sizeof(out));
    assert(!strcmp(out,"Sound log: fx/item/drink.wav, local (the interface or the player's own, no place), volume 100%"));
    assert(n==(int)strlen(out));
    s.name="fx/body/footbareleft.wav";s.source=AW_SL_PLAYER;s.origin[0]=-12.4f;s.origin[1]=300.6f;s.origin[2]=24;
    s.distance=0.2f;s.volume=0.5f;
    AW_SoundLogLine(&s,out,sizeof(out));
    assert(!strcmp(out,"Sound log: fx/body/footbareleft.wav, the player (entity 1), at -12 301 24, 0 from the listener "
                       "(within its reach 1000: heard), volume 50%, attenuation 1"));
    s.name="vo/d/m/hlo_dm001.mp3";s.source=AW_SL_ENTITY;s.entnum=37;s.who="Fargoth";s.distance=1200.4f;s.volume=0.8f;
    AW_SoundLogLine(&s,out,sizeof(out));
    assert(!strcmp(out,"Sound log: vo/d/m/hlo_dm001.mp3, entity 37 (Fargoth), at -12 301 24, 1200 from the listener "
                       "(past its reach 1000: not heard), volume 80%, attenuation 1"));
    s.who=NULL;s.attenuation=1.5f;s.distance=666;
    AW_SoundLogLine(&s,out,sizeof(out));
    assert(!strcmp(out,"Sound log: vo/d/m/hlo_dm001.mp3, entity 37, at -12 301 24, 666 from the listener (within its "
                       "reach 667: heard), volume 80%, attenuation 1.5"));
    s.source=AW_SL_WORLD;s.attenuation=0;s.distance=5000;s.name="";
    AW_SoundLogLine(&s,out,sizeof(out));
    assert(!strcmp(out,"Sound log: (no name), the world (entity 0), at -12 301 24, 5000 from the listener (heard "
                       "everywhere: no falloff), volume 80%, attenuation 0"));
    s.source=AW_SL_FIXED;s.name="fx/envrn/watr_wave.wav";s.attenuation=0.25f;s.distance=10;s.volume=-1;
    AW_SoundLogLine(&s,out,sizeof(out));
    assert(!strcmp(out,"Sound log: fx/envrn/watr_wave.wav, a fixed loop, at -12 301 24, 10 from the listener (within "
                       "its reach 4000: heard), volume 0%, attenuation 0.25"));
    /* a short buffer: cut and ended, never overrun; nothing for no buffer */
    n=AW_SoundLogLine(&s,small,sizeof(small));
    assert(n==(int)sizeof(small)-1 && strlen(small)==sizeof(small)-1 && !strncmp(small,"Sound log: fx/envrn/wat",23));
    assert(!AW_SoundLogLine(&s,small,0) && !AW_SoundLogLine(NULL,out,sizeof(out)) && !out[0]);
}
int main(void){
    words_checks();
    filter_checks();
    source_checks();
    line_checks();
    puts("aga_soundlog_test: ok");
    return 0;
}
