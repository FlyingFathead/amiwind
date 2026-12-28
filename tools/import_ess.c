/* SPDX-License-Identifier: GPL-2.0-or-later
 * TES3 import helper. Validate target content with the target's own codec. */
#include "quakedef.h"
#include "aw_save.h"
#include "aw_ledger.h"
#include "aw_debuguse.h"
#include <strings.h>
#include <errno.h>
#define check(x) do { if(!(x)){fprintf(stderr,"Import refused at line %d: %s\n",__LINE__,#x);exit(2);} }while(0)
#include <math.h>
static aw_save_t s,back;
static aw_changes_t changes,reloaded;
static aw_ledger_t l,rl;
static unsigned char raw[AW_SAVE_MAX_BYTES],second[AW_SAVE_MAX_BYTES];
static char line[512];
static char *next(void){
    size_t n;check(fgets(line,sizeof(line),stdin));n=strlen(line);
    check(n && line[n-1]=='\n');line[n-1]=0;return line;
}
static long num(void){char *p;long x;errno=0;x=strtol(next(),&p,10);check(!errno && *line && !*p && x>=INT32_MIN && x<=INT32_MAX);return x;}
static float flt(void){char *p;float x=strtof(next(),&p);check(*line && !*p && isfinite(x));return x;}
static void getname(char *p,int n){check(*next() && (int)strlen(line)<n);strcpy(p,line);}
static int which(int type){
    int i,n=type==0?aw_race_count:type==1?aw_class_count:type==2?aw_birth_count:aw_part_count;
    const char *q=next();
    if(type==1 && q[0]=='~'){
        check(strlen(q)==24 && n<32);strcpy(aw_classes[n].id,q);check(AW_CharacterClassCount()==n+1);return n;
    }
    for(i=0;i<n;i++){
        const char *id=type==0?aw_races[i].id:type==1?aw_classes[i].id:type==2?aw_births[i].id:aw_parts[i].id;
        if(!strcasecmp(q,id))return i;
    }
    fprintf(stderr,"Unresolved catalogue %d %s\n",type,q);exit(3);
}
int main(int argc,char **argv){
    int i,j,k,n,m;FILE *f;char id[64];aw_character_t *c=&s.character;
    check(argc==5);f=fopen(argv[1],"rb");check(f);
    n=fread(raw,1,sizeof(raw),f);check(!fclose(f));check(AW_CharacterDecode(raw,n));
    f=fopen(argv[2],"rb");check(f && fread(s.content,1,32,f)==32 && fgetc(f)==EOF);check(!fclose(f));
    s.profile=num();s.sequence=1;
    getname(s.scene,sizeof(s.scene));getname(s.story.name,sizeof(s.story.name));
    strcpy(s.label,"Imported (partial)");
    AW_SaveSetDebugMarks(&s,AW_DEBUG_USE_KEPT|AW_DEBUG_USE_UNKNOWN);
    s.story.stage=AW_STAGE_RELEASED;s.story.ship_disabled=1;s.story.captain=-1;
    for(i=0;i<3;i++){s.position[i]=flt();s.angles[i]=flt();}
    c->race=which(0);c->clas=which(1);c->birth=which(2);c->head=which(3);c->hair=which(3);
    c->valid=1;c->female=num();c->level=num();
    for(i=0;i<8;i++)c->attributes[i]=num();
    for(i=0;i<27;i++)c->skills[i]=num();
    for(i=0;i<3;i++){c->current[i]=flt();c->maximum[i]=flt();}
    check(AW_StateSet(&s.state,AW_GLOBAL,"chargenstate",-1));
    n=num();check(n>=0 && n<65536);
    for(i=0;i<n;i++){getname(id,64);k=num();check(k>0 && AW_ItemAppend(&s.state,id,k));}
    aw_save_ledger_rows=AW_LedgerRows;aw_save_ledger_encode=AW_LedgerEncode;aw_save_ledger_decode=AW_LedgerDecode;
    changes.ledger=&l;reloaded.ledger=&rl;
    for(j=0;j<3;j++){
        m=num();check(m>=0 && m<65536);
        for(i=0;i<m;i++){
            int32_t before;
            getname(id,64);k=num();
            check(!AW_LedgerValue(&l,j,AW_LedgerNameHash(id),&before));
            check(AW_LedgerValueSet(&l,j,AW_LedgerNameHash(id),k));
        }
    }
    s.state.inventory.initialized=1;
    n=num();check(n>=0 && n<=AW_INVENTORY_SLOTS);
    for(i=0;i<n;i++){
        k=num();check(k>=0 && k<AW_INVENTORY_SLOTS && !s.state.inventory.equipped[k][0]);
        getname(id,64);check(AW_ItemIndex(&s.state,id)>=0);strcpy(s.state.inventory.equipped[k],id);
    }
    n=num();check(n>=0 && n<=AW_LEDGER_ROWS);
    for(i=0;i<n;i++){
        uint32_t key=num();getname(id,64);
        check(key && AW_LedgerIdentSet(&l,key,AW_LedgerNameHash(id)));
        k=num();if(k){
            aw_ledger_actor_t *actor=AW_LedgerActor(&l,key,1);
            check(actor);actor->dead=1;actor->cleared=k==1;
        }else{
            aw_ledger_row_t *row=AW_LedgerPut(&l,key);
            check(row);row->fields=AW_LEDGER_TAKEN;
        }
    }
    check(AW_StateSet(&s.state,AW_GLOBAL,"amiwind:clock:ready",1));
    check(AW_StateSet(&s.state,AW_GLOBAL,"amiwind:clock:days",num()));
    check(AW_StateSet(&s.state,AW_GLOBAL,"amiwind:clock:ms",num()));
    c->level_progress=num();
    for(i=0;i<8;i++)c->raises[i]=num();
    for(i=0;i<3;i++)c->special[i]=num();
    for(j=0;j<2;j++){
        n=num();check(n>=0 && n<=s.state.items.count);
        for(i=0;i<n;i++){
            getname(id,64);k=AW_ItemIndex(&s.state,id);check(k>=0);
            AW_ItemMark(&s.state,k,j?AW_ITEM_CHARGE:AW_ITEM_CONDITION,flt());
        }
    }
    f=fopen(argv[4],"rb");check(f);
    changes.actors=malloc(AW_SAVE_ACTOR_MAX_BYTES);check(changes.actors);
    changes.actor_bytes=changes.actor_capacity=fread(changes.actors,1,AW_SAVE_ACTOR_MAX_BYTES,f);
    check(changes.actor_bytes>0 && fgetc(f)==EOF && !ferror(f) && !fclose(f));
    reloaded.take=1;
    check(!strcmp(next(),"END") && fgetc(stdin)==EOF);
    n=AW_SaveEncodeChanges(raw,sizeof(raw),&s,&changes);
    if(!n){fprintf(stderr,"Encode: %s\n",AW_SaveRefusedField());return 4;}
    if(!AW_SaveDecodeChanges(raw,n,&back,&reloaded)){fprintf(stderr,"Decode: %s\n",AW_SaveRefusedField());return 5;}
    for(i=0;i<3;i++)check(l.value_count[i]==rl.value_count[i]);
    check(s.state.items.count==back.state.items.count && !strcmp(s.story.name,back.story.name));
    check(!memcmp(s.position,back.position,sizeof(s.position)) && !memcmp(s.angles,back.angles,sizeof(s.angles)));
    check(c->level==back.character.level && !memcmp(c->attributes,back.character.attributes,sizeof(c->attributes)));
    check(!memcmp(c->skills,back.character.skills,sizeof(c->skills)));
    check(!memcmp(c->current,back.character.current,sizeof(c->current)));
    check(!memcmp(c->maximum,back.character.maximum,sizeof(c->maximum)));
    check(!memcmp(s.state.inventory.equipped,back.state.inventory.equipped,sizeof(s.state.inventory.equipped)));
    check(changes.actor_bytes==reloaded.actor_bytes && !memcmp(changes.actors,reloaded.actors,changes.actor_bytes));
    m=AW_SaveEncodeChanges(second,sizeof(second),&back,&reloaded);
    check(n==m && !memcmp(raw,second,n));
    printf("AWS4 %d bytes, %s L%d %s, items %d, globals %d quests %d topics %d. Codec round trip identical.\n",n,back.story.name,back.character.level,back.scene,back.state.items.count,rl.value_count[0],rl.value_count[1],rl.value_count[2]);
    f=fopen(argv[3],"wbx");check(f && fwrite(raw,1,n,f)==(size_t)n);check(!fclose(f));
    return 0;
}
