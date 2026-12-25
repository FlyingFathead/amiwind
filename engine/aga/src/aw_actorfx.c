/* SPDX-License-Identifier: GPL-2.0-or-later
 * Effect parts of a skeletal actor's model, the engine glue (aw_actorfx.h; docs/SCRIPTED_ACTORS.md "The Heart's
 * effects"). HEART-OF-LORKHAN-LOOK-62: the Heart of Lorkhan's shells, its death's rays and glows and its bursts.
 *
 * aw_actorfx 1 (the default, saved): a model whose layout names an effects record has its parts drawn; 0: none.
 * Nothing is loaded or drawn for a model without a record: with no record named this level the frame's call returns
 * at once. A record and its sprite are read the first time its model is seen (one Con_Printf line with their bytes)
 * into blocks of their own (aw_tryalloc.h), and freed when the next level's models are prepared (aw_anim.c's level
 * change hook) or the client's world changes; they are never in the Hunk, so leaving the room gives them back.
 * The sprite is decoded by the engine's own sprite loader into its block (Mod_LoadSpriteInto, as CHIM's streamed
 * statics); its model is in no model list, so nothing else can hold it. */
#include "quakedef.h"
#include "aw_actorfx.h"
#include "aw_magic.h"
#include "aw_tryalloc.h"

int Mod_LoadSpriteInto(model_t *mod,void *(*alloc)(void *context,int size),void *context);
int AW_UIColor(int r,int g,int b);
int AW_FxEmit(const aw_magic_emitter_t *e,const float centre[3],int n);
/* aw_anim.c: the layout reader hands each model's layout text here, and the level change */
extern void (*aw_anim_layout_hook)(model_t *m,const char *text);
extern void (*aw_anim_level_hook)(void);

#define MODELS 4                /* models with an effects record a level */
#define SLOTS 8                 /* entities whose bursts are followed at once */

typedef struct {
    model_t *model;             /* the actor's model (the server's and the client's share mod_known) */
    char path[AW_AFX_PATH];     /* the record */
    int used,stale,bad;         /* stale: registered on an earlier level; bad: refused, never tried again */
    unsigned char *raw;         /* the record read */
    aw_afx_t *afx;
    model_t *sprite;            /* the sprite's model, its decoded data in the same block */
    aw_magic_emitter_t *em;     /* one per part (bursts only) */
    long bytes;
} afx_model_t;
typedef struct {
    int number;                 /* cl_entities index + 1, 0 free */
    afx_model_t *model;
    int frame;                  /* host frame seen last */
    unsigned char share[AW_AFX_PARTS];
} afx_slot_t;
typedef struct {byte *base;int size,used;} afx_bump_t;

cvar_t aw_actorfx={"aw_actorfx","1",true};
static afx_model_t models[MODELS];
static afx_slot_t slots[SLOTS];
static int listening;          /* entries in use: 0 = the frame's call costs nothing */
static model_t *last_world;
static int host_frames;
static unsigned long frame_sprites,frame_particles,loads;

static void release(afx_model_t *m) {
    free(m->raw);free(m->afx);free(m->sprite);free(m->em);
    memset(m,0,sizeof(*m));
}
/* the next level's models are being prepared (aw_anim.c level_check): every entry is from the level before. Their
 * blocks are given back at the next frame's call, before it draws (a sprite of this frame may still be listed). */
static void level(void) {
    int k;
    for(k=0;k<MODELS;k++)if(models[k].used)models[k].stale=1;
    memset(slots,0,sizeof(slots));
}
/* a layout naming a record: the model's entry for this level (read at its first sight, in this level's palette) */
static void layout(model_t *model,const char *text) {
    char path[AW_AFX_PATH];int k,free_at=-1;
    if(!model || !AW_AfxLayoutWord(text,path,sizeof(path)))return;
    for(k=0;k<MODELS;k++){
        afx_model_t *m=&models[k];
        if(m->used && !m->stale && m->model==model && !strcmp(m->path,path))return;
    }
    for(k=0;k<MODELS && free_at<0;k++)if(!models[k].used)free_at=k;
    for(k=0;k<MODELS && free_at<0;k++)if(models[k].stale && !models[k].raw)free_at=k;
    if(free_at<0){Con_Printf("Actor effects %s: %d models with effects this level already\n",path,MODELS);return;}
    release(&models[free_at]);
    models[free_at].model=model;models[free_at].used=1;
    Q_strncpy(models[free_at].path,path,sizeof(models[free_at].path)-1);
    listening=1;
}

static void *bump(void *context,int size) {
    afx_bump_t *b=context;int at=(b->used+7)&~7;
    if(size<0 || at>b->size-size)return NULL;
    b->used=at+size;memset(b->base+at,0,(size_t)size);
    return b->base+at;
}
static unsigned char *read_file(const char *path,int *size) {
    FILE *f=NULL;unsigned char *raw;int n=COM_FOpenFile((char *)path,&f);
    *size=0;
    if(!f)return NULL;
    if(n<1 || !(raw=AW_TryMalloc((unsigned long)n))){fclose(f);return NULL;}
    if(fread(raw,1,(size_t)n,f)!=(size_t)n){fclose(f);free(raw);return NULL;}
    fclose(f);*size=n;
    return raw;
}
static int refuse(afx_model_t *m,const char *why) {
    Con_Printf("Actor effects %s: %s, not drawn\n",m->path,why);
    free(m->raw);free(m->afx);free(m->sprite);free(m->em);
    m->raw=NULL;m->afx=NULL;m->sprite=NULL;m->em=NULL;m->bad=1;
    return 0;
}
static int load(afx_model_t *m) {
    char why[48];int size,spr_size,k,i;unsigned char *spr;long need;afx_bump_t b;
    if(m->bad)return 0;
    if(!(m->raw=read_file(m->path,&size)))return refuse(m,"the record is missing");
    if(!(m->afx=AW_TryMalloc(sizeof(aw_afx_t))))return refuse(m,"no memory for the record");
    if(!AW_AfxRead(m->afx,m->raw,size,why,sizeof(why)))return refuse(m,why);
    if(!(m->em=AW_TryCalloc((unsigned long)m->afx->parts,sizeof(aw_magic_emitter_t))))return refuse(m,"no memory");
    for(k=0;k<m->afx->parts;k++){
        const aw_afx_part_t *p=&m->afx->part[k];aw_magic_emitter_t *e=&m->em[k];
        if(p->kind!=AW_AFX_KIND_BURST)continue;
        e->count=p->count;e->life=p->life;e->life_rand=p->life_rand;e->speed=p->speed;e->speed_rand=p->speed_rand;
        e->axis[2]=1;e->spread=50;e->gravity=p->flags&AW_AFX_FALLS?1:0;   /* every direction (the builder's rule) */
        for(i=0;i<3;i++)e->jitter[i]=p->jitter[i];
        for(i=0;i<AW_AFX_RAMP;i++){
            memcpy(e->ramp[i],p->ramp[i],3);
            e->index[i]=(unsigned char)AW_UIColor(p->ramp[i][0],p->ramp[i][1],p->ramp[i][2]);
        }
    }
    m->bytes=size+(long)sizeof(aw_afx_t)+(long)m->afx->parts*(long)sizeof(aw_magic_emitter_t);
    if(m->afx->sprite_frames>0){
        /* the file checked whole first: the loader's blocks are then exactly the bound (it ends the game when a
         * block does not fit, model.c AW_SpriteAlloc) */
        if(!(spr=read_file(m->afx->sprite,&spr_size)))return refuse(m,"the sprite is missing");
        k=AW_AfxSpriteCheck(spr,spr_size,m->afx->sprite_frames,m->afx->side);
        free(spr);
        if(!k)return refuse(m,"the sprite is not the record's");
        need=AW_AfxSpriteBytes(m->afx->sprite_frames,m->afx->side,r_pixbytes,(int)sizeof(msprite_t),
                               (int)sizeof(mspriteframedesc_t),(int)sizeof(mspriteframe_t));
        if(need<0 || need>0x7fffffffL-(long)sizeof(model_t))return refuse(m,"the sprite's size");
        if(!(m->sprite=AW_TryMalloc((unsigned long)sizeof(model_t)+(unsigned long)need)))
            return refuse(m,"no memory for the sprite");
        memset(m->sprite,0,sizeof(model_t));
        Q_strncpy(m->sprite->name,m->afx->sprite,sizeof(m->sprite->name)-1);
        b.base=(byte *)(m->sprite+1);b.size=(int)need;b.used=0;
        if(!Mod_LoadSpriteInto(m->sprite,bump,&b) || m->sprite->type!=mod_sprite)return refuse(m,"the sprite not loaded");
        m->bytes+=(long)sizeof(model_t)+need;
    }
    loads++;
    Con_Printf("Actor effects %s: %d parts, %d sprite frames, %ld bytes\n",m->path,m->afx->parts,m->afx->sprite_frames,
               m->bytes);
    return 1;
}

static afx_model_t *model_of(const model_t *model) {
    int k;
    for(k=0;k<MODELS;k++)if(models[k].used && !models[k].stale && models[k].model==model)return &models[k];
    return NULL;
}
static afx_slot_t *slot_of(const entity_t *e,afx_model_t *m) {
    int k,number,old=-1;
    if(e<cl_entities || e>=cl_entities+MAX_EDICTS)return NULL;   /* a server entity only */
    number=(int)(e-cl_entities)+1;
    for(k=0;k<SLOTS;k++)if(slots[k].number==number && slots[k].model==m)return &slots[k];
    for(k=0;k<SLOTS;k++)if(!slots[k].number || host_frames-slots[k].frame>2){old=k;break;}
    if(old<0)return NULL;
    memset(&slots[old],0,sizeof(slots[old]));
    slots[old].number=number;slots[old].model=m;slots[old].frame=-1;
    return &slots[old];
}

static void draw(entity_t *e,afx_model_t *m) {
    const aw_afx_t *a=m->afx;vec3_t ang,fwd,right,up,at,to;float s[3],len,step,w;int k,i,b,first;
    afx_slot_t *slot=slot_of(e,m);
    VectorCopy(e->angles,ang);ang[PITCH]=-ang[PITCH];   /* as the alias transform (r_alias.c) */
    AngleVectors(ang,fwd,right,up);
    for(k=0;k<3;k++)s[k]=R_AliasAxisScale(e,k);
    first=slot && slot->frame<0;
    for(k=0;k<a->parts;k++){
        const aw_afx_part_t *p=&a->part[k];
        b=AW_AfxByte(a,k,e->frame);
        for(i=0;i<3;i++)at[i]=e->origin[i]+fwd[i]*p->offset[0]*s[0]-right[i]*p->offset[1]*s[1]+up[i]*p->offset[2]*s[2];
        if(p->kind==AW_AFX_KIND_SPRITE){
            if(b==AW_AFX_HIDDEN || !m->sprite)continue;
            /* a shell's front layer: toward the view by its push, at the angle the shell covers from the view */
            VectorSubtract(r_refdef.vieworg,at,to);
            len=(float)sqrt(DotProduct(to,to));
            w=AW_AfxCardWidth(p->width*s[0],p->push*s[0],len,&step);
            if(step>0)VectorMA(at,step/len,to,at);
            frame_sprites+=AW_FxSprite(m->sprite,at,w,b);
        }else if(slot){
            int n=first?0:AW_AfxBurst(p->count,slot->share[k],b);
            slot->share[k]=(unsigned char)b;
            if(n>0)frame_particles+=AW_FxEmit(&m->em[k],at,n);
        }
    }
    if(slot)slot->frame=host_frames;
}

void AW_ActorFxUpdate(void) {
    int i,k,n;
    if(!listening)return;
    host_frames++;
    for(k=0,listening=0;k<MODELS;k++){
        if(models[k].used && models[k].stale)release(&models[k]);
        if(models[k].used)listening=1;
    }
    if(!listening || !aw_actorfx.value || cls.state!=ca_connected || !cl.worldmodel)return;
    if(cl.worldmodel!=last_world){memset(slots,0,sizeof(slots));last_world=cl.worldmodel;}
    frame_sprites=frame_particles=0;
    n=cl_numvisedicts;   /* the frame's entities; the sprites added below come after them */
    for(i=0;i<n;i++){
        entity_t *e=cl_visedicts[i];afx_model_t *m;
        if(!e || !e->model || e->model->type!=mod_alias || !(m=model_of(e->model)))continue;
        if(!m->afx && !load(m))continue;
        draw(e,m);
    }
}

void AW_ActorFxInit(void) {
    Cvar_RegisterVariable(&aw_actorfx);
    aw_anim_layout_hook=layout;
    aw_anim_level_hook=level;
}
