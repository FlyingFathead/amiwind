/* SPDX-License-Identifier: GPL-2.0-or-later
 * Magic effects, the engine glue (aw_magic.h, docs/MAGIC_EFFECTS.md): a spell's look with Quake's machinery.
 *
 * aw_magic_fx 0 (the default): nothing is loaded, spawned or drawn; dbg cast says how to turn it on.
 * aw_magic_fx 1: the effect table (gfx/magic.awm) and its sprites are loaded on the first cast; each phase's
 *   emitters start Quake particles (r_part.c's pool, pt_static / pt_slowgrav, colours from the emitter texture);
 *   the cast glow, the bolt, the hit and the area burst are Quake sprites drawn as temporary entities
 *   (cl_tent.c CL_NewTempEntity, r_sprite.c, aw_sprite_scale); the phase sounds are the game's school sounds.
 * aw_magic_fx 2: the same plus dynamic lights (cl_dlights): the bolt's light (OpenMW gives the bolt a point
 *   light in the effect's colour) and a short flash where it lands. Quake's lights are white and a software
 *   dynamic light rebuilds the surfaces it touches, so it has its own setting.
 *
 * dbg cast NAME [target | touch | self | fail] [area FEET] [repeat]: the player casts NAME's look: the hand glow and
 * the cast at once, the bolt from the hands along the view (target), its hit on an actor it strikes and the area
 * burst where it lands; touch lands within reach, self plays the hit on the player, fail plays only the school's
 * failure sound. Sounds: cast, the bolt's loop following it in flight, hit, area, fail. repeat casts again as each
 * cast ends (for measurements) until dbg cast stop. dbg cast list; dbg cast (status and costs).
 * Placement rules follow OpenMW (apps/openmw/mwmechanics/spellcasting.cpp, character.cpp,
 * mwworld/projectilemanager.cpp); the hand glow sits at two points before the caster's chest, not yet on the hand
 * bones. No magicka, skills, chances or effects on actors: the game logic work. Every effect that lands on someone,
 * by any route, shows its own hit there (AW_MagicHitLook, POISON-HIT-VISUAL-69) unless the cast's own look shows it.
 * A trapped soul shows the soul trap's look at the creature (AW_MagicSoulTrapLook, ENCHANTING-61; dbg cast soultrap
 * plays it at the actor in front) when the masters have the static VFX_Soul_Trap. */
#include "quakedef.h"
#include "aw_magic.h"
#include "aw_animkit.h"
#include "aw_tryalloc.h"
#include "aw_actorstate.h"
#include "aw_cast.h"
#include "aw_view.h"
#include <math.h>

extern particle_t *active_particles,*free_particles;
extern cvar_t chase_active;
entity_t *CL_NewTempEntity(void);
int AW_UIColor(int r,int g,int b);

#define CASTS 6                 /* casts alive at once */
#define RELEASE .25f            /* seconds from the cast to the bolt leaving the hands */
#define BOLT_LIFE 3.0f          /* a bolt that hits nothing ends after this */
#define TOUCH_REACH 48.0f       /* map units: a touch spell lands within this */
#define LIGHT_KEY 0x4d470       /* dynamic light keys: LIGHT_KEY + cast slot */
#define HIT_GROW 1.6f           /* hit and area sprites grow to this x their size */
#define RING 8                  /* the area burst's ring of sprites */
#define SOUND_ENT 32000         /* the magic sounds' own sound entity: no edict, never the view entity */
#define FAIL_LENGTH 1.0f        /* a failed cast is over after this (its sound plays on) */
#define VIEW_HIT 24.0f          /* a hit on the player's own view stands this far before the eye */
#define VIEW_SHARE .35f         /* ...with this share of its particles and half its sprite size */

static cvar_t aw_magic_fx={"aw_magic_fx","0",true};
/* MODE_HIT (POISON-HIT-VISUAL-69): a landing's look, the hit phase alone on whoever the effect landed on (no hands, no
 * cast, no bolt: AW_MagicHitLook) */
enum {MODE_TARGET,MODE_TOUCH,MODE_SELF,MODE_FAIL,MODE_HIT};
typedef struct {
    int used,fx,mode,repeat,hit_actor,bolt_alive,landed;
    int hit_view;               /* 1: it lands on the player seen from his own eyes (a small burst before the view) */
    float hit_height;           /* the height of the actor it lands on (its orb), 0 unknown */
    int target;                 /* the edict the spell landed on (its shell follows it), 0 none */
    float duration;             /* seconds the hit shell stays on the target (dbg cast ... dur S) */
    int shape;                  /* the shell shape for this cast (dbg cast ... shape S), -1: aw_magic_orb's */
    int caster;                 /* edict number of the caster: 0 = the player, else an actor casting at the player */
    float release;              /* seconds from the cast to the spell leaving: the spellcast group's release key, or RELEASE */
    int body;                   /* 1: the cast plays around the caster's body (an actor, or the player seen from behind) */
    vec3_t feet;float height;   /* the caster's feet and height (map units) for the body cast */
    float start,area;           /* cl.time of the cast; the area in feet */
    float bolt_start,land;      /* cl.time the bolt left / the spell landed */
    vec3_t eye,right,forward,up,bolt,dir,where,hit;
    float trail_debt;
    int begun,fail_done;        /* the start phases / the failure sound played (AW_MagicStartDue's once-flags) */
    int f_anim,f_start,f_sound,f_shell,f_release;   /* CAST-EGG-SYNC-62: host frames of the cast animation's start, the
                                               * look's first frame, the cast sound, the first
                                               * shell or cast sprite and the release (dbg cast shows the last cast's) */
} cast_t;
static cast_t last_sync;        /* the last released or failed held cast's frame record */
static unsigned long look_starts,look_releases,look_fails;   /* held looks (AW_MagicCastLookStart) */
static unsigned long hit_looks,hit_covered;   /* landings' looks (AW_MagicHitLook, POISON-HIT-VISUAL-69) */
static unsigned long soul_trap_looks,soul_trap_none;   /* the soul trap's look (AW_MagicSoulTrapLook, ENCHANTING-61) */
static unsigned long area_looks;   /* the area bursts' looks (AW_MagicAreaLook, MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76) */
static unsigned long glows,glow_particles;   /* a door's glow through Telekinesis (AW_MagicGlow, TELEKINESIS-EFFECT-73) */
static aw_magic_table_t *table;
static int table_state;         /* 0 not tried, 1 loaded, -1 refused */
static char table_why[64];
static model_t *sprites[AW_MAGIC_EFFECTS][AW_MAGIC_PHASES];
static sfx_t *sounds[AW_MAGIC_EFFECTS][AW_MAGIC_PHASES];
/* the bubbles' other copies (shell_model): [shape][fine], the egg's 32-pixel one is the phase sprite itself */
static model_t *shell_models[AW_MAGIC_EFFECTS][AW_MAGIC_SHAPES][2];
static unsigned char shell_tried[AW_MAGIC_EFFECTS][AW_MAGIC_SHAPES][2];
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: each effect's rings sprite (ring_model) and what the last frame drew of them
 * (dbg cast: the Rings line) */
static model_t *ring_models[AW_MAGIC_EFFECTS];
static unsigned char ring_tried[AW_MAGIC_EFFECTS];
static unsigned long frame_rings;
static int ring_last_fx=-1;
static float ring_last_low,ring_last_high,ring_last_size[AW_MAGIC_RINGS];
static cast_t casts[CASTS];
static double last_time;
static model_t *last_world;
static unsigned long frames,frame_particles,frame_sprites,total_particles,total_sprites,dropped_sprites,dropped_particles;
static double update_seconds;
static unsigned long update_frames;
static float frame_dt;          /* this frame's seconds (AW_MagicUpdate) */

static float frand(void) {return (rand()&32767)/16383.5f-1;}   /* -1 .. 1 */
static void ball(float r[3]) {
    int k;
    for(k=0;k<16;k++){
        r[0]=frand();r[1]=frand();r[2]=frand();
        if(r[0]*r[0]+r[1]*r[1]+r[2]*r[2]<=1)return;
    }
    r[0]=r[1]=0;r[2]=1;
}
static void bolt_sound_stop(int slot) {S_StopSound(SOUND_ENT,slot+1);}
static void clear_casts(void) {
    int i;
    for(i=0;i<CASTS;i++)if(casts[i].used && casts[i].bolt_alive)bolt_sound_stop(i);
    memset(casts,0,sizeof(casts));
}

/* ---- the table, loaded on the first cast ---- */
static void palette_ramps(void) {
    int i,p,e,k;
    for(i=0;i<table->effects;i++)for(p=0;p<AW_MAGIC_PHASES;p++)
        for(e=0;e<table->fx[i].phase[p].emitters;e++){
            aw_magic_emitter_t *m=&table->fx[i].phase[p].em[e];
            for(k=0;k<AW_MAGIC_RAMP;k++)m->index[k]=(unsigned char)AW_UIColor(m->ramp[k][0],m->ramp[k][1],m->ramp[k][2]);
        }
}
static int load_table(void) {
    FILE *f=NULL;int left,n,c,ok=1,first=1;char line[512],why[64];
    if(table_state)return table_state>0;
    table_state=-1;
    left=COM_FOpenFile(AW_MAGIC_FILE,&f);
    if(!f || left<6 || left>262144){if(f)fclose(f);strcpy(table_why,"gfx/magic.awm missing");return 0;}
    table=(aw_magic_table_t *)AW_TryMalloc(sizeof(*table));
    if(!table){fclose(f);strcpy(table_why,"no memory for the table");return 0;}
    why[0]=0;
    while(left>0 && ok){
        n=0;
        while(left>0){
            c=fgetc(f);left--;
            if(c==EOF){left=0;break;}
            if(c=='\n')break;
            if(c=='\r')continue;
            if(c<32 || c>126 || n>=(int)sizeof(line)-1){ok=0;strcpy(why,"bad character or long line");break;}
            line[n++]=(char)c;
        }
        line[n]=0;
        if(!ok)break;
        if(first){if(!AW_MagicHeader(table,line)){ok=0;strcpy(why,"not an AWMG1 table");}first=0;continue;}
        if(!AW_MagicLine(table,line,why,sizeof(why)))ok=0;
    }
    fclose(f);
    if(ok && !AW_MagicCheck(table,why,sizeof(why)))ok=0;
    if(!ok){free(table);table=NULL;sprintf(table_why,"gfx/magic.awm: %.48s",why);return 0;}
    palette_ramps();
    memset(sprites,0,sizeof(sprites));memset(sounds,0,sizeof(sounds));
    memset(shell_models,0,sizeof(shell_models));memset(shell_tried,0,sizeof(shell_tried));
    memset(ring_models,0,sizeof(ring_models));memset(ring_tried,0,sizeof(ring_tried));
    table_state=1;return 1;
}
static model_t *sprite_of(int fx,int phase) {
    const aw_magic_phase_t *ph=&table->fx[fx].phase[phase];
    if(!ph->sprite[0])return NULL;
    if(!sprites[fx][phase]){
        int i,p;
        /* the same sprite file is shared by effects and phases: one Mod_ForName per file */
        for(i=0;i<table->effects;i++)for(p=0;p<AW_MAGIC_PHASES;p++)
            if(sprites[i][p] && !strcmp(table->fx[i].phase[p].sprite,ph->sprite)){sprites[fx][phase]=sprites[i][p];return sprites[i][p];}
        sprites[fx][phase]=Mod_ForName((char *)ph->sprite,false);
        if(sprites[fx][phase] && sprites[fx][phase]->type!=mod_sprite)sprites[fx][phase]=NULL;
    }
    return sprites[fx][phase];
}
/* A phase's sound at AT. CHANNEL 0: plays out where it started; channel slot+1: the bolt's own channel, its sound
 * file loops (the image step writes a Quake loop point) until bolt_sound_stop, moved along by S_MoveSound. */
static void sound_on(int fx,int phase,vec3_t at,int channel) {
    const aw_magic_phase_t *ph=&table->fx[fx].phase[phase];
    if(!ph->present || !ph->sound[0])return;
    if(!sounds[fx][phase]){sounds[fx][phase]=S_PrecacheSound((char *)ph->sound);S_KeepSound(sounds[fx][phase]);}
    if(sounds[fx][phase])S_StartSound(SOUND_ENT,channel,sounds[fx][phase],at,1,1);
}
static void sound_at(int fx,int phase,vec3_t at) {sound_on(fx,phase,at,0);}

/* ---- particles and sprites of one frame ---- */
static void particle(const aw_magic_emitter_t *e,const vec3_t centre,const cast_t *c) {
    particle_t *p;float r[3],d[3],speed,life;int k;
    if(!free_particles){dropped_particles++;return;}
    p=free_particles;free_particles=p->next;p->next=active_particles;active_particles=p;
    ball(r);
    for(k=0;k<3;k++)p->org[k]=centre[k]+r[0]*e->jitter[0]*c->right[k]+r[1]*e->jitter[1]*c->forward[k]+r[2]*e->jitter[2]*c->up[k];
    ball(r);
    if(!AW_MagicDirection(e,r,d)){d[0]=d[1]=0;d[2]=1;}
    speed=e->speed+frand()*e->speed_rand;
    for(k=0;k<3;k++)p->vel[k]=speed*(d[0]*c->right[k]+d[1]*c->forward[k]+d[2]*c->up[k]);
    life=e->life+frand()*e->life_rand;if(life<.05f)life=.05f;
    p->die=cl.time+life;p->ramp=0;
    p->color=e->index[(rand()&3)+((rand()&7)==0?4:0)];   /* mostly the bright half of the texture's colours */
    p->type=e->gravity>0?pt_slowgrav:pt_static;
    frame_particles++;
}
static void emit_phase(const cast_t *c,int phase,const vec3_t centre,float from,float to) {
    const aw_magic_phase_t *ph=&table->fx[c->fx].phase[phase];int e,n;
    float share=c->hit_view && (phase==AW_MAGIC_HIT || phase==AW_MAGIC_AREA)?VIEW_SHARE:1;
    for(e=0;e<ph->emitters;e++)
        for(n=AW_MagicEmitBetween(&ph->em[e],from,to,share);n>0;n--)particle(&ph->em[e],centre,c);
}
static void sprite(int fx,int phase,const vec3_t at,float size,int frame) {
    model_t *m=sprite_of(fx,phase);entity_t *e;
    if(!m || !(size>0))return;
    e=CL_NewTempEntity();
    if(!e){dropped_sprites++;return;}
    e->model=m;VectorCopy(at,e->origin);e->frame=frame;e->aw_sprite_scale=size/AW_MAGIC_SPRITE_PIXELS;
    frame_sprites++;
}
/* The orb that wraps a magic user (the caster while casting, the target while the spell lands on it), the
 * maintainer's types to compare (dbg cast orb N): 0 the first prototype (the cast glow sprite, as tall as the
 * actor); 1 the bubble (the effect's own shell texture on a translucent sphere in its colour, AW_MAGIC_BUBBLE);
 * 2 the bubble with small sprites swirling on its radius; 3 the swirling sprites only, more and brighter. Each at
 * full strength for the first half of its time, then fading. */
/* aw_magic_orb (saved): the orb type in its ones (0-3, default 2), the shell shape of the effect set in its tens
 * (AW_MAGIC_SHAPE_EGG 0, the default; AW_MAGIC_SHAPE_SPHERE 1) and the player's own held shell seen from his eyes in
 * its hundreds (VIEW_TINTED 0, the default: a faint tint of the effect's colour; VIEW_VEILED 1: the v0.0.54 veil
 * sprite before the eye, kept selectable): dbg cast orb N / dbg cast shell egg|sphere / dbg cast view tint|veil set
 * it, dbg cast ... shape egg|sphere overrides the shape for one cast. */
static cvar_t aw_magic_orb={"aw_magic_orb","2",true};
static int orb_kind(void) {int v=(int)aw_magic_orb.value;return v<0?2:v%10>3?2:v%10;}
static int shell_default(void) {int v=(int)aw_magic_orb.value;return v<0?0:(v/10)%10<AW_MAGIC_SHAPES?(v/10)%10:0;}
enum {VIEW_TINTED,VIEW_VEILED,VIEW_LOOKS};
static int view_look(void) {int v=(int)aw_magic_orb.value;return v<0?VIEW_TINTED:(v/100)%10<VIEW_LOOKS?(v/100)%10:VIEW_TINTED;}
static void orb_store(int view,int shape,int type) {Cvar_SetValue("aw_magic_orb",(float)(view*100+shape*10+type));}
#define orb_type orb_kind()
#define SWIRL 6                /* swirling sprites of type 2 (type 3: twice as many) */
#define SWIRL_TURN 2.4f         /* radians a second */
#define SHELL_END .6f           /* a held shell fades over its last seconds */
#define VIEW_VEIL 12.0f         /* the player's own shell, seen from inside: a faint veil this far before the eye */
#define HOLD_DEFAULT 8.0f       /* dbg cast without dur: a ContinuousVfx effect's shell stays this long */
/* MAGIC-SHELL-EGG-STYLE-67: the player's own held shell seen from his eyes is a tint of the effect's colour over the
 * view (Quake's palette shift, the power-up slot: view.c V_CalcPowerupCshift), this many 256ths at full strength
 * (Quake's quad damage: 30): the world seen through the see-through shell around him, with no sprite before the eye
 * (the veil's 26-unit sprite 12 units away blew its dither up into a grid of squares across the view). */
#define VIEW_TINT 40
static int tint_rgb[3],tint_percent;   /* this frame's (AW_MagicUpdate clears it; aw_view_tint reads it) */
/* How long the hit shell stays on its target: the spell's duration when it has one, else the passing orb. */
static float hit_hold(const cast_t *c) {
    const aw_magic_effect_t *fx=&table->fx[c->fx];
    if(c->duration>0)return c->duration;
    return fx->phase[AW_MAGIC_BUBBLE].present && !c->hit_view?fx->phase[AW_MAGIC_BUBBLE].length:0;
}
/* A bubble copy of the effect set beside its phase sprite progs/awmx_NN.spr (tools/prepare_magic.py fine_path): the
 * egg's finer copy awmf (64 pixels, for shells seen close: the player's own and the first-person veil; the
 * maintainer: "the shield veil looks kinda wild"), the sphere awmy and its finer copy awmg. NULL for the egg's own
 * 32-pixel sprite (the phase sprite is drawn) and in an image without the copy. */
static model_t *shell_model(int fx,int shape,int fine) {
    static const char letters[AW_MAGIC_SHAPES][2]={{0,'f'},{'y','g'}};
    const char *s=table->fx[fx].phase[AW_MAGIC_BUBBLE].sprite,*p;char path[AW_MAGIC_PATH];FILE *f=NULL;
    model_t **m;
    if(shape<0 || shape>=AW_MAGIC_SHAPES || !letters[shape][fine!=0])return NULL;
    fine=fine!=0;m=&shell_models[fx][shape][fine];
    if(shell_tried[fx][shape][fine])return *m;
    shell_tried[fx][shape][fine]=1;
    if(!s[0] || !(p=strstr(s,"/awmx_")) || strlen(s)>=sizeof(path))return NULL;
    strcpy(path,s);path[p-s+4]=letters[shape][fine];   /* ".../awmx_NN" -> ".../awm?_NN" */
    COM_FOpenFile(path,&f);
    if(!f)return NULL;
    fclose(f);
    *m=Mod_ForName(path,false);
    if(*m && (*m)->type!=mod_sprite)*m=NULL;
    return *m;
}
/* MAGIC-SHELL-EGG-STYLE-67: where a shell stands on a character, by the rule of OpenMW 0.53
 * apps/openmw/mwrender/animation.cpp Animation::addEffect (read, not copied): the effect's model is attached at the
 * actor's root, its feet, and drawn at the actor's own scale (an NPC's and the player's: the race's height, OpenMW
 * mwclass/npc.cpp Npc::adjustScale on the whole actor); a creature's is also scaled to the creature's own bounds by
 * max(width, depth, height / 2) / 64 when that is above 1, and moved down by what its height lacks of 128 units (a
 * flying one by a twentieth of that), or by its height over 128 when it is wider than tall. The original's egg
 * (gfx/magic.awm's bubble phase: tools/prepare_magic.py bakes it from the Shield's hit model e\magic_hit_S.nif for
 * every effect) is SIZE map units wide with its middle RADIUS above the feet of a standard character. Before, the
 * shell was sized from the collision hull, the same 33.25-unit human box for every actor (world.qc aw_npc_floor), so
 * a larger creature's shell (Dagoth Ur's) wrapped only its middle. A creature's bounds are its drawn pose box
 * (R_AliasEntityBox), as OpenMW takes the creature's own mesh bounds. */
#define STD_HEIGHT 32.0f        /* a standard character's height (128 of the original's units) in map units */
#define MW_PER_MAP 4.0f         /* the original's units in a map unit (tools/prepare_magic.py SCALE 0.25) */
typedef struct {
    float x,y,feet;             /* the character's root (its feet) */
    float k,lift;               /* OpenMW's scale and its offset (map units, before the scale) */
    float height,mid;           /* the drawn body's height and middle (the sphere and an image without the egg) */
} shell_frame_t;
static void shell_frame(int n,const vec3_t feet,float height,shell_frame_t *f) {
    edict_t *e;aw_actor_t *a;vec3_t lo,hi;
    f->x=feet[0];f->y=feet[1];f->feet=feet[2];f->k=1;f->lift=0;
    f->height=height>8?height:STD_HEIGHT;f->mid=f->feet+f->height*.5f;
    if(!sv.active || n<=0 || n>=sv.num_edicts || (e=EDICT_NUM(n))->free)return;
    f->x=e->v.origin[0];f->y=e->v.origin[1];f->feet=e->v.origin[2]+e->v.mins[2];
    if(e==sv_player){
        f->k=AW_ViewRaceHeight();
        f->height=(e->v.maxs[2]-e->v.mins[2]>8?e->v.maxs[2]-e->v.mins[2]:STD_HEIGHT)*f->k;f->mid=f->feet+f->height*.5f;
        return;
    }
    a=AW_MwscriptActorOf(e,NULL);
    if(n<cl.num_entities && R_AliasEntityBox(&cl_entities[n],lo,hi) && hi[2]-lo[2]>1){
        f->height=hi[2]-lo[2];f->mid=e->v.origin[2]+(lo[2]+hi[2])*.5f;
        if(a && a->kind==1){   /* a creature: OpenMW's bounds rule (aw_magic_rules.c), in the original's units */
            float off;
            AW_MagicCreatureFit((hi[0]-lo[0])*MW_PER_MAP,(hi[1]-lo[1])*MW_PER_MAP,(hi[2]-lo[2])*MW_PER_MAP,
                                (a->record_flags&AWR_FLIES)!=0,&f->k,&off);
            f->lift=off/MW_PER_MAP;
            return;
        }
    }
    /* an NPC: its own scale (the fused model is drawn at its race's height, the reference's scale on the entity) */
    if(n<cl.num_entities)f->k=R_AliasAxisScale(&cl_entities[n],2);
    if(!(f->k>.25f && f->k<4))f->k=1;
}
/* The shell's middle AT and its world size on the character it wraps (edict N; FEET and HEIGHT the cast's own record
 * of it when N is gone), for SHAPE; *BODY: the drawn body's height (the swirl). OWN: the player himself. */
static float shell_place(const cast_t *c,int n,const vec3_t feet,float height,int shape,int own,vec3_t at,float *body) {
    const aw_magic_phase_t *bub=&table->fx[c->fx].phase[AW_MAGIC_BUBBLE];shell_frame_t f;float size;
    shell_frame(n,feet,height,&f);
    at[0]=f.x;at[1]=f.y;*body=f.height;
    if(shape==AW_MAGIC_SHAPE_EGG && bub->present && bub->radius>0 && bub->sprite_size>0){
        /* the original's egg on this character: from the feet to above the head */
        at[2]=f.feet+(bub->radius+f.lift)*f.k;
        return bub->sprite_size*f.k;
    }
    /* the sphere (and an image without the egg's height): around the drawn body's middle, never smaller than it; the
     * hit model's own outline as wide as SIZE for a standard character; the player's own a little smaller (632831f7) */
    at[2]=f.mid;
    size=bub->present && bub->sprite_size*f.height/STD_HEIGHT>f.height*1.15f?bub->sprite_size*f.height/STD_HEIGHT:f.height*1.15f;
    return own?size*.8f:size;
}
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: the effect's rings sprite (aw_magic_rings_t), NULL when it has none or the
 * image lacks the file */
static model_t *ring_model(int fx) {
    aw_magic_rings_t *r=&table->fx[fx].rings;FILE *f=NULL;model_t *m;   /* not const: COM_FOpenFile, Mod_ForName */
    if(r->bands<=0 || !r->sprite[0])return NULL;
    if(ring_tried[fx])return ring_models[fx];
    ring_tried[fx]=1;
    COM_FOpenFile(r->sprite,&f);
    if(!f)return NULL;
    fclose(f);
    m=Mod_ForName(r->sprite,false);
    ring_models[fx]=m && m->type==mod_sprite?m:NULL;
    return ring_models[fx];
}
/* The rings of a looping effect on the character N (FEET and HEIGHT the cast's record of it when N is gone), T seconds
 * into their LENGTH: every band lying flat at its own height under the feet, as OpenMW's addEffect places the looping
 * hit model at the actor's root at the actor's scale (shell_frame: the race's height, a creature's fit), full until
 * the last SHELL_END seconds fade them. The renderer draws an oriented sprite only from the side its face looks away
 * from (r_sprite.c R_SetupAndDrawSprite), so each band faces down when the eye is above it and up when below. */
static void rings_at(const cast_t *c,int n,const vec3_t feet,float height,float t,float length) {
    const aw_magic_rings_t *r=&table->fx[c->fx].rings;shell_frame_t f;model_t *m;entity_t *e;vec3_t at;
    int b,fade;float px;
    if(r->bands<=0 || !(length>0) || t>length || !(m=ring_model(c->fx)))return;
    shell_frame(n,feet,height,&f);
    fade=t>length-SHELL_END?2+(t>length-SHELL_END*.5f):0;
    px=m->maxs[0]-m->mins[0]>1?m->maxs[0]-m->mins[0]:AW_MAGIC_SPRITE_PIXELS;
    for(b=0;b<r->bands;b++){
        at[0]=f.x;at[1]=f.y;at[2]=AW_MagicRingZ(f.feet,f.lift,f.k,r->z[b]);
        if(!(e=CL_NewTempEntity())){dropped_sprites++;continue;}
        e->model=m;VectorCopy(at,e->origin);e->frame=AW_MagicRingFrame(b,fade);
        e->angles[0]=r_refdef.vieworg[2]>=at[2]?90:-90;
        e->aw_sprite_scale=r->size[b]*f.k/px;
        frame_sprites++;frame_rings++;
        if(b==0 || f.feet-at[2]>ring_last_low)ring_last_low=f.feet-at[2];
        if(b==0 || f.feet-at[2]<ring_last_high)ring_last_high=f.feet-at[2];
        ring_last_size[b]=r->size[b]*f.k;
    }
    ring_last_fx=c->fx;
}
/* The shell at CENTRE, SIZE map units wide, around a body HEIGHT tall. OWN: the player himself (seen from behind): a
 * frame fainter and the finer copy */
static void orb_at(const cast_t *c,const vec3_t centre,float size,float height,float t,float length,int held,int own) {
    const aw_magic_effect_t *fx=&table->fx[c->fx];const aw_magic_phase_t *bub=&fx->phase[AW_MAGIC_BUBBLE];
    int f,i,n,k,bubble=bub->present,shape=c->shape>=0?c->shape:shell_default();model_t *m;
    float radius=height*.5f;vec3_t at;
    if(!(length>0) || t>length || !(height>0) || !(size>0))return;
    /* a shell held for the spell's duration (OpenMW: the hit model loops while the effect lasts) pulses between its
     * two strongest frames and fades at the end; a passing orb fades over its second half */
    if(held)f=t>length-SHELL_END?2+(t>length-SHELL_END*.5f):((int)(t*4)&1)+own;
    else f=t<length*.5f?0:AW_MagicFadeFrame(t-length*.5f,length*.5f);
    if(f>AW_MAGIC_FADE_FRAMES-1)f=AW_MAGIC_FADE_FRAMES-1;
    if(orb_type==0 || ((orb_type==1 || orb_type==2) && !bubble)){
        float s=fx->phase[AW_MAGIC_CAST].sprite_size>size?fx->phase[AW_MAGIC_CAST].sprite_size:size;
        sprite(c->fx,AW_MAGIC_CAST,centre,AW_MagicGrow(s*.8f,1.3f,t,length),f);
    }else if(orb_type==1 || orb_type==2){
        float s=held?size:AW_MagicGrow(size*.9f,1.15f,t,length);
        /* the shape's copy (the finer one around the player himself), else the egg's own phase sprite */
        if((m=shell_model(c->fx,shape,own))!=NULL || (own && (m=shell_model(c->fx,shape,0))!=NULL)){
            if(AW_FxSprite(m,centre,s,f))frame_sprites++;else dropped_sprites++;
        }else sprite(c->fx,AW_MAGIC_BUBBLE,centre,s,f);
    }
    if(orb_type<2)return;
    n=orb_type==3?SWIRL*2:SWIRL;
    for(i=0;i<n;i++){
        /* two rings turning opposite ways, rising and sinking a little: the small sprites of the cast's glow */
        /* the table sine (mathlib.c Q_SinCosRad): the C library's sin/cos reach 68040-unimplemented instructions */
        float a=(i&1?-1:1)*SWIRL_TURN*t+i*6.2832f/n,sa,ca,sb,cb;
        Q_SinCosRad(a,&sa,&ca);Q_SinCosRad(t*3+i,&sb,&cb);
        for(k=0;k<3;k++)at[k]=centre[k]+radius*(ca*c->right[k]+sa*c->forward[k]);
        at[2]+=sb*height*.3f;
        sprite(c->fx,AW_MAGIC_CAST,at,fx->phase[AW_MAGIC_CAST].sprite_size*(orb_type==3?.6f:.45f),orb_type==3?0:f);
    }
}
static void light(int slot,const vec3_t at,float radius,float life) {
    dlight_t *dl;
    if((int)aw_magic_fx.value<2)return;
    dl=CL_AllocDlight(LIGHT_KEY+slot);
    VectorCopy(at,dl->origin);dl->radius=radius;dl->die=cl.time+life;dl->decay=0;dl->minlight=8;
}
/* the two hand points before the caster's chest: 20 forward, 7 to each side, 6 down, inside a first-person view
 * (16 forward / 12 down fell just below its bottom edge: FS-UAE session fx1, 2026-10-27) */
#define HAND_FORWARD 20
#define HAND_SIDE 7
#define HAND_DOWN 6
static void hands(const cast_t *c,vec3_t left,vec3_t right_hand) {
    /* a body seen from outside: the hands before its chest, by its height (an actor is about 33 map units tall) */
    float fw=c->body?c->height*.25f:HAND_FORWARD,sd=c->body?c->height*.15f:HAND_SIDE,dn=c->body?c->height*.25f:HAND_DOWN;
    int k;
    for(k=0;k<3;k++){
        left[k]=c->eye[k]+fw*c->forward[k]-sd*c->right[k]-dn*c->up[k];
        right_hand[k]=c->eye[k]+fw*c->forward[k]+sd*c->right[k]-dn*c->up[k];
    }
}
/* The caster's eye and aim: the player along the view, or an actor (c->caster) at the player's chest, its eye at
 * three quarters of its height. 0 when that actor is gone. */
static int aim(cast_t *c) {
    if(!sv.active || !sv_player)return 0;
    if(c->caster>0){
        edict_t *a;vec3_t to;float flat;
        if(c->caster>=sv.num_edicts)return 0;
        a=EDICT_NUM(c->caster);
        if(a->free || a->v.solid!=SOLID_SLIDEBOX)return 0;
        c->body=1;VectorCopy(a->v.origin,c->feet);c->feet[2]+=a->v.mins[2];c->height=a->v.maxs[2]-a->v.mins[2];
        VectorCopy(a->v.origin,c->eye);c->eye[2]+=a->v.mins[2]+(a->v.maxs[2]-a->v.mins[2])*.75f;
        VectorCopy(sv_player->v.origin,to);to[2]+=(sv_player->v.mins[2]+sv_player->v.maxs[2])*.5f;
        VectorSubtract(to,c->eye,c->forward);
        if(VectorNormalize(c->forward)<1)return 0;
        /* right = forward x up(0,0,1), level; up = right x forward */
        flat=(float)sqrt(c->forward[0]*c->forward[0]+c->forward[1]*c->forward[1]);
        if(flat<1e-3f){c->right[0]=1;c->right[1]=c->right[2]=0;}
        else{c->right[0]=c->forward[1]/flat;c->right[1]=-c->forward[0]/flat;c->right[2]=0;}
        CrossProduct(c->right,c->forward,c->up);
        return 1;
    }
    VectorCopy(sv_player->v.origin,c->eye);c->eye[2]+=sv_player->v.view_ofs[2];
    AngleVectors(cl.viewangles,c->forward,c->right,c->up);
    /* seen from behind (the chase camera), the player's own body carries the cast */
    c->body=chase_active.value!=0;
    VectorCopy(sv_player->v.origin,c->feet);c->feet[2]+=sv_player->v.mins[2];
    c->height=sv_player->v.maxs[2]-sv_player->v.mins[2];
    /* the player's hull may be empty here (FS-UAE session shell, 2026-10-28: no shell around the player seen from
     * behind): a standard character's height then (an actor is about 33 map units tall) */
    if(c->height<8)c->height=33;
    return 1;
}
/* The caster plays its spellcast group (aw_animkit.c AW_AnimKitCast; the spell leaves on the group's release key,
 * rule from OpenMW mwmechanics/character.cpp; a failed cast plays it too); without a table the cast is timed. */
static void animate(cast_t *c) {
    static const char *const variant[]={"target","touch","self","self"};
    edict_t *e=c->caster>0?EDICT_NUM(c->caster):sv_player;
    float r=e?AW_AnimKitCast(e,variant[c->mode]):-1;
    c->release=r>=0 && r<3?r:RELEASE;
}
/* The actor that casts at the player for `dbg cast NAME npc`: the solid actor most in front of the view within 600
 * units (0 when none). */
static int npc_caster(void) {
    int i,best=0;float best_dot=.3f;vec3_t fwd,r,u,d;
    AngleVectors(cl.viewangles,fwd,r,u);
    for(i=1;i<sv.num_edicts;i++){
        edict_t *a=EDICT_NUM(i);float len,dot;
        if(a->free || a==sv_player || a->v.solid!=SOLID_SLIDEBOX)continue;
        VectorSubtract(a->v.origin,sv_player->v.origin,d);
        len=(float)sqrt(DotProduct(d,d));
        if(len<32 || len>600)continue;
        dot=DotProduct(d,fwd)/len;
        if(dot>best_dot){best_dot=dot;best=i;}
    }
    return best;
}
/* A spell that lands on the player seen from his own eyes: the burst stands VIEW_HIT units before the eye, towards
 * where it came from, smaller and with fewer particles (Quake draws a particle bigger the nearer it is: at the eye
 * the burst was a wall of squares, FS-UAE session fx4, 2026-10-27). */
static void view_hit(cast_t *c) {
    vec3_t eye,back;int k;
    if(!sv_player || chase_active.value)return;
    VectorCopy(sv_player->v.origin,eye);eye[2]+=sv_player->v.view_ofs[2];
    for(k=0;k<3;k++)back[k]=c->mode==MODE_TARGET?-c->dir[k]:c->forward[k];
    for(k=0;k<3;k++)c->hit[k]=c->where[k]=eye[k]+VIEW_HIT*back[k];
    c->hit_view=1;
}
/* where the bolt goes this frame: a move from the bolt to its next point, stopped by the world or an actor */
static void fly(cast_t *c,int slot,float dt) {
    vec3_t next;trace_t tr;int k;
    for(k=0;k<3;k++)next[k]=c->bolt[k]+c->dir[k]*table->bolt_speed*dt;
    if(sv.active && sv_player){
        edict_t *from=c->caster>0 && c->caster<sv.num_edicts?EDICT_NUM(c->caster):sv_player;
        tr=SV_Move(c->bolt,vec3_origin,vec3_origin,next,MOVE_NORMAL,from);
        if(tr.fraction<1 || tr.allsolid || tr.startsolid){
            VectorCopy(tr.endpos,c->where);
            c->hit_actor=tr.ent && tr.ent!=sv.edicts && tr.ent->v.solid==SOLID_SLIDEBOX;
            if(c->hit_actor)for(k=0;k<3;k++)c->hit[k]=tr.ent->v.origin[k]+(k==2?(tr.ent->v.mins[2]+tr.ent->v.maxs[2])*.5f:0);
            if(c->hit_actor){c->hit_height=tr.ent->v.maxs[2]-tr.ent->v.mins[2];c->target=NUM_FOR_EDICT(tr.ent);}
            if(c->hit_actor && tr.ent==sv_player)view_hit(c);
            c->bolt_alive=0;c->landed=1;c->land=cl.time;bolt_sound_stop(slot);return;
        }
    }
    VectorCopy(next,c->bolt);
    S_MoveSound(SOUND_ENT,slot+1,c->bolt);
    if(cl.time-c->bolt_start>BOLT_LIFE){
        VectorCopy(c->bolt,c->where);c->bolt_alive=0;c->landed=1;c->land=cl.time;c->hit_actor=0;bolt_sound_stop(slot);
    }
}
static void update_cast(cast_t *c,int slot,float t0,float t1) {
    const aw_magic_effect_t *fx=&table->fx[c->fx];const aw_magic_phase_t *ph;vec3_t lh,rh,mid,at;float age,size,end=0;int k,f;
    hands(c,lh,rh);
    for(k=0;k<3;k++)mid[k]=(lh[k]+rh[k])*.5f;
    /* a held look whose spell never left (the cast was dropped: death, a load) ends by itself */
    if(c->release>=AW_MAGIC_HELD_RELEASE && t1>AW_MAGIC_HELD_MAX){c->used=0;return;}
    /* a failed cast (OpenMW spellcasting.cpp: the roll fails before any effect plays): the school's failure sound
     * at the caster and nothing seen */
    if(c->mode==MODE_FAIL){
        if(AW_MagicStartDue(c->fail_done,t1)){
            c->fail_done=1;sound_at(c->fx,AW_MAGIC_FAIL,c->eye);
            if(c->f_start){c->f_release=host_framecount;last_sync=*c;}
        }
        if(t1>FAIL_LENGTH){
            if(c->repeat){c->start=cl.time;}else c->used=0;
        }
        return;
    }
    /* the hand glow (VFX_Hands, textured with the effect's particle texture) and the cast at the caster; a landing's
     * look (MODE_HIT) has neither: it starts landed (AW_MagicHitLook) */
    ph=&fx->phase[AW_MAGIC_HAND];
    if(ph->present && c->mode!=MODE_HIT){
        if(t1<=ph->length){emit_phase(c,AW_MAGIC_HAND,lh,t0,t1);emit_phase(c,AW_MAGIC_HAND,rh,t0,t1);}
        if(end<ph->length)end=ph->length;
    }
    ph=&fx->phase[AW_MAGIC_CAST];
    if(ph->present && c->mode!=MODE_HIT){
        if(t1<=ph->length){
            f=AW_MagicFadeFrame(t1,ph->length);
            /* the cast effect wraps the caster (OpenMW mwmechanics/spellcasting.cpp playSpellCastingEffects: the
             * CVFX model on the caster, its root at the feet): the emitters from the feet */
            emit_phase(c,AW_MAGIC_CAST,c->body?c->feet:mid,t0,t1);
            sprite(c->fx,AW_MAGIC_CAST,lh,ph->sprite_size*(c->body?.5f:1),f);
            sprite(c->fx,AW_MAGIC_CAST,rh,ph->sprite_size*(c->body?.5f:1),f);
        }
        if(c->body){
            /* the orb around the caster, from the start of the cast to just after the spell leaves */
            float orb=ph->length>c->release+.5f?ph->length:c->release+.5f;
            if(t1<=orb){
                float body,wide=shell_place(c,c->caster>0?c->caster:sv_player?NUM_FOR_EDICT(sv_player):0,c->feet,
                                            c->height,c->shape>=0?c->shape:shell_default(),c->caster==0,at,&body);
                orb_at(c,at,wide,body,t1,orb,0,c->caster==0);
            }
            if(end<orb)end=orb;
        }
        if(end<ph->length)end=ph->length;
    }
    /* the cast sound, the hand glow and the cast sprites (and the orb or egg around a caster seen from outside) all
     * start on the look's first frame, the frame the cast animation starts (CAST-EGG-SYNC-62; OpenMW character.cpp
     * plays the casting effects and their sound as the spellcast group starts) */
    if(AW_MagicStartDue(c->begun,t1)){
        c->begun=1;sound_at(c->fx,AW_MAGIC_CAST,c->eye);
        c->f_start=c->f_sound=c->f_shell=host_framecount;
    }
    if(!c->f_release && !c->landed && !c->bolt_alive && t1>=c->release && c->f_start){
        c->f_release=host_framecount;
        last_sync=*c;
    }
    /* the bolt (target), the reach (touch) or the caster (self), on the spellcast group's release key */
    if(c->mode==MODE_TARGET){
        if(!c->bolt_alive && !c->landed && t1>=c->release){
            c->bolt_alive=1;c->bolt_start=cl.time;VectorCopy(mid,c->bolt);VectorCopy(c->forward,c->dir);
            sound_on(c->fx,AW_MAGIC_BOLT,c->bolt,slot+1);
        }
        if(c->bolt_alive){
            fly(c,slot,t1-t0);
            ph=&fx->phase[AW_MAGIC_BOLT];
            if(c->bolt_alive && ph->present){
                int e;float due;
                for(e=0;e<ph->emitters;e++){
                    c->trail_debt+=AW_MagicTrailRate(&ph->em[e])*(t1-t0);
                    for(due=c->trail_debt;due>=1;due-=1)particle(&ph->em[e],c->bolt,c);
                    c->trail_debt-=(float)(int)c->trail_debt;
                }
                sprite(c->fx,AW_MAGIC_BOLT,c->bolt,ph->sprite_size,0);
                light(slot,c->bolt,96,.1f);
            }
        }
    }else if(!c->landed && t1>=c->release){
        c->landed=1;c->land=cl.time;
        if(c->mode==MODE_SELF){
            VectorCopy(c->eye,c->where);c->where[2]-=12;c->hit_actor=1;VectorCopy(c->where,c->hit);
            c->hit_height=c->height;c->target=c->caster>0?c->caster:(sv_player?NUM_FOR_EDICT(sv_player):0);
            if(c->body){VectorCopy(c->feet,c->hit);c->hit[2]+=c->height*.5f;VectorCopy(c->hit,c->where);}
            else view_hit(c);
        }
        else{
            vec3_t to;trace_t tr;
            for(k=0;k<3;k++)to[k]=mid[k]+c->forward[k]*TOUCH_REACH;
            VectorCopy(to,c->where);c->hit_actor=0;
            if(sv.active && sv_player){
                tr=SV_Move(mid,vec3_origin,vec3_origin,to,MOVE_NORMAL,sv_player);VectorCopy(tr.endpos,c->where);
                c->hit_actor=tr.ent && tr.ent!=sv.edicts && tr.ent->v.solid==SOLID_SLIDEBOX;
                if(c->hit_actor)for(k=0;k<3;k++)c->hit[k]=tr.ent->v.origin[k]+(k==2?(tr.ent->v.mins[2]+tr.ent->v.maxs[2])*.5f:0);
                if(c->hit_actor){c->hit_height=tr.ent->v.maxs[2]-tr.ent->v.mins[2];c->target=NUM_FOR_EDICT(tr.ent);}
            }
        }
    }
    /* the landing: the hit on an actor; the area burst for a target spell (OpenMW spawns it even with area 0) or an
     * area > 0 */
    if(c->landed){
        float la1=(float)(cl.time-c->land),la0=la1-frame_dt;
        if(la0<0)la0=-1;   /* the landing frame takes everything that starts at 0 */
        if(la0<0){
            if(c->hit_actor)sound_at(c->fx,AW_MAGIC_HIT,c->hit);
            if(c->mode==MODE_TARGET || c->area>0)sound_at(c->fx,AW_MAGIC_AREA,c->where);
        }
        ph=&fx->phase[AW_MAGIC_HIT];
        if(c->hit_actor && ph->present && la1<=ph->length){
            emit_phase(c,AW_MAGIC_HIT,c->hit,la0,la1);
            size=AW_MagicGrow(ph->sprite_size*(c->hit_view?.5f:1),HIT_GROW,la1,ph->length);
            sprite(c->fx,AW_MAGIC_HIT,c->hit,size,AW_MagicFadeFrame(la1,ph->length));
        }
        /* the shell wraps the character the spell lands on (OpenMW mwrender/animation.cpp addEffect: the hit model on
         * the target, looping for the effect's duration when its record has ContinuousVfx, removed when the effect
         * ends: mwmechanics/character.cpp updateContinuousVfx) and follows it as it moves, placed and sized on that
         * character by addEffect's rule (shell_place); the player's own view sees it as a tint of the effect's colour
         * (or the v0.0.54 veil before the eye: dbg cast view veil) */
        if(c->hit_actor && c->hit_height>0){
            float len=hit_hold(c),body,wide;vec3_t feet,now;
            edict_t *t=c->target>0 && c->target<sv.num_edicts?EDICT_NUM(c->target):NULL;
            int own=t && t==sv_player;
            /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: an effect with its own rings loops them for the duration; its
             * egg passes with the hit's moment, as a spell without a duration's (MAGIC-SHELL-EGG-STYLE-67 kept) */
            int ringed=fx->rings.bands>0 && c->duration>0;
            if(t && t->free)t=NULL;
            VectorCopy(c->hit,feet);feet[2]-=c->hit_height*.5f;   /* the landing's record when the target is gone */
            if(ringed)rings_at(c,t?c->target:0,feet,c->hit_height,la1,len);
            /* the player's own shell: seen from his eyes or from behind, decided every frame (a held shell that
             * landed in first person showed its veil in third person too, MAGIC-SHELL-EGG-STYLE-67) */
            if(own && !chase_active.value){
                if(!ringed && c->duration>0 && fx->phase[AW_MAGIC_BUBBLE].present && la1<=len){
                    /* the tint of the effect's colour, full until the shell's end fades it (VIEW_TINT) */
                    int p=(int)(VIEW_TINT*(len-la1<SHELL_END?(len-la1)/SHELL_END:1));
                    if(view_look()==VIEW_TINTED && p>tint_percent){
                        tint_percent=p;for(k=0;k<3;k++)tint_rgb[k]=fx->rgb[k];
                    }
                }
            }else{
                wide=shell_place(c,t?c->target:0,feet,c->hit_height,c->shape>=0?c->shape:shell_default(),own,now,&body);
                if(ringed)orb_at(c,now,wide,body,la1,fx->phase[AW_MAGIC_BUBBLE].length,0,own);
                else orb_at(c,now,wide,body,la1,len,c->duration>0,own);
            }
            if(own && !ringed && !chase_active.value && view_look()==VIEW_VEILED && c->duration>0 && sv_player &&
               fx->phase[AW_MAGIC_BUBBLE].present && la1<=len){
                vec3_t eye,fw,rt,upv;
                /* before the eye the client draws from (r_refdef.vieworg, cl.viewangles): vpn is only the last
                 * frame's (FS-UAE session shell: no veil) */
                AngleVectors(cl.viewangles,fw,rt,upv);
                VectorCopy(r_refdef.vieworg,eye);
                for(k=0;k<3;k++)eye[k]+=VIEW_VEIL*fw[k];
                /* about as wide as the view at that distance (90 degrees: 2 x VIEW_VEIL), so the shell's strong rim
                 * frames the screen and its see-through middle leaves the view clear; always the faintest frame
                 * and the finer copy (the maintainer, 2026-10-28: "the shield veil looks kinda
                 * wild") */
                {model_t *fine=shell_model(c->fx,c->shape>=0?c->shape:shell_default(),1);
                 if(fine){if(AW_FxSprite(fine,eye,VIEW_VEIL*2.2f,AW_MAGIC_FADE_FRAMES-1))frame_sprites++;else dropped_sprites++;}
                 else sprite(c->fx,AW_MAGIC_BUBBLE,eye,VIEW_VEIL*2.2f,AW_MAGIC_FADE_FRAMES-1);}
            }
        }
        ph=&fx->phase[AW_MAGIC_AREA];
        if((c->mode==MODE_TARGET || c->area>0) && ph->present && la1<=ph->length){
            float scale=AW_MagicAreaScale(c->area),radius=ph->radius*scale,grow;
            static const float ring[RING][2]={{1,0},{.7071f,.7071f},{0,1},{-.7071f,.7071f},{-1,0},{-.7071f,-.7071f},{0,-1},{.7071f,-.7071f}};
            emit_phase(c,AW_MAGIC_AREA,c->where,la0,la1);
            f=AW_MagicFadeFrame(la1,ph->length);
            size=AW_MagicGrow(ph->sprite_size*(scale>1?1+scale*.25f:1)*(c->hit_view?.5f:1),HIT_GROW,la1,ph->length);
            sprite(c->fx,AW_MAGIC_AREA,c->where,size,f);
            if(scale>1 && !c->hit_view){   /* the ring spreads around the player: not drawn across his own view */
                grow=radius*(la1/ph->length);
                for(k=0;k<RING;k++){
                    for(f=0;f<3;f++)at[f]=c->where[f]+grow*(ring[k][0]*c->right[f]+ring[k][1]*c->forward[f]);
                    sprite(c->fx,AW_MAGIC_AREA,at,ph->sprite_size,AW_MagicFadeFrame(la1,ph->length));
                }
            }
            if(la1<.4f)light(slot,c->where,160*(1-la1/.4f)+32,.1f);
        }
        age=(float)(cl.time-c->land);
        if((!c->hit_actor || (age>fx->phase[AW_MAGIC_HIT].length && age>hit_hold(c))) &&
           (!(c->mode==MODE_TARGET || c->area>0) || age>fx->phase[AW_MAGIC_AREA].length) && t1>end){
            if(c->repeat){int fxi=c->fx,mode=c->mode,caster=c->caster,shape=c->shape;float area=c->area,duration=c->duration;
                memset(c,0,sizeof(*c));c->used=1;c->fx=fxi;c->mode=mode;c->area=area;c->repeat=1;c->start=cl.time;
                c->caster=caster;c->duration=duration;c->shape=shape;
                if(!aim(c))c->used=0;
                else animate(c);
            }else c->used=0;
        }
    }
}
/* view.c V_CalcPowerupCshift (aw_view_tint): the player's own held shell seen from his eyes, this frame's tint */
static int view_tint(int rgb[3],int *percent) {
    if(tint_percent<=0)return 0;
    rgb[0]=tint_rgb[0];rgb[1]=tint_rgb[1];rgb[2]=tint_rgb[2];*percent=tint_percent;
    return 1;
}
void AW_MagicUpdate(void) {
    int i;float dt;double t;
    tint_percent=0;   /* set again below while a held shell on the player is seen from his eyes */
    if(!aw_magic_fx.value){
        if(last_world)clear_casts();
        last_world=NULL;return;
    }
    if(cls.state!=ca_connected || !cl.worldmodel || table_state<=0)return;
    if(cl.worldmodel!=last_world || cl.time<last_time){clear_casts();last_world=cl.worldmodel;last_time=cl.time;return;}
    dt=(float)(cl.time-last_time);last_time=cl.time;
    if(!(dt>0))return;
    if(dt>.25f)dt=.25f;
    frame_dt=dt;t=Sys_FloatTime();frame_particles=frame_sprites=frame_rings=0;
    for(i=0;i<CASTS;i++)if(casts[i].used){
        float t1=(float)(cl.time-casts[i].start),t0=t1-dt;
        if(t0<0)t0=-1;   /* the first frame takes everything that starts at 0 */
        update_cast(&casts[i],i,t0,t1);
    }
    frames++;total_particles+=frame_particles;total_sprites+=frame_sprites;
    update_seconds+=Sys_FloatTime()-t;update_frames++;
}

/* ---- the shared effect path (aw_magic.h): particles and sprites for other effects ---- */
int AW_FxParticles(const float at[3],int count,float spread,const float vel[3],float vel_rand,float life,
                   int r,int g,int b,int gravity) {
    int i,k,colour,started=0;
    if(!at || count<=0 || !(life>0))return 0;
    if(count>256)count=256;
    colour=AW_UIColor(r<0?0:r>255?255:r,g<0?0:g>255?255:g,b<0?0:b>255?255:b);
    for(i=0;i<count;i++){
        particle_t *p;
        if(!free_particles)break;
        p=free_particles;free_particles=p->next;p->next=active_particles;active_particles=p;
        for(k=0;k<3;k++){p->org[k]=at[k]+frand()*spread;p->vel[k]=(vel?vel[k]:0)+frand()*vel_rand;}
        p->die=cl.time+life*(1+frand()*.25f);p->ramp=0;p->color=colour;
        p->type=gravity?pt_grav:pt_static;
        started++;
    }
    return started;
}
int AW_FxEmit(const aw_magic_emitter_t *e,const float centre[3],int n) {
    static cast_t world;        /* only its axes: the world's own (an emitter's axis and start box in them) */
    unsigned long keep=frame_particles;int started=0;
    if(!e || !centre || n<=0 || !(e->life>0))return 0;
    if(n>256)n=256;
    world.right[0]=world.forward[1]=world.up[2]=1;
    for(;started<n && free_particles;started++)particle(e,centre,&world);
    frame_particles=keep;       /* the magic effects' own count stays theirs */
    return started;
}
int AW_FxSprite(struct model_s *model,const float at[3],float world_size,int frame) {
    entity_t *e;
    if(!model || model->type!=mod_sprite || !at || !(world_size>0))return 0;
    if(!(e=CL_NewTempEntity()))return 0;
    e->model=model;VectorCopy(at,e->origin);e->frame=frame;
    /* the sprite's own width: Mod_LoadSpriteModel sets its bounds to +-maxwidth/2 */
    e->aw_sprite_scale=world_size/(model->maxs[0]-model->mins[0]>1?model->maxs[0]-model->mins[0]:AW_MAGIC_SPRITE_PIXELS);
    return 1;
}

/* ---- dbg cast ---- */
static void status(void) {
    int i,alive=0;
    for(i=0;i<CASTS;i++)alive+=casts[i].used;
    Con_Printf("Magic effects: aw_magic_fx %d (0 off, 1 sprites and particles, 2 also their light)\n",(int)aw_magic_fx.value);
    if(table_state>0)Con_Printf("Table: %d effects, bolt speed %.0f; casts alive %d\n",table->effects,table->bolt_speed,alive);
    else if(table_state<0)Con_Printf("Table refused: %s\n",table_why);
    else Con_Printf("Table not loaded yet (the first cast loads it)\n");
    Con_Printf("Last frame: %lu particles started, %lu sprites; %lu frames: %lu particles, %lu sprites, dropped %lu sprites, %lu particles\n",
               frame_particles,frame_sprites,frames,total_particles,total_sprites,dropped_sprites,dropped_particles);
    if(update_frames)Con_Printf("Update cost: %.3f ms a frame on average (spawning only; drawing is in the frame)\n",update_seconds*1000/update_frames);
    Con_Printf("Shell: %s (orb type %d), seen from your eyes: %s; casts with the animation: %lu started, %lu released, %lu failed\n",
               shell_default()==AW_MAGIC_SHAPE_EGG?"egg (the default)":"sphere",orb_type,
               view_look()==VIEW_TINTED?"tint (the default)":"veil",look_starts,look_releases,look_fails);
    Con_Printf("Hit looks of landed effects (a trap, a potion, a strike, a spell): %lu shown, %lu shown by the cast's own look\n",
               hit_looks,hit_covered);
    /* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: the looping rings the last frame drew (rings_at) */
    if(frame_rings && ring_last_fx>=0 && table_state>0){
        const aw_magic_rings_t *r=&table->fx[ring_last_fx].rings;int b;
        Con_Printf("Rings: %lu band(s) of %s drawn last frame, flat under the feet, %.1f to %.1f map units below them, widths",
                   frame_rings,table->fx[ring_last_fx].name,ring_last_high,ring_last_low);
        for(b=0;b<r->bands && b<AW_MAGIC_RINGS;b++)Con_Printf(" %.1f",ring_last_size[b]);
        Con_Printf("\n");
    }else Con_Printf("Rings: none drawn last frame\n");
    Con_Printf("Doors used through Telekinesis glowed: %lu, %lu particles\n",glows,glow_particles);   /* TELEKINESIS-EFFECT-73 */
    /* ENCHANTING-61 */
    Con_Printf("The soul trap's look (VFX_Soul_Trap): %s; %lu shown, %lu trapped souls with no look in the table\n",
               table_state>0?(AW_MagicSoulTrap(table)>=0?"in the table":"not in the table (the masters have no such static: "
               "the sound alone)"):"the table not loaded",soul_trap_looks,soul_trap_none);
    Con_Printf("Area bursts of strikes, rounds, Touch spells and landings at once: %lu shown\n",area_looks);
    if(last_sync.f_start)Con_Printf("Last cast frames: animation %d, look %d, cast sound %d, shell %d, release %d (%s)\n",
                                   last_sync.f_anim,last_sync.f_start,last_sync.f_sound,last_sync.f_shell,last_sync.f_release,
                                   AW_MagicInSync(last_sync.f_anim,last_sync.f_sound,last_sync.f_shell)?"in sync":"NOT in sync");
}
static void command(void) {
    static char shapes[AW_MAGIC_SHAPES][8]={"egg","sphere"};   /* not const: Q_strcasecmp takes char * */
    int i,fx,mode=MODE_TARGET,repeat=0,slot=-1,caster=0,shape=-1;float area=0,dur=-1;char *a;
    if(cmd_source!=src_command)return;
    if(Cmd_Argc()<2){status();return;}
    if(AW_CastCommand())return;   /* PLAYER-CASTING-59: ready, spell, now, casting (aw_cast.c) */
    a=Cmd_Argv(1);
    if(!Q_strcasecmp(a,"stop")){clear_casts();Con_Printf("Magic effects: casts stopped.\n");return;}
    if(!Q_strcasecmp(a,"orb")){
        static const char *const types[4]={"the first prototype (the cast glow)","the bubble","the bubble and swirling sprites",
                                          "swirling sprites only"};
        if(Cmd_Argc()==3 && Cmd_Argv(2)[0]>='0' && Cmd_Argv(2)[0]<='3' && !Cmd_Argv(2)[1])
            orb_store(view_look(),shell_default(),Cmd_Argv(2)[0]-'0');
        else if(Cmd_Argc()!=2){Con_Printf("Usage: dbg cast orb 0|1|2|3\n");return;}
        Con_Printf("Magic orb type %d: %s\n",orb_type,types[orb_type]);return;
    }
    /* the shell shape of the effect set (AW_MAGIC_SHAPE_*): the original's egg (the default) or the dotted sphere;
     * saved with the orb type in aw_magic_orb */
    if(!Q_strcasecmp(a,"shell")){
        for(i=0;Cmd_Argc()==3 && i<AW_MAGIC_SHAPES;i++)
            if(!Q_strcasecmp(Cmd_Argv(2),shapes[i])){orb_store(view_look(),i,orb_type);break;}
        if(Cmd_Argc()>3 || (Cmd_Argc()==3 && i>=AW_MAGIC_SHAPES)){Con_Printf("Usage: dbg cast shell egg|sphere\n");return;}
        Con_Printf("Magic shell shape %d: %s\n",shell_default(),shapes[shell_default()]);return;
    }
    /* the player's own held shell seen from his eyes (MAGIC-SHELL-EGG-STYLE-67): a tint of the effect's colour (the
     * default) or the v0.0.54 veil sprite before the eye; saved in aw_magic_orb's hundreds */
    if(!Q_strcasecmp(a,"view")){
        static char looks[VIEW_LOOKS][8]={"tint","veil"};   /* not const: Q_strcasecmp takes char * */
        for(i=0;Cmd_Argc()==3 && i<VIEW_LOOKS;i++)
            if(!Q_strcasecmp(Cmd_Argv(2),looks[i])){orb_store(i,shell_default(),orb_type);break;}
        if(Cmd_Argc()>3 || (Cmd_Argc()==3 && i>=VIEW_LOOKS)){Con_Printf("Usage: dbg cast view tint|veil\n");return;}
        Con_Printf("Your own shell seen from your eyes: %s\n",looks[view_look()]);return;
    }
    if(!aw_magic_fx.value){Con_Printf("Magic effects are off: dbg magicfx 1 turns them on (2 adds their light).\n");return;}
    if(!sv.active || svs.maxclients!=1 || !sv_player){Con_Printf("dbg cast: single-player game only.\n");return;}
    if(!load_table()){Con_Printf("Magic effects unavailable: %s\n",table_why);return;}
    if(!Q_strcasecmp(a,"list")){
        for(i=0;i<table->effects;i++)
            if(table->fx[i].mgef==AW_MAGIC_SOUL_TRAP_LOOK)   /* ENCHANTING-61 */
                Con_Printf(" %s (the soul trap's look, VFX_Soul_Trap: plays at the actor in front)\n",table->fx[i].name);
            else Con_Printf(" %s (%s, effect %d)\n",table->fx[i].name,AW_MagicSchoolName(table->fx[i].school),table->fx[i].mgef);
        return;
    }
    if((fx=AW_MagicFind(table,a))<0){Con_Printf("dbg cast: no effect '%s' (dbg cast list)\n",a);return;}
    /* ENCHANTING-61: the soul trap's look is cast by no one: it plays where a soul is trapped, here at the actor in
     * front (within 600 units) */
    if(table->fx[fx].mgef==AW_MAGIC_SOUL_TRAP_LOOK){
        int who=npc_caster();
        if(!who){Con_Printf("dbg cast: the soul trap's look plays at an actor: none in front within 600 units\n");return;}
        Con_Printf(AW_MagicSoulTrapLook(EDICT_NUM(who)->v.origin)?"The soul trap's look at the actor in front\n":
                   "dbg cast: every look slot is in use\n");
        return;
    }
    for(i=2;i<Cmd_Argc();i++){
        a=Cmd_Argv(i);
        if(!Q_strcasecmp(a,"target"))mode=MODE_TARGET;
        else if(!Q_strcasecmp(a,"touch"))mode=MODE_TOUCH;
        else if(!Q_strcasecmp(a,"self"))mode=MODE_SELF;
        else if(!Q_strcasecmp(a,"fail"))mode=MODE_FAIL;
        else if(!Q_strcasecmp(a,"npc")){
            if(!(caster=npc_caster())){Con_Printf("dbg cast: no actor in front within 600 units\n");return;}
        }
        else if(!Q_strcasecmp(a,"repeat"))repeat=1;
        else if(!Q_strcasecmp(a,"area") && i+1<Cmd_Argc() && AW_MagicNumber(Cmd_Argv(i+1),&area) && area>=0 && area<=100)i++;
        else if(!Q_strcasecmp(a,"dur") && i+1<Cmd_Argc() && AW_MagicNumber(Cmd_Argv(i+1),&dur) && dur>=0 && dur<=120)i++;
        else if(!Q_strcasecmp(a,"shape") && i+1<Cmd_Argc() &&
                (!Q_strcasecmp(Cmd_Argv(i+1),shapes[0]) || !Q_strcasecmp(Cmd_Argv(i+1),shapes[1]))){
            shape=Q_strcasecmp(Cmd_Argv(i+1),shapes[0])?AW_MAGIC_SHAPE_SPHERE:AW_MAGIC_SHAPE_EGG;i++;
        }
        else{Con_Printf("Usage: dbg cast NAME [target | touch | self | fail] [npc] [area FEET] [dur SECONDS] [shape egg|sphere] [repeat]; dbg cast list / stop / orb N / shell egg|sphere / view tint|veil\n");return;}
    }
    for(i=0;i<CASTS;i++)if(!casts[i].used){slot=i;break;}
    if(slot<0){Con_Printf("dbg cast: %d casts already alive\n",CASTS);return;}
    memset(&casts[slot],0,sizeof(cast_t));
    casts[slot].used=1;casts[slot].fx=fx;casts[slot].mode=mode;casts[slot].repeat=repeat;casts[slot].area=area;
    casts[slot].start=cl.time;casts[slot].caster=caster;casts[slot].shape=shape;
    /* the hit shell's time on the target: dur S, else HOLD_DEFAULT for an effect whose record keeps its hit visual
     * for the duration (ContinuousVfx: shields, levitate, light ...), else the passing orb */
    casts[slot].duration=dur>=0?dur:(table->fx[fx].flags&AW_MAGIC_CONTINUOUS_VFX)?HOLD_DEFAULT:0;
    if(!aim(&casts[slot])){casts[slot].used=0;Con_Printf("dbg cast: the caster is gone\n");return;}
    animate(&casts[slot]);
    if(last_world!=cl.worldmodel){last_world=cl.worldmodel;last_time=cl.time;}
    /* the label on screen (notify line): who casts what */
    if(caster){
        edict_t *e=EDICT_NUM(caster);const char *who=e->v.netname?pr_strings+e->v.netname:"";
        Con_Printf("%s casts %s (%s) at you%s\n",*who?who:"An actor",table->fx[fx].name,
                   AW_MagicSchoolName(table->fx[fx].school),repeat?", repeating":"");
    }else Con_Printf("You cast %s (%s)%s%s\n",table->fx[fx].name,AW_MagicSchoolName(table->fx[fx].school),
                     mode==MODE_FAIL?": the spell fails":"",repeat?", repeating":"");
}
/* PLAYER-CASTING-59 (aw_cast.c): the look of the player's real cast of effect MGEF on RANGE (0 self, 1 touch, 2
 * target; FAIL: the failure's sound only), as dbg cast plays it; an effect the table has no look for takes the first
 * of its school's. The bolt seen here is the look only: the spell's own bolt is aw_cast.c's. 0 when nothing plays. */
/* CAST-EGG-SYNC-62: one look of CASTER (0 the player, else an actor's edict at the player). HELD: the look starts with
 * the cast animation (the hand glow, the cast sound, the orb or egg around the caster, all on this frame) and waits for
 * AW_MagicCastLookRelease, called on the frame the spell itself leaves; else it times its own release (the old one-call
 * look of items and dbg cast). Returns the cast's handle (slot + 1), 0 when nothing plays. */
static int look_begin(int caster,int mgef,int range,int fail,float area,int held) {
    int i,fx=-1,slot=-1;aw_mgef_t m;
    if(!aw_magic_fx.value || mgef<0 || !sv.active || svs.maxclients!=1 || !sv_player || !load_table())return 0;
    for(i=0;i<table->effects;i++)if(table->fx[i].mgef==mgef){fx=i;break;}
    if(fx<0 && AW_ActorMagicEffect(mgef,&m))for(i=0;i<table->effects;i++)if(table->fx[i].school==m.school){fx=i;break;}
    if(fx<0)return 0;
    if(table->fx[fx].mgef==AW_MAGIC_SOUL_TRAP_LOOK)return 0;   /* ENCHANTING-61: no cast; never a school's stand-in */
    for(i=0;i<CASTS;i++)if(!casts[i].used){slot=i;break;}
    if(slot<0)return 0;
    memset(&casts[slot],0,sizeof(cast_t));
    casts[slot].used=1;casts[slot].fx=fx;casts[slot].area=area;casts[slot].start=cl.time;casts[slot].shape=-1;
    casts[slot].caster=caster;
    casts[slot].mode=fail?MODE_FAIL:range==0?MODE_SELF:range==1?MODE_TOUCH:MODE_TARGET;
    casts[slot].duration=(table->fx[fx].flags&AW_MAGIC_CONTINUOUS_VFX)?HOLD_DEFAULT:0;
    if(!aim(&casts[slot])){casts[slot].used=0;return 0;}
    animate(&casts[slot]);casts[slot].f_anim=host_framecount;
    if(held)casts[slot].release=AW_MAGIC_HELD_RELEASE;   /* the caller releases it (AW_MagicCastRelease's rule) */
    if(last_world!=cl.worldmodel){last_world=cl.worldmodel;last_time=cl.time;}
    look_starts+=held!=0;
    return slot+1;
}
int AW_MagicCastLook(int mgef,int range,int fail,float area) {return look_begin(0,mgef,range,fail,area,0)!=0;}
int AW_MagicCastLookStart(int caster,int mgef,int range,float area) {return look_begin(caster,mgef,range,0,area,1);}
/* POISON-HIT-VISUAL-69 (aw_cast.h): the hit look of effect MGEF on the one it landed on (ON; NULL: the player), from
 * any route (aw_mwhost.c AW_MwscriptLand: a spell, a trap, a potion, a strike, a script's Cast): the effect's own hit
 * sprite and particles, its hit sound and the shell on that body, held SECONDS for an effect whose record keeps its hit
 * model for the duration (OpenMW 0.53 spellcasting.cpp playEffects, spelleffects.cpp 1351-1358). Nothing when the
 * looks are off (aw_magic_fx 0; the game's default settings turn them on, config/game.cfg), when a look already shows
 * this hit (AW_MagicHitCovered: the cast's own look of a spell, which lands its hit itself), or when every slot is in
 * use. Cost: one of the looks' CASTS slots for the hit's time, nothing resident beyond the table the first look loads. */
int AW_MagicHitLook(edict_t *on,int mgef,float seconds) {
    int i,fx=-1,slot=-1,n;edict_t *t;cast_t *c;aw_mgef_t m;
    if(!aw_magic_fx.value || mgef<0 || !sv.active || svs.maxclients!=1 || !sv_player || !load_table())return 0;
    t=on?on:sv_player;
    if(t->free)return 0;
    for(i=0;i<table->effects;i++)if(table->fx[i].mgef==mgef){fx=i;break;}
    if(fx<0 && AW_ActorMagicEffect(mgef,&m))for(i=0;i<table->effects;i++)if(table->fx[i].school==m.school){fx=i;break;}
    if(fx<0)return 0;
    if(table->fx[fx].mgef==AW_MAGIC_SOUL_TRAP_LOOK)return 0;   /* ENCHANTING-61: the trap's own, never a school's stand-in */
    n=NUM_FOR_EDICT(t);
    for(i=0;i<CASTS;i++){
        c=&casts[i];
        if(!c->used)continue;
        if(AW_MagicHitCovered(c->mode==MODE_HIT?AW_MAGIC_LOOK_HIT:c->mode==MODE_FAIL?AW_MAGIC_LOOK_FAIL:AW_MAGIC_LOOK_CAST,
                              c->fx,c->landed,c->target,fx,n)){hit_covered++;return 0;}
    }
    for(i=0;i<CASTS;i++)if(!casts[i].used){slot=i;break;}
    if(slot<0)return 0;
    c=&casts[slot];memset(c,0,sizeof(*c));
    c->used=1;c->fx=fx;c->mode=MODE_HIT;c->start=c->land=cl.time;c->shape=-1;c->begun=1;c->landed=1;
    c->duration=AW_MagicHitHold((table->fx[fx].flags&AW_MAGIC_CONTINUOUS_VFX)!=0,seconds,HOLD_DEFAULT);
    /* the particles' axes from the view; the hit at the middle of the body it landed on, followed by its shell */
    AngleVectors(cl.viewangles,c->forward,c->right,c->up);
    VectorCopy(sv_player->v.origin,c->eye);c->eye[2]+=sv_player->v.view_ofs[2];
    c->hit_actor=1;c->target=n;c->hit_height=t->v.maxs[2]-t->v.mins[2];
    if(c->hit_height<8)c->hit_height=33;          /* an empty hull: a standard character's height (aim's rule) */
    VectorCopy(t->v.origin,c->hit);c->hit[2]+=(t->v.mins[2]+t->v.maxs[2])*.5f;
    VectorCopy(c->hit,c->where);
    if(t==sv_player)view_hit(c);                  /* seen from his own eyes: the small burst before the view */
    if(last_world!=cl.worldmodel){last_world=cl.worldmodel;last_time=cl.time;}
    hit_looks++;
    return slot+1;
}
/* ENCHANTING-61 (aw_cast.h; aw_soulgem.c AW_SoulGemTrap, dbg cast soultrap): the soul trap's look where a soul was
 * trapped. OpenMW 0.53 actors.cpp soulTrap 219-226 (read, not copied): the model of the masters' static VFX_Soul_Trap
 * spawned at the creature's position, beside the `conjuration hit` sound (aw_soulgem.c plays it); no such static, no
 * look (its if (fx)). Here the table's soul trap look (tools/prepare_magic.py, from that static) plays as a landing at
 * ORIGIN: its hit sprite and particles for the look's length, no sound of its own, no shell (hit_height 0). 0 when the
 * looks are off, the table has no such look (counted) or every slot is in use. Cost: one of the looks' CASTS slots
 * for the look's length; nothing resident. */
int AW_MagicSoulTrapLook(const float origin[3]) {
    int i,fx,slot=-1;cast_t *c;
    if(!aw_magic_fx.value || !origin || !sv.active || svs.maxclients!=1 || !sv_player || !load_table())return 0;
    if((fx=AW_MagicSoulTrap(table))<0){soul_trap_none++;return 0;}
    for(i=0;i<CASTS;i++)if(!casts[i].used){slot=i;break;}
    if(slot<0)return 0;
    c=&casts[slot];memset(c,0,sizeof(*c));
    c->used=1;c->fx=fx;c->mode=MODE_HIT;c->start=c->land=cl.time;c->shape=-1;c->begun=1;c->landed=1;
    AngleVectors(cl.viewangles,c->forward,c->right,c->up);
    VectorCopy(sv_player->v.origin,c->eye);c->eye[2]+=sv_player->v.view_ofs[2];
    c->hit_actor=1;   /* the hit phase plays at HIT; no target and no height: no shell */
    for(i=0;i<3;i++)c->hit[i]=origin[i];
    VectorCopy(c->hit,c->where);
    if(last_world!=cl.worldmodel){last_world=cl.worldmodel;last_time=cl.time;}
    soul_trap_looks++;
    return slot+1;
}
/* MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76 (aw_cast.h; aw_cast.c burst): the area burst of effect MGEF with an area of FEET
 * where a strike, a round, a Touch or a landing at once reached (AT). OpenMW 0.53 spellcasting.cpp explodeSpell 63-92
 * (read, not copied) spawns, for every effect with an area, its record's area model (VFX_DefaultArea without one) at the
 * hit position scaled by the area times 2, and plays its area sound there (the record's ASND, else its school's), whether
 * anyone is near or not. Here the table's look of that effect (its school's first when it has none) plays as a landing
 * at AT: the area phase alone, scaled by AW_MagicAreaScale and with its area sound on the landing frame (the landing's
 * rule: an area above 0), no hit and no shell (the landings show their own). 0 when the looks are off, the effect has no
 * look in the table or every slot is in use. Cost: one of the looks' CASTS slots for the area phase's length; nothing
 * resident. */
int AW_MagicAreaLook(const float at[3],int mgef,float feet) {
    int i,fx=-1,slot=-1;cast_t *c;aw_mgef_t m;
    if(!aw_magic_fx.value || !at || !(feet>0) || mgef<0 || !sv.active || svs.maxclients!=1 || !sv_player || !load_table())
        return 0;
    for(i=0;i<table->effects;i++)if(table->fx[i].mgef==mgef){fx=i;break;}
    if(fx<0 && AW_ActorMagicEffect(mgef,&m))   /* the soul trap's look is never a school's stand-in */
        for(i=0;i<table->effects;i++)if(table->fx[i].school==m.school && table->fx[i].mgef!=AW_MAGIC_SOUL_TRAP_LOOK){fx=i;break;}
    if(fx<0 || table->fx[fx].mgef==AW_MAGIC_SOUL_TRAP_LOOK)return 0;
    for(i=0;i<CASTS;i++)if(!casts[i].used){slot=i;break;}
    if(slot<0)return 0;
    c=&casts[slot];memset(c,0,sizeof(*c));
    c->used=1;c->fx=fx;c->mode=MODE_HIT;c->start=c->land=cl.time;c->shape=-1;c->begun=1;c->landed=1;c->area=feet;
    AngleVectors(cl.viewangles,c->forward,c->right,c->up);
    VectorCopy(sv_player->v.origin,c->eye);c->eye[2]+=sv_player->v.view_ofs[2];
    for(i=0;i<3;i++)c->hit[i]=c->where[i]=at[i];   /* hit_actor 0: no hit phase; the area plays at WHERE */
    if(last_world!=cl.worldmodel){last_world=cl.worldmodel;last_time=cl.time;}
    area_looks++;
    return slot+1;
}
/* TELEKINESIS-EFFECT-73 (aw_cast.h): the glow of a door used through Telekinesis. OpenMW 0.53 mwclass/door.cpp 125-139
 * (read, not copied) lays the effect record's colour over the door's mesh for 1 second (addSpellCastGlow); a door here
 * is a brush or a placement without such a tint, so the glow is particles of that colour over its box, GLOW_ROWS high
 * by GLOW_COLUMNS across its width, living SECONDS. The colour: the effect's own look in the table, else its school's
 * (the table holds the looks dbg cast fires, tools/prepare_magic.py EFFECTS, one a school at least: none is
 * Telekinesis's; Mysticism's is Dispel's, its record's colour 255 223 255, within 11 of Telekinesis's 255 221 244). Cost: GLOW_ROWS x GLOW_COLUMNS x GLOW_EACH particles of r_part.c's pool for
 * SECONDS; nothing resident. */
#define GLOW_ROWS 6
#define GLOW_COLUMNS 4
#define GLOW_EACH 3
int AW_MagicGlow(const float mins[3],const float maxs[3],int mgef,float seconds) {
    int i,j,k,fx=-1,started=0;aw_mgef_t m;float at[3],spread,width;const unsigned char *rgb;
    static const float still[3]={0,0,0};
    if(!aw_magic_fx.value || !mins || !maxs || !(seconds>0) || !load_table())return 0;
    for(i=0;i<table->effects;i++)if(table->fx[i].mgef==mgef){fx=i;break;}
    if(fx<0 && AW_ActorMagicEffect(mgef,&m))   /* ENCHANTING-61: the soul trap's look is never a school's stand-in */
        for(i=0;i<table->effects;i++)if(table->fx[i].school==m.school && table->fx[i].mgef!=AW_MAGIC_SOUL_TRAP_LOOK){fx=i;break;}
    if(fx<0)return 0;
    rgb=table->fx[fx].rgb;
    width=(float)sqrt((maxs[0]-mins[0])*(maxs[0]-mins[0])+(maxs[1]-mins[1])*(maxs[1]-mins[1]));
    spread=width/(GLOW_COLUMNS*2);if(spread<1)spread=1;
    for(j=0;j<GLOW_ROWS;j++)for(k=0;k<GLOW_COLUMNS;k++){
        /* across the box's width (its diagonal on the ground: a door is thin one way) and up its height */
        at[0]=mins[0]+(maxs[0]-mins[0])*(k+.5f)/GLOW_COLUMNS;at[1]=mins[1]+(maxs[1]-mins[1])*(k+.5f)/GLOW_COLUMNS;
        at[2]=mins[2]+(maxs[2]-mins[2])*(j+.5f)/GLOW_ROWS;
        started+=AW_FxParticles(at,GLOW_EACH,spread,still,2,seconds,rgb[0],rgb[1],rgb[2],0);
    }
    glows++;glow_particles+=(unsigned long)started;
    return started;
}
/* OK 1: the spell left on this frame: the bolt, the touch or the self hit from now; 0: the cast failed: the school's
 * failure sound now and the look ends; -1: the cast was dropped, the look ends */
void AW_MagicCastLookRelease(int handle,int ok) {
    cast_t *c;
    if(handle<1 || handle>CASTS || !(c=&casts[handle-1])->used || c->release<AW_MAGIC_HELD_RELEASE)return;
    if(ok>0){c->release=AW_MagicCastRelease((float)(cl.time-c->start));look_releases++;return;}
    if(ok<0){c->used=0;return;}   /* the cast was dropped: the look ends quietly */
    c->mode=MODE_FAIL;c->start=cl.time;c->release=0;c->repeat=0;c->fail_done=0;look_fails++;
}
void AW_MagicInit(void) {
    Cvar_RegisterVariable(&aw_magic_fx);
    Cvar_RegisterVariable(&aw_magic_orb);
    aw_view_tint=view_tint;
    Cmd_AddCommand("aw_magicfx",command);
    /* SAVE-STATE-PARITY-73: a load takes the selected spell and the used powers back (aw_cast.c, the aw_magicfx words'
     * module); set at the start-up, so the first load after it has them too (AW_CastFrame runs with a game only) */
    {extern void (*aw_save_cast_loaded)(void);aw_save_cast_loaded=AW_CastLoaded;}
}
