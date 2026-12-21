/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_repairall_rules.c: dbg inventory repair, the word's rules (REPAIR-ALL-WORD-75; aw_repairall.h). No engine
 * dependencies: aw_repairall.c gives them the game (tests/aga_repairall_game_test.c runs both over the repair list's own
 * code), tests/aga_repairall_test.c a stand-in that can break every rule. */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "aw_repairall.h"

static const char *const WORD="inventory: repair";

static int lower(int c){return c>='A' && c<='Z'?c+32:c;}
static int same(const char *a,const char *b){   /* record ids, without case */
    for(;*a && *b;a++,b++)if(lower((unsigned char)*a)!=lower((unsigned char)*b))return 0;
    return !*a && !*b;
}

static void sayf(const aw_repairall_t *r,const char *fmt,...){
    char line[AW_WINKEYS_LINE];va_list ap;size_t n;
    va_start(ap,fmt);vsnprintf(line,sizeof(line)-1,fmt,ap);va_end(ap);
    n=strlen(line);line[n]='\n';line[n+1]=0;
    r->say(r->ctx,line);
}
/* TEXT appended to OUT (SIZE bytes), cut at its end */
static void add(char *out,size_t size,const char *fmt,...){
    size_t n=strlen(out);va_list ap;
    if(n+1>=size)return;
    va_start(ap,fmt);vsnprintf(out+n,size-n,fmt,ap);va_end(ap);
}
static const char *where_words(int where){
    return where==AW_REPAIRALL_IN_HAND?"in hand":where==AW_REPAIRALL_WORN?"worn":"carried";
}
/* the tool kind ID carried now: 1 with *OUT; 0 when none is carried any more */
static int tool_now(const aw_repairall_t *r,const char *id,aw_repairall_tool_t *out){
    int i;aw_repairall_tool_t t;
    for(i=0;r->tool(r->ctx,i,&t);i++)if(same(t.id,id)){*out=t;return 1;}
    memset(out,0,sizeof(*out));snprintf(out->id,sizeof(out->id),"%s",id);
    return 0;
}
/* the tool the word uses next: the lowest quality with a use left, then the fewest uses left, then the first listed */
static int tool_next(const aw_repairall_t *r,aw_repairall_tool_t *out){
    int i,found=0;aw_repairall_tool_t t;
    for(i=0;r->tool(r->ctx,i,&t);i++){
        if(t.copies<1 || t.left<1)continue;
        if(!found || t.quality<out->quality || (t.quality==out->quality && t.left<out->left)){*out=t;found=1;}
    }
    return found;
}
/* the piece ID in SLOT below full now: its condition in *NOW; 0 when it is full (it left the list) */
static int piece_now(const aw_repairall_t *r,const char *id,int slot,int *now){
    int i;aw_repairall_piece_t p;
    for(i=0;r->piece(r->ctx,i,&p);i++)if(p.slot==slot && same(p.id,id)){*now=p.now;return 1;}
    return 0;
}
/* the open list's row the word tries next: the lowest WHERE, then the list's order; -1 when no row is to repair */
static int row_next(const aw_repairall_t *r,int rows,aw_repairall_piece_t *out){
    int k,best=-1;aw_repairall_piece_t p;
    for(k=0;k<rows;k++){
        if(!r->row(r->ctx,k,&p) || p.max<=0 || p.now>=p.max)continue;
        if(best<0 || p.where<out->where){*out=p;best=k;}
    }
    return best;
}
static int open_list(const aw_repairall_t *r,const char *tool){
    char id[AW_WINKEYS_ID];int n=r->list(r->ctx,id,sizeof(id));
    return n>=0 && same(id,tool)?n:-1;
}
/* Esc until no repair list is open; 1 when none is */
static int close_list(const aw_repairall_t *r){
    char id[AW_WINKEYS_ID];int i;
    for(i=0;i<3 && r->list(r->ctx,id,sizeof(id))>=0;i++)r->press(r->ctx,AW_WINKEYS_KEY_CLOSE);
    return r->list(r->ctx,id,sizeof(id))<0;
}
static int failed(const aw_repairall_t *r,const char *line){
    int closed=close_list(r);
    sayf(r,"%s: FAILED: %s; %s",WORD,line,closed?"no repair list open":"the repair list did not close after 3 presses of Esc");
    return AW_WINKEYS_FAILED;
}
/* the tool kinds the word used, as they were before its first use of each */
typedef struct {char id[AW_WINKEYS_ID];long copies;int left;} kind_t;

int AW_RepairAll(const aw_repairall_t *r){
    const char *why;char line[AW_WINKEYS_LINE],listed[AW_WINKEYS_ID];
    aw_repairall_tool_t tool,t0,t1;aw_repairall_piece_t p;kind_t kinds[AW_REPAIRALL_KINDS];
    int i,n,k,rows,res,skill0,skill,skill1,count[3]={0,0,0},used=0,tries=0,full=0,fails=0,roll,now1,still,named;
    float progress0,progress,progress1,chance;unsigned long tried0,won0,tried1,won1;
    if((why=r->not_now(r->ctx))!=NULL){sayf(r,"%s: REFUSED: not now: %s",WORD,why);return AW_WINKEYS_REFUSED;}
    r->armorer(r->ctx,&skill0,&progress0);
    /* the start: what is damaged, what tools are carried */
    for(i=0;r->piece(r->ctx,i,&p);i++)count[p.where<0 || p.where>2?2:p.where]++;
    line[0]=0;
    for(k=0;r->tool(r->ctx,k,&tool);k++)
        add(line,sizeof(line),"%s%s %ldx%d q %.2f",k?", ":"",tool.id,tool.copies,tool.left,tool.quality);
    sayf(r,"%s: start: %d damaged (%d in hand, %d worn, %d carried); tools %s; Armorer %d+%.3f",WORD,i,count[0],count[1],
         count[2],k?line:"none",skill0,progress0);
    for(;;){
        if(!r->piece(r->ctx,0,&p))break;                            /* every piece full */
        if(!tool_next(r,&tool))break;                               /* no tool with a use left */
        for(k=0;k<used && !same(kinds[k].id,tool.id);k++);
        if(k==used && used<AW_REPAIRALL_KINDS){
            snprintf(kinds[used].id,sizeof(kinds[0].id),"%s",tool.id);kinds[used].copies=tool.copies;kinds[used].left=tool.left;used++;
        }
        /* the tool used from the inventory window with its own keys (its lines said there) */
        if((res=r->open(r->ctx,tool.id))!=AW_WINKEYS_DONE){
            sayf(r,"%s: %s: the inventory window's use of %s opened no repair list (the line above says why)",WORD,
                 res==AW_WINKEYS_REFUSED?"REFUSED":"FAILED",tool.id);
            return res==AW_WINKEYS_REFUSED?AW_WINKEYS_REFUSED:AW_WINKEYS_FAILED;
        }
        if((rows=open_list(r,tool.id))<0){
            snprintf(line,sizeof(line),"no repair list of %s open after its use",tool.id);return failed(r,line);}
        if(row_next(r,rows,&p)<0){   /* the list and the damaged pieces read the same rows: a list without one is wrong */
            snprintf(line,sizeof(line),"the repair list of %s has no row to repair (%d rows) while pieces are damaged",
                     tool.id,rows);
            return failed(r,line);
        }
        /* the list's tries, while it stays open with this tool and has a row to repair */
        while(rows>=0 && (k=row_next(r,rows,&p))>=0){
            if(++tries>AW_REPAIRALL_TRIES){
                snprintf(line,sizeof(line),"more than %d tries in one word",AW_REPAIRALL_TRIES);return failed(r,line);}
            if((why=r->box(r->ctx))!=NULL){
                snprintf(line,sizeof(line),"the %s is over the repair list (it takes the keys)",why);return failed(r,line);}
            tool_now(r,tool.id,&t0);
            r->counts(r->ctx,&tried0,&won0);r->armorer(r->ctx,&skill,&progress);
            /* Home, the Down arrow to the row, each press checked, Enter */
            if(r->selected(r->ctx)!=k){
                r->press(r->ctx,AW_WINKEYS_KEY_HOME);
                if((i=r->selected(r->ctx))!=0){
                    snprintf(line,sizeof(line),"Home left the repair list's selection on row %d, not the first",i+1);
                    return failed(r,line);
                }
                while((i=r->selected(r->ctx))<k){
                    r->press(r->ctx,AW_WINKEYS_KEY_DOWN);
                    if(r->selected(r->ctx)!=i+1){
                        snprintf(line,sizeof(line),"the Down arrow took the repair list's selection from row %d to row %d, "
                                 "not %d",i+1,r->selected(r->ctx)+1,i+2);
                        return failed(r,line);
                    }
                }
            }
            r->press(r->ctx,AW_WINKEYS_KEY_ENTER);
            r->counts(r->ctx,&tried1,&won1);r->armorer(r->ctx,&skill1,&progress1);
            if(tried1!=tried0+1){
                snprintf(line,sizeof(line),"Enter on row %d (%s) made %lu tries, not one",k+1,p.id,tried1-tried0);
                return failed(r,line);
            }
            if(!r->last(r->ctx,&roll,&chance)){roll=-1;chance=0;}
            /* the piece as the inventory holds it now, and the list agreeing: listed below full, gone from it when full */
            if((now1=r->condition(r->ctx,p.id,p.slot,p.max))<0){
                snprintf(line,sizeof(line),"%s (%s) is not carried any more after a try",p.id,where_words(p.where));
                return failed(r,line);
            }
            if((n=piece_now(r,p.id,p.slot,&i))?i!=now1:now1<p.max){
                if(n)snprintf(line,sizeof(line),"the inventory holds %s at %d/%d, the repair list's row at %d",p.id,now1,p.max,i);
                else snprintf(line,sizeof(line),"the inventory holds %s at %d/%d, below full, and the repair list leaves it out",
                              p.id,now1,p.max);
                return failed(r,line);
            }
            n=tool_now(r,tool.id,&t1);
            /* the use spent first, either way (repair.cpp 30-33): the copy's uses one less, or at its last the copy gone
             * and the next one full (mwgui/repair.cpp onRepairItem) */
            if(t0.left>1?(t1.copies!=t0.copies || t1.left!=t0.left-1):
                         (t1.copies!=t0.copies-1 || (n && t1.copies>0 && t1.left!=t1.uses))){
                snprintf(line,sizeof(line),"the try did not spend one use of %s: %ldx%d -> %ldx%d",tool.id,t0.copies,t0.left,
                         t1.copies,t1.left);
                return failed(r,line);
            }
            if(won1!=won0 && won1!=won0+1){snprintf(line,sizeof(line),"one try counted %lu successes",won1-won0);return failed(r,line);}
            if(roll>=0 && (won1==won0+1)!=((float)roll<=chance)){
                snprintf(line,sizeof(line),"the try %s with roll %d at chance %.2f",won1==won0?"failed":"repaired",roll,chance);
                return failed(r,line);
            }
            if(won1==won0){                                         /* a failure changes nothing else */
                fails++;
                if(now1!=p.now || skill1!=skill || progress1!=progress){
                    snprintf(line,sizeof(line),"a failed try changed %s %d -> %d/%d, Armorer %d+%.3f -> %d+%.3f",p.id,p.now,
                             now1,p.max,skill,progress,skill1,progress1);
                    return failed(r,line);
                }
                sayf(r,"%s: try %d: %s %s %d -> %d/%d, %s (quality %.2f) roll %d at chance %.2f: failed; uses %ldx%d -> "
                     "%ldx%d%s; Armorer %d+%.3f -> %d+%.3f",WORD,tries,p.id,where_words(p.where),p.now,now1,p.max,tool.id,
                     tool.quality,roll,chance,t0.copies,t0.left,t1.copies,t1.left,t0.left>1?"":" (a copy used up)",skill,progress,
                     skill1,progress1);
            }else{
                int points=roll>=0?r->amount(r->ctx,tool.quality,roll):0,want=p.now+points;
                if(want>p.max)want=p.max;
                if(roll<0 || now1!=want){
                    snprintf(line,sizeof(line),"a success took %s %d -> %d/%d, the rule's %d (roll %d, quality %.2f)",p.id,p.now,
                             now1,p.max,want,roll,tool.quality);
                    return failed(r,line);
                }
                if(skill>=0 && skill<100 && skill1<=skill && progress1<=progress){
                    snprintf(line,sizeof(line),"a success gave Armorer no progress: %d+%.3f -> %d+%.3f",skill,progress,skill1,
                             progress1);
                    return failed(r,line);
                }
                if(now1>=p.max)full++;
                sayf(r,"%s: try %d: %s %s %d -> %d/%d, %s (quality %.2f) roll %d at chance %.2f: repaired (+%d of the rule's %d); "
                     "uses %ldx%d -> %ldx%d%s; Armorer %d+%.3f -> %d+%.3f",WORD,tries,p.id,where_words(p.where),p.now,now1,
                     p.max,tool.id,tool.quality,roll,chance,now1-p.now,points,t0.copies,t0.left,t1.copies,t1.left,
                     t0.left>1?"":" (a copy used up)",skill,progress,skill1,progress1);
            }
            rows=open_list(r,tool.id);
            if(rows<0 && r->list(r->ctx,listed,sizeof(listed))>=0){
                snprintf(line,sizeof(line),"the repair list of %s turned into one of %s",tool.id,listed);return failed(r,line);}
            if(rows<0 && t1.copies>0){
                snprintf(line,sizeof(line),"the repair list closed with %ld %s left",t1.copies,tool.id);return failed(r,line);}
            if(rows>=0 && t1.copies<1){
                snprintf(line,sizeof(line),"the repair list of %s stayed open after its last copy was used up",tool.id);
                return failed(r,line);
            }
        }
        if(!close_list(r))return failed(r,"the repair list stayed open");
    }
    /* the end: what is still damaged and why, the tries, the tools, Armorer */
    r->armorer(r->ctx,&skill1,&progress1);
    line[0]=0;
    for(still=0,named=0;r->piece(r->ctx,still,&p);still++)
        if(named<AW_REPAIRALL_NAMED){add(line,sizeof(line),"%s%s %s %d/%d",named?", ":"",p.id,where_words(p.where),p.now,p.max);named++;}
    if(still>named)add(line,sizeof(line)," and %d more",still-named);
    {char tools[200];tools[0]=0;
     for(k=0;k<used;k++){
         tool_now(r,kinds[k].id,&t1);
         add(tools,sizeof(tools),"%s%s %ldx%d -> %ldx%d",k?", ":"",kinds[k].id,kinds[k].copies,kinds[k].left,t1.copies,t1.left);
     }
     if(!still)
         sayf(r,"%s: done: all full: %d repaired to full; %d tries, %d repaired, %d failed; tools %s; Armorer %d+%.3f -> %d+%.3f",
              WORD,full,tries,tries-fails,fails,used?tools:"none used",skill0,progress0,skill1,progress1);
     else
         sayf(r,"%s: done: out of tools: %d still damaged (%s), no repair tool with a use left; %d repaired to full; %d tries, "
              "%d repaired, %d failed; tools %s; Armorer %d+%.3f -> %d+%.3f",WORD,still,line,full,tries,tries-fails,fails,
              used?tools:"none used",skill0,progress0,skill1,progress1);
    }
    return AW_WINKEYS_DONE;
}
