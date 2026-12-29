/* SPDX-License-Identifier: GPL-2.0-or-later
 * Waypoint files read by the engine's own reader (engine/aga/src/aw_route_rules.c, DBG-READMAP-ROUTE-77), one file a
 * line, so tests/test_waypoint.py holds tools/awpoint.py (the host's twin) to the same answers on the same files:
 *   FILE: OK points P notes N interior I map "M" title "T" ground G find "F" bytes B fnv1a H uses U "S"
 * (G the FOLLOWGROUND line's number, 0 none; F the FIND line's kind and target, "npc ref 32637", "door an id", "";
 * U the USE lines, S each by the point it is used before, "2:ref 296005;3:activator an_id", ROUTE-SWITCH-PRESS-77)
 *   FILE: REFUSED WHY
 * Each file is read as dbg goto waypoint reads it: fgets into a buffer of AW_WAYPOINT_LINE+4 bytes, a line at a time.
 * --index FILE: the route index (aw_route_rules.h THE ROUTE INDEX) as the engine splits it, a line each:
 *   N: fields K id=I file=F title=T from=A to=B replaces=R description=D [cut]   (a route line)
 *   N: skip                                                                   (a comment, a blank line, the head)
 * --id WORD...: each WORD as AW_WaypointIndexId reads it: "WORD: id N" or "WORD: no"
 * --list INDEX [WORD...]: dbg goto waypoint list WORD... on INDEX as the game folder's index, the lines the engine's
 *   wp_list (aw_interact.c) says, by the same rules (AW_WaypointListArgs, AW_WaypointListRoute, AW_WaypointListEnd;
 *   WAYPOINT-LIST-CONSOLE-OVERFLOW-77), each as Con_Printf gets it */
#include <stdio.h>
#include <string.h>
#include "aw_route_rules.h"

#define USES_SAID 1024   /* the USE lines said, as tools/awpoint.py's Waypoints.uses_words cuts them */

static void one(const char *path)
{
    char line[AW_WAYPOINT_LINE+4],note[AW_WAYPOINT_NOTE+1],why[200],find[AW_WAYPOINT_FIND_ID+16];long at[3],bytes=0;
    char uses[USES_SAID];unsigned long h=AW_WAYPOINT_HASH0;aw_waypoint_read_t w;FILE *f;int said=0,k,n;
    AW_WaypointReadBegin(&w);uses[0]=0;
    if(!(f=fopen(path,"rb"))){printf("%s: REFUSED could not be read\n",path);return;}
    while(fgets(line,sizeof(line),f)){
        k=(int)strlen(line);h=AW_WaypointHash(h,line,k);bytes+=k;
        if((said=AW_WaypointReadLine(&w,line,at,note,why,sizeof(why)))<0)break;
        /* ROUTE-SWITCH-PRESS-77: each USE by the point it is used before: "2:ref 296005", "3:activator an_id" */
        n=(int)strlen(uses);
        if(said==3 && n<USES_SAID-AW_WAYPOINT_FIND_ID-24){
            if(w.use_ref)snprintf(uses+n,(size_t)(USES_SAID-n),"%s%d:ref %lu",n?";":"",w.points+1,w.use_ref);
            else snprintf(uses+n,(size_t)(USES_SAID-n),"%s%d:activator %s",n?";":"",w.points+1,w.use_id);
        }
    }
    fclose(f);
    if(said>=0 && !AW_WaypointReadEnd(&w,why,sizeof(why)))said=-1;
    if(said<0){printf("%s: REFUSED %s\n",path,why);return;}
    if(!w.find)find[0]=0;
    else if(w.find_ref)snprintf(find,sizeof(find),"%s ref %lu",AW_WaypointFindWord(w.find),w.find_ref);
    else snprintf(find,sizeof(find),"%s %s",AW_WaypointFindWord(w.find),w.find_id);
    printf("%s: OK points %d notes %d interior %d map \"%s\" title \"%s\" ground %d find \"%s\" bytes %ld fnv1a "
           "%08lx uses %d \"%s\"\n",path,w.points,w.notes_all,w.interior,w.map,w.title,w.ground,find,bytes,h,w.uses_all,
           uses);
}

static void index_lines(const char *path)
{
    static const char *const names[AW_WAYPOINT_INDEX_FIELDS]={"id","file","title","from","to","replaces",
                                                            "description"};
    char line[AW_WAYPOINT_INDEX_LINE+4],*field[AW_WAYPOINT_INDEX_FIELDS];FILE *f;int n=0,k,c,cut;
    if(!(f=fopen(path,"rb"))){printf("%s: could not be read\n",path);return;}
    while(fgets(line,sizeof(line),f)){
        n++;
        cut=!strchr(line,'\n') && !feof(f);   /* as the engine's wp_index_next: the rest of a long line passed over */
        if(cut)while((c=fgetc(f))!=EOF && c!='\n');
        k=AW_WaypointIndexFields(line,field);
        if(!k){printf("%d: skip\n",n);continue;}
        printf("%d: fields %d",n,k);
        for(c=0;c<AW_WAYPOINT_INDEX_FIELDS;c++)printf(" %s=%s",names[c],field[c]);
        printf("%s\n",cut?" cut":"");
    }
    fclose(f);
}

/* the engine's wp_list on one index, the game folder's (wp_index_open and wp_index_next as aw_interact.c reads them) */
static void list_lines(const char *path,int n,char **words)
{
    char line[AW_WAYPOINT_INDEX_LINE+4],*field[AW_WAYPOINT_INDEX_FIELDS],filter[AW_WAYPOINT_LIST_FILTER+1];
    char said[AW_WAYPOINT_LIST_SAID],why[200];FILE *f;int page,routes=0,matched=0,cut,c,k;
    if(!AW_WaypointListArgs(n,words,filter,&page,why,sizeof(why))){printf("goto: waypoint list: refused: %s\n",why);return;}
    if(!(f=fopen(path,"rb"))){
        printf("goto: waypoint list: no awdbg/waypoints/" AW_WAYPOINT_INDEX " in the remote folder or the game folder\n");
        return;
    }
    if(!fgets(line,sizeof(line),f))line[0]=0;
    k=(int)strlen(line);while(k && (line[k-1]=='\n' || line[k-1]=='\r'))line[--k]=0;
    if(strcmp(line,AW_WAYPOINT_INDEX_HEAD)){
        printf("goto: waypoint list: %s: its first line is not \"" AW_WAYPOINT_INDEX_HEAD "\"\n",path);
        printf("goto: waypoint list: no awdbg/waypoints/" AW_WAYPOINT_INDEX " in the remote folder or the game folder\n");
        fclose(f);return;
    }
    printf("goto: waypoint list: %s (the game folder):\n",path);
    while(fgets(line,sizeof(line),f)){
        cut=!strchr(line,'\n') && !feof(f);
        if(cut)while((c=fgetc(f))!=EOF && c!='\n');
        if(AW_WaypointIndexFields(line,field)<=0)continue;
        routes++;
        if(AW_WaypointListRoute(field,cut,filter,page,&matched,said,sizeof(said)))printf("goto: waypoint list: %s\n",said);
    }
    fclose(f);
    printf("goto: waypoint list: %d route%s\n",routes,routes==1?"":"s");
    AW_WaypointListEnd(routes,matched,page,filter,said,sizeof(said));
    printf("goto: waypoint list: %s\n",said);
}

int main(int argc,char **argv)
{
    int i;unsigned long n;
    if(argc==3 && !strcmp(argv[1],"--index")){index_lines(argv[2]);return 0;}
    if(argc>=3 && !strcmp(argv[1],"--list")){list_lines(argv[2],argc-3,argv+3);return 0;}
    if(argc>1 && !strcmp(argv[1],"--id")){
        for(i=2;i<argc;i++){
            if(AW_WaypointIndexId(argv[i],&n))printf("%s: id %lu\n",argv[i],n);
            else printf("%s: no\n",argv[i]);
        }
        return 0;
    }
    for(i=1;i<argc;i++)one(argv[i]);
    return 0;
}
