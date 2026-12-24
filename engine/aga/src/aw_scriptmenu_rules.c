/* SPDX-License-Identifier: GPL-2.0-or-later
 * The script browser's rules (aw_scriptmenu.h; DBG-SCRIPT-MENU-PLAYTHROUGH-76): menu.idx read in place, a row's label,
 * detail line and readable name, the checkpoint a row starts from, and the command's words. No engine dependencies;
 * host-tested by tests/aga_scriptmenu_test.c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_scriptmenu.h"

static int lower(int c){return c>='A' && c<='Z'?c-'A'+'a':c;}
static int same(const char *a,const char *b){
    for(;*a && *b;a++,b++)if(lower((unsigned char)*a)!=lower((unsigned char)*b))return 0;
    return !*a && !*b;
}
static int name_ok(const char *s){   /* a script's name: aw_script.c AW_ScriptNameOk's characters, under AW_SM_NAME */
    int n=(int)strlen(s);const char *p;
    if(n<1 || n>=AW_SM_NAME-6 || s[0]=='/' || s[n-1]=='/' || strstr(s,"..") || strstr(s,"//"))return 0;
    for(p=s;*p;p++)
        if(!((*p>='a' && *p<='z') || (*p>='A' && *p<='Z') || (*p>='0' && *p<='9') || *p=='_' || *p=='-' || *p=='.' ||
             *p=='/'))return 0;
    return 1;
}
static int number(const char *s,long *out){
    char *end;long v;
    if(!*s || !((*s>='0' && *s<='9') || (*s=='-' && s[1]>='0' && s[1]<='9')))return 0;
    v=strtol(s,&end,10);
    if(*end || v<-1 || v>32767)return 0;
    *out=v;return 1;
}

int AW_SmCount(const char *text,long size,int *entries,int *steps){
    long i=0;int e=0,c=0;
    if(size<5 || memcmp(text,"AWSM1",5) || (size>5 && text[5]!='\n' && text[5]!='\r'))return -1;
    while(i<size){
        if(i+1<size && text[i+1]=='|'){if(text[i]=='e')e++;else if(text[i]=='c')c++;}
        while(i<size && text[i]!='\n')i++;
        i++;
    }
    if(entries)*entries=e;
    if(steps)*steps=c;
    return 0;
}

/* LINE's fields between '|' made NULs into FIELD (at most MAX); their count */
static int split(char *line,char **field,int max){
    int n=0;char *p=line;
    field[n++]=p;
    for(;*p;p++)if(*p=='|'){*p=0;if(n>=max)return max+1;field[n++]=p+1;}
    return n;
}
static int start_of(char *s,aw_sm_entry_t *e){
    if((s[0]=='m' || s[0]=='s' || s[0]=='f') && s[1]==':' && s[2] && !strchr(s+2,' ')){
        e->start=s[0]=='m'?AW_SM_START_MAP:s[0]=='s'?AW_SM_START_SAVE:AW_SM_START_FILE;e->place=s+2;return 1;}
    if(!strcmp(s,"t") || !strcmp(s,"p")){e->start=s[0]=='t'?AW_SM_START_TITLE:AW_SM_START_PLAY;e->place="";return 1;}
    return 0;
}
int AW_SmParse(char *text,long size,aw_sm_catalogue_t *c,char *why,int why_size){
    int entries,steps,ne=0,ns=0,line_no=0,n;long i=0;char *line,*f[9];long v,w;
    if(why && why_size>0)why[0]=0;
    if(AW_SmCount(text,size,&entries,&steps)<0){if(why)snprintf(why,why_size,"line 1: not AWSM1");return 0;}
    c->whole=NULL;c->whole_from=c->whole_to=-1;
    while(i<size){
        line=text+i;line_no++;
        while(i<size && text[i]!='\n')i++;
        if(i<size)text[i++]=0;
        n=(int)strlen(line);
        if(n && line[n-1]=='\r')line[--n]=0;
        if(line_no==1 || !n || line[0]=='#' || line[1]!='|')continue;   /* the magic, a blank, a comment, another row */
        if(line[0]=='e'){
            aw_sm_entry_t *e;
            if(ne>=entries || split(line+2,f,7)!=7)goto bad;
            e=&c->entries[ne];memset(e,0,sizeof(*e));
            e->name=f[0];e->title=f[1];e->leaves=f[5];
            if(!name_ok(f[0]) || !f[1][0] || (int)strlen(f[1])>=AW_SM_TITLE || !f[5][0])goto bad;
            if(!number(f[2],&v) || v<AW_SM_MSQ || v>AW_SM_GYM)goto bad;
            e->category=(short)v;
            if(!strcmp(f[3],"-"))e->rung=-1;
            else if(number(f[3],&v) && v>=0)e->rung=(short)v;
            else goto bad;
            if(!start_of(f[4],e))goto bad;
            if(strlen(f[6])!=1 || !strchr("fwrtxd",f[6][0]))goto bad;
            e->kind=f[6][0];ne++;
        }else if(line[0]=='c'){
            aw_sm_step_t *s;
            if(ns>=steps || split(line+2,f,3)!=3)goto bad;
            s=&c->steps[ns];
            if(!number(f[0],&v) || v<0 || !name_ok(f[1]) || strlen(f[2])!=1 || !strchr("rvb",f[2][0]))goto bad;
            s->rung=(short)v;s->name=f[1];s->role=f[2][0];ns++;
        }else if(line[0]=='m'){
            if(split(line+2,f,3)!=3 || !f[0][0] || (int)strlen(f[0])>=AW_SM_TITLE || !number(f[1],&v) || !number(f[2],&w) ||
               v<0 || w<v)goto bad;
            c->whole=f[0];c->whole_from=(int)v;c->whole_to=(int)w;
        }
        continue;
    bad:
        if(why)snprintf(why,why_size,"line %d: not a %s row",line_no,line[0]=='e'?"script":line[0]=='c'?"chain":"whole quest");
        c->entry_count=ne;c->step_count=ns;
        return 0;
    }
    c->entry_count=ne;c->step_count=ns;
    if(c->whole && !ns){c->whole=NULL;}   /* a whole quest with no steps is no row */
    return 1;
}
int AW_SmFind(const aw_sm_catalogue_t *c,const char *name){
    int i;
    for(i=0;i<c->entry_count;i++)if(same(c->entries[i].name,name))return i;
    return -1;
}
int AW_SmLeaves(const aw_sm_entry_t *e,const char *save){
    const char *p=e->leaves;int n=(int)strlen(save);
    if(!n || !p || !strcmp(p,"-"))return 0;   /* "-": it leaves none */
    while(*p){
        const char *end=strchr(p,',');int k=end?(int)(end-p):(int)strlen(p);
        if(k==n){int i;for(i=0;i<n && lower((unsigned char)p[i])==lower((unsigned char)save[i]);i++);if(i==n)return 1;}
        if(!end)break;
        p=end+1;
    }
    return 0;
}
int AW_SmLeaverOf(const aw_sm_catalogue_t *c,const char *save){
    int i;
    for(i=0;i<c->entry_count;i++)if(AW_SmLeaves(&c->entries[i],save))return i;
    return -1;
}
int AW_SmRungEntry(const aw_sm_catalogue_t *c,int rung){
    int i;
    for(i=0;i<c->step_count;i++)if(c->steps[i].rung==rung && c->steps[i].role!='b')return AW_SmFind(c,c->steps[i].name);
    for(i=0;i<c->entry_count;i++)if(c->entries[i].rung==rung && c->entries[i].category==AW_SM_MSQ)return i;
    return -1;
}

int AW_SmAssisted(int kind){return kind=='t' || kind=='x' || kind=='d';}
const char *AW_SmKindWords(int kind){
    switch(kind){
    case 'f':return "played in full";
    case 'w':return "walked, by waypoints";
    case 'r':return "a recording played back";
    case 't':return "assisted: a teleport";
    case 'x':return "assisted: a forced target";
    case 'd':return "assisted: a debug command";
    case 'c':return "the main quest's rungs in one session";
    default:return "";
    }
}
void AW_SmLabel(const aw_sm_entry_t *e,char *out,int size){
    if(e->rung>=0)snprintf(out,size,"%2d %s\t%s",e->rung,e->title,e->name);   /* the titles in line under 100 rungs */
    else snprintf(out,size,"%s\t%s",e->title,e->name);
}
void AW_SmDetail(const aw_sm_entry_t *e,char *out,int size){
    char from[48];const char *lead;int assisted=AW_SmAssisted(e->kind);
    switch(e->start){
    case AW_SM_START_MAP:snprintf(from,sizeof(from),"map %s",e->place);break;
    case AW_SM_START_SAVE:snprintf(from,sizeof(from),"save %s",e->place);break;
    case AW_SM_START_FILE:snprintf(from,sizeof(from),"file %s",e->place);break;
    case AW_SM_START_TITLE:snprintf(from,sizeof(from),"the title");break;
    default:snprintf(from,sizeof(from),assisted?"in play":"In play");break;
    }
    /* the shortcut first (a line too long for the box loses its end, never that), then where, then what it keeps:
     * "From save sharn_errand > llevule_skull", "Assisted, map seyda > puzzle_box", "In play" */
    if(!e->kind){snprintf(out,size,"Your own script: runs in play");return;}
    if(e->kind=='c'){snprintf(out,size,"One session, from %s",from);return;}   /* the whole main quest's row */
    lead=assisted?"Assisted, ":e->start==AW_SM_START_PLAY?"":"From ";
    if(strcmp(e->leaves,"-"))snprintf(out,size,"%s%s > %s",lead,from,e->leaves);
    else snprintf(out,size,"%s%s",lead,from);
}
void AW_SmReadable(const char *name,char *out,int size){
    const char *p=strrchr(name,'/');int n=0;
    p=p?p+1:name;
    if(size<1)return;
    for(;*p && n<size-1 && n<AW_SM_TITLE-1;p++){
        if(*p=='.' && !strcmp(p,".awdbg"))break;
        out[n++]=*p=='_' || *p=='-'?' ':*p;
    }
    out[n]=0;
    if(out[0]>='a' && out[0]<='z')out[0]=(char)(out[0]-'a'+'A');
}
int AW_SmTitleLine(const char *line,char *out,int size){
    int n=0;
    if(strncmp(line,"#% title: ",10))return 0;
    for(line+=10;*line && *line!='\n' && *line!='\r' && *line!='|' && n<size-1 && n<AW_SM_TITLE-1;line++)
        out[n++]=*line>=32 && *line<127?*line:' ';
    while(n && out[n-1]==' ')n--;
    out[n]=0;
    return n>0;
}
int AW_SmStartLines(const aw_sm_entry_t *e,int in_play,int file_there,char *out,int size,char *why,int why_size){
    out[0]=0;if(why && why_size>0)why[0]=0;
    switch(e->start){
    case AW_SM_START_MAP:snprintf(out,size,"map %s\n",e->place);return 1;
    case AW_SM_START_TITLE:snprintf(out,size,"disconnect\naw_main_menu\n");return 1;
    case AW_SM_START_FILE:
        if(file_there){snprintf(out,size,"dbg loadgame file %s\n",e->place);return 1;}
        if(why)snprintf(why,why_size,"Needs saves/files/%s.aws",e->place);
        return 0;
    case AW_SM_START_SAVE:
        if(why)snprintf(why,why_size,"Needs %s: the quick save a run kept",e->place);
        return 0;
    default:
        if(in_play)return 1;
        if(why)snprintf(why,why_size,"Starts in play: load a game first");
        return 0;
    }
}
/* ---- the chain (aw_scriptmenu.h THE CHAIN) ---- */
int AW_SmChainStart(aw_sm_chain_t *ch,const aw_sm_catalogue_t *c,int from,int to,long now,char *why,int why_size){
    int i,first=-1,last=-1,lo,hi,r,prev;
    memset(ch,0,sizeof(*ch));ch->at=-1;ch->ended=AW_SM_STOPPED;
    if(why && why_size>0)why[0]=0;
    if(!c->step_count){if(why)snprintf(why,why_size,"menu.idx has no chain rows");return 0;}
    lo=c->steps[0].rung;hi=c->steps[c->step_count-1].rung;
    if(c->whole){if(from<0)from=c->whole_from;if(to<0)to=c->whole_to;}
    if(from<0)from=lo;
    if(to<0)to=hi;
    if(from>to){if(why)snprintf(why,why_size,"rung %d comes after rung %d",from,to);return 0;}
    if(from<lo || to>hi){if(why)snprintf(why,why_size,"the chain has rungs %d to %d",lo,hi);return 0;}
    for(i=0,prev=-1;i<c->step_count;i++){
        if(c->steps[i].rung<prev){if(why)snprintf(why,why_size,"the chain rows are out of order at rung %d",c->steps[i].rung);
                                  return 0;}
        prev=c->steps[i].rung;
        if(c->steps[i].rung>=from && c->steps[i].rung<=to){if(first<0)first=i;last=i;}
    }
    for(r=from;r<=to;r++){   /* every rung between has its step */
        for(i=first;i<=last && c->steps[i].rung!=r;i++);
        if(i>last){if(why)snprintf(why,why_size,"rung %d has no chain row",r);return 0;}
    }
    for(i=first;i<=last;i++){
        if(AW_SmFind(c,c->steps[i].name)>=0)continue;
        if(why)snprintf(why,why_size,"rung %d's script %s is not listed",c->steps[i].rung,c->steps[i].name);
        return 0;
    }
    ch->first=first;ch->last=last;ch->at=first;ch->from=from;ch->to=to;ch->verdict=AW_SM_PASS;
    ch->started=ch->rung_started=now;ch->ended=0;
    return 1;
}
const char *AW_SmChainStep(const aw_sm_chain_t *ch,const aw_sm_catalogue_t *c){
    return !ch->ended && ch->at>=ch->first && ch->at<=ch->last && ch->at<c->step_count?c->steps[ch->at].name:NULL;
}
int AW_SmChainEnded(aw_sm_chain_t *ch,const aw_sm_catalogue_t *c,int outcome,const char *state,long now,char *line,
                    int size,char *end,int end_size){
    const aw_sm_step_t *s;const aw_sm_entry_t *e,*played;int k,rung;long took;const char *word;
    if(size>0)line[0]=0;
    if(end_size>0)end[0]=0;
    if(!AW_SmChainStep(ch,c))return 0;
    s=&c->steps[ch->at];rung=s->rung;
    k=AW_SmFind(c,s->name);e=k>=0?&c->entries[k]:NULL;
    if(outcome==AW_SM_PASS && (!e || AW_SmAssisted(e->kind)))ch->verdict=AW_SM_INTERVENED;   /* unread: never a pass */
    if(outcome==AW_SM_PASS && ch->at<ch->last && c->steps[ch->at+1].rung==rung){ch->at++;return 1;}   /* its bridge */
    k=AW_SmRungEntry(c,rung);played=k>=0?&c->entries[k]:e;
    took=now-ch->rung_started;
    if(outcome==AW_SM_PASS){
        if(ch->verdict==AW_SM_PASS)ch->passed++;else ch->intervened++;
        snprintf(line,size,"Chain rung %d of %d to %d: %s: %s (%s), %ld s%s\n",rung,ch->from,ch->to,
                 ch->verdict==AW_SM_PASS?"PASS":"INTERVENED",played?played->title:s->name,played?played->name:s->name,took,
                 ch->verdict==AW_SM_PASS?"":"; a shortcut taken: not counted as a pass");
        if(ch->at<ch->last){ch->at++;ch->verdict=AW_SM_PASS;ch->rung_started=now;return 1;}
        ch->ended=AW_SM_PASS;
        snprintf(end,end_size,"Chain done: rungs %d to %d: %d PASS, %d INTERVENED, in %ld s\n",ch->from,ch->to,ch->passed,
                 ch->intervened,now-ch->started);
    }else{
        word=outcome==AW_SM_STOPPED?"STOPPED":"FAILED";
        snprintf(line,size,"Chain rung %d of %d to %d: %s (%s): %s (%s), at %s, after %ld s\n",rung,ch->from,ch->to,word,
                 state && state[0]?state:outcome==AW_SM_STOPPED?"stopped":"failed",played?played->title:s->name,
                 played?played->name:s->name,s->name,took);
        ch->ended=outcome==AW_SM_STOPPED?AW_SM_STOPPED:AW_SM_FAILED;
        snprintf(end,end_size,"Chain %s at rung %d: %d PASS, %d INTERVENED before it, in %ld s (dbg scripts chain %d %d: "
                 "that rung again, from its start)\n",outcome==AW_SM_STOPPED?"stopped":"stops",rung,ch->passed,
                 ch->intervened,now-ch->started,rung,ch->to);
    }
    ch->at=-1;
    return 0;
}
int AW_SmWholeEntry(const aw_sm_catalogue_t *c,aw_sm_entry_t *e,char *name,int size){
    int i,first=-1,last=-1,k;const aw_sm_entry_t *a,*b;
    memset(e,0,sizeof(*e));
    if(!c->whole || !c->step_count)return 0;
    for(i=0;i<c->step_count;i++){
        if(c->steps[i].rung<c->whole_from || c->steps[i].rung>c->whole_to)continue;
        if(first<0)first=i;
        last=i;
    }
    if(first<0 || (k=AW_SmFind(c,c->steps[first].name))<0)return 0;
    a=&c->entries[k];
    if((k=AW_SmFind(c,c->steps[last].name))<0)return 0;
    b=&c->entries[k];
    snprintf(name,size,"rungs %d to %d",c->whole_from,c->whole_to);
    e->name=name;e->title=c->whole;e->place=a->place;e->start=a->start;e->leaves=b->leaves;
    e->category=AW_SM_MSQ;e->rung=-1;e->kind='c';
    return 1;
}

void AW_SmArgs(int argc,char **argv,int *category,int *rung,char *search,int size){
    static const char *const words[]={"all","msq","quests","tests","gym","user"};
    int i,k,n=0;long v;
    *category=-1;*rung=-1;if(size>0)search[0]=0;
    for(i=0;i<argc;i++){
        for(k=0;k<AW_SM_CATEGORIES;k++)if(same(argv[i],words[k]) || (k==AW_SM_MSQ && same(argv[i],"main")) ||
                                         (k==AW_SM_QUESTS && same(argv[i],"quest")))break;
        if(k<AW_SM_CATEGORIES && *category<0){*category=k;continue;}
        if(*rung<0 && number(argv[i],&v) && v>=0){*rung=(int)v;continue;}
        if(n && n<size-1)search[n++]=' ';
        for(k=0;argv[i][k] && n<size-1;k++)search[n++]=argv[i][k];
        if(size>0)search[n]=0;
    }
}
