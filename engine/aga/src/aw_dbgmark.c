/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg mark / dbg recall: numbered debug marks (DBG-MARK-RECALL-73, docs/CAMERA_MARKS.md "Debug marks"). Two console commands reached
 * through the on-disk dbg catalogue:
 *
 *   dbg mark [NAME]          the place the player stands, as the next numbered mark (a NAME used before: that mark
 *                            is set here again, its number kept)
 *   dbg mark list            every mark: number, name, place, map, position, view
 *   dbg mark del N|NAME      that mark out of the file (the others keep their numbers)
 *   dbg mark clear [yes]     every mark out of the file (alone: says how many and asks for "yes")
 *   dbg mark spell           the game's own mark (the Mark spell's, kept in the saved game: aw_spellmark.c), read only
 *   dbg recall N|NAME        back to that mark (alone: the list)
 *
 * The marks live in saves/debug-marks.txt in the game folder (aw_dbgmark_rules.c: the line), never in memory between
 * commands and never in a saved game: nothing to reset on New Game, nothing in the save, and the file can be edited or
 * sent with a test. Each command opens the file, reads it line by line and closes it; a change rewrites it in one go
 * from a buffer given back at once (the C library's rename is not linked on the Amiga, as dbg cam mark).
 * A recall travels by the debug teleport's own routes (aw_scene.c AW_SceneDebugRecall: dbg tp X Y Z outdoors, the
 * door's load for a room). It never casts, gives no skill use, takes no follower along, and never touches the game's
 * one Mark (the spell's), the scripts' no-teleport switch, a quest stage or the clock. */
#include "quakedef.h"
#include "aw_links.h"
#include "amiwind_version.h"
#include "aw_dbgmark.h"
#include "aw_spellmark.h"
#include "aw_clock.h"
#include "aw_world.h"
#include "aw_maps.h"
#include "aw_testbox.h"
#include "aw_tryalloc.h"
#include "aw_look.h"   /* a mark's pitch: the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */

#define USAGE_MARK "Usage: dbg mark [NAME] / dbg mark list / dbg mark del N|NAME / dbg mark clear [yes] / dbg mark spell\n"
#define USAGE_RECALL "Usage: dbg recall N|NAME (dbg mark list shows the marks)\n"

static int read_line(FILE *f,int *left,char *line) {
    int n=0,c;
    if(*left<=0)return 0;
    while(*left>0){
        c=fgetc(f);
        if(c==EOF){if(!n)return 0;break;}
        --*left;
        if(c=='\n')break;
        if(c=='\r')continue;
        if(n>=AW_DBGMARK_LINE-1)return -1;
        line[n++]=(char)c;
    }
    line[n]=0;return 1;
}
static int marks_path(char *out,int size) {
    int n=snprintf(out,size,"%s/saves/" AW_DBGMARK_FILE,com_gamedir);
    return n>0 && n<size;
}
/* The marks file, read from its first mark on; NULL when there is none (*bad 0) or its header is wrong (*bad 1). */
static FILE *open_marks(int *left,int *bad) {
    FILE *f;char path[256],line[AW_DBGMARK_LINE];
    *bad=0;
    if(!marks_path(path,sizeof(path)) || !(f=fopen(path,"rb")))return NULL;
    *left=AW_DBGMARK_FILE_BYTES;
    if(read_line(f,left,line)!=1 || strcmp(line,AW_DBGMARK_MAGIC)){fclose(f);*bad=1;return NULL;}
    return f;
}
static void bad_file(void) {
    Con_Printf("Debug marks: saves/" AW_DBGMARK_FILE " has an invalid line, a wrong header or is too large; nothing changed.\n");
}
/* KEY's mark: 1 found, 0 not there, -1 the file is invalid (said). */
static int find_mark(const char *key,aw_dbgmark_t *m) {
    FILE *f;int left,bad,status,parsed,found=0;char line[AW_DBGMARK_LINE];
    f=open_marks(&left,&bad);
    if(!f){if(bad)bad_file();return bad?-1:0;}
    while((status=read_line(f,&left,line))>0){
        parsed=AW_DbgMarkParse(line,m);
        if(parsed<0){status=-1;break;}
        if(parsed && AW_DbgMarkMatches(m,key)){found=1;break;}
    }
    if(!found && status==0 && left<=0 && fgetc(f)!=EOF)status=-1;   /* over the size limit */
    fclose(f);
    if(status<0 && !found){bad_file();return -1;}
    return found;
}
static edict_t *player(void) {
    if(!sv.active || svs.maxclients!=1 || cls.state!=ca_connected || !svs.clients || !svs.clients[0].edict){
        Con_Printf("Debug marks: start the local scene first.\n");return NULL;
    }
    return svs.clients[0].edict;
}
static void describe(const aw_dbgmark_t *m,const char *what) {
    Con_Printf("Debug mark %d%s%s%s: %s, map %s %s %ld %ld %ld, facing %ld tilt %ld%s\n",m->number,m->name[0]?" (":"",
        m->name,m->name[0]?")":"",m->place,m->map,m->global?"outdoors":"room",(long)m->point[0],(long)m->point[1],
        (long)m->point[2],(long)m->yaw,(long)m->pitch,what);
    if(m->global)Con_Printf("  original %ld %ld %ld (dbg tp X Y Z); %s\n",(long)m->ground[0],(long)m->ground[1],
        (long)m->ground[2],m->note);
    else Con_Printf("  %s\n",m->note);
}
static void list_command(void) {
    FILE *f;int left,bad,status,parsed,shown=0;char line[AW_DBGMARK_LINE];aw_dbgmark_t m;
    f=open_marks(&left,&bad);
    if(!f){if(bad)bad_file();else Con_Printf("No marks yet: dbg mark [NAME] marks the place you stand.\n");return;}
    while((status=read_line(f,&left,line))>0){
        parsed=AW_DbgMarkParse(line,&m);
        if(parsed<0){status=-1;break;}
        if(parsed){describe(&m,"");shown++;}
    }
    if(status==0 && left<=0 && fgetc(f)!=EOF)status=-1;   /* over the size limit */
    fclose(f);
    if(status<0){bad_file();return;}
    Con_Printf("%d debug mark%s (saves/" AW_DBGMARK_FILE ").\n",shown,shown==1?"":"s");
}
/* The player's place now as mark M (number and name set by the caller); the game's Mark takes it too (aw_spellmark.c). */
int AW_DbgMarkPlace(edict_t *p,aw_dbgmark_t *m) {
    long x,y;int year,month,day,hour,minute,kind;float yaw,pitch,feet[3],arrival[3];char id[96],text[112],target[32];
    const char *region;
    if(strlen(sv.name)<1 || strlen(sv.name)>=sizeof(m->map))return 0;
    strcpy(m->map,sv.name);
    VectorCopy(p->v.origin,m->point);
    yaw=cl.viewangles[1]-360.0f*(float)floor(cl.viewangles[1]/360.0f);
    yaw=(float)floor(yaw*10.0f+.5f)/10.0f;if(yaw>=360)yaw=0;
    pitch=AW_LOOK_CLAMP(cl.viewangles[0]);   /* the look range (aw_look.h; 80 before, a view past it was cut) */
    m->yaw=yaw;m->pitch=pitch;
    /* outdoors: the original coordinates of the feet (dbg tp X Y Z names the floor), by the shared conversion (the
     * region table, then the loaded CHIM frame of this map; a room has none), and only when the map the coordinate
     * teleport picks for them lies on the same land (Mournhold's districts keep their own units) */
    VectorCopy(p->v.origin,feet);feet[2]+=p->v.mins[2];
    m->global=AW_WorldToSource(sv.name,feet,m->ground) && AW_WorldMapTarget(m->ground,target,arrival) &&
              !strcmp(AW_IslandOf(target),AW_IslandOf(sv.name));
    kind=AW_HudPlayerCell(&x,&y,id,sizeof(id),&region);
    if(kind==1)snprintf(text,sizeof(text),"CELL %ld,%ld %s",x,y,region?region:"");
    else if(kind==2)snprintf(text,sizeof(text),"INT %s",id);
    else snprintf(text,sizeof(text),"-");
    AW_DbgMarkCleanText(text,m->place,sizeof(m->place));
    if(AW_ClockReady()){
        AW_ClockDate(&year,&month,&day,&hour,&minute);
        snprintf(id,sizeof(id),"AmiWind v" AMIWIND_VERSION ", game day %d.%d.%d %02d:%02d",day,month,year,hour,minute);
    }else snprintf(id,sizeof(id),"AmiWind v" AMIWIND_VERSION);
    AW_DbgMarkCleanText(id,m->note,sizeof(m->note));
    return 1;
}
/* The whole file again: the header, KEPT (lines with their line ends) and LINE (one more, or none). */
static int write_marks(const char *kept,const char *line) {
    char path[256];FILE *out;int status;
    if(!AW_CamSavesFolder(path,sizeof(path)) || !marks_path(path,sizeof(path))){
        Con_Printf("Debug marks: cannot create the saves folder.\n");return 0;
    }
    out=fopen(path,"wb");
    if(!out){Con_Printf("Debug marks: cannot write saves/" AW_DBGMARK_FILE ".\n");return 0;}
    status=fprintf(out,"%s\n%s%s%s",AW_DBGMARK_MAGIC,kept,line?line:"",line?"\n":"")>0;
    status=fclose(out)==0 && status;
    if(!status)Con_Printf("Debug marks: cannot write saves/" AW_DBGMARK_FILE ".\n");
    return status;
}
/* Every line of the file but the one KEY names into a buffer (the caller frees it). DROP: KEY's mark is left out and
 * copied into *FOUND; else it is kept in its place, marked by *AT (its offset in the buffer). *HIGHEST: the highest
 * number, *COUNT the marks read. NULL when the file is invalid or there is no memory (said). */
static char *read_all(const char *key,int drop,aw_dbgmark_t *found,int *at,int *highest,int *count) {
    FILE *f;int left,bad,status=0,used=0,n,parsed;char line[AW_DBGMARK_LINE],*kept;aw_dbgmark_t m;
    *highest=*count=0;if(at)*at=-1;if(found)found->number=0;
    kept=AW_TryMalloc(AW_DBGMARK_FILE_BYTES+AW_DBGMARK_LINE+8);
    if(!kept){Con_Printf("Debug marks: no memory to rewrite the file.\n");return NULL;}
    kept[0]=0;
    f=open_marks(&left,&bad);
    if(!f && bad){free(kept);bad_file();return NULL;}
    if(f){
        while((status=read_line(f,&left,line))>0){
            parsed=AW_DbgMarkParse(line,&m);
            if(parsed<0){status=-1;break;}
            if(parsed){
                (*count)++;if(m.number>*highest)*highest=m.number;
                if(key && found && !found->number && AW_DbgMarkMatches(&m,key)){
                    *found=m;
                    if(drop)continue;
                    if(at)*at=used;
                }
            }
            n=(int)strlen(line);
            if(used+n+2>AW_DBGMARK_FILE_BYTES+2){status=-1;break;}   /* never: the read stops at the file's limit */
            memcpy(kept+used,line,n);used+=n;kept[used++]='\n';kept[used]=0;
        }
        if(status==0 && left<=0 && fgetc(f)!=EOF)status=-1;
        fclose(f);
        if(status<0){free(kept);Con_Printf("Debug marks: saves/" AW_DBGMARK_FILE " is invalid or full; nothing changed.\n");return NULL;}
    }
    return kept;
}
static void mark_command(const char *name) {
    edict_t *p;aw_dbgmark_t m,old;char line[AW_DBGMARK_LINE],*kept,*rest;int at,highest,count,ok,n;
    if(name && !AW_DbgMarkValidName(name)){
        Con_Printf("dbg mark NAME: 1..31 of A-Z a-z 0-9 _ - . starting with a letter (not list, del, clear, spell or yes).\n");
        return;
    }
    if(!(p=player()))return;
    if(AW_SceneStarting()){Con_Printf("Debug marks: a load is in progress; mark again when it has arrived.\n");return;}
    memset(&m,0,sizeof(m));
    if(!AW_DbgMarkPlace(p,&m)){Con_Printf("Debug marks: this place cannot be written (map %s).\n",sv.name);return;}
    if(!(kept=read_all(name,0,&old,&at,&highest,&count)))return;
    if(name && old.number){
        /* that name's mark, set here again: its number kept, the line replaced in its place */
        m.number=old.number;Q_strcpy_bounded(m.name,old.name,sizeof(m.name));
        if(!AW_DbgMarkFormat(&m,line,sizeof(line))){free(kept);Con_Printf("Debug marks: this place cannot be written.\n");return;}
        rest=strchr(kept+at,'\n');rest=rest?rest+1:kept+strlen(kept);
        n=(int)strlen(line);
        if(at+n+1+(int)strlen(rest)+8>AW_DBGMARK_FILE_BYTES){
            free(kept);Con_Printf("Debug marks: saves/" AW_DBGMARK_FILE " is full (%d marks); dbg mark del or clear first.\n",count);return;
        }
        memmove(kept+at+n+1,rest,strlen(rest)+1);memcpy(kept+at,line,n);kept[at+n]='\n';
        ok=write_marks(kept,NULL);free(kept);
        if(ok)describe(&m," (set here again)");
        return;
    }
    if(highest>=AW_DBGMARK_MAX){free(kept);Con_Printf("Debug marks: mark %d is the last number; dbg mark clear starts again.\n",AW_DBGMARK_MAX);return;}
    m.number=highest+1;
    if(name)Q_strcpy_bounded(m.name,name,sizeof(m.name));
    if(!AW_DbgMarkFormat(&m,line,sizeof(line))){free(kept);Con_Printf("Debug marks: this place cannot be written.\n");return;}
    if((int)strlen(kept)+(int)strlen(line)+8>AW_DBGMARK_FILE_BYTES){
        free(kept);Con_Printf("Debug marks: saves/" AW_DBGMARK_FILE " is full (%d marks); dbg mark del or clear first.\n",count);return;
    }
    ok=write_marks(kept,line);free(kept);
    if(ok)describe(&m,"");
}
static void del_command(const char *key) {
    aw_dbgmark_t m;char *kept;int highest,count,ok;
    if(!AW_DbgMarkNumber(key) && !AW_DbgMarkValidName(key)){Con_Printf(USAGE_MARK);return;}
    if(!(kept=read_all(key,1,&m,NULL,&highest,&count)))return;
    if(!m.number){free(kept);Con_Printf("No debug mark %s; dbg mark list shows the marks.\n",key);return;}
    ok=write_marks(kept,NULL);free(kept);
    if(ok)Con_Printf("Debug mark %d%s%s%s removed; %d left.\n",m.number,m.name[0]?" (":"",m.name,m.name[0]?")":"",count-1);
}
static void clear_command(int yes) {
    aw_dbgmark_t m;char *kept;int highest,count;
    if(!(kept=read_all(NULL,0,&m,NULL,&highest,&count)))return;
    free(kept);
    if(!count){Con_Printf("No marks to clear.\n");return;}
    if(!yes){Con_Printf("dbg mark clear yes removes all %d debug mark%s (numbers start at 1 again).\n",count,count==1?"":"s");return;}
    if(write_marks("",NULL))Con_Printf("Debug marks cleared: %d removed.\n",count);
}
static void dbgmark_command(void) {
    int n=Cmd_Argc();const char *sub=n>1?Cmd_Argv(1):"";
    if(n==1){mark_command(NULL);return;}
    if(!Q_strcasecmp((char *)sub,"list") && n==2){list_command();return;}
    if(!Q_strcasecmp((char *)sub,"del") && n==3){del_command(Cmd_Argv(2));return;}
    if(!Q_strcasecmp((char *)sub,"clear") && (n==2 || (n==3 && !Q_strcasecmp(Cmd_Argv(2),"yes")))){clear_command(n==3);return;}
    if(!Q_strcasecmp((char *)sub,"spell") && n==2){AW_SpellMarkReport();return;}   /* the game's mark: read only */
    if(n==2 && AW_DbgMarkValidName(sub)){mark_command(sub);return;}
    Con_Printf(USAGE_MARK);
}
static void dbgrecall_command(void) {
    aw_dbgmark_t m;int found,result;char how[48];
    if(Cmd_Argc()!=2){Con_Printf(USAGE_RECALL);if(Cmd_Argc()==1)list_command();return;}
    if(!AW_DbgMarkNumber(Cmd_Argv(1)) && !AW_DbgMarkValidName(Cmd_Argv(1))){Con_Printf(USAGE_RECALL);return;}
    if(AW_SceneTpHold("aw_dbgrecall"))return;   /* a load runs: held, as dbg tp (DBG-TP-DURING-LOAD-66) */
    found=find_mark(Cmd_Argv(1),&m);
    if(found<=0){if(!found)Con_Printf("No debug mark %s; dbg mark list shows the marks. Nothing moved.\n",Cmd_Argv(1));return;}
    if(!player())return;
    snprintf(how,sizeof(how),"dbg recall %d",m.number);
    result=AW_SceneDebugRecall(m.global?m.ground:NULL,m.map,m.point,m.yaw,m.pitch,how);
    if(!result){
        Con_Printf("Debug mark %d: travel not possible now (no game, a load, the player is dead or the story holds him, "
                   "or map %s is not on this disk); nothing moved.\n",m.number,m.map);
        return;
    }
    describe(&m,m.global?" (travelling as dbg tp X Y Z)":" (travelling as a door)");
}
void AW_DbgMarkInit(void) {
    Cmd_AddCommand("aw_dbgmark",dbgmark_command);
    Cmd_AddCommand("aw_dbgrecall",dbgrecall_command);
}
