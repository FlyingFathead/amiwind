/* SPDX-License-Identifier: GPL-3.0-only
 * The script browser's rules (DBG-SCRIPT-MENU-PLAYTHROUGH-76; engine/aga/src/aw_scriptmenu_rules.c, run by
 * tests/test_script_menu.py): a catalogue written here read in place, each refusal by its line, a row's label, detail
 * line and readable name, the checkpoint lines, the command's words; with a path, the catalogue the macro library
 * writes (tools/macro_library.py catalogue), read as the game reads it.
 */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_scriptmenu.h"

static char *held[64];static int held_count;
static char *copy(const char *s){char *p=(char *)malloc(strlen(s)+1);assert(p);strcpy(p,s);held[held_count++]=p;return p;}
/* TEXT read as the game reads it; 1, 0 refused (WHY), -1 not AWSM1 */
static int parse(const char *text,aw_sm_catalogue_t *c,char *why){
    int e,s;char *t=copy(text);long n=(long)strlen(t);
    memset(c,0,sizeof(*c));
    if(AW_SmCount(t,n,&e,&s)<0)return -1;
    c->entries=(aw_sm_entry_t *)calloc((size_t)e+1,sizeof(aw_sm_entry_t));
    c->steps=(aw_sm_step_t *)calloc((size_t)s+1,sizeof(aw_sm_step_t));
    return AW_SmParse(t,n,c,why,120);
}
static void done(aw_sm_catalogue_t *c){free(c->entries);free(c->steps);memset(c,0,sizeof(*c));}
static int refused(const char *row,const char *why_holds){
    char text[600],why[120];aw_sm_catalogue_t c;int r;
    snprintf(text,sizeof(text),"AWSM1\n# a comment\n%s\n",row);
    r=parse(text,&c,why);done(&c);
    if(r!=0)fprintf(stderr,"not refused: %s\n",row);
    if(r==0 && !strstr(why,why_holds))fprintf(stderr,"why %s, not %s\n",why,why_holds);
    return r==0 && strstr(why,why_holds)!=NULL;
}

#define SAMPLE \
    "AWSM1\n" \
    "# the script browser: a sample\n" \
    "m|The whole main quest|0|2\n" \
    "e|quests/main/opening_restart_to_seyda|New game to Seyda Neen|1|0|m:seyda|seyda_released|w\n" \
    "e|quests/main/chain_to_puzzle_box|Opening to the puzzle box|1|1|m:seyda|puzzle_box|d\n" \
    "e|quests/main/opening_seyda_to_caius|Seyda Neen to Caius Cosades|1|1|s:seyda_released|-|w\n" \
    "e|quests/main/from_puzzle_box_to_hasphat_notes|Puzzle box to Hasphat's notes|1|2|s:puzzle_box|hasphat_notes,x|w\r\n" \
    "e|mechanics/saves/load_named|A named save|3|-|f:checkpoint_a|-|f\n" \
    "e|gym/security_session|Security in the gym|4|-|p|-|f\n" \
    "x|a row of a later catalogue|left out\n" \
    "\n" \
    "c|0|quests/main/opening_restart_to_seyda|r\n" \
    "c|1|quests/main/opening_seyda_to_caius|r\n" \
    "c|2|quests/main/from_puzzle_box_to_hasphat_notes|r\n"

static void sample(void){
    aw_sm_catalogue_t c;char why[120],out[200];int e,s,i;const char *words[4];
    char *t=copy(SAMPLE);
    assert(AW_SmCount(t,(long)strlen(t),&e,&s)==0 && e==6 && s==3);
    assert(parse(SAMPLE,&c,why)==1 && !why[0]);
    assert(c.entry_count==6 && c.step_count==3);
    assert(c.whole && !strcmp(c.whole,"The whole main quest") && c.whole_from==0 && c.whole_to==2);
    assert(c.entries[0].start==AW_SM_START_MAP && !strcmp(c.entries[0].place,"seyda") && c.entries[0].rung==0 &&
           c.entries[0].category==AW_SM_MSQ && c.entries[0].kind=='w' && !strcmp(c.entries[0].leaves,"seyda_released"));
    assert(c.entries[2].start==AW_SM_START_SAVE && !strcmp(c.entries[2].place,"seyda_released"));
    assert(!strcmp(c.entries[3].leaves,"hasphat_notes,x"));   /* a CR before the line end is no part of the row */
    assert(c.entries[4].start==AW_SM_START_FILE && c.entries[4].rung==-1 && c.entries[4].category==AW_SM_TESTS);
    assert(c.entries[5].start==AW_SM_START_PLAY && !strcmp(c.entries[5].place,"") && c.entries[5].category==AW_SM_GYM);
    assert(c.steps[1].rung==1 && c.steps[1].role=='r' && !strcmp(c.steps[1].name,"quests/main/opening_seyda_to_caius"));
    /* a name found whatever its case; a rung's entry is its chain step, not another entry of the rung */
    assert(AW_SmFind(&c,"QUESTS/MAIN/chain_to_puzzle_box")==1 && AW_SmFind(&c,"nothere")==-1);
    assert(AW_SmRungEntry(&c,1)==2 && AW_SmRungEntry(&c,2)==3 && AW_SmRungEntry(&c,0)==0 && AW_SmRungEntry(&c,9)==-1);
    /* the saves a row leaves, a comma between them; the run that leaves a save */
    assert(AW_SmLeaves(&c.entries[3],"hasphat_notes") && AW_SmLeaves(&c.entries[3],"X") &&
           !AW_SmLeaves(&c.entries[3],"hasphat") && !AW_SmLeaves(&c.entries[2],"-"));
    assert(AW_SmLeaverOf(&c,"seyda_released")==0 && AW_SmLeaverOf(&c,"puzzle_box")==1 && AW_SmLeaverOf(&c,"none")==-1);
    /* labels: the rung in two places, the title, a tab, the name (the list box's search finds every part) */
    AW_SmLabel(&c.entries[0],out,sizeof(out));
    assert(!strcmp(out," 0 New game to Seyda Neen\tquests/main/opening_restart_to_seyda"));
    AW_SmLabel(&c.entries[4],out,sizeof(out));assert(!strcmp(out,"A named save\tmechanics/saves/load_named"));
    /* the detail line: a shortcut first, then where it starts, then what it keeps */
    AW_SmDetail(&c.entries[1],out,sizeof(out));assert(!strcmp(out,"Assisted, map seyda > puzzle_box"));
    AW_SmDetail(&c.entries[2],out,sizeof(out));assert(!strcmp(out,"From save seyda_released"));
    AW_SmDetail(&c.entries[3],out,sizeof(out));assert(!strcmp(out,"From save puzzle_box > hasphat_notes,x"));
    AW_SmDetail(&c.entries[4],out,sizeof(out));assert(!strcmp(out,"From file checkpoint_a"));
    AW_SmDetail(&c.entries[5],out,sizeof(out));assert(!strcmp(out,"In play"));
    /* the checkpoint: a map and a named save file this copy can reach; a run's quick save it cannot */
    assert(AW_SmStartLines(&c.entries[0],0,0,out,sizeof(out),why,sizeof(why)) && !strcmp(out,"map seyda\n"));
    assert(AW_SmStartLines(&c.entries[4],1,1,out,sizeof(out),why,sizeof(why)) &&
           !strcmp(out,"dbg loadgame file checkpoint_a\n"));
    assert(!AW_SmStartLines(&c.entries[4],1,0,out,sizeof(out),why,sizeof(why)) && !out[0] &&
           !strcmp(why,"Needs saves/files/checkpoint_a.aws"));
    assert(!AW_SmStartLines(&c.entries[2],1,1,out,sizeof(out),why,sizeof(why)) && strstr(why,"seyda_released"));
    assert(AW_SmStartLines(&c.entries[5],1,0,out,sizeof(out),why,sizeof(why)) && !out[0]);
    assert(!AW_SmStartLines(&c.entries[5],0,0,out,sizeof(out),why,sizeof(why)) && strstr(why,"in play"));
    {aw_sm_entry_t title=c.entries[5];title.start=AW_SM_START_TITLE;
     assert(AW_SmStartLines(&title,1,0,out,sizeof(out),NULL,0) && !strcmp(out,"disconnect\naw_main_menu\n"));}
    /* the shortcut kinds */
    assert(AW_SmAssisted('t') && AW_SmAssisted('x') && AW_SmAssisted('d'));
    assert(!AW_SmAssisted('f') && !AW_SmAssisted('w') && !AW_SmAssisted('r') && !AW_SmAssisted(0));
    assert(!strcmp(AW_SmKindWords('w'),"walked, by waypoints") && !strcmp(AW_SmKindWords(0),""));
    done(&c);
    /* the command's words */
    {int cat,rung;char search[32];
     words[0]="msq";words[1]="29";AW_SmArgs(2,(char **)words,&cat,&rung,search,sizeof(search));
     assert(cat==AW_SM_MSQ && rung==29 && !search[0]);
     words[0]="tests";words[1]="guar";words[2]="walk";AW_SmArgs(3,(char **)words,&cat,&rung,search,sizeof(search));
     assert(cat==AW_SM_TESTS && rung==-1 && !strcmp(search,"guar walk"));
     words[0]="GYM";words[1]="quests";AW_SmArgs(2,(char **)words,&cat,&rung,search,sizeof(search));
     assert(cat==AW_SM_GYM && !strcmp(search,"quests"));   /* one button: the second word is a search */
     words[0]="Main";AW_SmArgs(1,(char **)words,&cat,&rung,search,sizeof(search));assert(cat==AW_SM_MSQ);
     words[0]="user";AW_SmArgs(1,(char **)words,&cat,&rung,search,sizeof(search));assert(cat==AW_SM_USER);
     AW_SmArgs(0,(char **)words,&cat,&rung,search,sizeof(search));assert(cat==-1 && rung==-1 && !search[0]);
     words[0]="a-very-long-search-word-indeed";words[1]="more";
     AW_SmArgs(2,(char **)words,&cat,&rung,search,8);assert(strlen(search)==7);}
    /* a script's name made readable; a title row */
    AW_SmReadable("quests/main/seg_box_ok",out,sizeof(out));assert(!strcmp(out,"Seg box ok"));
    AW_SmReadable("my-own_walk.awdbg",out,sizeof(out));assert(!strcmp(out,"My own walk"));
    AW_SmReadable("a_name_that_runs_on_and_on_and_on_past_thirty",out,sizeof(out));assert(strlen(out)==AW_SM_TITLE-1);
    assert(AW_SmTitleLine("#% title: New game to Seyda Neen\r\n",out,sizeof(out)) && !strcmp(out,"New game to Seyda Neen"));
    assert(!AW_SmTitleLine("#% titles: no",out,sizeof(out)) && !AW_SmTitleLine("#% title:   \n",out,sizeof(out)));
    assert(AW_SmTitleLine("#% title: a|b",out,sizeof(out)) && !strcmp(out,"a"));
    for(i=0;i<held_count;i++)free(held[i]);
    held_count=0;
}

static void refusals(void){
    aw_sm_catalogue_t c;char why[120];
    assert(parse("AWSM2\ne|a|b|1|-|p|-|f\n",&c,why)==-1);done(&c);
    assert(parse("AWSM1x\n",&c,why)==-1);done(&c);
    /* an m row without its chain is no row */
    assert(parse("AWSM1\nm|The whole main quest|0|1\ne|a|A|3|-|p|-|f\n",&c,why)==1 && !c.whole);done(&c);
    assert(refused("e|quests/main/x|A|9|-|p|-|f","line 3: not a script row"));            /* no such category */
    assert(refused("e|../x|A|3|-|p|-|f","line 3"));                                          /* no name outside */
    assert(refused("e|x|A title of exactly thirty chars|3|-|p|-|f","line 3"));              /* 31: over 30 */
    assert(parse("AWSM1\ne|x|A title of exactly thirty char|3|-|p|-|f\n",&c,why)==1 && c.entry_count==1 &&
           strlen(c.entries[0].title)==30);done(&c);                                         /* 30 is the most */
    assert(refused("e|x||3|-|p|-|f","line 3"));                                              /* no title */
    assert(refused("e|x|A|3|-|q:x|-|f","line 3"));                                           /* no such start */
    assert(refused("e|x|A|3|-|m:|-|f","line 3"));                                            /* a map without its id */
    assert(refused("e|x|A|3|-|p|-|z","line 3"));                                             /* no such kind */
    assert(refused("e|x|A|3|two|p|-|f","line 3"));                                           /* a rung is a number */
    assert(refused("e|x|A|3|-|p|-","line 3"));                                               /* a field short */
    assert(refused("e|x|A|3|-|p|-|f|more","line 3"));                                        /* a field over */
    assert(refused("c|1|quests/main/x|z","line 3: not a chain row"));
    assert(refused("c|-1|quests/main/x|r","line 3: not a chain row"));
    assert(refused("m|The whole main quest|3|2","line 3: not a whole quest row"));
    for(;held_count>0;)free(held[--held_count]);
}

/* THE CHAIN (aw_scriptmenu.h): the rungs in order in one session, a rung's bridge before its line, PASS, INTERVENED
 * for a rung that took a shortcut (never a pass), a stop at the first rung that fails, the refusals, the whole row */
#define CHAIN_SAMPLE \
    "AWSM1\n" \
    "m|The whole main quest|0|3\n" \
    "e|q/r0|Rung zero|1|0|m:seyda|a|w\n" \
    "e|q/r1|Rung one|1|1|s:a|b|w\n" \
    "e|q/b1|Bridge one|1|-|s:b|c|w\n" \
    "e|q/r2|Rung two|1|2|s:c|d|d\n" \
    "e|q/r3|Rung three|1|3|f:d|e|f\n" \
    "c|0|q/r0|r\n" \
    "c|1|q/r1|r\n" \
    "c|1|q/b1|b\n" \
    "c|2|q/r2|r\n" \
    "c|3|q/r3|r\n"
static void chain_test(void){
    aw_sm_catalogue_t c;aw_sm_chain_t ch;char why[120],line[320],end[240],name[24];aw_sm_entry_t whole;
    assert(parse(CHAIN_SAMPLE,&c,why)==1);
    /* the whole main quest, from a new game to the end */
    assert(AW_SmChainStart(&ch,&c,-1,-1,100,why,sizeof(why)) && ch.from==0 && ch.to==3 && ch.first==0 && ch.last==4);
    assert(!strcmp(AW_SmChainStep(&ch,&c),"q/r0"));
    assert(AW_SmChainEnded(&ch,&c,AW_SM_PASS,"completed",110,line,sizeof(line),end,sizeof(end)) && !end[0]);
    assert(!strcmp(line,"Chain rung 0 of 0 to 3: PASS: Rung zero (q/r0), 10 s\n"));
    assert(!strcmp(AW_SmChainStep(&ch,&c),"q/r1"));
    /* rung 1's own script completed: its bridge plays on before the rung's line */
    assert(AW_SmChainEnded(&ch,&c,AW_SM_PASS,"completed",130,line,sizeof(line),end,sizeof(end)) && !line[0]);
    assert(!strcmp(AW_SmChainStep(&ch,&c),"q/b1"));
    assert(AW_SmChainEnded(&ch,&c,AW_SM_PASS,"completed",150,line,sizeof(line),end,sizeof(end)));
    assert(!strcmp(line,"Chain rung 1 of 0 to 3: PASS: Rung one (q/r1), 40 s\n"));
    /* rung 2 is a debug intervention: it completes INTERVENED, never a pass */
    assert(AW_SmChainEnded(&ch,&c,AW_SM_PASS,"completed",160,line,sizeof(line),end,sizeof(end)));
    assert(strstr(line,"Chain rung 2 of 0 to 3: INTERVENED: Rung two (q/r2), 10 s; ") &&
           strstr(line,"not counted as a pass"));
    assert(!strcmp(AW_SmChainStep(&ch,&c),"q/r3") && ch.verdict==AW_SM_PASS);   /* the next rung starts clean */
    assert(!AW_SmChainEnded(&ch,&c,AW_SM_PASS,"completed",170,line,sizeof(line),end,sizeof(end)));
    assert(!strcmp(line,"Chain rung 3 of 0 to 3: PASS: Rung three (q/r3), 10 s\n"));
    assert(!strcmp(end,"Chain done: rungs 0 to 3: 3 PASS, 1 INTERVENED, in 70 s\n"));
    assert(ch.ended==AW_SM_PASS && ch.passed==3 && ch.intervened==1 && !AW_SmChainStep(&ch,&c));
    assert(!AW_SmChainEnded(&ch,&c,AW_SM_PASS,"completed",180,line,sizeof(line),end,sizeof(end)) && !line[0] && !end[0]);
    /* the first rung that fails stops it: the rungs after it never run */
    assert(AW_SmChainStart(&ch,&c,1,3,0,why,sizeof(why)) && !strcmp(AW_SmChainStep(&ch,&c),"q/r1"));
    assert(!AW_SmChainEnded(&ch,&c,AW_SM_FAILED,"timed-out",25,line,sizeof(line),end,sizeof(end)));
    assert(!strcmp(line,"Chain rung 1 of 1 to 3: FAILED (timed-out): Rung one (q/r1), at q/r1, after 25 s\n"));
    assert(strstr(end,"Chain stops at rung 1: 0 PASS, 0 INTERVENED before it, in 25 s") && strstr(end,"chain 1 3"));
    assert(ch.ended==AW_SM_FAILED && !AW_SmChainStep(&ch,&c));
    /* a bridge that fails fails its rung, named where */
    assert(AW_SmChainStart(&ch,&c,1,1,0,why,sizeof(why)) && ch.first==1 && ch.last==2);
    assert(AW_SmChainEnded(&ch,&c,AW_SM_PASS,"completed",5,line,sizeof(line),end,sizeof(end)) && !line[0]);
    assert(!AW_SmChainEnded(&ch,&c,AW_SM_FAILED,"failed",9,line,sizeof(line),end,sizeof(end)));
    assert(strstr(line,"FAILED (failed): Rung one (q/r1), at q/b1, after 9 s"));
    /* stopped (dbgscript stop, dbg scripts chain stop); TO -1 is the m row's last */
    assert(AW_SmChainStart(&ch,&c,2,-1,0,why,sizeof(why)) && ch.to==3);
    assert(!AW_SmChainEnded(&ch,&c,AW_SM_STOPPED,"cancelled",3,line,sizeof(line),end,sizeof(end)));
    assert(strstr(line,"Chain rung 2 of 2 to 3: STOPPED (cancelled)") && strstr(end,"Chain stopped at rung 2"));
    assert(ch.ended==AW_SM_STOPPED);
    /* the refusals: nothing starts */
    assert(!AW_SmChainStart(&ch,&c,3,1,0,why,sizeof(why)) && !strcmp(why,"rung 3 comes after rung 1") && ch.ended);
    assert(!AW_SmChainStep(&ch,&c));
    assert(!AW_SmChainStart(&ch,&c,0,9,0,why,sizeof(why)) && !strcmp(why,"the chain has rungs 0 to 3"));
    /* the whole main quest's row: where the first rung starts, what the last leaves */
    assert(AW_SmWholeEntry(&c,&whole,name,sizeof(name)) && !strcmp(whole.name,"rungs 0 to 3") &&
           !strcmp(whole.title,"The whole main quest") && whole.start==AW_SM_START_MAP && !strcmp(whole.place,"seyda") &&
           !strcmp(whole.leaves,"e") && whole.kind=='c' && whole.category==AW_SM_MSQ && whole.rung==-1);
    AW_SmDetail(&whole,line,sizeof(line));assert(!strcmp(line,"One session, from map seyda"));
    AW_SmLabel(&whole,line,sizeof(line));assert(!strcmp(line,"The whole main quest\trungs 0 to 3"));
    assert(!AW_SmAssisted(whole.kind) && AW_SmKindWords('c')[0]);
    done(&c);
    /* a rung without its row, a step the catalogue does not list, no chain at all */
    assert(parse("AWSM1\ne|q/r0|A|1|0|m:x|a|w\ne|q/r2|C|1|2|s:a|-|w\nc|0|q/r0|r\nc|2|q/r2|r\n",&c,why)==1);
    assert(!AW_SmChainStart(&ch,&c,0,2,0,why,sizeof(why)) && !strcmp(why,"rung 1 has no chain row"));
    assert(AW_SmChainStart(&ch,&c,2,2,0,why,sizeof(why)));
    assert(!AW_SmWholeEntry(&c,&whole,name,sizeof(name)));   /* no m row: no whole row */
    done(&c);
    assert(parse("AWSM1\ne|q/r0|A|1|0|m:x|a|w\nc|0|q/r0|r\nc|1|q/gone|r\n",&c,why)==1);
    assert(!AW_SmChainStart(&ch,&c,0,1,0,why,sizeof(why)) && !strcmp(why,"rung 1's script q/gone is not listed"));
    done(&c);
    assert(parse("AWSM1\ne|q/r0|A|1|0|m:x|a|w\n",&c,why)==1);
    assert(!AW_SmChainStart(&ch,&c,-1,-1,0,why,sizeof(why)) && !strcmp(why,"menu.idx has no chain rows"));
    done(&c);
    for(;held_count>0;)free(held[--held_count]);
}

/* the catalogue the macro library writes, read whole as the game reads it */
static void library(const char *path){
    FILE *f=fopen(path,"rb");long size;char *text,why[120];int i,e,s,whole_rows=0;aw_sm_catalogue_t c;
    assert(f);fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);
    assert(size>0 && size<=AW_SM_FILE_MAX);
    text=(char *)malloc((size_t)size+1);assert(text && fread(text,1,(size_t)size,f)==(size_t)size);fclose(f);
    text[size]=0;
    assert(AW_SmCount(text,size,&e,&s)==0);
    memset(&c,0,sizeof(c));
    c.entries=(aw_sm_entry_t *)calloc((size_t)e,sizeof(aw_sm_entry_t));c.steps=(aw_sm_step_t *)calloc((size_t)s,sizeof(aw_sm_step_t));
    if(!AW_SmParse(text,size,&c,why,sizeof(why))){fprintf(stderr,"refused: %s\n",why);assert(0);}
    assert(c.entry_count==e && c.step_count==s && c.whole && c.whole_from==0 && c.whole_to>=c.whole_from);
    for(i=0;i<c.step_count;i++){   /* every step of the chain is a row the browser lists */
        assert(AW_SmFind(&c,c.steps[i].name)>=0);
        if(c.steps[i].role!='b')whole_rows++;
    }
    for(i=0;i<c.entry_count;i++)assert(strlen(c.entries[i].title)<AW_SM_TITLE && c.entries[i].kind);
    assert(AW_SmRungEntry(&c,0)>=0 && !strcmp(c.entries[AW_SmRungEntry(&c,0)].name,"quests/main/opening_restart_to_seyda"));
    printf("menu.idx: %ld bytes, %d scripts, %d chain steps (%d rungs), rungs %d to %d\n",size,c.entry_count,
           c.step_count,whole_rows,c.whole_from,c.whole_to);
    /* the whole main quest in one session: each step starts where the one before it ended (its start save is one the
     * step before leaves: one session, no load between them), and run through with every step completing, a line a
     * rung, INTERVENED only for a step that takes a shortcut */
    {aw_sm_chain_t ch;char line[320],end[240];int lines=0,steps=1,prev=-1,k,gaps=0,assisted=0;long now=0;
     assert(AW_SmChainStart(&ch,&c,-1,-1,0,why,sizeof(why)));
     for(i=ch.first;i<=ch.last;i++){
        k=AW_SmFind(&c,c.steps[i].name);
        if(AW_SmAssisted(c.entries[k].kind))assisted++;
        if(prev>=0 && !((c.entries[k].start==AW_SM_START_SAVE || c.entries[k].start==AW_SM_START_FILE) &&
                        AW_SmLeaves(&c.entries[prev],c.entries[k].place))){
            fprintf(stderr,"the chain is open before %s: it starts from %s, %s leaves %s\n",c.steps[i].name,
                    c.entries[k].place,c.entries[prev].name,c.entries[prev].leaves);
            gaps++;
        }
        prev=k;
     }
     while(AW_SmChainEnded(&ch,&c,AW_SM_PASS,"completed",now+=60,line,sizeof(line),end,sizeof(end))){
        if(line[0])lines++;
        steps++;
     }
     if(line[0])lines++;
     assert(ch.ended==AW_SM_PASS && steps==ch.last-ch.first+1 && lines==c.whole_to-c.whole_from+1);
     assert(ch.passed+ch.intervened==lines && strstr(end,"Chain done: rungs "));
     printf("chain: %d scripts, %d rung lines, %d PASS, %d INTERVENED (%d assisted scripts), %d gaps\n",steps,lines,
            ch.passed,ch.intervened,assisted,gaps);
     assert(!gaps);}
    free(c.entries);free(c.steps);free(text);
}

int main(int argc,char **argv){
    sample();
    refusals();
    chain_test();
    if(argc>1)library(argv[1]);
    printf("script menu rules ok\n");
    return 0;
}
