/* SPDX-License-Identifier: GPL-2.0-or-later
 * SPELLS-NOT-NAMED-LEFT-OUT-OF-BUILD-74: a spell no actor, script, start rule, trap or birthsign names is in the
 * build's spell table, so "dbg give spell ID" gives it, and a saved game keeps its spells. The command itself (aw_cast.c
 * "dbg give spell", cut out by tests/test_spell_table_all.py into give_spell_slice.c, as tests/test_trap_cast_native.py
 * cuts the trap's cast out of aw_mwhost.c) and the real actor table reader (aw_actorstate.c) on a file the builder wrote
 * from a synthetic master:
 *   argv[1] the file, argv[2] the id of a spell no one names, argv[3] a save's player spell block as hex ("AWPL" ...)
 *   written with the rows the builder gave the same master before every spell had one, argv[4] how many rows that was.
 * Every line is printed; the Python side checks them. */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_cast.h"
#include "aw_actorstate.h"
#include "aw_tryalloc.h"
#include "aw_listbox.h"

/* the console: the words of the command line and what it prints; the box line the command says */
static char *words[8];static int nwords;
int Cmd_Argc(void){return nwords;}
char *Cmd_Argv(int arg){return arg>=0 && arg<nwords?words[arg]:"";}
void Con_Printf(char *fmt,...){va_list ap;va_start(ap,fmt);vprintf(fmt,ap);va_end(ap);}
int Q_atoi(char *str){return atoi(str);}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
double Sys_FloatTime(void){return 0;}
static void say(const char *text){printf("say: %s\n",text);}
int AW_ListBoxOpen(const aw_listbox_spec_t *spec){(void)spec;return 0;}   /* no screen: the list's console form */
#include "give_spell_slice.c"

static void dbg(const char *a,const char *b){
    words[0]="aw_inventory";words[1]="give";words[2]="spell";words[3]=(char *)a;words[4]=(char *)b;
    nwords=b?5:a?4:3;
    printf("> dbg give spell%s%s%s%s\n",a?" ":"",a?a:"",b?" ":"",b?b:"");
    give_spell_command(3);
}
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
static int row_of(const char *id){   /* the row of a spell id, by the table's own ids */
    char s[64];int i;
    for(i=0;i<AW_ActorSpellCount();i++)if(AW_ActorSpellId(i,s,sizeof(s)) && !strcasecmp(s,id))return i;
    return -1;
}
static void show_player(const char *what){
    aw_actor_t *p=AW_ActorPlayer();int i;char s[64];
    printf("%s:",what);
    for(i=0;p && i<p->nspells;i++){
        if(!AW_ActorSpellId(p->spells[i].spell,s,sizeof(s)))strcpy(s,"?");
        printf(" %s/%d/%+d",s,p->spells[i].spell,p->spells[i].change);
    }
    printf("\n");
}
int main(int argc,char **argv){
    FILE *f;aw_actorstate_io_t io={rd,NULL};unsigned char block[1024],old[256];int n,row,type,cost,i,bytes,old_rows;
    char name[64];aw_spell_effect_t e[8];
    if(argc<5 || !(f=fopen(argv[1],"rb")))return 2;
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc(size);
    if(!file || fread(file,1,size,f)!=(size_t)size)return 2;
    fclose(f);
    old_rows=atoi(argv[4]);
    n=AW_ActorStateOpen(file,(uint32_t)size,&io);
    printf("open %d rows %d\n",n,AW_ActorSpellCount());
    /* the spell no one names: a row after every row of the old table, with its name, type, cost and effects */
    row=row_of(argv[2]);
    name[0]=0;type=-1;cost=-1;
    if(row>=0)AW_ActorSpellInfo(row,&type,name,sizeof(name),&cost);
    printf("row %s type %d cost %d name %s\n",row<0?"none":row>=old_rows?"after the old rows":"among the old rows",
           type,cost,name);
    n=row>=0?AW_ActorSpellEffects(row,e,8):0;
    printf("effects %d",n);
    for(i=0;i<n;i++)printf(" [%d range %d %d-%d %ds]",e[i].effect,e[i].range,e[i].magnitude_min,e[i].magnitude_max,
                         e[i].duration);
    printf("\n");
    /* dbg give spell ID: learnt, then known */
    dbg(argv[2],NULL);
    printf("has %d\n",row>=0 && AW_ActorHasSpell(AW_ActorPlayer(),row));
    dbg(argv[2],NULL);
    /* the list counts it among the spells and powers */
    dbg("list","1");
    show_player("player");
    /* the save: the player's spell block out and back in, after a load emptied the record */
    bytes=AW_ActorPlayerSpellsExport(block,sizeof(block));
    printf("export %d\n",bytes);
    AW_ActorStateClose();
    printf("reopen %d\n",AW_ActorStateOpen(file,(uint32_t)size,&io));
    printf("import %d\n",bytes>0 && AW_ActorPlayerSpellsImport(block,bytes));
    show_player("loaded");
    /* a save made with the old table: its block names the old rows, and each still names the same spell */
    AW_ActorStateClose();
    printf("reopen %d\n",AW_ActorStateOpen(file,(uint32_t)size,&io));
    n=(int)strlen(argv[3])/2;
    for(i=0;i<n && i<(int)sizeof(old);i++){unsigned v;if(sscanf(argv[3]+2*i,"%2x",&v)!=1)return 3;old[i]=(unsigned char)v;}
    printf("old import %d\n",AW_ActorPlayerSpellsImport(old,n));
    show_player("old save");
    AW_ActorStateClose();free(file);
    return 0;
}
