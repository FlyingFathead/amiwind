/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg quest, the quest debugger (DBG-QUEST-STAGES-69; engine/aga/src/aw_questdbg.c built with AW_QUESTDBG_RULES_ONLY)
 * over a small journal catalogue written here in the image's own forms (world/quests.awq AWQ1, world/journal.awj AWJ2,
 * world/entries.dat, world/quest-sources.awq AWQX1) and a host of our own (the quests the scripts keep, Journal and
 * SetJournalIndex as aw_mwhost.c host_journal_set does them, the dated history): every stage of a quest listed with its
 * text, the stage now marked, the earned ones marked, where each is set; a quest found by its id or words; a stage set
 * as Journal does (the dated entry, never lower) and quiet as SetJournalIndex does; the started quests listed and the
 * rest counted; and the two list boxes (dbg quest alone): the quest rows with the started ones first and their stage,
 * the categories, a quest's stage rows with their marks, and choosing a stage. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_questdbg.h"

/* ---- the catalogue ---- */
static void put32(unsigned char *p,uint32_t v){p[0]=(unsigned char)v;p[1]=(unsigned char)(v>>8);p[2]=(unsigned char)(v>>16);p[3]=(unsigned char)(v>>24);}
static void put16(unsigned char *p,unsigned v){p[0]=(unsigned char)v;p[1]=(unsigned char)(v>>8);}
static void write_file(const char *name,const unsigned char *data,long n){
    FILE *f=fopen(name,"wb");assert(f);assert(fwrite(data,1,(size_t)n,f)==(size_t)n);fclose(f);
}
typedef struct {const char *id,*title;} quest_t;
/* sorted by id, as tools/prepare_world_ui.py quest_labels writes them */
static const quest_t catalogue[]={
    {"a1_1_findspymaster","Report to Caius Cosades"},
    {"ms_lookout","Fargoth's Hiding Place"},
    {"ms_unused","Unused Errand"},
    {"mv_done","Finished Errand"},
    {"zz_later","Later Quest"},
};
#define QUESTS ((int)(sizeof(catalogue)/sizeof(catalogue[0])))
typedef struct {const char *id;int32_t stage;uint32_t flags;const char *text;} entry_t;
/* sorted by id, then stage (journal_assets) */
static const entry_t entries[]={
    {"a1_1_findspymaster",1,0,"I have been told to report to Caius Cosades in Balmora."},
    {"ms_lookout",10,0,"Hrisskar Flat-Foot wants me to find out where Fargoth hides his money.\nHe goes out at night."},
    {"ms_lookout",20,0,"I should watch Fargoth at night."},
    {"ms_lookout",30,0,"Fargoth went to the tree stump by the lighthouse."},
    {"ms_lookout",40,0,"I found Fargoth's hiding place in the tree stump."},
    {"ms_lookout",100,1,"Hrisskar paid me for the news."},
    {"ms_unused",10,0,"Nothing ever sets this one."},
    {"mv_done",50,0,"I did the errand."},
    {"mv_done",100,1,"The errand is finished."},
    {"zz_later",10,0,"Later."},
};
#define ENTRIES ((int)(sizeof(entries)/sizeof(entries[0])))
typedef struct {const char *id;int32_t stage;int kind;const char *text;} source_t;
static const source_t sources[]={
    {"ms_lookout",10,0,"Hrisskar Flat-Foot, topic Fargoth's hiding place"},
    {"ms_lookout",20,0,"Hrisskar Flat-Foot, topic Fargoth's hiding place"},
    {"ms_lookout",30,0,"Hrisskar Flat-Foot, topic Fargoth's hiding place"},
    {"ms_lookout",40,AW_QX_SCRIPT,"treestumpScript"},
    {"ms_lookout",45,AW_QX_SET|AW_QX_SCRIPT,"lookoutProbe"},      /* an index without an entry */
    {"ms_lookout",100,0,"Hrisskar Flat-Foot, topic Fargoth's hiding place"},
    {"a1_1_findspymaster",1,0,"Sellus Gravius, topic orders"},
    {"mv_done",100,0,"the Mages Guild, topic errand"},
};
#define SOURCES ((int)(sizeof(sources)/sizeof(sources[0])))
typedef struct {uint32_t hash;int32_t stage;int kind;const char *text;} srow_t;
static int by_row(const void *a,const void *b){
    const srow_t *x=(const srow_t *)a,*y=(const srow_t *)b;
    if(x->hash!=y->hash)return x->hash<y->hash?-1:1;
    if(x->stage!=y->stage)return x->stage<y->stage?-1:1;
    if(x->kind!=y->kind)return x->kind-y->kind;
    return strcmp(x->text,y->text);
}
static void write_catalogue(void){
    static unsigned char awq[8+QUESTS*160],awj[8+ENTRIES*80],dat[4096],awx[16+SOURCES*16+2048];
    srow_t rows[SOURCES];long used=0,pool=0;int i;
    memcpy(awq,"AWQ1",4);put32(awq+4,QUESTS);
    for(i=0;i<QUESTS;i++){
        memset(awq+8+i*160,0,160);strcpy((char *)awq+8+i*160,catalogue[i].id);strcpy((char *)awq+8+i*160+64,catalogue[i].title);
    }
    write_file("quests.awq",awq,(long)sizeof(awq));
    memcpy(awj,"AWJ2",4);put32(awj+4,ENTRIES);
    for(i=0;i<ENTRIES;i++){
        unsigned char *r=awj+8+i*80;long n=(long)strlen(entries[i].text)+1;
        memset(r,0,80);strcpy((char *)r,entries[i].id);
        put32(r+64,(uint32_t)entries[i].stage);put32(r+68,(uint32_t)used);put32(r+72,(uint32_t)n);put32(r+76,entries[i].flags);
        memcpy(dat+used,entries[i].text,(size_t)n);used+=n;
    }
    write_file("journal.awj",awj,(long)sizeof(awj));
    write_file("entries.dat",dat,used);
    for(i=0;i<SOURCES;i++){rows[i].hash=AW_QdHash(sources[i].id);rows[i].stage=sources[i].stage;rows[i].kind=sources[i].kind;rows[i].text=sources[i].text;}
    qsort(rows,SOURCES,sizeof(rows[0]),by_row);
    memcpy(awx,"AWQX",4);put16(awx+4,1);put16(awx+6,16);put32(awx+8,SOURCES);
    for(i=0;i<SOURCES;i++){
        unsigned char *r=awx+16+i*16;unsigned n=(unsigned)strlen(rows[i].text);
        put32(r,rows[i].hash);put32(r+4,(uint32_t)rows[i].stage);put32(r+8,(uint32_t)pool);put16(r+12,n);r[14]=(unsigned char)rows[i].kind;r[15]=0;
        memcpy(awx+16+SOURCES*16+pool,rows[i].text,n);pool+=n;
    }
    put32(awx+12,(uint32_t)pool);
    write_file("quest-sources.awq",awx,16+SOURCES*16+pool);
}

/* ---- the host: the scripts' quests, the history, the console ---- */
#define KNOWN 4
static const char *known_id[KNOWN]={"A1_1_FindSpymaster","MS_Lookout","MV_Done","ZZ_Later"};
static int32_t known_stage[KNOWN];
static struct {uint32_t quest;int32_t stage,days;} history[64];
static int histories,sets,last_topic,last_advance,quests_opened,stages_opened,game_on=1;
static int32_t last_index;
static char opened_id[64],out[65536];
static int has_entry(const char *id,int32_t stage){
    int i;
    for(i=0;i<ENTRIES;i++)if(!strcmp(entries[i].id,id) && entries[i].stage==stage)return 1;
    return 0;
}
static int earned(uint32_t hash,int32_t stage){
    int i;
    for(i=0;i<histories;i++)if(history[i].quest==hash && history[i].stage==stage)return 1;
    return 0;
}
static long t_open(void *ctx,const char *name,FILE **f){
    const char *base=strrchr(name,'/');long size;(void)ctx;
    *f=fopen(base?base+1:name,"rb");
    if(!*f)return -1;
    fseek(*f,0,SEEK_END);size=ftell(*f);fseek(*f,0,SEEK_SET);
    return size;
}
static void t_print(void *ctx,const char *text){(void)ctx;assert(strlen(out)+strlen(text)<sizeof(out));strcat(out,text);}
static int t_quests(void *ctx){(void)ctx;return KNOWN;}
static const char *t_id(void *ctx,int i){(void)ctx;return known_id[i];}
static int32_t t_get(void *ctx,int i){(void)ctx;return known_stage[i];}
/* as aw_mwhost.c host_journal_set: Journal raises the index with a dated entry, or dates an entry not heard yet at or
 * below it (JOURNAL-LOWER-INDEX-ENTRY-64); SetJournalIndex sets the index alone */
static void t_set(void *ctx,int i,int32_t index,int advance){
    char low[64];int k;uint32_t h=AW_QdHash(known_id[i]);(void)ctx;
    for(k=0;known_id[i][k];k++)low[k]=(char)(known_id[i][k]>='A' && known_id[i][k]<='Z'?known_id[i][k]+32:known_id[i][k]);
    low[k]=0;
    sets++;last_topic=i;last_index=index;last_advance=advance;
    if(!advance){known_stage[i]=index;return;}
    if(index>known_stage[i] || (has_entry(low,index) && !earned(h,index))){
        if(!earned(h,index)){history[histories].quest=h;history[histories].stage=index;history[histories].days=3;histories++;}
        if(index>known_stage[i])known_stage[i]=index;
    }
}
static int t_history(void *ctx,int i,uint32_t *quest,int32_t *stage,int32_t *days){
    (void)ctx;
    if(i<0 || i>=histories)return 0;
    *quest=history[i].quest;*stage=history[i].stage;*days=history[i].days;return 1;
}
static int t_open_quests(void *ctx){(void)ctx;quests_opened++;return 1;}
static int t_open_stages(void *ctx,const char *id){(void)ctx;stages_opened++;strcpy(opened_id,id);return 1;}
static int t_playing(void *ctx){(void)ctx;return game_on;}
static const aw_qd_host_t host={NULL,t_open,t_print,t_quests,t_id,t_get,t_set,t_history,NULL,t_open_quests,t_open_stages,
                                t_playing,80};

static void reset(void){
    memset(known_stage,0,sizeof(known_stage));histories=0;
    known_stage[0]=1;                                    /* A1_1_FindSpymaster at 1 */
    known_stage[1]=10;                                   /* MS_Lookout at 10, earned with a date */
    history[histories].quest=AW_QdHash("ms_lookout");history[histories].stage=10;history[histories].days=1;histories++;
    known_stage[2]=100;                                  /* MV_Done: 50 then 100 earned: finished */
    history[histories].quest=AW_QdHash("MV_Done");history[histories].stage=50;history[histories].days=1;histories++;
    history[histories].quest=AW_QdHash("MV_Done");history[histories].stage=100;history[histories].days=2;histories++;
    sets=0;quests_opened=stages_opened=0;opened_id[0]=0;game_on=1;
}
static int run(const char *line){
    static char copy[256];const char *argv[16];int argc=0;char *p;
    strcpy(copy,line);out[0]=0;
    for(p=strtok(copy," ");p && argc<16;p=strtok(NULL," "))argv[argc++]=p;
    return AW_QuestDbgRun(&host,argc,argv);
}
static int has(const char *text){if(!strstr(out,text)){fprintf(stderr,"missing \"%s\" in:\n%s\n",text,out);return 0;}return 1;}

static void rules(void){
    char line[64];
    /* the source table's key is the engine's AW_LedgerNameHash: tools/quest_sources.py name_hash gives the same */
    assert(AW_QdHash("MS_Lookout")==0xe91aa8e3u && AW_QdHash("ms_lookout")==0xe91aa8e3u);
    assert(AW_QdLine("  one\n two\t three  ",line,40)==13 && !strcmp(line,"one two three"));
    assert(AW_QdLine("abcdefghij klmnop",line,10)==10 && !strcmp(line,"abcdefg..."));
    assert(AW_QdLine("\001\006Hors went \004\002\003out",line,40) && !strcmp(line,"Hors went out"));   /* define codes out */
    assert(AW_QdWordsMatch("Fargoth's Hiding Place","ms_lookout","fargoth hiding"));
    assert(AW_QdWordsMatch("Fargoth's Hiding Place","ms_lookout","LOOKOUT"));
    assert(AW_QdWordsMatch("Fargoth's Hiding Place","ms_lookout","fargoths"));
    assert(!AW_QdWordsMatch("Fargoth's Hiding Place","ms_lookout","fargoth ring"));
    assert(!AW_QdWordsMatch("Fargoth's Hiding Place","ms_lookout","' -"));
    puts("rules passed");
}
static void stages(void){
    FILE *j=fopen("journal.awj","rb"),*x=fopen("quest-sources.awq","rb");aw_qd_stage_t st[AW_QD_STAGES];long js,xs;int n;
    fseek(j,0,SEEK_END);js=ftell(j);fseek(x,0,SEEK_END);xs=ftell(x);
    n=AW_QdStagesOf(j,0,js,x,0,xs,"MS_Lookout",st,AW_QD_STAGES);
    assert(n==6);
    assert(st[0].stage==10 && st[1].stage==20 && st[2].stage==30 && st[3].stage==40 && st[4].stage==45 && st[5].stage==100);
    assert((st[0].flags&AW_QD_ENTRY) && !(st[4].flags&AW_QD_ENTRY) && (st[5].flags&AW_QD_FINISHED));
    assert(st[0].sources==1 && st[3].sources==1 && st[4].sources==1);
    /* without the source table: the journal's rows only */
    assert(AW_QdStagesOf(j,0,js,NULL,0,0,"ms_lookout",st,AW_QD_STAGES)==5);
    /* the bound holds */
    assert(AW_QdStagesOf(j,0,js,x,0,xs,"ms_lookout",st,3)==3);
    assert(AW_QdStagesOf(j,0,js,x,0,xs,"no_such_quest",st,AW_QD_STAGES)==0);
    assert(AW_QdStagesOf(j,0,js-1,x,0,xs,"ms_lookout",st,AW_QD_STAGES)==-1);   /* a damaged index is refused */
    fclose(j);fclose(x);
    puts("stages passed");
}
static void show(void){
    reset();
    assert(run("ms_lookout"));
    assert(has("Fargoth's Hiding Place (MS_Lookout): stage 10 now, active; 6 stages"));
    /* the entry on one line, cut to the console's width (80 - 8) */
    assert(has(">   10  Hrisskar Flat-Foot wants me to find out where Fargoth hides his money...\n"));
    assert(has("   20  I should watch Fargoth at night."));
    assert(has("         Journal by script: treestumpScript"));
    assert(has("   45  (no journal entry: an index only)"));
    assert(has("         SetJournalIndex by script: lookoutProbe"));
    assert(has("  100F Hrisskar paid me for the news."));
    assert(has("         Journal by dialogue: Hrisskar Flat-Foot, topic Fargoth's hiding place"));
    /* by words, and by the shown name */
    assert(run("fargoth hiding") && has("(MS_Lookout): stage 10 now"));
    assert(run("Fargoth's Hiding Place") && has("(MS_Lookout)"));
    /* several hold the words: named, nothing shown */
    assert(!run("errand") && has("2 quests hold \"errand\"") && has("Unused Errand (ms_unused)") && has("Finished Errand (mv_done)"));
    assert(!run("nothing like it") && has("no quest is named"));
    /* a finished quest, and a quest no script or dialogue sets */
    assert(run("mv_done") && has("stage 100 now, finished") && has("+   50") && has(">  100F"));
    assert(run("ms_unused") && has("not started") && has("No script or dialogue of the game sets this quest"));
    assert(has("         set by nothing in the game's scripts or dialogue"));
    puts("show passed");
}
static void set(void){
    reset();
    /* as Journal does: the dated entry, the stage up */
    assert(run("ms_lookout 20"));
    assert(sets==1 && last_topic==1 && last_index==20 && last_advance==1 && known_stage[1]==20);
    assert(has("Journal MS_Lookout 20: the stage 10 -> 20, with its dated entry."));
    assert(run("ms_lookout") && has(">   20") && has("+   10"));
    /* Journal never lowers it */
    assert(run("ms_lookout 10") && known_stage[1]==20 && has("the stage stays 20 (Journal never lowers it"));
    /* quiet: as SetJournalIndex, the index alone, down too */
    assert(run("ms_lookout 10 quiet"));
    assert(last_advance==0 && last_index==10 && known_stage[1]==10);
    assert(has("SetJournalIndex MS_Lookout 10: the stage 20 -> 10 (the index alone: no entry, no notice)."));
    /* an index without an entry says so */
    assert(run("ms_lookout 45 quiet") && has("No journal entry has this index."));
    /* by words too (45 now: Journal 100 raises it) */
    assert(run("fargoth hiding 100") && known_stage[1]==100 && has("the stage 45 -> 100, with its dated entry."));
    /* a quest nothing sets cannot be set; and not without a game */
    sets=0;
    assert(!run("ms_unused 10") && sets==0 && has("so the engine keeps no stage for it"));
    game_on=0;
    assert(!run("ms_lookout 40") && sets==0 && has("start or load a game first"));
    game_on=1;
    /* quiet needs a stage before it */
    assert(!run("ms_lookout quiet") && has("Usage: dbg quest"));
    puts("set passed");
}
static void list(void){
    const char *a,*b,*c;
    reset();
    assert(run("list"));
    assert(has("3 quests started, 1 of them finished, marked F:"));
    a=strstr(out,"   10  Fargoth's Hiding Place (MS_Lookout)");b=strstr(out,"  100F Finished Errand (MV_Done)");
    c=strstr(out,"    1  Report to Caius Cosades (A1_1_FindSpymaster)");
    assert(a && b && c && a<b && b<c);                   /* by name */
    assert(!strstr(out,"Later Quest") && has("dbg quest list all"));
    assert(run("list all") && has("Not started: 1 of the 4 quests the scripts and dialogue set, and 1 more of the 5"));
    assert(!run("list maybe") && has("Usage"));
    puts("list passed");
}
static void boxes(void){
    aw_qd_list_t l;static aw_qd_stages_t s;char id[64],detail[AW_QD_DETAIL];int i;
    reset();
    /* dbg quest alone: the quest box; ID menu: its stage box */
    assert(run("") && quests_opened==1);
    assert(run("fargoth menu") && stages_opened==1 && !strcmp(opened_id,"ms_lookout"));
    game_on=0;assert(!run("") && quests_opened==1 && has("start or load a game first"));game_on=1;
    /* the quest rows: the started first, by name, with their stage; then the rest */
    memset(&l,0,sizeof(l));
    assert(AW_QdListBuild(&host,&l) && l.count==5 && l.started==3 && l.finished==1);
    assert(!strcmp(AW_QdListLabel(&l,0),"  10  Fargoth's Hiding Place\tms_lookout"));
    assert(!strcmp(AW_QdListLabel(&l,1)," 100F Finished Errand\tmv_done"));
    assert(!strcmp(AW_QdListLabel(&l,2),"   1  Report to Caius Cosades\ta1_1_findspymaster"));
    assert(!strcmp(AW_QdListLabel(&l,3),"      Later Quest\tzz_later"));
    assert(!strcmp(AW_QdListLabel(&l,4),"      Unused Errand\tms_unused"));
    assert(AW_QdListCategory(&l,0)==AW_QD_CAT_ACTIVE && AW_QdListCategory(&l,1)==AW_QD_CAT_FINISHED &&
           AW_QdListCategory(&l,3)==AW_QD_CAT_NEW);
    assert(AW_QdListId(&l,0,id,sizeof(id)) && !strcmp(id,"ms_lookout"));
    assert(AW_QdListDetail(&host,&l,0,detail,sizeof(detail)) && !strcmp(detail,"ms_lookout: stage 10, 6 stages\tactive"));
    assert(AW_QdListDetail(&host,&l,4,detail,sizeof(detail)) && !strcmp(detail,"ms_unused: not started, 1 stage\tnothing sets it"));
    AW_QdListFree(&l);
    assert(!l.pool && !l.count);
    /* a quest's stage rows: the start row, then each stage with its mark */
    assert(AW_QdStagesBuild(&host,"MS_Lookout",&s) && s.count==7 && s.kept==10 && s.topic==1);
    assert(!strcmp(s.title,"Fargoth's Hiding Place"));
    assert(!strcmp(s.label[0],"    0  back to the start (quiet only)"));
    assert(!strncmp(s.label[1],">  10  Hrisskar Flat-Foot wants me",34));
    assert(!strncmp(s.label[2],"   20  I should watch",21));
    assert(!strcmp(s.label[5],"   45  (no journal entry: an index only)"));
    assert(!strncmp(s.label[6],"  100F Hrisskar paid",20));
    assert(AW_QdStagesDetail(&host,&s,4,detail,sizeof(detail)) && !strcmp(detail,"treestumpScript\tJournal script"));
    assert(AW_QdStagesDetail(&host,&s,6,detail,sizeof(detail)) &&
           !strcmp(detail,"Ends it. Hrisskar Flat-Foot, topic Fargoth's hiding place\tJournal dialogue"));
    assert(AW_QdStagesDetail(&host,&s,0,detail,sizeof(detail)) && strstr(detail,"quiet only"));
    /* choosing a stage sets it as Journal does; with the switch quiet, as SetJournalIndex does */
    sets=0;
    assert(AW_QdStagesChoose(&host,&s,3,0) && sets==1 && last_index==30 && last_advance==1 && known_stage[1]==30);
    assert(AW_QdStagesChoose(&host,&s,1,1) && last_index==10 && last_advance==0 && known_stage[1]==10);
    /* the start row only quiet */
    out[0]=0;
    assert(!AW_QdStagesChoose(&host,&s,0,0) && sets==2 && has("turn quiet on"));
    assert(AW_QdStagesChoose(&host,&s,0,1) && last_index==0 && known_stage[1]==0);
    /* the rows mark the new stage: not started now, so the start row */
    assert(AW_QdStagesBuild(&host,"ms_lookout",&s) && s.label[0][0]=='>' && s.label[1][0]=='+');
    puts("boxes passed");
}
int main(void){
    write_catalogue();
    rules();stages();show();set();list();boxes();
    puts("dbg quest rules passed");
    return 0;
}
