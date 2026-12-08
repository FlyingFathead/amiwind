/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_npc_face.c with aw_speech.c, aw_talkpack.c and aw_skel.c (NPC-STRIP-ALL-72, NPC-TALK-MOUTH-STILL-69): a
 * character-creation person drawn from parts alive keeps the face its own model shows. A 21-frame np_ model's face
 * frames written here (a mouth vertex its talk frames 9..11 move down, a lid vertex its blink frame 12 moves down, a
 * still vertex beside the mouth, a far one) and a body composed from parts with a vertex at the mouth, the lid and the
 * far one, drawn at the race's scale (0.9, 0.9, 1.1): the np_ frames map onto the parts' table as the bake sampled
 * them; a voice line on the person's entity puts that entity at frame 8 + the voice's level (AW_SpeechRelink); the copy
 * drawn in its place keys its pose by that level (above the talk pack's three) and its mouth vertex moves down with
 * it, further at each level; its lid moves with the blink; the far vertex never moves, and nothing moves at the shut
 * frame 8, nor on the person's own entity (its own model's frames do it). Before: no such person was drawn from parts,
 * and without the face nothing of the copy moves. The same on the 16-bit grid (AW_TalkApplyOf16, AW_FaceTransfer16,
 * AW_FaceApply16: the method aw_pose16 1, ACTOR-POSED-VERTS-16BIT-72), where the mouth keeps its depth. */
#include "quakedef.h"
#include "aw_skel.h"
#include "aw_skel16.h"
#include "aw_npc_face.h"
#include <assert.h>
int soundtime;client_state_t cl;entity_t cl_entities[MAX_EDICTS];
double S_SceneVoiceRemaining(void){return 0;}
int COM_FOpenFile(char *s,FILE **f){(void)s;*f=NULL;return -1;}   /* no .lip beside the line, no talk pack */
void Con_Printf(char *fmt,...){(void)fmt;}
void Con_DPrintf(char *fmt,...){(void)fmt;}
extern cvar_t aw_speech_envelope;
void AW_SpeechStartPcm(int,int,const char *,int,int,int,int,const void *,int);
extern const entity_t *(*aw_talk_original)(const entity_t *e);
extern const aw_face_source_t *(*aw_talk_face_of)(const entity_t *e,float actor[3]);
int AW_TalkLevelOf(const entity_t *e);
int AW_TalkApplyOf(const entity_t *e,const void *hdr,const aw_skel_block_t *block,const float world[][3][4],
                   unsigned char *out);
int AW_TalkApplyOf16(const entity_t *e,const void *hdr,const aw_skel_block_t *block,const float world[][3][4],
                     aw_trivertx16_t *out);
static int absi(int v){return v<0?-v:v;}
/* ACTOR-POSED-VERTS-16BIT-72: a vertex kept on the 16-bit grid (the same words, to one step of float rounding) */
static int kept16(const aw_trivertx16_t *a,const aw_trivertx16_t *b){
    return absi((int)a->v[0]-b->v[0])<=1 && absi((int)a->v[1]-b->v[1])<=1 && absi((int)a->v[2]-b->v[2])<=1;
}

#define NV_NP 4
#define NV_BODY 3
enum {MOUTH,LID,FAR_,STILL};       /* the np_ model's vertices; the body has the first three */
static const float np_scale[3]={.1f,.1f,.1f},np_origin[3]={-10,-10,0};
static const float body_scale[3]={.2f,.2f,.2f},body_origin[3]={-20,-20,-5},actor_now[3]={.9f,.9f,1.1f};
static const float np_at[NV_NP][3]={{0,0,10},{1,0,12},{8,0,0},{.5f,0,10}};
/* aw_npc_parts.c's answers: COPY is drawn in the place of client entity 7, a character-creation person */
static entity_t copy,stray;static aw_face_source_t src;
static const entity_t *original_of(const entity_t *e){return e==&copy?&cl_entities[7]:NULL;}
static const aw_face_source_t *face_of(const entity_t *e,float actor[3]){
    if(e!=&copy)return NULL;
    actor[0]=actor_now[0];actor[1]=actor_now[1];actor[2]=actor_now[2];
    return &src;
}
static void be16(unsigned char *p,int v){p[0]=(unsigned char)((unsigned)v>>8);p[1]=(unsigned char)v;}
static int round_of(float v){return (int)(v+.5f);}
/* 2 s at 11025, 0.4 s each: silence, then square waves of 33, 60 and 100: the mouth levels 0, 1, 2, 3, 3 */
static signed char pcm8[22050];
static int at_bin(int start,int bin){return start+bin*441+220;}
int main(void){
    static model_t np,body_model;static float world[AW_SKEL_MAX_BONES][3][4];
    static struct {aliashdr_t h;mdl_t m;} hdr;
    unsigned char np_frames[1+AW_FACE_LEVELS][NV_NP*4],verts[NV_BODY*AW_SKEL_VERT_BYTES],normals[NV_BODY*4];
    unsigned char shut[NV_BODY*4],out[NV_BODY*4],talk[4][NV_BODY*4];
    aw_trivertx16_t shut16[NV_BODY],out16[NV_BODY];float depth,exact;
    const unsigned char *frames[1+AW_FACE_LEVELS];aw_skel_block_t block;int i,k,l,start,before;

    /* the frames: the face's level of each np_ frame, and the parts' table frame each stands for (tools/npc_faces.py
     * actor_samples: idle i at the idle group's i/8, walk i at the walk loop's i/8, the face frames at idle[0]) */
    assert(AW_FaceLevel(8)==0 && AW_FaceLevel(9)==1 && AW_FaceLevel(10)==2 && AW_FaceLevel(11)==3 &&
           AW_FaceLevel(12)==4 && AW_FaceLevel(0)==0 && AW_FaceLevel(7)==0 && AW_FaceLevel(13)==0);
    assert(AW_FaceTableFrame(0,100,140,200,232)==100 && AW_FaceTableFrame(3,100,140,200,232)==115 &&
           AW_FaceTableFrame(7,100,140,200,232)==135);
    for(i=8;i<=12;i++)assert(AW_FaceTableFrame(i,100,140,200,232)==100);
    assert(AW_FaceTableFrame(13,100,140,200,232)==200 && AW_FaceTableFrame(16,100,140,200,232)==212 &&
           AW_FaceTableFrame(20,100,140,200,232)==228);
    assert(AW_FaceTableFrame(21,100,140,200,232)==-1 && AW_FaceTableFrame(-1,100,140,200,232)==-1);
    assert(AW_FaceTableFrame(3,-1,-1,200,232)==-1 && AW_FaceTableFrame(14,100,140,-1,-1)==-1);

    /* the np_ model's frames 8..12: the mouth 0.5 units lower at each talk level, the lid 0.5 lower in the blink */
    for(l=0;l<=AW_FACE_LEVELS;l++){
        for(i=0;i<NV_NP;i++){
            for(k=0;k<3;k++)np_frames[l][4*i+k]=(unsigned char)round_of((np_at[i][k]-np_origin[k])/np_scale[k]);
            np_frames[l][4*i+3]=0;
        }
        if(l>=1 && l<=3)np_frames[l][4*MOUTH+2]=(unsigned char)(np_frames[l][4*MOUTH+2]-5*l);
        if(l==4)np_frames[l][4*LID+2]=(unsigned char)(np_frames[l][4*LID+2]-5);
        frames[l]=np_frames[l];
    }
    /* the face: the two vertices that move and the still one beside them; not the far one */
    assert(AW_FaceSource(frames,NV_NP,np_scale,np_origin,&src)==3 && src.n==3 && src.id==0);
    src.id=1;
    /* a model whose face frames do not move shows no face */
    {aw_face_source_t none;const unsigned char *same[1+AW_FACE_LEVELS];
     for(l=0;l<=AW_FACE_LEVELS;l++)same[l]=np_frames[0];
     assert(AW_FaceSource(same,NV_NP,np_scale,np_origin,&none)==0);}

    /* the body: one bone, the identity; each vertex where the np_ model's is drawn (its place over the race's scale) */
    memset(verts,0,sizeof(verts));memset(normals,0,sizeof(normals));
    for(i=0;i<NV_BODY;i++){
        unsigned char *p=verts+i*AW_SKEL_VERT_BYTES;
        p[0]=0;p[1]=AW_SKEL_NONE;
        for(k=0;k<3;k++)be16(p+4+2*k,round_of(np_at[i][k]/actor_now[k]*64.0f));
    }
    memset(&block,0,sizeof(block));
    block.rest_scale=1.0f/64;block.verts=NV_BODY;block.frames=1;block.data=verts;
    for(k=0;k<3;k++){block.pose_origin[k]=body_origin[k];block.pose_step[k]=body_scale[k];}
    for(k=0;k<3;k++)world[0][k][k]=1;
    AW_SkelPoseVerts(verts,normals,4,NV_BODY,block.rest_scale,(const float (*)[3][4])world,block.pose_origin,
                     block.pose_step,shut);
    assert(shut[4*MOUTH]==100 && shut[4*MOUTH+1]==100 && shut[4*MOUTH+2]==70);
    assert(shut[4*LID]==106 && shut[4*LID+2]==80 && shut[4*FAR_]==144 && shut[4*FAR_+2]==25);
    /* the same body on the 16-bit grid: each word's nearest byte step is the byte */
    AW_SkelPoseVerts16(verts,normals,4,NV_BODY,block.rest_scale,(const float (*)[3][4])world,block.pose_origin,
                       block.pose_step,shut16);
    for(i=0;i<NV_BODY;i++)for(k=0;k<3;k++)
        assert(absi((int)shut16[i].v[k]-AW_POSE16_STEPS*(int)shut[4*i+k])<=AW_POSE16_STEPS/2+1);
    memset(&hdr,0,sizeof(hdr));
    hdr.h.model=(int)((byte *)&hdr.m-(byte *)&hdr.h);
    for(k=0;k<3;k++){hdr.m.scale[k]=body_scale[k];hdr.m.scale_origin[k]=body_origin[k];}
    hdr.m.numverts=NV_BODY;

    /* the person and the copy drawn in its place (aw_npc_parts.c bodies_update) */
    strcpy(np.name,"progs/np_test.mdl");np.numframes=21;
    strcpy(body_model.name,"*body/0000abcd.mdl");body_model.numframes=1;
    cl_entities[7].model=&np;cl.num_entities=8;copy.model=&body_model;stray.model=&body_model;
    aw_talk_original=original_of;aw_talk_face_of=face_of;
    aw_speech_envelope.value=1;AW_SpeechStop(-1,-1);

    /* standing silent: its own frame 0, no face level, nothing moved */
    cl.time=0;cl_entities[7].frame=0;AW_SpeechRelink();
    assert(cl_entities[7].frame==0 && AW_TalkLevelOf(&copy)==0);
    memcpy(out,shut,sizeof(out));assert(AW_TalkApplyOf(&copy,&hdr,&block,(const float (*)[3][4])world,out)==0);
    assert(!memcmp(out,shut,sizeof(out)));

    /* a voice line on its entity: the frame follows the voice's level, the copy's mouth with it */
    for(i=0;i<22050;i++){int seg=i/4410,amp=seg==1?33:seg==2?60:seg>=3?100:0;pcm8[i]=(signed char)(i%2?amp:-amp);}
    start=soundtime=50000;
    AW_SpeechStartPcm(7,2,"pool/a0123456789abcdef.wav",start,22050,11025,0,pcm8,1);
    soundtime=at_bin(start,5);AW_SpeechRelink();
    assert(cl_entities[7].frame==8 && AW_TalkLevelOf(&copy)==0);      /* the shut mouth: nothing */
    memcpy(out,shut,sizeof(out));assert(AW_TalkApplyOf(&copy,&hdr,&block,(const float (*)[3][4])world,out)==0);
    assert(!memcmp(out,shut,sizeof(out)));
    for(l=1;l<=3;l++){
        soundtime=at_bin(start,5+10*l);AW_SpeechRelink();
        assert(cl_entities[7].frame==8+l);
        /* above the talk pack's three levels, so the pose cache never takes one for the other */
        assert(AW_TalkLevelOf(&copy)==3+l);
        memcpy(out,shut,sizeof(out));
        assert(AW_TalkApplyOf(&copy,&hdr,&block,(const float (*)[3][4])world,out)==2);
        memcpy(talk[l],out,sizeof(out));
        /* the mouth down, x and y kept; the lid and the far vertex as posed */
        assert(out[4*MOUTH]==shut[4*MOUTH] && out[4*MOUTH+1]==shut[4*MOUTH+1]);
        assert(out[4*MOUTH+2]<(l==1?shut:talk[l-1])[4*MOUTH+2]);
        assert(!memcmp(out+4*LID,shut+4*LID,3) && !memcmp(out+4*FAR_,shut+4*FAR_,3));
        /* the person's own entity draws its own model's talk frame: nothing lent to it; nor to another copy */
        assert(AW_TalkLevelOf(&cl_entities[7])==0 && AW_TalkLevelOf(&stray)==0);
        /* ACTOR-POSED-VERTS-16BIT-72: the same copy on the 16-bit grid (AW_TalkApplyOf16 after AW_SkelPoseVerts16, the
         * method aw_pose16 1), its face made from that frame (another source id: a face is kept per source): the
         * mouth down by the np_ model's 0.5 units a level in the body's steps, 0.5 / (0.2 x 1.1) = 2.27 byte steps,
         * to a twentieth of a byte step (the byte frame above keeps 2, 4 and 6), and within one byte step of the
         * byte frame; x, y, the lid and the far vertex kept */
        src.id=5;memcpy(out16,shut16,sizeof(out16));
        assert(AW_TalkApplyOf16(&copy,&hdr,&block,(const float (*)[3][4])world,out16)==2);
        src.id=1;
        assert(absi((int)out16[MOUTH].v[0]-shut16[MOUTH].v[0])<=1 && absi((int)out16[MOUTH].v[1]-shut16[MOUTH].v[1])<=1);
        assert(kept16(&out16[LID],&shut16[LID]) && kept16(&out16[FAR_],&shut16[FAR_]));
        depth=(float)((int)shut16[MOUTH].v[2]-(int)out16[MOUTH].v[2])/AW_POSE16_STEPS;
        exact=(float)l*.5f/(.2f*1.1f);
        assert(depth>exact-.05f && depth<exact+.05f);
        assert(absi((int)out16[MOUTH].v[2]-AW_POSE16_STEPS*(int)out[4*MOUTH+2])<=AW_POSE16_STEPS);
    }
    /* the levels' depths: the np_ model's 0.5, 1.0 and 1.5 units in the body's steps (0.2 x 1.1) */
    assert(shut[4*MOUTH+2]-talk[1][4*MOUTH+2]==2 && shut[4*MOUTH+2]-talk[2][4*MOUTH+2]==4 &&
           shut[4*MOUTH+2]-talk[3][4*MOUTH+2]==6);
    /* without the face (the talk pack before): the copy of a speaking person keeps its mouth shut */
    aw_talk_face_of=NULL;
    assert(AW_TalkLevelOf(&copy)==0);
    memcpy(out,shut,sizeof(out));assert(AW_TalkApplyOf(&copy,&hdr,&block,(const float (*)[3][4])world,out)==0);
    aw_talk_face_of=face_of;

    /* the blink (no voice, its own idle frame, the blink's moment): the lid down, the mouth as posed */
    AW_SpeechStop(-1,-1);cl_entities[7].frame=0;cl.time=3.17;AW_SpeechRelink();
    assert(cl_entities[7].frame==12 && AW_TalkLevelOf(&copy)==3+4);
    memcpy(out,shut,sizeof(out));
    assert(AW_TalkApplyOf(&copy,&hdr,&block,(const float (*)[3][4])world,out)==2);
    assert(out[4*LID+2]<shut[4*LID+2] && out[4*LID]==shut[4*LID] && out[4*LID+1]==shut[4*LID+1]);
    assert(!memcmp(out+4*MOUTH,shut+4*MOUTH,3) && !memcmp(out+4*FAR_,shut+4*FAR_,3));

    /* the face made again when its source is filled again (another np_ model in that slot) */
    before=out[4*LID+2];
    for(l=0;l<=AW_FACE_LEVELS;l++)frames[l]=np_frames[l];
    np_frames[4][4*LID+2]=(unsigned char)(np_frames[0][4*LID+2]-10);   /* a deeper blink */
    assert(AW_FaceSource(frames,NV_NP,np_scale,np_origin,&src)==3);src.id=2;
    memcpy(out,shut,sizeof(out));
    assert(AW_TalkApplyOf(&copy,&hdr,&block,(const float (*)[3][4])world,out)==2 && out[4*LID+2]<before);
    return 0;
}
