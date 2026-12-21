/* SPDX-License-Identifier: GPL-3.0-only
 * CONSOLE-ADDITEM-PLACED-CONTAINER-69 (FARGOTH-STASH-STUMP-69): a script's AddItem, RemoveItem and GetItemCount on a
 * placed container with no edict reach its contents, however the line names the container: by its id (lookoutScript's
 * "flora_treestump_unique"->additem "gold_001" 300, Fargoth's stash), from the container's own script (no target), and
 * as the console's target (console_begin: a scratch instance on the reference, the target AW_MWVM_SELF). Through the
 * real interpreter (aw_mwvm.c) on a file the builder's own compiler and writer made (tests/test_script_container_items.py),
 * the real actor table reader (aw_actorstate.c: the item rows), the real container store (aw_inventory.c over a focus
 * file with the two containers and no contents, the world change list aw_ledger.c), and the script host's own item
 * call, cut out of aw_mwhost.c into item_slice.c (target_reference, folded_item_id, host_item). actor_of is the one
 * stand-in: a container has no actor record (its object row names none; checked below), so it gives none.
 *
 * Usage: aga_mwhost_container_test OUT FILE.awm STUMP_REF STASH_REF LOOKOUT_REF GOLD_ROW */
#include "quakedef.h"
#include "aw_mwvm.h"
#include "aw_actorstate.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include "aw_state.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
static edict_t entities[4];
char *pr_strings;
static char strings[16];
static FILE *out;
static unsigned char buf[1 << 20];
static long nbuf;
static byte focus_file[8+12+2*96+12+8+2*12+4];
void Con_Printf(char *format,...){(void)format;}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){assert(i>=0 && i<4);return &entities[i];}
eval_t *GetEdictFieldValue(edict_t *e,char *field){(void)e;(void)field;return NULL;}
void *AW_TryMalloc(int size){return calloc(1,size);}
int COM_FOpenFile(char *name,FILE **file){
    *file=NULL;
    if(!strcmp(name,"focus.awf")){
        *file=tmpfile();assert(*file);
        assert(fwrite(focus_file,1,sizeof(focus_file),*file)==sizeof(focus_file));rewind(*file);
        return (int)sizeof(focus_file);
    }
    return -1;
}
int AW_WorldToSource(const char *name,const float *local,float *o){(void)name;(void)local;(void)o;return 0;}
int AW_SourceToWorld(const char *name,const float *in,float *local){(void)name;(void)in;(void)local;return 0;}
void AW_MwscriptRoomShift(float shift[3]){shift[0]=shift[1]=shift[2]=0;}
int AW_ObjectDisabled(unsigned reference){(void)reference;return 0;}
int AW_ObjectTake(unsigned reference,int stolen){(void)reference;(void)stolen;assert(0);return 0;}
int ChimRoom_Has(unsigned reference){(void)reference;return 0;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;}
void AW_UISubtitle(const char *speaker,const char *text,double duration){(void)speaker;(void)text;(void)duration;}
void AW_CombatEquipmentChanged(void){}
void ED_Free(edict_t *e){(void)e;assert(0);}
edict_t *ED_Alloc(void){assert(0);return NULL;}
char *ED_NewString(char *s){(void)s;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;assert(0);}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *c){(void)c;assert(0);return NULL;}
int SV_PointContents(vec3_t p){(void)p;assert(0);return 0;}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
static void put32(byte *p,unsigned long v){p[0]=(byte)v;p[1]=(byte)(v>>8);p[2]=(byte)(v>>16);p[3]=(byte)(v>>24);}
static uint32_t be32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
/* focus.awf: one exterior cell, two container rows (the stash and the stump, neither with contents in the data, as
 * Morrowind.esm's flora_treestump_unique has none), no owners, the contents list naming both with no items */
static void tables(unsigned stash,unsigned stump){
    byte *p=focus_file,*row;
    memset(focus_file,0,sizeof(focus_file));
    memcpy(p,"AWF3",4);put32(p+4,1);
    put32(p+8,0x80000000u|((unsigned)(-2+2048)<<12)|(unsigned)(-9+2048));put32(p+12,0);put32(p+16,2);
    row=p+20;row[0]='C';row[2]=1;put32(row+4,stash);memcpy(row+28,"Stash",5);
    row+=96;row[0]='C';row[2]=1;put32(row+4,stump);memcpy(row+28,"Hollow Treestump",16);
    p=row+96;memcpy(p,"AWO1",4);put32(p+4,0);put32(p+8,0);
    p+=12;memcpy(p,"AWC1",4);put32(p+4,2);
    put32(p+8,stash);put32(p+12,0);p[16]=0;p[17]=0;p[18]=0;
    put32(p+20,stump);put32(p+24,0);p[28]=0;p[29]=0;p[30]=4;          /* organic, as the stump's record */
    put32(p+32,0);                                                       /* no items */
}
/* aw_mwhost.c's string reader (the compiled file's STRS), here from the loaded buffer */
static int read_string(int index,char *s,int capacity){
    uint32_t off,rows,bytes;const unsigned char *t;int n=0;
    s[0]=0;
    if(index<0 || !AW_MwvmSection("STRS",&off,&rows,&bytes) || (uint32_t)index>=rows)return 0;
    t=buf+off+4*rows+be32(buf+off+4*(uint32_t)index);
    while(t[n] && n<capacity-1){s[n]=(char)t[n];n++;}
    s[n]=0;return n;
}
static int actor_read(void *context,uint32_t offset,void *o,uint32_t bytes){
    (void)context;if((long)offset+(long)bytes>nbuf)return 1;memcpy(o,buf+offset,bytes);return 0;
}
/* aw_mwhost.c's actor_of for these targets: a container has no actor record */
static aw_actor_t *actor_of(int instance,int target,edict_t **edict){(void)instance;(void)target;*edict=NULL;return NULL;}
static unsigned long actor_calls,actor_misses,notices;
static void item_notice(const char *id,int32_t count,int added){(void)id;(void)count;(void)added;notices++;}
/* aw_mwhost.c's script_who, which host_item asks only while dbg transactionlog is on (DBG-GOLD-TRANSACTION-LOG-75) */
static void script_who(int instance,char *out,int capacity){snprintf(out,capacity,"script instance %d",instance);}
#include "item_slice.c"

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
static void contents(const char *what,unsigned reference){
    aw_container_item_t items[AW_CONTAINER_ITEMS];int n=AW_ContainerContents(reference,items,AW_CONTAINER_ITEMS,NULL),i;
    fprintf(out,"%s %d",what,n);
    for(i=0;i<n;i++)fprintf(out," %s=%d",items[i].id,items[i].count);
    fprintf(out,"\n");
}
static void locals(const char *what,uint32_t reference,int count){
    int slot,script;aw_mwcell_t v;
    fprintf(out,"%s",what);
    for(slot=0;slot<count;slot++){
        if(!AW_MwvmLocalGet(reference,slot,&script,&v)){fprintf(out," -");continue;}
        fprintf(out," %d",(int)v.i);
    }
    fprintf(out,"\n");
}
int main(int argc,char **argv){
    FILE *f;unsigned stump,stash,lookout;int gold,k,tick,scratch;float player[3]={0,0,0};
    static aw_mwvm_host_t host;aw_actorstate_io_t io;
    if(argc<7){printf("usage: OUT FILE STUMP STASH LOOKOUT GOLD_ROW\n");return 2;}
    if(!(out=fopen(argv[1],"w")))return 2;
    if(!(f=fopen(argv[2],"rb")))return 2;
    nbuf=(long)fread(buf,1,sizeof(buf),f);fclose(f);
    stump=(unsigned)strtoul(argv[3],NULL,10);stash=(unsigned)strtoul(argv[4],NULL,10);
    lookout=(unsigned)strtoul(argv[5],NULL,10);gold=atoi(argv[6]);
    memset(&sv,0,sizeof(sv));pr_strings=strings;
    host.item=host_item;
    assert(AW_MwvmLoad(buf,(unsigned long)nbuf,&host));
    io.read=actor_read;io.context=NULL;
    assert(AW_ActorStateOpen(buf,(uint32_t)(nbuf<65536?nbuf:65536),&io));
    aw_ledger_on=1;AW_LedgerClear(&aw_ledger);AW_StateReset();
    tables(stash,stump);
    /* the stump's object row: placed once (its reference) and no actor record (actor_of's stand-in above) */
    for(k=0;k<AW_MwvmObjectCount();k++)if(AW_MwvmObjectReference(k)==stump){
        fprintf(out,"stump object %d actor %s\n",k,AW_MwvmObjectActor(k)==AW_ACTOR_NONE?"none":"some");break;}
    fprintf(out,"before %d %d %d\n",AW_ContainerCount(stump,"gold_001"),AW_ContainerCount(stash,"gold_001"),
            AW_ContainerCount(4242,"gold_001"));               /* the two empty, a reference that is no container */
    AW_MwvmBeginMap();
    fprintf(out,"attached %d\n",attach());
    for(tick=0;tick<4;tick++)AW_MwvmTick(0.25f,player);
    locals("lookout",lookout,3);                                /* state, the gold and the pick it counted */
    contents("stump holds",stump);
    contents("stash holds",stash);                              /* its own script's AddItem, no target */
    /* the console's line on the stump as its target (aw_mwhost.c console_begin, console_command): a scratch instance
     * on the reference, the target AW_MWVM_SELF, the item's row */
    scratch=AW_MwvmScratch(stump,-1);
    assert(scratch>=0);
    fprintf(out,"console additem %d\n",(int)host_item(scratch,AW_MWVM_SELF,1,gold,7));
    fprintf(out,"console getitemcount %d\n",(int)host_item(scratch,AW_MWVM_SELF,0,gold,0));
    fprintf(out,"console removeitem %d\n",(int)host_item(scratch,AW_MWVM_SELF,2,gold,7));
    AW_MwvmScratchEnd(scratch);
    contents("stump at last holds",stump);
    fprintf(out,"calls %lu misses %lu notices %lu\n",actor_calls,actor_misses,notices);
    fprintf(out,"done\n");
    fclose(out);
    return 0;
}
