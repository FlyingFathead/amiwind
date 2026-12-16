/* SPDX-License-Identifier: GPL-2.0-or-later
 * TALK-IGNORED-4S-AFTER-WINDOW-74: the compiled QC's use key (world.qc aw_interact and aw_greet) run on stand-in
 * builtins: whom the use key finds (aw_npctarget), what the talk opens (aw_converse: a conversation window; the
 * engine's refusal of a second window for a person of the original game, pr_cmds.c PF_aw_converse returning .1 with no
 * line in its place; a subtitle of an actor without a record; nothing, and then QC says the hello line) and the hello
 * line itself (aw_glut_say). The cases, each on fresh entities:
 *   a. a hello-only actor A, then a window person B at once: B's window opens;
 *   b. a window person, Goodbye, the same person at once: the window opens again;
 *   c. a hello-only actor used again within 4 s: nothing is said; after 4 s it speaks again;
 *   d. a use while the window is up: no second window and nothing said;
 *   e. a subtitle actor (no record, a greeting text) used again within 4 s: no second subtitle.
 * argv[1] is the QC under test (progs.dat); its builtins are bound by the QC's own numbers, as the engine binds them
 * (a builtin's first statement is minus its number); the Python runner checks those numbers against the engine's
 * table. Every case is printed with ok or FAILED, and the exit code is the count of failed cases. */
#include "quakedef.h"
#include <assert.h>
#include <stddef.h>
#include <stdarg.h>
server_t sv;
server_static_t svs;
client_static_t cls;
client_state_t cl;
keydest_t key_dest = key_game;
dprograms_t *progs;dfunction_t *pr_functions;char *pr_strings;
ddef_t *pr_globaldefs,*pr_fielddefs;dstatement_t *pr_statements;
globalvars_t *pr_global_struct;float *pr_globals;int pr_edict_size;
#define BUILTINS 128
static builtin_t builtins[BUILTINS];
builtin_t *pr_builtins=builtins;int pr_numbuiltins=BUILTINS;
void Con_Printf(char *fmt,...){(void)fmt;}
void Con_DPrintf(char *fmt,...){(void)fmt;}
void Host_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);abort();}
void Sys_Error(char *fmt,...){va_list a;va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);fputc('\n',stderr);abort();}
void ED_Print(edict_t *e){(void)e;}
char *PR_GlobalString(int offset){(void)offset;return "test";}
char *PR_GlobalStringNoContents(int offset){(void)offset;return "test";}
/* pr_edict.c's numbering (the file is not linked: no spawn, no parse) */
edict_t *EDICT_NUM(int n){assert(n>=0 && n<sv.num_edicts);return (edict_t *)((byte *)sv.edicts+n*pr_edict_size);}
int NUM_FOR_EDICT(edict_t *e){return (int)(((byte *)e-(byte *)sv.edicts)/pr_edict_size);}

enum{WORLD,PLAYER,A,B,EDICTS};
enum{KIND_HELLO,KIND_SUBTITLE,KIND_WINDOW};
static int kind[EDICTS],windows[EDICTS],refused[EDICTS],subtitles[EDICTS],hellos[EDICTS];
static int focus,window_up;
static int text_line,empty_text,npc_class;   /* string offsets found in the QC's own strings */

static float *field(edict_t *e,const char *name){
    int i;
    for(i=0;i<progs->numfielddefs;i++)if(!strcmp(pr_strings+pr_fielddefs[i].s_name,name))
        return (float *)&e->v+pr_fielddefs[i].ofs;
    fprintf(stderr,"no field %s in the QC\n",name);abort();
}
static int string_at(const char *text){
    int i;for(i=0;i<progs->numstrings;i++)if(!strcmp(pr_strings+i,text))return i;
    fprintf(stderr,"no string \"%s\" in the QC\n",text);abort();
}
static int builtin_of(const char *name){
    int i;
    for(i=1;i<progs->numfunctions;i++)if(!strcmp(pr_strings+pr_functions[i].s_name,name)){
        assert(pr_functions[i].first_statement<0 && -pr_functions[i].first_statement<BUILTINS);
        return -pr_functions[i].first_statement;
    }
    fprintf(stderr,"no builtin %s in the QC\n",name);abort();
}
static int function_of(const char *name){
    int i;for(i=1;i<progs->numfunctions;i++)if(!strcmp(pr_strings+pr_functions[i].s_name,name))return i;
    fprintf(stderr,"no function %s in the QC\n",name);abort();
}
/* aw_npctarget: the actor under the crosshair (world when none) */
static void npctarget(void){G_INT(OFS_RETURN)=EDICT_TO_PROG(EDICT_NUM(focus));}
/* aw_converse: the engine's answer for each kind of actor (pr_cmds.c PF_aw_converse, aw_dialwin.c AW_DialWindowOpen) */
static void converse(void){
    int n=NUM_FOR_EDICT(G_EDICT(OFS_PARM0));
    G_FLOAT(OFS_RETURN)=0;
    if(kind[n]==KIND_WINDOW){
        if(window_up){refused[n]++;G_FLOAT(OFS_RETURN)=.1f;return;}   /* a second open refused: no line shown */
        window_up=1;windows[n]++;G_FLOAT(OFS_RETURN)=8;return;
    }
    if(kind[n]==KIND_SUBTITLE){subtitles[n]++;G_FLOAT(OFS_RETURN)=8;}    /* no record: the greeting as a subtitle */
}
static void glut_prep(void){G_FLOAT(OFS_RETURN)=1;}
static void glut_say(void){hellos[NUM_FOR_EDICT(G_EDICT(OFS_PARM0))]++;G_FLOAT(OFS_RETURN)=1;}
static void glut_text(void){G_INT(OFS_RETURN)=text_line;}
static void ignore(void){}

static int interact_fn,failures;
static void reset(void){
    int n;
    memset(sv.edicts,0,EDICTS*pr_edict_size);
    memset(windows,0,sizeof(windows));memset(refused,0,sizeof(refused));
    memset(subtitles,0,sizeof(subtitles));memset(hellos,0,sizeof(hellos));
    window_up=0;focus=WORLD;
    EDICT_NUM(PLAYER)->v.movetype=3;
    for(n=A;n<=B;n++){
        edict_t *e=EDICT_NUM(n);
        e->v.classname=npc_class;
        *(int *)field(e,"aw_voice")=empty_text;
        /* a person of the original game has its record id; an AmiWind actor has none */
        *(int *)field(e,"aw_source_id")=kind[n]==KIND_WINDOW?npc_class:empty_text;
    }
}
static void use(int who,float now){
    focus=who;pr_global_struct->time=now;pr_global_struct->self=EDICT_TO_PROG(EDICT_NUM(PLAYER));
    PR_ExecuteProgram(interact_fn);
}
static void check(const char *name,int ok){printf("%s: %s\n",name,ok?"ok":"FAILED");if(!ok)failures++;}

int main(int argc,char **argv)
{
    FILE *f;byte *raw;long size;
    assert(argc==2);
    f=fopen(argv[1],"rb");assert(f);fseek(f,0,SEEK_END);size=ftell(f);rewind(f);
    assert(size>(long)sizeof(dprograms_t) && size<1048576);raw=malloc(size);assert(raw);
    assert(fread(raw,1,size,f)==(size_t)size);fclose(f);progs=(dprograms_t *)raw;
    assert(progs->version==6);
    pr_functions=(dfunction_t *)(raw+progs->ofs_functions);pr_strings=(char *)(raw+progs->ofs_strings);
    pr_globaldefs=(ddef_t *)(raw+progs->ofs_globaldefs);
    pr_fielddefs=(ddef_t *)(raw+progs->ofs_fielddefs);pr_statements=(dstatement_t *)(raw+progs->ofs_statements);
    pr_globals=(float *)(raw+progs->ofs_globals);pr_global_struct=(globalvars_t *)pr_globals;
    pr_edict_size=(offsetof(edict_t,v)+progs->entityfields*4+7)&~7;
    sv.edicts=calloc(EDICTS,pr_edict_size);assert(sv.edicts);sv.num_edicts=EDICTS;sv.max_edicts=EDICTS;
    builtins[builtin_of("aw_npctarget")]=npctarget;builtins[builtin_of("aw_converse")]=converse;
    builtins[builtin_of("aw_glut_prep")]=glut_prep;builtins[builtin_of("aw_glut_say")]=glut_say;
    builtins[builtin_of("aw_glut_text")]=glut_text;
    builtins[builtin_of("centerprint")]=ignore;builtins[builtin_of("sound")]=ignore;
    interact_fn=function_of("aw_interact");
    empty_text=string_at("");npc_class=string_at("aw_npc");text_line=npc_class;

    /* a. a hello-only actor, then a window person at once: the second person's window opens */
    kind[A]=KIND_HELLO;kind[B]=KIND_WINDOW;reset();
    use(A,10);use(B,10.5f);
    check("a. a hello line, then another person's window at once",hellos[A]==1 && windows[B]==1);

    /* b. a window, Goodbye, the same person at once: the window opens again */
    kind[B]=KIND_WINDOW;reset();
    use(B,20);window_up=0;use(B,20.5f);
    check("b. the same person again at once after Goodbye",windows[B]==2);

    /* c. a hello-only actor again within 4 s: nothing said; after 4 s: said again */
    kind[A]=KIND_HELLO;reset();
    use(A,30);use(A,31);
    check("c. the same hello-only actor within 4 s says nothing",hellos[A]==1);
    use(A,34.5f);
    check("c. and speaks again after 4 s",hellos[A]==2);

    /* d. a use while the window is up: no second window, nothing said */
    kind[B]=KIND_WINDOW;reset();
    use(B,40);use(B,40.5f);
    check("d. a use while the window is up opens no second window",windows[B]==1 && hellos[B]==0 && !subtitles[B]);

    /* e. a subtitle actor (no record) again within 4 s: no second subtitle */
    kind[A]=KIND_SUBTITLE;reset();
    use(A,50);use(A,51);
    check("e. the same subtitle actor within 4 s shows no second subtitle",subtitles[A]==1 && hellos[A]==0);
    use(A,54.5f);
    check("e. and shows it again after 4 s",subtitles[A]==2);

    printf("%s: %d of 7 checks failed\n",failures?"FAILED":"talk QC passed",failures);
    free(sv.edicts);free(raw);
    return failures;
}
