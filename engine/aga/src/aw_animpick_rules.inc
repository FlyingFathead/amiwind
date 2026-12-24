/* SPDX-License-Identifier: GPL-2.0-or-later
 * Every humanoid animation group hooked up: the group choice by OpenMW's rules (aw_animpick.h). Pure, host-tested.
 * Included by aw_animkit_rules.c (one unit).
 *
 * Rules read in OpenMW 0.51 (apps/openmw/mwmechanics/character.cpp: refreshMovementAnims, refreshIdleAnims,
 * refreshHitRecoilAnims, refreshJumpAnims, playRandomDeath, updateWeaponState, fallbackShortWeaponGroup,
 * getWeaponAnimation; weapontype.cpp: the short and long groups; aiwander.cpp: getRandomIdle; mwrender/
 * characterpreview.cpp: the inventory picture) and written here independently; no code copied.
 */
#include <string.h>
#include "aw_animpick.h"

/* index weapon + 4 (AW_PW_PICKPROBE .. AW_PW_LAST) */
static const char *const shorts[16]={"1h","hh","spell","","1s","1h","2c","1b","2b","2w","2w","1b","2b","bow","crossbow","1t"};
static const char *const longs[16]={"pickprobe","handtohand","spellcast","","shortbladeonehand","weapononehand",
    "weapontwohand","bluntonehand","blunttwohand","weapontwowide","weapontwowide","bluntonehand","blunttwohand",
    "bowandarrow","crossbow","throwweapon"};
static int known(int w) {return w>=AW_PW_PICKPROBE && w<=AW_PW_LAST;}
static int real(int w) {return w>=0 && w<=AW_PW_LAST;}
/* weapontype.cpp: TwoHanded and Melee (long blade, blunt and axe two-handed, two-wide blunt, spear) */
static int two_handed_melee(int w) {return w==2 || w==4 || w==5 || w==6 || w==8;}
static int ranged(int w) {return w==9 || w==10 || w==11;}
const char *AW_PickShortGroup(int w) {return known(w)?shorts[w+4]:"";}
const char *AW_PickLongGroup(int w) {return known(w)?longs[w+4]:"";}

static void put(char *out,int size,const char *a,const char *b) {
    int n=0;
    while(a && *a && n<size-1)out[n++]=*a++;
    while(b && *b && n<size-1)out[n++]=*b++;
    out[n]=0;
}
static int has(aw_pick_has_t f,void *c,const char *name) {return name[0] && f(c,name);}

/* getWeaponAnimation: the weapon's own group, else the two-handed or one-handed long blade's (isWeaponOrToolType: a
 * lockpick or probe too, PICKPROBE-HELD-MODEL-70) */
static void weapon_group(int w,aw_pick_has_t h,void *c,char *out) {
    put(out,AW_PICK_NAME,AW_PickLongGroup(w),NULL);
    if((real(w) || w==AW_PW_PICKPROBE) && !has(h,c,out))
        put(out,AW_PICK_NAME,two_handed_melee(w)?"weapontwohand":"weapononehand",NULL);
}
/* REGRESSION PLAYER-READY-MOVEMENT-39: broke in v0.0.66-dev4 by ec909e212, 26075634f; fixed in v0.0.71-dev1 (dfcf8aa99); guarded by tests/test_anim_coverage.py::Coverage.test_every_table_group_is_catalogued_and_reached_by_the_rules; a change here must keep that test passing */
/* fallbackShortWeaponGroup: a real weapon's missing stance group -> the long blade's (2c / 1h), else the base group.
 * PLAYER-READY-MOVEMENT-39: *LOWER (NULL: not asked, as refreshIdleAnims) 1 when the group serves the legs only
 * (BlendMask_LowerBody): the base group of a stance that is no weapon or tool (the spell stance, the bare hands), the
 * crossbow's one-handed group, a weapon's base group when even the long blade's is missing */
static void fallback_short(int w,const char *base,aw_pick_has_t h,void *c,char *out,int *lower) {
    if(lower)*lower=0;
    if(!real(w) && w!=AW_PW_PICKPROBE){put(out,AW_PICK_NAME,base,NULL);if(lower)*lower=1;return;}
    put(out,AW_PICK_NAME,base,two_handed_melee(w)?"2c":"1h");
    if(w==10 && lower)*lower=1;               /* the crossbow: the one-handed set on its legs only */
    if(!has(h,c,out)){put(out,AW_PICK_NAME,base,NULL);if(lower)*lower=1;}
}
static int standing(const aw_pick_state_t *s,aw_pick_has_t h,void *c,aw_pick_t *o);
/* PLAYER-READY-MOVEMENT-39: the stance's standing group held on the upper body over a legs-only group: the idle state's
 * group as refreshIdleAnims picks it (idlesneak while sneaking, not in a jump; else idle + the stance's short group,
 * with its fallback) */
static void upper_of(const aw_pick_state_t *s,int jumping,aw_pick_has_t h,void *c,aw_pick_t *o) {
    aw_pick_state_t t=*s;aw_pick_t u;
    t.event=AW_PE_NONE;t.move=AW_PM_NONE;t.run=0;t.idle=0;t.storm=0;t.swim=0;
    if(jumping)t.sneak=0;
    memset(&u,0,sizeof(u));
    if(standing(&t,h,c,&u))put(o->upper,AW_PICK_NAME,u.group,NULL);
}
/* REGRESSION PLAYER-READY-MOVEMENT-39 end */
/* chooseRandomGroup: PREFIX1..PREFIXn (n consecutive groups present), one of them by the roll */
static int random_group(const char *prefix,int roll,aw_pick_has_t h,void *c,char *out) {
    int n=0;char name[AW_PICK_NAME],digit[2]={0,0};
    for(;n<9;n++){digit[0]=(char)('1'+n);put(name,sizeof(name),prefix,digit);if(!has(h,c,name))break;}
    if(!n)return 0;
    digit[0]=(char)('1'+roll%n);put(out,AW_PICK_NAME,prefix,digit);
    return 1;
}
static void keys(aw_pick_t *o,const char *start,const char *stop) {
    put(o->start,AW_PICK_KEY,start,NULL);put(o->stop,AW_PICK_KEY,stop,NULL);
}
/* CREATURE-ATTACK-PICTURE-DAMAGE-APART-69: a creature's own attack group of number ATTACK + 1 (PREFIX "attack" or
 * "swimattack"), the one whose damage the fight's blow takes; 0 when the table lacks it */
static int numbered(const char *prefix,int attack,aw_pick_has_t h,void *c,char *out) {
    char name[AW_PICK_NAME],digit[2]={0,0};
    digit[0]=(char)('1'+(attack>=0 && attack<3?attack:0));put(name,sizeof(name),prefix,digit);
    if(!has(h,c,name))return 0;
    put(out,AW_PICK_NAME,name,NULL);
    return 1;
}

/* REGRESSION PLAYER-READY-MOVEMENT-39: broke in v0.0.66-dev4 by ec909e212, 26075634f; fixed in v0.0.71-dev1 (dfcf8aa99); guarded by tests/test_anim_coverage.py::Coverage.test_every_table_group_is_catalogued_and_reached_by_the_rules; a change here must keep that test passing */
static int movement(const aw_pick_state_t *s,aw_pick_has_t h,void *c,aw_pick_t *o) {
    static const char *const dirs[AW_PM_COUNT]={"","forward","back","left","right","left","right"};
    char name[AW_PICK_NAME],w[AW_PICK_NAME];const char *kind,*sg=AW_PickShortGroup(s->weapon);int swim=s->swim,turning,lower=0;char *p;
    turning=s->move==AW_PM_TURNLEFT || s->move==AW_PM_TURNRIGHT;
    if(turning && s->sneak)return 0;              /* no turning animation while sneaking (character.cpp) */
    if(turning)kind=swim?"swimturn":"turn";
    else kind=swim?(s->run?"swimrun":"swimwalk"):s->sneak?"sneak":s->run?"run":"walk";
    put(name,sizeof(name),kind,dirs[s->move]);
    o->rule="moving or turning: refreshMovementAnims";
    if(swim && !has(h,c,name)){put(name,sizeof(name),kind+4,dirs[s->move]);swim=0;}   /* swimturnleft -> turnleft */
    if(!swim && sg[0]){
        if(s->weapon==AW_PW_SPELL && turning)put(w,sizeof(w),sg,name);      /* spellturnleft */
        else put(w,sizeof(w),name,sg);                                      /* walkforward1h, runleft2c ... */
        if(!has(h,c,w))fallback_short(s->weapon,name,h,c,w,&lower);
        put(name,sizeof(name),w,NULL);
        o->rule="moving or turning with the stance drawn: refreshMovementAnims + weapon short group";
    }
    if(!has(h,c,name)){
        if((p=strstr(name,"run"))!=NULL){char tail[AW_PICK_NAME];put(tail,sizeof(tail),p+3,NULL);*p=0;put(w,sizeof(w),name,"walk");put(name,sizeof(name),w,tail);}
        if(!has(h,c,name))return 0;
    }
    put(o->group,AW_PICK_NAME,name,NULL);keys(o,"start","stop");o->loop=1;
    /* PLAYER-READY-MOVEMENT-39: a moving group plays its lead-in once and then goes round its loop keys (Animation::play,
     * handleTextKey); a group without them goes round whole (the clock's caller: AW_PickLoopStep) */
    put(o->loop_start,AW_PICK_KEY,"loop start",NULL);put(o->loop_stop,AW_PICK_KEY,"loop stop",NULL);
    if(lower){upper_of(s,0,h,c,o);o->rule="moving or turning, the stance's group on the legs only: refreshMovementAnims + fallbackShortWeaponGroup";}
    return 1;
}

static int standing(const aw_pick_state_t *s,aw_pick_has_t h,void *c,aw_pick_t *o) {
    char name[AW_PICK_NAME],w[AW_PICK_NAME];const char *sg=AW_PickShortGroup(s->weapon);
    o->loop=1;keys(o,"start","stop");
    if(s->idle>=2 && s->idle<=9 && s->weapon==AW_PW_NONE && !s->swim && !s->sneak){
        char digit[2]={(char)('0'+s->idle),0};
        put(name,sizeof(name),"idle",digit);
        if(has(h,c,name)){put(o->group,AW_PICK_NAME,name,NULL);o->rule="wander idle: aiwander.cpp getRandomIdle";return 1;}
    }
    if(s->storm && s->weapon==AW_PW_NONE && !s->swim && has(h,c,"idlestorm")){
        put(o->group,AW_PICK_NAME,"idlestorm",NULL);put(o->loop_start,AW_PICK_KEY,"loop start",NULL);
        put(o->loop_stop,AW_PICK_KEY,"loop stop",NULL);o->rule="standing in a storm: updateIdleStormState";
        return 1;
    }
    put(name,sizeof(name),s->swim?"idleswim":s->sneak?"idlesneak":"idle",NULL);
    o->rule=s->swim?"standing in water: refreshIdleAnims":s->sneak?"standing, sneaking: refreshIdleAnims":"standing: refreshIdleAnims";
    if((s->swim || s->sneak) && !has(h,c,name))put(name,sizeof(name),"idle",NULL);
    if(!strcmp(name,"idle") && sg[0]){
        put(w,sizeof(w),"idle",sg);
        if(!has(h,c,w))fallback_short(s->weapon,"idle",h,c,w,NULL);
        put(name,sizeof(name),w,NULL);
        o->rule="standing with the stance drawn: refreshIdleAnims + weapon short group";
    }
    if(!has(h,c,name))return 0;
    put(o->group,AW_PICK_NAME,name,NULL);
    return 1;
}

int AW_AnimPick(const aw_pick_state_t *s,aw_pick_has_t h,void *c,aw_pick_t *o) {
    static const char *const attacks[3]={"chop","slash","thrust"},*const follows[3]={"small","medium","large"},
        *const ranges[3]={"self","touch","target"};
    char a[AW_PICK_KEY],b[AW_PICK_KEY];int w=known(s->weapon)?s->weapon:AW_PW_NONE;
    memset(o,0,sizeof(*o));o->rule="";
    switch(s->event){
    case AW_PE_NONE:
        return s->move!=AW_PM_NONE && s->move<AW_PM_COUNT && movement(s,h,c,o)?1:standing(s,h,c,o);
    case AW_PE_HIT:
        o->rule="hit recovery, a random one: refreshHitRecoilAnims";
        if(!(s->swim && random_group("swimhit",s->roll,h,c,o->group)) && !random_group("hit",s->roll,h,c,o->group))return 0;
        break;
    case AW_PE_KNOCKDOWN:
        o->rule="knocked down: refreshHitRecoilAnims";
        put(o->group,AW_PICK_NAME,s->swim?"swimknockdown":"knockdown",NULL);
        break;
    case AW_PE_KNOCKOUT:
        o->rule="knocked out, looped while out: refreshHitRecoilAnims";
        put(o->group,AW_PICK_NAME,s->swim?"swimknockout":"knockout",NULL);
        put(o->loop_start,AW_PICK_KEY,"loop start",NULL);put(o->loop_stop,AW_PICK_KEY,"loop stop",NULL);
        break;
    case AW_PE_BLOCK:
        o->rule="block: refreshHitRecoilAnims";
        put(o->group,AW_PICK_NAME,"shield",NULL);keys(o,"block start","block stop");
        return has(h,c,o->group);
    case AW_PE_DEATH:
        o->rule="death: playRandomDeath / hitStateToDeathState";
        if(s->knocked==1)put(o->group,AW_PICK_NAME,s->swim?"swimdeathknockdown":"deathknockdown",NULL);
        else if(s->knocked==2)put(o->group,AW_PICK_NAME,s->swim?"swimdeathknockout":"deathknockout",NULL);
        else if(s->swim)put(o->group,AW_PICK_NAME,"swimdeath",NULL);
        if(!has(h,c,o->group) && !random_group("death",s->roll,h,c,o->group))return 0;
        break;
    case AW_PE_ATTACK:
        if(w==AW_PW_SPELL){aw_pick_state_t t=*s;t.event=AW_PE_CAST;return AW_AnimPick(&t,h,c,o);}
        if(w==AW_PW_PICKPROBE){aw_pick_state_t t=*s;t.event=AW_PE_USE;return AW_AnimPick(&t,h,c,o);}
        if(w==AW_PW_NONE)w=AW_PW_HANDTOHAND;      /* drawn with nothing in the hand: hand-to-hand */
        weapon_group(w,h,c,o->group);
        if(!has(h,c,o->group) && (numbered("attack",s->attack,h,c,o->group) || random_group("attack",s->roll,h,c,o->group) ||
                                  (s->swim && random_group("swimattack",s->roll,h,c,o->group)))){
            /* a creature's own attacks (CREATURE-COMBAT-ANIM-GROUPS-54): attack1..N, swimattackN in water, start to stop
             * (rule from OpenMW 0.51 mwmechanics/character.cpp chooseRandomAttackAnimation). CREATURE-ATTACK-PICTURE-
             * DAMAGE-APART-69: the group is the one of the fight's attack type (attack1 chop, attack2 slash, attack3
             * thrust), which the fight rolls among the groups the table has (aw_animkit.c AW_AnimKitOwnAttacks), so the
             * attack shown is the one whose damage lands, at its "hit" key (OpenMW 0.53 character.cpp 894-907 and
             * handleTextKey 1083-1146: the group rolled, the damage type by its number, the blow at its hit key or its
             * start; read, not copied); the random one only when the table lacks that number. It was rolled here apart
             * from the damage: a creature with two attack groups still dealt its third attack's damage. */
            if(s->swim){char t[AW_PICK_NAME];
                if(numbered("swimattack",s->attack,h,c,t) || random_group("swimattack",s->roll,h,c,t))put(o->group,AW_PICK_NAME,t,NULL);}
            keys(o,"start","stop");put(o->hit,AW_PICK_KEY,"hit",NULL);
            o->rule="creature attack, the fight's: chooseRandomAttackAnimation";
            return 1;
        }
        /* ACTOR-ATTACK-ONE-CLOCK-69: the key the blow lands on (a shot leaves on), for the fight's clock */
        if(ranged(w)){keys(o,"shoot start","shoot follow stop");put(o->hit,AW_PICK_KEY,"shoot release",NULL);
                      o->rule="attack, shoot: updateWeaponState";}
        else{
            put(a,sizeof(a),attacks[s->attack%3]," start");
            put(b,sizeof(b),attacks[s->attack%3]," ");put(b,sizeof(b),b,follows[s->follow%3]);put(b,sizeof(b),b," follow stop");
            keys(o,a,b);put(o->hit,AW_PICK_KEY,attacks[s->attack%3]," hit");
            o->rule="attack, chop/slash/thrust: updateWeaponState";
        }
        return has(h,c,o->group);
    case AW_PE_CAST:
        o->rule="casting, the first effect's range: updateWeaponState";
        put(o->group,AW_PICK_NAME,"spellcast",NULL);
        put(a,sizeof(a),ranges[s->range%3]," start");put(b,sizeof(b),ranges[s->range%3]," stop");keys(o,a,b);
        return has(h,c,o->group);
    case AW_PE_EQUIP:case AW_PE_UNEQUIP:
        if(w==AW_PW_NONE)return 0;
        o->rule=s->event==AW_PE_EQUIP?"drawing: updateWeaponState equip start":"putting away: updateWeaponState unequip start";
        /* PICKPROBE-HELD-MODEL-70: a lockpick or probe draws and puts away by its own group's keys, as every weapon type
         * (updateWeaponState plays getWeaponAnimation's group); the one-handed long blade's when the table lacks it */
        weapon_group(w,h,c,o->group);
        if(s->event==AW_PE_EQUIP)keys(o,"equip start","equip stop");else keys(o,"unequip start","unequip stop");
        return has(h,c,o->group);
    case AW_PE_JUMP:{
        const char *sg=AW_PickShortGroup(w);int lower=0;
        o->rule="jump: refreshJumpAnims";
        put(o->group,AW_PICK_NAME,"jump",sg);
        if(sg[0] && !has(h,c,o->group))fallback_short(w,"jump",h,c,o->group,&lower);
        put(o->loop_start,AW_PICK_KEY,"loop start",NULL);put(o->loop_stop,AW_PICK_KEY,"loop stop",NULL);
        /* PLAYER-READY-MOVEMENT-39: the spell stance's and the crossbow's jump on the legs, the stance on the upper body */
        if(lower){upper_of(s,1,h,c,o);o->rule="jump, the stance's group on the legs only: refreshJumpAnims + fallbackShortWeaponGroup";}
        break;}
    case AW_PE_USE:
        o->rule="a lockpick or probe used: updateWeaponState";
        put(o->group,AW_PICK_NAME,"pickprobe",NULL);
        break;
    case AW_PE_INVENTORY:
        o->rule="the inventory picture: characterpreview.cpp";
        put(o->group,AW_PICK_NAME,"inventoryhandtohand",NULL);
        if(real(w)){
            put(a,sizeof(a),"inventory",AW_PickLongGroup(w));
            if(has(h,c,a))put(o->group,AW_PICK_NAME,a,NULL);
            else put(o->group,AW_PICK_NAME,two_handed_melee(w)?"inventoryweapontwohand":"inventoryweapononehand",NULL);
        }
        break;
    default:
        return 0;
    }
    if(!o->start[0])keys(o,"start","stop");
    return has(h,c,o->group);
}
/* REGRESSION PLAYER-READY-MOVEMENT-39 end */

/* ACTOR-ATTACK-ONE-CLOCK-69 (aw_animpick.h): the span's own time at the table's rate over the weapon's speed, and the
 * hit key's share of it. Rule from OpenMW 0.53 mwmechanics/character.cpp (read, not copied): the weapon group's
 * sections play at their own key times scaled by the weapon's speed (playBlendedAnimation with weapSpeed, 1716-1717,
 * 1785-1786, 1805-1806), the blow is dealt at the group's "<type> hit" key (1083-1109), a shot leaves at "shoot
 * release" (1150-1157). */
int AW_PickAttackClock(int from,int hit,int to,float rate,float speed,float *seconds,float *hit_fraction) {
    if(from<0 || hit<from || to<hit || to<=from || !(rate>0) || !(speed>0))return 0;
    *seconds=(float)(to-from)/rate/speed;
    *hit_fraction=(float)(hit-from)/(float)(to-from);
    return 1;
}
/* ACTOR-SWING-STRENGTH-NOT-SHOWN-69 (aw_animpick.h): the swing's three sections by its strength. Rule from OpenMW 0.53
 * mwmechanics/character.cpp (read, not copied): the wind-up plays "<type> start" to "max attack" and a fighter lets go when
 * calculateWindUp ((time - min attack) / (max attack - min attack), 1230-1243) reaches its strength (aicombat.cpp
 * updateAttack 706-715); the release plays "max attack" to "hit" from startPoint 1 - strength, times (min hit - max
 * attack) / (hit - max attack) when min hit lies between them (1772-1786); the follow-through is the strength's small,
 * medium or large section (1794-1810). */
int AW_PickFollow(float strength) {
    return strength<.33f?AW_PF_SMALL:strength<.66f?AW_PF_MEDIUM:AW_PF_LARGE;
}
int AW_PickSwingPlan(const int k[7],float strength,float plan[6]) {
    float skip;
    if(!(strength>=0))strength=0;
    if(strength>1)strength=1;
    if(k[0]<0 || k[1]<k[0] || k[2]<k[1] || k[4]<k[2] || k[5]<0 || k[6]<k[5])return 0;
    skip=1-strength;
    plan[0]=(float)k[0];plan[1]=(float)k[1]+strength*(float)(k[2]-k[1]);
    plan[2]=(float)k[2]+skip*(float)(k[3]>=k[2] && k[3]<k[4]?k[3]-k[2]:k[4]-k[2]);plan[3]=(float)k[4];
    plan[4]=(float)k[5];plan[5]=(float)k[6];
    return 1;
}
int AW_PickSwingClock(const float p[6],float rate,float speed,float *seconds,float *hit_fraction) {
    float total=(p[1]-p[0])+(p[3]-p[2])+(p[5]-p[4]);
    if(!(total>0) || !(rate>0) || !(speed>0))return 0;
    *seconds=total/rate/speed;
    *hit_fraction=((p[1]-p[0])+(p[3]-p[2]))/total;
    return 1;
}
float AW_PickSwingFrame(const float p[6],float progress) {
    float a=p[1]-p[0],b=p[3]-p[2],c=p[5]-p[4],t;
    if(!(progress>0))progress=0;
    if(progress>1)progress=1;
    t=progress*(a+b+c);
    if(t<a)return p[0]+t;
    if(t<=a+b+1e-4f || !(c>0))return p[2]+(t-a<b?t-a:b);   /* the blow's moment (a rounding over) shows the hit frame */
    return p[4]+(t-a-b<c?t-a-b:c);
}

int AW_PickPlayerState(int weapon,int hand,int goal,int move,int run,int attack,int air,int swim,aw_pick_state_t *out) {
    memset(out,0,sizeof(*out));out->weapon=AW_PW_NONE;
    /* PLAYER-CASTING-59: the spell stance (magic ready) is a stance as a drawn weapon: idlespell, spellcast equip /
     * unequip, and the attack is the cast (AW_PE_ATTACK -> AW_PE_CAST by out->range, set by the caller) */
    /* PLAYER-PUNCH-THIRDPERSON-39 / TP-DRAW-WEAPON-LAGS-67: so are the bare hands (AW_PW_HANDTOHAND, given by the caller
     * while the fists rise, strike or lower): the handtohand group's equip, attack by type and unequip (OpenMW 0.51
     * character.cpp updateWeaponState plays the hand-to-hand weapon type's group as any weapon's, read not copied) */
    /* PICKPROBE-HELD-MODEL-70 (v0.0.73): so is a lockpick or probe (AW_PW_PICKPROBE): its short group's stance (idle1h),
     * the draw and the put-away of the one-handed long blade's group, its use the pickprobe group (AW_PE_USE) */
    if(!(real(weapon) || weapon==AW_PW_SPELL || weapon==AW_PW_HANDTOHAND || weapon==AW_PW_PICKPROBE) || swim)return 0;
    out->weapon=(signed char)weapon;
    if(hand==1)out->event=AW_PE_EQUIP;
    else if(hand==4)out->event=AW_PE_UNEQUIP;
    else if(goal!=1 || (hand!=2 && hand!=3))return 0;      /* put away (or never drawn): no stance */
    else if(hand==3){
        out->event=AW_PE_ATTACK;out->attack=(unsigned char)(attack>=AW_PA_CHOP && attack<=AW_PA_THRUST?attack:AW_PA_CHOP);
        out->follow=AW_PF_LARGE;
    }else if(air)out->event=AW_PE_JUMP;
    else{out->move=(unsigned char)(move>=AW_PM_NONE && move<AW_PM_COUNT?move:AW_PM_NONE);out->run=(unsigned char)(run!=0);}
    return 1;
}

/* REGRESSION PLAYER-READY-MOVEMENT-39: broke in v0.0.66-dev4 by ec909e212, 26075634f; fixed in v0.0.71-dev1 (dfcf8aa99); guarded by tests/test_anim_coverage.py::Coverage.test_every_table_group_is_catalogued_and_reached_by_the_rules; a change here must keep that test passing */
int AW_PickPlayerBody(const aw_pick_player_t *in,aw_pick_state_t *out) {
    int drawn=in->goal==1 && (in->hand==2 || in->hand==3),turning=in->turn==AW_PM_TURNLEFT || in->turn==AW_PM_TURNRIGHT;
    /* PLAYER-READY-MOVEMENT-39: the hands up (rising, ready, striking, lowering) with nothing in them: the hand-to-hand
     * stance (the caller says so too) */
    int weapon=in->weapon==AW_PW_NONE && (in->hand==1 || in->hand==3 || in->hand==4 || drawn)?AW_PW_HANDTOHAND:in->weapon;
    if(in->react==AW_PE_HIT || in->react==AW_PE_KNOCKDOWN || in->react==AW_PE_KNOCKOUT){
        /* a hit, a knockdown or a knockout plays over every stance (the upper body's is cancelled) */
        memset(out,0,sizeof(*out));
        out->weapon=(signed char)((real(in->weapon) || in->weapon==AW_PW_SPELL || in->weapon==AW_PW_PICKPROBE) && drawn?
                                  in->weapon:AW_PW_NONE);
        out->event=(unsigned char)in->react;out->swim=(unsigned char)(in->swim!=0);out->roll=(unsigned char)in->roll;
        return 1;
    }
    if(AW_PickPlayerState(weapon,in->hand,in->goal,in->move,in->run,in->attack,in->air,in->swim,out)){
        if(out->event==AW_PE_NONE){
            out->sneak=(unsigned char)(in->sneak!=0);
            if(out->sneak)out->run=0;
            if(out->move==AW_PM_NONE && turning && !out->sneak)out->move=(unsigned char)in->turn;
        }
        return 1;
    }
    /* PLAYER-READY-MOVEMENT-39: every other state through the same mapping (aw_animpick.h): nothing drawn, the fists up
     * (the caller's AW_PW_HANDTOHAND), swimming. Before, only the sneak and the turn on the spot came here and the rest
     * kept the body's own layout, whose groups face forward only. A draw, swing or put-away in water keeps the swim. */
    memset(out,0,sizeof(*out));
    out->swim=(unsigned char)(in->swim!=0);
    out->weapon=(signed char)(!drawn?AW_PW_NONE:real(in->weapon) || in->weapon==AW_PW_SPELL ||
                              in->weapon==AW_PW_PICKPROBE?in->weapon:AW_PW_HANDTOHAND);
    if(in->air && !in->swim){out->event=AW_PE_JUMP;return 1;}
    out->sneak=(unsigned char)(in->sneak!=0 && !in->swim);
    out->run=(unsigned char)(in->run!=0 && !out->sneak);
    if(in->move>AW_PM_NONE && in->move<=AW_PM_RIGHT)out->move=(unsigned char)in->move;
    else if(turning && in->move==AW_PM_NONE && !out->sneak)out->move=(unsigned char)in->turn;
    return 1;
}

/* PLAYER-READY-MOVEMENT-39 (aw_animpick.h): a weapon's draw, put-away or swing over the legs' own group */
int AW_PickPlayerLegs(const aw_pick_player_t *in,const aw_pick_state_t *s,aw_pick_state_t *legs) {
    int turning=in->turn==AW_PM_TURNLEFT || in->turn==AW_PM_TURNRIGHT,moving=in->move>AW_PM_NONE && in->move<=AW_PM_RIGHT;
    if(s->event!=AW_PE_EQUIP && s->event!=AW_PE_UNEQUIP && s->event!=AW_PE_ATTACK)return 0;
    if(in->swim || !(moving || (turning && !in->sneak) || in->sneak || in->air))return 0;   /* standing: the whole body */
    memset(legs,0,sizeof(*legs));
    legs->weapon=s->weapon;
    if(in->air){legs->event=AW_PE_JUMP;return 1;}
    legs->sneak=(unsigned char)(in->sneak!=0);
    legs->run=(unsigned char)(in->run!=0 && !legs->sneak);
    legs->move=(unsigned char)(moving?in->move:legs->sneak?AW_PM_NONE:in->turn);
    return 1;
}

/* PLAYER-READY-MOVEMENT-39 (aw_animpick.h): the clock of a group played round, one per group name */
int AW_PickLoopStep(aw_pick_clock_t *c,const char *group,int from,int lfrom,int lto,int to,float fps,float dt) {
    int f,span;
    if(strncmp(c->group,group,AW_PICK_NAME)){put(c->group,AW_PICK_NAME,group,NULL);c->t=0;c->inner=0;}
    if(!(fps>0))fps=8;
    if(dt>0)c->t+=dt;
    if(to<from)to=from;
    /* no loop keys: the whole group round, its "stop" the pose of its "start" again (as the layout's loops, npc_anim.py
     * table_groups) */
    if(!(lfrom>=from && lto>lfrom && lto<=to)){lfrom=from;lto=to;}
    if(lto<=lfrom)return from;                    /* one frame */
    if(!c->inner){
        f=(int)(c->t*fps);                        /* the first round: "start" to "loop stop" */
        if(from+f<lto)return from+f;
        c->t-=(float)(lto-from)/fps;c->inner=1;
    }
    span=lto-lfrom;                               /* then "loop start" .. the frame before "loop stop" (its pose again) */
    while(c->t*fps>=(float)span)c->t-=(float)span/fps;
    if(c->t<0)c->t=0;
    f=(int)(c->t*fps);
    return lfrom+(f<span?f:span-1);
}

/* PLAYER-READY-MOVEMENT-39 (aw_animpick.h): the takeoff or the landing of a jump group */
int AW_PickJumpFrame(int from,int lfrom,int lstop,int to,int landing,float progress) {
    if(!(progress>0))progress=0;
    if(progress>1)progress=1;
    if(lfrom<from || lfrom>to)lfrom=from;
    if(lstop<lfrom || lstop>to)lstop=lfrom;
    if(landing)return lstop+(int)(progress*(float)(to-lstop)+.5f);
    return from+(int)(progress*(float)(lfrom-from)+.5f);
}
/* REGRESSION PLAYER-READY-MOVEMENT-39 end */

/* PLAYER-SNEAK-NOT-HELD-69 (aw_animpick.h): the sneak gait at the speed over the sneak animation's own */
float AW_PickSneakRate(float speed) {
    float r=speed/AW_PICK_SNEAK_SPEED;
    if(!(r>.25f))r=.25f;
    if(r>10)r=10;
    return r;
}

int AW_PickWanderIdle(const unsigned char chances[8],int multiplier100,int roll_gate,const unsigned char rolls[8]) {
    int i,best=0,pick=0;
    if(roll_gate>multiplier100)return 0;
    /* one roll per idle; the highest roll at or under its own chance wins */
    for(i=0;i<8;i++)if(rolls[i]<=chances[i] && rolls[i]>best){best=rolls[i];pick=2+i;}
    return pick;
}

/* ANIM-ALL-CHARACTERS-57 (aw_animpick.h): every animation mode of the original, one state each, in a fixed order. The
 * states are the ones the rules above answer (OpenMW 0.53 mwmechanics/character.cpp refreshIdleAnims,
 * refreshMovementAnims, refreshJumpAnims, refreshHitRecoilAnims, playRandomDeath, chooseRandomAttackAnimation,
 * updateWeaponState; aiwander.cpp getRandomIdle; mwrender/characterpreview.cpp; read, not copied); the groups are the
 * base game's humanoid file's and, for a creature, the names those functions ask a creature's files for. Built from
 * short parts (no name table: the engine keeps no 1 KiB table, tests/test_resident_registry.py); config/anim-modes.json
 * is the same list as data (tests/test_anim_modes.py holds the two equal). */
static const char *const family_names[AW_PFAM_COUNT]={"idle","move","sneak","turn","swim","jump","draw","attack","cast",
    "hit","knock","death","block","use","inventory","carry"};
const char *AW_PickFamilyName(int f) {return f>=0 && f<AW_PFAM_COUNT?family_names[f]:"";}
typedef struct {aw_pick_visit_t visit;void *context;int count;aw_pick_mode_t m;} pick_modes_t;
static aw_pick_state_t *mode_new(pick_modes_t *v,int family,int flags,const char *a,const char *b,const char *variant) {
    memset(&v->m.state,0,sizeof(v->m.state));v->m.state.weapon=AW_PW_NONE;
    v->m.family=(unsigned char)family;v->m.flags=(unsigned char)flags;v->m.variant=variant?variant:"";
    put(v->m.group,AW_PICK_NAME,a,b);
    return &v->m.state;
}
static void mode_out(pick_modes_t *v) {v->count++;if(v->visit)v->visit(&v->m,v->context);}
static const char *const mode_dirs[4]={"forward","back","left","right"};
static const char *const mode_ranges[3]={"self","touch","target"};
/* the numbered groups PREFIX1..PREFIXN (a hit, a death: the roll that picks number I of a full set) */
static void mode_numbered(pick_modes_t *v,int family,int fp_upto,const char *prefix,int n,int event,int swim) {
    int i;char digit[2]={0,0};aw_pick_state_t *s;
    for(i=1;i<=n;i++){
        digit[0]=(char)('0'+i);
        s=mode_new(v,family,i<=fp_upto?AW_PMF_FP:0,prefix,digit,NULL);
        s->event=(unsigned char)event;s->roll=(unsigned char)(i-1);s->swim=(unsigned char)swim;mode_out(v);
    }
}
/* the moving and turning groups of one stance: walk, run, sneak each way, the two turns (SWIM: in water) */
static void mode_moves(pick_modes_t *v,int weapon,int flags,int swim) {
    static const char *const gaits[3]={"walk","run","sneak"};
    const char *sg=AW_PickShortGroup(weapon);char name[AW_PICK_NAME];int j,k;aw_pick_state_t *s;
    for(k=0;k<(swim?2:3);k++)for(j=0;j<4;j++){
        put(name,sizeof(name),swim?(k?"swimrun":"swimwalk"):gaits[k],mode_dirs[j]);
        s=mode_new(v,swim?AW_PFAM_SWIM:k==2?AW_PFAM_SNEAK:AW_PFAM_MOVE,flags,name,sg,NULL);
        s->weapon=(signed char)weapon;s->move=(unsigned char)(AW_PM_FORWARD+j);s->run=(unsigned char)(k==1);
        s->sneak=(unsigned char)(!swim && k==2);s->swim=(unsigned char)swim;mode_out(v);
    }
    for(j=0;j<2;j++){
        s=mode_new(v,swim?AW_PFAM_SWIM:AW_PFAM_TURN,flags,swim?(j?"swimturnright":"swimturnleft"):(j?"turnright":"turnleft"),sg,NULL);
        s->weapon=(signed char)weapon;s->move=(unsigned char)(AW_PM_TURNLEFT+j);s->swim=(unsigned char)swim;mode_out(v);
    }
}
/* the knockdowns and knockouts, on land and in water, and the deaths: random, after a knockdown or knockout, in water */
static void mode_falls(pick_modes_t *v) {
    static const char *const deaths[5]={"deathknockdown","deathknockout","swimdeath","swimdeathknockdown","swimdeathknockout"};
    int j;aw_pick_state_t *s;
    for(j=0;j<4;j++){
        s=mode_new(v,AW_PFAM_KNOCK,v->m.kind==AW_PK_HUMANOID?AW_PMF_FP:0,j&2?"swimknock":"knock",j&1?"out":"down",NULL);
        s->event=(unsigned char)(j&1?AW_PE_KNOCKOUT:AW_PE_KNOCKDOWN);s->swim=(unsigned char)(j>>1);mode_out(v);
    }
    mode_numbered(v,AW_PFAM_DEATH,0,"death",5,AW_PE_DEATH,0);
    for(j=0;j<5;j++){
        s=mode_new(v,AW_PFAM_DEATH,0,deaths[j],NULL,NULL);s->event=AW_PE_DEATH;
        s->swim=(unsigned char)(j>=2);s->knocked=(unsigned char)(j==0 || j==3?1:j==1 || j==4?2:0);mode_out(v);
    }
}
static void mode_casts(pick_modes_t *v,int flags) {
    int j;aw_pick_state_t *s;
    for(j=0;j<3;j++){
        s=mode_new(v,AW_PFAM_CAST,flags,"spellcast",NULL,mode_ranges[j]);s->weapon=AW_PW_SPELL;s->event=AW_PE_CAST;
        s->range=(unsigned char)j;mode_out(v);
    }
}
static void humanoid_modes(pick_modes_t *v) {
    /* the five stances with their own moving groups ("", hh, 1h, 2c, 2w); the weapons with their own groups (hand to
     * hand, long blade one- and two-handed, spear: weapontwowide, bow, crossbow, thrown); the inventory pictures */
    static const signed char stances[5]={AW_PW_NONE,AW_PW_HANDTOHAND,1,2,6},weapons[7]={AW_PW_HANDTOHAND,1,2,6,9,10,11};
    static const char *const melee[3]={"chop","slash","thrust"};
    aw_pick_state_t *s;int i,j;char digit[2]={0,0};
    for(i=0;i<5;i++){
        s=mode_new(v,AW_PFAM_IDLE,AW_PMF_FP,"idle",AW_PickShortGroup(stances[i]),NULL);s->weapon=stances[i];mode_out(v);
        mode_moves(v,stances[i],AW_PMF_FP,0);
        s=mode_new(v,AW_PFAM_JUMP,AW_PMF_FP,"jump",AW_PickShortGroup(stances[i]),NULL);s->weapon=stances[i];
        s->event=AW_PE_JUMP;mode_out(v);
    }
    for(i=2;i<=9;i++){digit[0]=(char)('0'+i);s=mode_new(v,AW_PFAM_IDLE,0,"idle",digit,NULL);s->idle=(unsigned char)i;mode_out(v);}
    s=mode_new(v,AW_PFAM_SNEAK,0,"idlesneak",NULL,NULL);s->sneak=1;mode_out(v);
    s=mode_new(v,AW_PFAM_SWIM,0,"idleswim",NULL,NULL);s->swim=1;mode_out(v);
    s=mode_new(v,AW_PFAM_IDLE,AW_PMF_FP,"idlestorm",NULL,NULL);s->storm=1;mode_out(v);
    s=mode_new(v,AW_PFAM_IDLE,AW_PMF_FP,"idlespell",NULL,NULL);s->weapon=AW_PW_SPELL;mode_out(v);
    s=mode_new(v,AW_PFAM_IDLE,AW_PMF_FP,"idlecrossbow",NULL,NULL);s->weapon=10;mode_out(v);
    for(j=0;j<2;j++){
        s=mode_new(v,AW_PFAM_TURN,AW_PMF_FP,j?"spellturnright":"spellturnleft",NULL,NULL);s->weapon=AW_PW_SPELL;
        s->move=(unsigned char)(AW_PM_TURNLEFT+j);mode_out(v);
    }
    mode_moves(v,AW_PW_NONE,0,1);
    for(i=0;i<7;i++){
        for(j=0;j<2;j++){
            s=mode_new(v,AW_PFAM_DRAW,AW_PMF_FP,AW_PickLongGroup(weapons[i]),NULL,j?"unequip":"equip");s->weapon=weapons[i];
            s->event=(unsigned char)(j?AW_PE_UNEQUIP:AW_PE_EQUIP);mode_out(v);
        }
        for(j=0;j<(i>=4?1:3);j++){
            s=mode_new(v,AW_PFAM_ATTACK,AW_PMF_FP,AW_PickLongGroup(weapons[i]),NULL,i>=4?"shoot":melee[j]);
            s->weapon=weapons[i];s->event=AW_PE_ATTACK;s->attack=(unsigned char)j;mode_out(v);
        }
    }
    for(j=0;j<2;j++){
        s=mode_new(v,AW_PFAM_DRAW,AW_PMF_FP,"spellcast",NULL,j?"unequip":"equip");s->weapon=AW_PW_SPELL;
        s->event=(unsigned char)(j?AW_PE_UNEQUIP:AW_PE_EQUIP);mode_out(v);
    }
    mode_casts(v,AW_PMF_FP);
    s=mode_new(v,AW_PFAM_USE,AW_PMF_FP,"pickprobe",NULL,NULL);s->weapon=AW_PW_PICKPROBE;s->event=AW_PE_USE;mode_out(v);
    s=mode_new(v,AW_PFAM_BLOCK,AW_PMF_FP,"shield",NULL,"block");s->event=AW_PE_BLOCK;mode_out(v);
    mode_new(v,AW_PFAM_CARRY,AW_PMF_FP|AW_PMF_NAMED,"torch",NULL,NULL);mode_out(v);
    mode_numbered(v,AW_PFAM_HIT,3,"hit",5,AW_PE_HIT,0);
    mode_falls(v);
    for(i=0;i<4;i++){
        s=mode_new(v,AW_PFAM_INVENTORY,0,"inventory",AW_PickLongGroup(weapons[i]),NULL);s->weapon=weapons[i];
        s->event=AW_PE_INVENTORY;mode_out(v);
    }
}
static void creature_modes(pick_modes_t *v) {
    aw_pick_state_t *s;int i,j;char digit[2]={0,0};
    s=mode_new(v,AW_PFAM_IDLE,0,"idle",NULL,NULL);mode_out(v);
    for(i=2;i<=9;i++){digit[0]=(char)('0'+i);s=mode_new(v,AW_PFAM_IDLE,0,"idle",digit,NULL);s->idle=(unsigned char)i;mode_out(v);}
    s=mode_new(v,AW_PFAM_SWIM,0,"idleswim",NULL,NULL);s->swim=1;mode_out(v);
    /* walk and run each way and the turns (a creature has no sneak gaits: OpenMW plays its walk), then in water */
    for(j=0;j<8;j++){
        s=mode_new(v,AW_PFAM_MOVE,0,j<4?"walk":"run",mode_dirs[j&3],NULL);s->move=(unsigned char)(AW_PM_FORWARD+(j&3));
        s->run=(unsigned char)(j>=4);mode_out(v);
    }
    for(j=0;j<2;j++){s=mode_new(v,AW_PFAM_TURN,0,j?"turnright":"turnleft",NULL,NULL);s->move=(unsigned char)(AW_PM_TURNLEFT+j);mode_out(v);}
    mode_moves(v,AW_PW_NONE,0,1);
    for(j=0;j<6;j++){
        digit[0]=(char)('1'+j%3);
        s=mode_new(v,AW_PFAM_ATTACK,0,j<3?"attack":"swimattack",digit,NULL);s->event=AW_PE_ATTACK;
        s->attack=(unsigned char)(j%3);s->swim=(unsigned char)(j>=3);mode_out(v);
    }
    mode_casts(v,0);
    mode_numbered(v,AW_PFAM_HIT,0,"hit",5,AW_PE_HIT,0);
    mode_numbered(v,AW_PFAM_HIT,0,"swimhit",3,AW_PE_HIT,1);
    mode_falls(v);
}
int AW_PickModes(int kind,aw_pick_visit_t visit,void *context) {
    pick_modes_t v;
    memset(&v,0,sizeof(v));v.visit=visit;v.context=context;v.m.kind=(unsigned char)kind;
    if(kind==AW_PK_HUMANOID)humanoid_modes(&v);
    else if(kind==AW_PK_CREATURE)creature_modes(&v);
    return v.count;
}
int AW_PickModeVerdict(const aw_pick_mode_t *m,aw_pick_has_t h,aw_pick_key_t k,void *c,char played[AW_PICK_NAME]) {
    aw_pick_t o;char key[AW_PICK_KEY];
    played[0]=0;
    if(m->flags&AW_PMF_NAMED){
        if(!has(h,c,m->group))return AW_PV_MISSING;
        put(played,AW_PICK_NAME,m->group,NULL);
    }else{
        if(!AW_AnimPick(&m->state,h,c,&o) || !has(h,c,o.group))return AW_PV_MISSING;
        put(played,AW_PICK_NAME,o.group,NULL);
        if(strcmp(o.group,m->group))return AW_PV_FALLBACK;
    }
    if(k && m->variant && m->variant[0]){put(key,sizeof(key),m->variant," start");if(!k(c,played,key))return AW_PV_NO_KEY;}
    return AW_PV_PRESENT;
}
/* the hands' stances by the original group they are made from (tools/prepare_hands.py STANCES, SPELL_STANCES;
 * tools/prepare_player_fp_parts.py LIGHT_STANCE, TOOL_STANCES): the idle group, then the weapon's group */
int AW_PickHandsPose(const aw_pick_mode_t *m,char stance[AW_PICK_STANCE],int *part) {
    static const char *const stances[]={"idlehh","hh","idle1h","1h","idle2c","2c","idle2w","2w","idlecrossbow","xb",
        "idlespell","sps","handtohand","hh","weapononehand","1h","weapontwohand","2c","weapontwowide","2w","bowandarrow",
        "bow","crossbow","xb","throwweapon","1t","pickprobe","pp","torch","light",0};
    const char *v=m->variant?m->variant:"",*st=NULL;int i;
    stance[0]=0;*part=0;
    if(m->kind!=AW_PK_HUMANOID || !(m->flags&AW_PMF_FP))return 0;
    if(!strcmp(m->group,"spellcast"))st=!strcmp(v,"touch")?"spt":!strcmp(v,"target")?"sp":"sps";
    for(i=0;!st && stances[i];i+=2)if(!strcmp(m->group,stances[i]))st=stances[i+1];
    if(!st)return 0;
    if(m->family==AW_PFAM_IDLE || m->family==AW_PFAM_CARRY)*part=0;
    else if(!strcmp(v,"equip"))*part=1;
    else if(!strcmp(v,"unequip"))*part=2;
    else if(!strcmp(v,"chop") || !strcmp(v,"shoot") || m->family==AW_PFAM_USE || m->family==AW_PFAM_CAST)*part=3;
    else return 0;                     /* a slash or a thrust: the hands' one swing is the chop's span */
    put(stance,AW_PICK_STANCE,st,NULL);
    return 1;
}

/* The catalogue of every table group and its hook: aw_animpick_catalogue.inc (source data, never in the engine). */
