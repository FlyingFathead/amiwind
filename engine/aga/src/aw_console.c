/* SPDX-License-Identifier: GPL-2.0-or-later
 * Space-separated diagnostics and an opaque palette-based console backdrop.
 * Background: no disk reads, alpha blending or extra framebuffer.
 * Explicit font changes read one atlas from disk.
 */
#include "quakedef.h"
#include "aw_tryalloc.h"
#include "aw_mwconsole.h"
#include "aw_exec.h"
#include "aw_remote.h"
#include "aw_helpwin.h"
static cvar_t colour={"_aw_console_colour","255",true};
/* DBG-HELP-WINDOW-73: how dbg help shows the commands: 1 the list in the console a screen at a time (the pager), 2 the
 * help window (aw_helpwin.c), the default; saved. dbg help type sets and prints it. */
static cvar_t help_style={"aw_console_help_displaystyle","2",true};
extern int (*aw_console_help_draw)(void);   /* console.c Con_DrawConsole: the help window in the console's place */
extern int (*aw_console_help_mouse)(int dx,int dy);   /* in_amiga.c: the mouse's moves while the console is down */
extern int scr_copyeverything;
extern byte *draw_chars;
/* Command/help metadata belongs on disk, not in a permanently resident table.
 * Read on submitted dbg commands/help only; opening/typing does no catalogue I/O.
 * Handler code and Quake's small registered-command list remain resident.
 * Honor COM_FOpenFile's member size: FILE may point inside a larger PAK. */
#define DEBUG_LINE 384
#define DEBUG_BYTES AW_DEBUG_CATALOGUE_BYTES   /* aw_helpwin.h, DBG-CATALOGUE-HEADROOM-73 */
extern int con_linewidth;
typedef struct {char *group,*words,*command,*arguments;} route_t;
static int catalogue_line(FILE *f,int *left,char *line) {
    int n=0,c;
    if(!*left)return 0;
    while(*left>0){
        c=fgetc(f);--*left;
        if(c==EOF)return -1;
        if(c=='\n'){line[n]=0;return 1;}
        if(c=='\r')continue;
        if(c<32 || c>126 || n>=DEBUG_LINE-1)return -1;
        line[n++]=(char)c;
    }
    line[n]=0;return 1;
}
static FILE *catalogue_open(int *left,char *line) {
    FILE *f=NULL;*left=COM_FOpenFile("debug-commands.txt",&f);
    if(!f || *left<6 || *left>DEBUG_BYTES ||
       catalogue_line(f,left,line)!=1 || strcmp(line,"AWDC1")){
        if(f)fclose(f);
        return NULL;
    }
    return f;
}
static int catalogue_route(char *line,route_t *r) {
    char *p,*fields[4];int i,n;
    fields[0]=line;
    for(i=1;i<4;i++){
        p=strchr(fields[i-1],'|');if(!p)return 0;
        *p=0;fields[i]=p+1;
    }
    if(strchr(fields[3],'|') || !*fields[0] || strlen(fields[0])>31 ||
       !*fields[1] || strlen(fields[1])>63 || !*fields[2] || strlen(fields[2])>63)return 0;
    /* Catalogue command text cannot inject separators, quotes or new commands. */
    for(i=1;i<=2;i++){
        n=(int)strlen(fields[i]);
        for(p=fields[i];*p;p++)if(!((*p>='a'&&*p<='z') ||
            (*p>='0'&&*p<='9') || *p=='_' || (i==1 && *p==' ')))return 0;
        if(fields[i][0]==' ' || fields[i][n-1]==' ' || strstr(fields[i],"  "))return 0;
    }
    r->group=fields[0];r->words=fields[1];r->command=fields[2];r->arguments=fields[3];
    return 1;
}
static int route_match(char *words,int argc,char **argv,int start) {
    int j=start,n;
    while(*words && j<argc){
        n=0;while(words[n] && words[n]!=' ')n++;
        if((int)strlen(argv[j])!=n || Q_strncasecmp(words,argv[j],n))return 0;
        words+=n;if(*words==' ')words++;j++;
    }
    return *words?0:j;
}
/* DBG-SUPERSPEED-62: every on/off debug command turns the other way when typed bare. A pure on/off entry is one whose
 * help starts with the switch words only (on/off, true/false, 1/0, 0/1, "or", commas), not followed by another choice
 * ("/ list"). Bare, a route onto a setting gets the other value of that setting; a route onto a command whose state
 * is a setting (the table) gets "on" or "off" by that setting; commands that turn themselves (god, photomode,
 * crosshair, noburden, superspeed, the debug overlays) get nothing added. tests/aga_console_test.c checks every pure
 * on/off entry of the catalogue. */
static const char *const toggle_state[][2]={
    {"footsteps","aw_player_footsteps"},{"music","aw_music"},{"worldbounds","aw_world_bounds"},
    {"headlamp","aw_headlamp"},{"hlamp","aw_headlamp"},{"ui targetnames","aw_target_names"},{"logs live","aw_logs_live"},
    {"camera parts","aw_player_body_parts"},{"camera hands","aw_hand_parts"},{"camera fpview","aw_fp_view"},
    {"ui topiccolours","aw_dialogue_topic_colours"}};
int AW_DebugPureToggle(const char *a);
int AW_DebugPureToggle(const char *a) {
    int words=0,n;
    if(!a)return 0;
    if(*a=='[')a++;
    for(;;){
        while(*a==' ' || *a==',')a++;
        for(n=0;a[n] && a[n]!=' ' && a[n]!=',' && a[n]!=';' && a[n]!=']';n++);
        if(!n)break;
        if((n==6 && !strncmp(a,"on/off",6)) || (n==10 && !strncmp(a,"true/false",10)) ||
           (n==3 && (!strncmp(a,"1/0",3) || !strncmp(a,"0/1",3))) || (n==2 && !strncmp(a,"or",2))){words++;a+=n;continue;}
        if(*a=='/')return 0;                    /* another choice follows: not a plain switch */
        break;
    }
    return words>0;
}
const char *AW_DebugToggleState(const char *words,const char *command);
const char *AW_DebugToggleState(const char *words,const char *command) {
    int i;
    if(Cvar_FindVar((char *)command))return command;
    for(i=0;i<(int)(sizeof(toggle_state)/sizeof(toggle_state[0]));i++)if(!strcmp(words,toggle_state[i][0]))return toggle_state[i][1];
    return NULL;
}
/* DBG-SETTING-WORD-SILENT-70 (v0.0.70): a number as Quake's Cvar_Set reads one (a sign, digits, a point), nothing after */
static int plain_number(const char *s) {
    int digits=0;
    if(!s)return 0;
    if(*s=='+' || *s=='-')s++;
    for(;*s>='0' && *s<='9';s++)digits++;
    if(*s=='.')for(s++;*s>='0' && *s<='9';s++)digits++;
    return digits>0 && !*s;
}
static int word_char(char c) {return (c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c=='_';}
/* 1 when HELP names WORD as a word of its own (any case) */
static int help_names(const char *help,const char *word) {
    int n=(int)strlen(word);const char *p;
    if(!help || !n)return 0;
    for(p=help;*p;p++)
        if((p==help || !word_char(p[-1])) && !Q_strncasecmp((char *)p,(char *)word,n) && !word_char(p[n]))return 1;
    return 0;
}
/* AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74: the words of a dbg line as it was typed, from ARGS (Cmd_Args: the line
 * after its first word). Quake's parser (common.c COM_Parse) makes { } ( ) ' and : words of their own, so a guided
 * step topic:NAME reached the router as 'topic' ':' 'NAME'. Here a word ends at a blank only, as typed; a quoted run is
 * one word (its quotes dropped) and the line ends at its end, a line end or a // comment, as COM_Parse reads those.
 * WORD[0] is left for the line's first word; returns the count with it, -1 for more than MAX words or SIZE bytes. */
#define DEBUG_TYPED_WORDS 24
static int typed_words(const char *args,char *buf,int size,char **word,int max) {
    int n=1,used=0;
    if(!args || size<1)return -1;
    for(;;){
        while(*args && *args!='\n' && (unsigned char)*args<=' ')args++;
        if(!*args || *args=='\n' || (args[0]=='/' && args[1]=='/'))return n;
        if(n>=max)return -1;
        word[n++]=buf+used;
        if(*args=='"'){
            for(args++;*args && *args!='"' && *args!='\n';args++){if(used>=size-1)return -1;buf[used++]=*args;}
            if(*args=='"')args++;
        }else for(;(unsigned char)*args>' ';args++){if(used>=size-1)return -1;buf[used++]=*args;}
        buf[used++]=0;
    }
}
static int route_format(route_t *r,int argc,char **argv,int j,const char *args,char *out,int capacity) {
    int used,n,k,setting,quoted,spaced,equals,slash;char *token;const char *flip;cvar_t *var;
    char typed_buf[DEBUG_LINE],*typed[DEBUG_TYPED_WORDS];
    /* AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74: the autodialogue route takes its words as typed (typed_words above), so
     * a guided step (topic:NAME, link:NAME, choice:N, topic:NAME=INFO) is one word; it holds a ':' and is quoted below,
     * and the command gets it whole. The route's own words must be the ones the tokenizer read, else the line is
     * refused, never guessed. Why as typed and not the parser's ':' joined back to its neighbours: a join cannot tell
     * "topic:NAME" from "topic: NAME", and would make "topic: goodbye" (a step without its name, then Goodbye) one step,
     * a topic named goodbye; as typed, a blank always ends a step and the nameless one is refused. Up to v0.0.74-dev3
     * every guided step with a colon was refused (the command was handed ':' alone). Without the typed line (ARGS NULL:
     * a caller that has only the words) the words are read as before. */
    if(args && !strcmp(r->command,"aw_autodialogue")){
        int m=typed_words(args,typed_buf,(int)sizeof(typed_buf),typed,DEBUG_TYPED_WORDS);
        if(m<j)return 0;
        for(k=1;k<j;k++)if(strcmp(typed[k],argv[k]))return 0;
        typed[0]=argv[0];argv=typed;argc=m;
    }
    /* dbg tp X Y [Z]: a fourth number is refused; a place's name as the list shows it may take more words (dbg tp
     * reception area, DBG-TP-EXPANSION-ARRIVALS-66), at most 8 */
    if(!strcmp(r->command,"aw_teleport") && argc-j>3 &&
       (argc-j>8 || (argv[j][0]>='0' && argv[j][0]<='9') || argv[j][0]=='-' || argv[j][0]=='+' || argv[j][0]=='.'))
        return 0;
    if(!strcmp(r->command,"aw_shroomtracker") && argc!=j)return 0;
    if(!strcmp(r->command,"aw_shroompicker")){
        if(argc-j>1)return 0;
        if(argc>j && strcmp(argv[j],"list")){
            n=0;
            for(token=argv[j];*token;token++){
                if(*token<'0'||*token>'9' || n>10)return 0;
                n=n*10+*token-'0';
            }
            if(n<1 || n>10)return 0;
        }
    }
    /* dbg fog rule / dbg cut groups: switches in aw_cull's upper bits
     * (quakedef.h AW_CULL_*), so they need no registry entry of their own;
     * the far test in the low bits is kept. No argument prints aw_cull. */
    if(!strcmp(r->command,"aw_cull") && (!strcmp(r->words,"fog rule") || !strcmp(r->words,"cut groups"))){
        int bit=r->words[0]=='f'?AW_CULL_FOG_RULE:AW_CULL_GROUPS,value=(int)Cvar_VariableValue("aw_cull"),on;
        if(argc-j>1 || capacity<16)return 0;
        /* bare: the switch turns the other way (DBG-SUPERSPEED-62; it printed aw_cull before) */
        if(argc==j)on=!(value&bit);
        else{
            token=argv[j];
            on=!Q_strcasecmp(token,"on") || !Q_strcasecmp(token,"true") || !strcmp(token,"1")?1:
                !Q_strcasecmp(token,"off") || !Q_strcasecmp(token,"false") || !strcmp(token,"0")?0:-1;
        }
        if(on<0)return 0;
        value=on?value|bit:value&~bit;
        sprintf(out,"aw_cull %d\n",value&AW_CULL_MAX);return 1;
    }
    /* DBG-SUPERSPEED-62: a bare pure on/off command turns the other way (AW_DebugPureToggle above): the word is added
     * at the end, after any words the route adds */
    flip=NULL;
    if(argc==j && AW_DebugPureToggle(r->arguments)){
        const char *state=AW_DebugToggleState(r->words,r->command);
        if(state){
            int on=Cvar_VariableValue((char *)state)==0;
            flip=!strcmp(state,r->command)?(on?"1":"0"):(on?"on":"off");
        }
    }
    used=(int)strlen(r->command);if(used+2>capacity)return 0;
    strcpy(out,r->command);
    /* dbg camera fpview|hands|parts and dbg cast casting|now|ready|spell|start|strike (DBG-SUPERSPEED-62): the
     * command's own word goes with what follows; up to v0.0.62-dev2 the route dropped it ("aw_camera off") */
    /* dbg combat hit (PLAYER-READY-MOVEMENT-39): the test blow, aw_combat_cmd hit, a row of its own */
    /* dbg combat melee exact|cone (PLAYER-MELEE-MISSES-LOW-CREATURE-73): the hit mode, aw_combat_cmd melee, a row of its
     * own; without its word the command got the mode alone and printed its usage */
    /* dbg help here|type|win|window (DBG-HELP-WINDOW-73): the help command's word, aw_console_help here ... */
    /* dbg inventory use|equip and dbg magic select (DBG-WINDOW-KEYS-75): the word after the window's, aw_winkeys use ...
     * (its rows' words "inventory use", "inventory equip", "magic select") */
    /* dbg combat ways on|off (ARCHER-WAITS-UNDER-PLAYER-79): aw_combat_cmd ways, a row of its own: without its word it
     * would turn the fights off */
    /* dbg gym cast|jump|menu|ring|run|spawn|stop (DBG-SUBWORD-ROUTE-DROPPED-62): the gym command's station word; in
     * v0.0.74-dev1 the route dropped it, so dbg gym spawn mudcrab reached the gym as aw_gym mudcrab (an unknown word) */
    if((!strcmp(r->command,"aw_camera") && !strncmp(r->words,"camera ",7)) ||
       (!strcmp(r->command,"aw_magicfx") && !strncmp(r->words,"cast ",5)) ||
       (!strcmp(r->command,"aw_cam") && !strncmp(r->words,"cam ",4)) ||
       (!strcmp(r->command,"aw_combat_cmd") && !strcmp(r->words,"combat hit")) ||
       (!strcmp(r->command,"aw_combat_cmd") && !strcmp(r->words,"combat melee")) ||
       (!strcmp(r->command,"aw_combat_cmd") && !strcmp(r->words,"combat ways")) ||
       (!strcmp(r->command,"aw_gym") && !strncmp(r->words,"gym ",4)) ||
       (!strcmp(r->command,"aw_winkeys") && strchr(r->words,' ')) ||
       (!strcmp(r->command,"aw_console_help") && !strncmp(r->words,"help ",5))){
        const char *sub=strchr(r->words,' ');
        n=(int)strlen(sub);if(used+n+2>capacity)return 0;
        strcpy(out+used,sub);used+=n;
    }
    /* dbg exitmenu and dbg menurows (DBG-NEWGAME-MAINMENU-ALIASES-77): the window keys command's menu words, aw_winkeys
     * exitmenu and aw_winkeys menurows (dbg menu pick, a row of two words, is aw_winkeys pick above) */
    if(!strcmp(r->command,"aw_winkeys") && !strchr(r->words,' ')){
        n=(int)strlen(r->words);if(used+n+2>capacity)return 0;
        out[used++]=' ';strcpy(out+used,r->words);used+=n;
    }
    /* dbg pan cam (DBG-CAM-PAN-TRACK-68): the alias of dbg cam pan, the camera marks command's pan, no resident command */
    if(!strcmp(r->command,"aw_cam") && !strcmp(r->words,"pan cam")){
        if(used+5>capacity)return 0;
        strcpy(out+used," pan");used+=4;
    }
    /* The appearance-only alias reuses quickchar; no second resident command. */
    if(!strcmp(r->words,"characterchange") && argc==j){
        if(used+13>capacity)return 0;
        strcpy(out+used," appearance\n");return 1;
    }
    if(!strcmp(r->command,"aw_inventory") && !strcmp(r->words,"inventory grant")){
        if(used+7>capacity)return 0;
        strcpy(out+used," grant");used+=6;
    }
    /* dbg torch, dbg dbgtorch, dbg debugtorch, dbg give dbgtorch, dbg give debugtorch (TORCH-HIDES-HELM-62; the two short
     * names since v0.0.65, when the census exit stopped giving it): one more debug torch, through the inventory
     * command, no resident command of its own */
    if(!strcmp(r->command,"aw_inventory") && (!strcmp(r->words,"torch") || !strcmp(r->words,"dbgtorch") ||
                                              !strcmp(r->words,"debugtorch") || !strcmp(r->words,"give dbgtorch") ||
                                              !strcmp(r->words,"give debugtorch"))){
        if(argc!=j || used+17>capacity)return 0;
        strcpy(out+used," give debugtorch");used+=16;
    }
    /* dbg give weapons [stats] (DBG-GIVE-WEAPONS-59): the inventory command's weapon kit, no resident command of its own */
    if(!strcmp(r->command,"aw_inventory") && !strcmp(r->words,"give weapons")){
        if(argc-j>1 || (argc>j && Q_strcasecmp(argv[j],"stats")) || used+14>capacity)return 0;
        strcpy(out+used," give weapons");used+=13;
    }
    /* dbg give spell [ID / all / list [N]] (DBG-GIVE-SPELL-67): the inventory command's spell words, no resident
     * command of their own */
    if(!strcmp(r->command,"aw_inventory") && !strcmp(r->words,"give spell")){
        if(argc-j>2 || used+12>capacity)return 0;
        strcpy(out+used," give spell");used+=11;
    }
    /* dbg give [ID [N] / money|coin|rich [N]] and dbg additem, the same (DBG-GIVE-MONEY-62): the inventory command's give
     * words (alone: the item picker), no resident command of their own */
    if(!strcmp(r->command,"aw_inventory") && (!strcmp(r->words,"give") || !strcmp(r->words,"additem") ||
       !strcmp(r->words,"give money") || !strcmp(r->words,"give coin") || !strcmp(r->words,"give rich"))){
        int money=r->words[0]=='g' && r->words[4]==' ';
        if(argc-j>(money?1:2) || used+12>capacity)return 0;
        strcpy(out+used,money?" give money":" give");used+=money?11:5;
    }
    /* dbg repair ["tool id"] and dbg condition <slot / "item id"> <percent> (GEAR-DURABILITY-REPAIR-PLAY-73): the
     * inventory command's repair and condition words (aw_security.c), no resident command of their own; before, dbg
     * repair dropped its word and reached the inventory command bare (the inventory window, or an unknown word) */
    if(!strcmp(r->command,"aw_inventory") && (!strcmp(r->words,"repair") || !strcmp(r->words,"condition"))){
        int repair=r->words[0]=='r';
        if(argc-j>(repair?1:2) || used+11>capacity)return 0;
        strcpy(out+used,repair?" repair":" condition");used+=repair?7:10;
    }
    /* dbg soulgem [NAME [SOUL] / list] (ENCHANTING-61, v0.0.73): the inventory command's soul gem words (aw_soulgem.c):
     * list the gems held with their souls; NAME [SOUL] gives a gem, empty or filled with that creature's soul (its
     * give word); alone, the soul gem readout. No resident command of its own */
    if(!strcmp(r->command,"aw_inventory") && !strcmp(r->words,"soulgem")){
        int list=argc>j && !Q_strcasecmp(argv[j],"list"),give=argc>j && !list;
        if(argc-j>(list?1:2) || used+14>capacity)return 0;
        strcpy(out+used,give?" soulgem give":" soulgem");used+=give?13:8;
    }
    /* dbg noburden / unburdened / noweight [on/off] (DBG-NOBURDEN-62): the inventory command's no-burden mode, no
     * resident command or setting of its own */
    if(!strcmp(r->command,"aw_inventory") && (!strcmp(r->words,"noburden") || !strcmp(r->words,"unburdened") ||
       !strcmp(r->words,"noweight"))){
        if(argc-j>1 || used+10>capacity)return 0;
        strcpy(out+used," noburden");used+=9;
    }
    /* dbg vanish [on/off] (DBG-VANISH-72): the god command's vanish word (aw_vanish.c), no resident command or setting of
     * its own; one switch word at most, bare it turns itself */
    if(!strcmp(r->command,"aw_godmode") && !strcmp(r->words,"vanish")){
        if(argc-j>1 || used+8>capacity)return 0;
        strcpy(out+used," vanish");used+=7;
    }
    /* dbg vanish photo [on/off] (DBG-VANISH-PHOTO-MODE-72): the same word with photo mode and no idle orbit camera */
    if(!strcmp(r->command,"aw_godmode") && !strcmp(r->words,"vanish photo")){
        if(argc-j>1 || used+14>capacity)return 0;
        strcpy(out+used," vanish photo");used+=13;
    }
    /* dbg quietconsole (DEBUG-TEXT-STREAM-SWITCH-73): dbg consolestream silent, an alias row, no resident command */
    if(!strcmp(r->command,"aw_consolestream_set") && !strcmp(r->words,"quietconsole")){
        if(argc!=j || used+8>capacity)return 0;
        strcpy(out+used," silent");used+=7;
    }
    /* dbg setlvl|setlevel [N], dbg restorestats|restore stats|stats restore, dbg maxstats|maxstat
     * (DBG-STATS-COMMANDS-62): the levelling command's words, no resident command of their own */
    if(!strcmp(r->command,"aw_levelup") && strcmp(r->words,"levelup") && strcmp(r->words,"skill progress")){
        const char *w=r->words[0]=='s' && r->words[1]=='e'?" setlevel":r->words[0]=='m'?" max":" restore";
        if(argc-j>(w[1]=='s'?1:0) || used+10>capacity)return 0;
        strcpy(out+used,w);used+=(int)strlen(w);
    }
    /* dbg weapon / dbg gear (WEAPONS-57): the inventory command's list box, no resident command of its own */
    if(!strcmp(r->command,"aw_inventory") && (!strcmp(r->words,"weapon") || !strcmp(r->words,"gear"))){
        if(argc>j || used+12>capacity)return 0;
        strcpy(out+used,!strcmp(r->words,"weapon")?" box weapon\n":" box gear\n");return 1;
    }
    /* dbg creatures [on/off]: "chim actors creatures", no resident command or cvar of its own (aw_actors.c); dbg
     * creatures near [RANGE] (OUTDOOR-CREATURES-MISSING-66, v0.0.71): the creatures near the player, sent and drawn */
    if(!strcmp(r->command,"chim") && !strcmp(r->words,"creatures")){
        if(argc-j>(argc>j && !Q_strcasecmp(argv[j],"near")?2:1) || used+20>capacity)return 0;
        strcpy(out+used," actors creatures");used+=17;
    }
    /* dbg oldplaces [next / cancel] (OUTDOOR-CREATURES-REGRESSION-66, v0.0.79): "chim actors oldplaces", no resident
     * command or cvar of its own (aw_actors.c) */
    if(!strcmp(r->command,"chim") && !strcmp(r->words,"oldplaces")){
        if(argc-j>1 || used+19>capacity)return 0;
        strcpy(out+used," actors oldplaces");used+=17;
    }
    /* dbg kill [REF] (DBG-KILL-60): "chim actors killpick" (the red crosshair pick) or "chim actors kill REF"; no
     * resident command of its own */
    if(!strcmp(r->command,"chim") && !strcmp(r->words,"kill")){
        if(argc-j>1 || used+26>capacity)return 0;
        if(argc==j){strcpy(out+used," actors killpick\n");return 1;}
        /* dbg kill crime (CRIME-59): the same pick, the kill counted as the player's (the murder when it is one) */
        if(!Q_strcasecmp(argv[j],"crime")){strcpy(out+used," actors killpick crime\n");return 1;}
        strcpy(out+used," actors kill");used+=12;
    }
    /* dbg spawn [ID [model]] and dbg despawn [all] (DBG-SPAWN-MENU-67): "chim actors spawn ..." (the list box, or that
     * record), "chim actors despawnpick" (the red crosshair pick) and "chim actors despawn all"; no resident command */
    if(!strcmp(r->command,"chim") && !strcmp(r->words,"spawn")){
        if(argc-j>2 || used+14>capacity)return 0;
        strcpy(out+used," actors spawn");used+=13;
    }
    if(!strcmp(r->command,"chim") && !strcmp(r->words,"despawn")){
        if(argc-j>1 || (argc>j && Q_strcasecmp(argv[j],"all")) || used+21>capacity)return 0;
        strcpy(out+used,argc==j?" actors despawnpick\n":" actors despawn all\n");return 1;
    }
    /* dbg travelend [openmw/old] (NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74, v0.0.76): "chim actors ambient travelend",
     * how a blocked travel ends (aw_ambient.c); no resident command or setting of its own; alone it names the rule */
    if(!strcmp(r->command,"chim") && !strcmp(r->words,"travelend")){
        if(argc-j>1 || used+27>capacity)return 0;
        strcpy(out+used," actors ambient travelend");used+=25;
    }
    /* dbg mwscript alone: what the compiled scripts do and what was loaded (DBG-MWSCRIPT-SILENT-56); dbg mwscript
     * status keeps the counts only */
    if(!strcmp(r->command,"aw_mwscript_status") && !strcmp(r->words,"mwscript") && argc==j){
        if(used+8>capacity)return 0;
        strcpy(out+used," about\n");return 1;
    }
    /* dbg mwscript stats [ID|on|off] (ACTOR-STATS-ALL-61): a being's stats, no resident command of its own */
    if(!strcmp(r->command,"aw_mwscript_status") && !strcmp(r->words,"mwscript stats")){
        if(used+7>capacity)return 0;
        strcpy(out+used," stats");used+=6;
    }
    /* dbg werewolf [on|off] (WEREWOLF-BODY-63, v0.0.68): the compiled scripts' command's werewolf words (on and off run
     * the script's BecomeWerewolf and UndoWerewolf, alone the status), no resident command of its own */
    if(!strcmp(r->command,"aw_mwscript_status") && !strcmp(r->words,"werewolf")){
        if(argc-j>1 || (argc>j && Q_strcasecmp(argv[j],"on") && Q_strcasecmp(argv[j],"off")) || used+10>capacity)return 0;
        strcpy(out+used," werewolf");used+=9;
    }
    /* dbg quest [ID or words [N [quiet] / menu] / list [all]] (DBG-QUEST-STAGES-69, aw_questdbg.c): the quest
     * debugger, the compiled scripts' command's quest words (alone: the quest list box), no resident command of its own */
    if(!strcmp(r->command,"aw_mwscript_status") && (!strcmp(r->words,"quest") || !strcmp(r->words,"quests"))){
        if(argc-j>8 || used+7>capacity)return 0;
        strcpy(out+used," quest");used+=6;
    }
    /* dbg mwscript result TOPIC NPC [N] (MWSCRIPT-PLAYER-CONTROL-62): a result script without the dialogue window,
     * no resident command of its own; topics and ids may hold spaces (quoted) and apostrophes */
    if(!strcmp(r->command,"aw_mwscript_status") && !strcmp(r->words,"mwscript result")){
        if(argc-j>3 || used+8>capacity)return 0;   /* alone or short: the handler prints its usage */
        strcpy(out+used," result");used+=7;
    }
    /* dbg mwscript global NAME [NAME ...] (DBG-GLOBAL-READOUT-73): the globals by name, their values, types and starts,
     * no resident command of its own */
    if(!strcmp(r->command,"aw_mwscript_status") && !strcmp(r->words,"mwscript global")){
        if(used+8>capacity)return 0;   /* alone: the handler prints its usage */
        strcpy(out+used," global");used+=7;
    }
    /* dbg door roulette [SEED]: the teleport command's roulette, no resident command of its own */
    if(!strcmp(r->command,"aw_teleport") && !strcmp(r->words,"door roulette")){
        if(used+10>capacity)return 0;
        strcpy(out+used," roulette");used+=9;
    }
    /* dbg goto waypoint FILE [...] (DBG-READMAP-ROUTE-77): the goto command's walk of a waypoint file, a row of its own */
    if(!strcmp(r->command,"aw_goto") && !strcmp(r->words,"goto waypoint")){
        if(used+10>capacity)return 0;
        strcpy(out+used," waypoint");used+=9;
    }
    /* dbg goto roads [...] (WALK-STUCK-NEAREST-ROAD-77): the goto command's settings of its plans over the roads, the same */
    if(!strcmp(r->command,"aw_goto") && !strcmp(r->words,"goto roads")){
        if(used+7>capacity)return 0;
        strcpy(out+used," roads");used+=6;
    }
    /* dbg date (LORE-DATE-FORMAT-62): the clock command's date report, no resident command of its own */
    if(!strcmp(r->command,"aw_set_time") && !strcmp(r->words,"date")){
        if(used+6>capacity)return 0;
        strcpy(out+used," date");used+=5;
    }
    /* dbg doorlocks [on/off]: the hinged door command's lock switch, no resident command of its own */
    if(!strcmp(r->command,"aw_hinged_door") && !strcmp(r->words,"doorlocks")){
        if(used+7>capacity)return 0;
        strcpy(out+used," locks");used+=6;
    }
    if(!strcmp(r->command,"aw_quickchar_set") &&
       (!strcmp(r->words,"set race") || !strcmp(r->words,"set playerrace"))){
        if(used+13>capacity)return 0;
        strcpy(out+used," playerrace");used+=11;
    }
    var=Cvar_FindVar(r->command);setting=var!=NULL;
    /* A quoted word with a space or an apostrophe (a record ID such as "agronian guy", a topic, a race) reaches every
     * command route quoted again, as one argument; a setting takes one plain value. Up to v0.0.62-dev1 only the
     * inventory, race and result routes took them, and dbg npcs talk "agronian guy" was refused as an unknown
     * debug command (TEST-HARNESS-MINIWIND-62). The characters stay checked: no separator, quote or new command.
     * A place's name holds commas and colons too (dbg tp "Mournhold, Royal Palace: Reception Area" was refused as an
     * unknown debug command, DBG-TP-EXPANSION-ARRIVALS-66): they pass in a quoted word, as Quake's parser splits at a
     * colon as well. */
    spaced=!setting;
    /* AUTODIALOGUE-STEP-EQUALS-REFUSED-74: a guided step names its INFO entry as TOPIC=INFO (ring=22579, the form its
     * help and docs give); '=' is no separator in Quake's parser, so it passes for the autodialogue route only. Before,
     * dbg autodialogue ... ring=22579 was refused as an unknown debug command */
    equals=!strcmp(r->command,"aw_autodialogue");
    /* RECORDER-MACRO-NAME-SLASH-REFUSED-74: a recorded macro is named TYPE/NAME (dbg recorder macro, repeat, and the
     * begin, frames and end steps the recorder itself writes into its .awdbg, aw_macro_rules.c); '/' passes for the
     * recorder's route only (its own name check, AW_MacroName, still applies). Before, every such line was refused as an
     * unknown debug command, and a recorded macro failed at its first step */
    slash=!strcmp(r->command,"aw_recorder");
    for(;j<argc;j++){
        token=argv[j];
        /* A route straight onto a setting gets 1/0 for the toggle words the
         * help promises; Quake would read "on" as 0 (DBG-TOGGLE-WORDS-31). */
        if(setting && argc-j==1){
            if(!Q_strcasecmp(token,"on") || !Q_strcasecmp(token,"true") || !Q_strcasecmp(token,"yes"))token="1";
            else if(!Q_strcasecmp(token,"off") || !Q_strcasecmp(token,"false") || !Q_strcasecmp(token,"no"))token="0";
            /* DBG-SETTING-WORD-SILENT-70: a numeric setting takes a number; another word is refused (unknown debug
             * command) unless the entry's help names it. Before, the word was set and read as 0: dbg atmos status on
             * an image whose catalogue had no "atmos status" entry set aw_atmos to "status", the falling weather and
             * the smoke off, with nothing printed */
            else if(var->string && plain_number(var->string) && !plain_number(token) && !help_names(r->arguments,token))
                return 0;
        }
        n=(int)strlen(token);
        quoted=spaced && (strchr(token,' ')!=NULL || strchr(token,'\'')!=NULL ||   /* Quake's parser splits at ' */
                          strchr(token,':')!=NULL);
        if(!n || used+n+(quoted?5:3)>capacity)return 0;
        for(k=0;k<n;k++)if(!((token[k]>='a'&&token[k]<='z') ||
            (token[k]>='A'&&token[k]<='Z') || (token[k]>='0'&&token[k]<='9') ||
            token[k]=='-' || token[k]=='+' || token[k]=='.' || token[k]=='_' || (equals && token[k]=='=') ||
            (slash && token[k]=='/') ||
            (spaced && (token[k]==' ' || token[k]=='\'' || token[k]==',' || token[k]==':'))))return 0;
        out[used++]=' ';if(quoted)out[used++]='"';
        memcpy(out+used,token,n);used+=n;if(quoted)out[used++]='"';
    }
    if(flip){n=(int)strlen(flip);if(used+n+3>capacity)return 0;out[used++]=' ';memcpy(out+used,flip,n);used+=n;}
    out[used++]='\n';out[used]=0;return 1;
}
/* Return -1 for missing/invalid catalogue, 0 for bad command, 1 translated,
 * 2 help. Do not queue anything until the complete bounded scan validates.
 * ARGS: the line after argv[0] as typed (Cmd_Args), NULL when the caller has only the words
 * (AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74: the autodialogue route reads its words from it). */
int AW_DebugTranslateArgs(int argc,char **argv,const char *args,char *out,int capacity);
int AW_DebugTranslate(int argc,char **argv,char *out,int capacity) {return AW_DebugTranslateArgs(argc,argv,NULL,out,capacity);}
int AW_DebugTranslateArgs(int argc,char **argv,const char *args,char *out,int capacity) {
    int start=1,left,status,j,best=0,valid=0;FILE *f;route_t r;
    char line[DEBUG_LINE],candidate[160];
    if(capacity>0)out[0]=0;
    if(argc<1)return 0;
    if(!Q_strcasecmp(argv[0],"amiwind")){
        if(argc<2 || Q_strcasecmp(argv[1],"debug"))return 0;
        start=2;
    }else if(Q_strcasecmp(argv[0],"debug") && Q_strcasecmp(argv[0],"dbg") && Q_strcasecmp(argv[0],"aw"))return 0;
    /* "aw" is the same prefix (aw bench halloween, aw halloweenbench: the benchmark testers type) */
    if(argc==start || (argc==start+1 && !Q_strcasecmp(argv[start],"help")))return 2;
    f=catalogue_open(&left,line);if(!f)return -1;
    while((status=catalogue_line(f,&left,line))>0){
        if(!*line || *line=='#')continue;
        if(!catalogue_route(line,&r)){status=-1;break;}
        j=route_match(r.words,argc,argv,start);
        if(!j || j<best)continue;
        if(j==best){status=-1;break;}
        best=j;valid=route_format(&r,argc,argv,j,args,candidate,sizeof(candidate));
    }
    fclose(f);
    if(status<0)return -1;
    if(!valid || (int)strlen(candidate)+1>capacity)return 0;
    strcpy(out,candidate);return 1;
}
/* A --no-npc-gallery image lists the gallery's commands as absent. The marker
 * is checked once per listing (dbg help, dbg help <word>), never on dispatch.
 * dbg combattest enters the Vivec Arena now, which needs no gallery (its
 * floor test, dbg combattest gallery, explains itself when used). */
static const char *availability(int omitted,const route_t *r) {
    return omitted && !strcmp(r->command,"aw_charplane")?" (not in this build)":"";
}
/* DBG-HELP-WINDOW-73 (aw_helpwin.h): THE ONE WALK of the command table for every listing: the console listing (dbg help
 * here, the pager), the help window, dbg help WORD and the tests read the catalogue's rows through it, in its order,
 * with their availability mark; NOTES: the lines both show before the first row and after the last. Streamed from the
 * disk file like every dbg command (nothing resident); the gallery marker is checked once per walk. */
static const char *const help_notes_top[]={"Prefix: debug / dbg / amiwind debug"};
static const char *const help_notes_end[]={"Old names still work","Toggle values: on/off true/false 1/0; none: the other way",
                                           "Noclip: look+WASD, E/Q vertical, Shift"};
int AW_ConsoleHelpWalk(aw_help_row_fn row,void *ctx,int notes) {
    FILE *f;route_t r;int left,status,omitted,i;char line[DEBUG_LINE];
    f=catalogue_open(&left,line);if(!f)return 0;
    omitted=AW_GalleryOmitted();
    for(i=0;notes && i<(int)(sizeof(help_notes_top)/sizeof(help_notes_top[0]));i++)row(ctx,NULL,NULL,help_notes_top[i],"");
    while((status=catalogue_line(f,&left,line))>0){
        if(!*line || *line=='#')continue;
        if(!catalogue_route(line,&r)){status=-1;break;}
        row(ctx,r.group,r.words,r.arguments,availability(omitted,&r));
    }
    fclose(f);
    if(status<0)return 0;
    for(i=0;notes && i<(int)(sizeof(help_notes_end)/sizeof(help_notes_end[0]));i++)row(ctx,NULL,NULL,help_notes_end[i],"");
    return 1;
}
int AW_ConsoleHelpPrefix(const char *words,const char *word) {
    int n=(int)strlen(word);
    return n>0 && !Q_strncasecmp((char *)words,(char *)word,n) && (!words[n] || words[n]==' ');
}
int AW_ConsoleHelpGroup(const char *group,const char *word) {
    int n=(int)strlen(word),m;const char *p=group;
    if(!n)return 0;
    if(!Q_strcasecmp((char *)group,(char *)word))return 1;
    while(*p){
        while(*p==' ' || *p=='/')p++;
        m=(int)strcspn(p," /");
        if(m==n && !Q_strncasecmp((char *)p,(char *)word,n))return 1;
        p+=m;
    }
    return 0;
}
/* the console's characters per line for tables printed elsewhere (dbg give weapons, aw_inventory.c; declared in
 * aw_inventory.h) */
int AW_ConsoleWidth(void);
int AW_ConsoleWidth(void) {
    int width=con_linewidth;
    return width<1?38:width>128?128:width;
}
/* The console pager (DBG-HELP-PAGER-62): a long listing (dbg, dbg help, dbg help WORD) is collected while it is
 * made, then shown one console screen at a time with AW_PAGER_LINE between the pages; Enter shows the next page,
 * q (or Esc) stops. The text is held only while the pager waits (malloc, given back when it ends). */
#define AW_PAGER_LINE "---------- [ more: ENTER | stop: q ] ----------"
#define AW_PAGER_BYTES (DEBUG_BYTES+16384)
static char *pager_text;static int pager_used,pager_pos,pager_collect,pager_waiting;
static void pager_end(void) {
    if(pager_text)free(pager_text);
    pager_text=NULL;pager_used=pager_pos=pager_collect=pager_waiting=0;
}
static void say(const char *fmt,...) {
    char text[DEBUG_LINE+160];va_list args;int n;
    va_start(args,fmt);vsnprintf(text,sizeof(text),fmt,args);va_end(args);
    n=(int)strlen(text);
    if(pager_collect && pager_text && pager_used+n<AW_PAGER_BYTES){memcpy(pager_text+pager_used,text,n+1);pager_used+=n;return;}
    Con_Printf("%s",text);
}
static void pager_begin(void) {
    pager_end();
    pager_text=AW_TryMalloc(AW_PAGER_BYTES);   /* NULL: the listing is printed whole, as before the pager */
    if(pager_text){pager_text[0]=0;pager_collect=1;}
}
/* the console rows one page may use: half the screen of console text, less the input line and the pager line */
int AW_ConsolePageRows(void);
int AW_ConsolePageRows(void) {
    int rows=(int)vid.conheight/8/2-5;
    return rows<8?20:rows;
}
/* a group's separator line (dashes only, help() below) */
static int pager_rule(const char *line,int n){
    int k;
    for(k=0;k<n;k++)if(line[k]!='-')return 0;
    return n>0;
}
static void pager_page(void) {
    int rows=AW_ConsolePageRows(),width=AW_ConsoleWidth(),used=0,n,need,pair,next,third;char *line,*end,keep;
    while(pager_text && pager_pos<pager_used){
        line=pager_text+pager_pos;end=strchr(line,'\n');
        n=end?(int)(end-line):(int)strlen(line);
        need=n<1?1:(n+width-1)/width;
        /* DBG-HELP-PAGER-TITLE-SPLIT-67: a group's title stays with its separator line: when the pair does not fit,
         * the page ends before the title (it ended between them: the title alone at the bottom of a page) */
        pair=need;
        if(end && (next=(int)strcspn(end+1,"\n"))>0 && pager_rule(end+1,next)){
            pair+=(next+width-1)/width;
            /* DBG-HELP-WINDOW-73: and with the group's first row, so a title never ends a page with its separator alone
             * under it (the pair fitted on the page's last two rows) */
            if(end[1+next]=='\n' && (third=(int)strcspn(end+2+next,"\n"))>0)pair+=(third+width-1)/width;
        }
        if(used && used+pair>rows)break;
        keep=line[n];line[n]=0;Con_Printf("%s\n",line);line[n]=keep;
        used+=need;pager_pos+=n+(end?1:0);
    }
    if(pager_text && pager_pos<pager_used){pager_waiting=1;Con_Printf("\n%s\n\n",AW_PAGER_LINE);}
    else pager_end();
}
static void pager_show(void) {
    if(!pager_collect){return;}
    pager_collect=0;pager_pos=0;pager_page();
}
/* MW-CONSOLE-COMMANDS-62: dbg help mw / dbg mw help, the original game's console commands, paged straight from
 * id1/mwconsole-help.txt (tools/mwscript_console.py): each page opens the file, reads from where the last page ended
 * and closes it; only the offset and one line's buffer are kept between the pages, never the list. */
static long mwhelp_at=-1;
static void mwhelp_page(void) {
    FILE *f=NULL;int length,rows=AW_ConsolePageRows(),width=AW_ConsoleWidth(),used=0,need,n;long base,at;
    static char line[256];
    length=COM_FOpenFile("mwconsole-help.txt",&f);
    if(!f || length<6){if(f)fclose(f);mwhelp_at=-1;Con_Printf("No mwconsole-help.txt in this image.\n");return;}
    base=ftell(f);at=mwhelp_at;
    if(at==0){   /* the header line AWMH1 */
        if(!fgets(line,sizeof(line),f) || strncmp(line,"AWMH1",5)){fclose(f);mwhelp_at=-1;Con_Printf("mwconsole-help.txt: bad file.\n");return;}
        at=(long)strlen(line);
    }else if(fseek(f,base+at,SEEK_SET)){fclose(f);mwhelp_at=-1;return;}
    while(at<length && fgets(line,sizeof(line),f)){
        n=(int)strlen(line);
        need=n<=1?1:(n-1+width-1)/width;
        if(used && used+need>rows)break;
        Con_Printf("%s",line);used+=need;at+=n;
    }
    fclose(f);
    if(at<length){mwhelp_at=at;pager_waiting=1;Con_Printf("\n%s\n\n",AW_PAGER_LINE);}
    else mwhelp_at=-1;
}
void AW_MwConsoleHelp(void) {
    pager_end();mwhelp_at=0;mwhelp_page();
}
static void mw_help(void) {AW_MwConsoleHelp();}
/* keys.c Key_Console, before the input line, and Key_Event's Esc in the console: 1 = the help window or the pager took
 * the key */
int AW_ConsolePagerKey(int key);
int AW_ConsolePagerKey(int key) {
    if(AW_HelpWinKey(key))return 1;   /* DBG-HELP-WINDOW-73: the window's while it is open (Esc closes it) */
    /* the left button reaches here only for the help window (keys.c, HELPWIN-SEARCH-TOPICS-73): a waiting listing
     * neither pages nor ends on it, and the button's binding runs as before */
    if(key==K_MOUSE1 || !pager_waiting)return 0;
    /* Shift, Ctrl or Alt alone neither pages nor ends it (they reach here before the line editor in both console modes,
     * CONSOLE-PAGER-KEYS-TERMINAL-73) */
    if(key==K_SHIFT || key==K_CTRL || key==K_ALT)return 0;
    if(key==K_ENTER){pager_waiting=0;if(mwhelp_at>0)mwhelp_page();else pager_page();return 1;}
    if(key=='q' || key=='Q'){pager_end();mwhelp_at=-1;Con_Printf("(listing stopped)\n");return 1;}
    pager_end();mwhelp_at=-1;   /* any other key (Esc included) ends the listing and does what it always did */
    return 0;
}
static void catalogue_error(void) {
    Con_Printf("Debug catalogue missing/invalid: debug-commands.txt\n");
    Con_Printf("Restore the matching build's file; legacy command names still work.\n");
}
/* The list in the console, from THE ONE WALK (AW_ConsoleHelpWalk): every row under its group's title and separator, the
 * notes around them, a screen at a time (the pager); dbg help WORD: the rows whose words start with WORD (" dbg words
 * ..."), or, when none does, the group WORD names (dbg help audio). */
typedef struct {char *word;int by_group,shown;char group[32],separator[129];} listing_t;
static void listing_row(void *ctx,const char *group,const char *words,const char *arguments,const char *mark) {
    listing_t *l=(listing_t *)ctx;
    if(!group){say("%s\n",arguments);return;}
    if(l->word && (l->by_group?!AW_ConsoleHelpGroup(group,l->word):!AW_ConsoleHelpPrefix(words,l->word)))return;
    l->shown++;
    if(l->word && !l->by_group){say(" dbg %s %s%s\n",words,arguments,mark);return;}
    if(strcmp(l->group,group)){strcpy(l->group,group);say("\n%s\n%s\n",group,l->separator);}
    say(" %s %s%s\n",words,arguments,mark);
}
static void help_listing(char *word) {
    listing_t l;int width=AW_ConsoleWidth();
    memset(&l,0,sizeof(l));l.word=word;
    memset(l.separator,'-',width);l.separator[width]=0;
    AW_HelpWinClose();
    pager_begin();
    if(!word)say("AmiWind debug commands (Enter: next page, q: stop)\n");
    if(!AW_ConsoleHelpWalk(listing_row,&l,!word)){pager_end();catalogue_error();return;}
    if(word && !l.shown){
        l.by_group=1;
        if(!AW_ConsoleHelpWalk(listing_row,&l,0)){pager_end();catalogue_error();return;}
    }
    pager_show();
    if(word && !l.shown)Con_Printf("No debug command starts with \"%s\" and no group is named so; use debug help\n",word);
}
/* dbg help (DBG-HELP-WINDOW-73): HOW 0 as aw_console_help_displaystyle says (2 the help window, the default; 1 the list
 * in the console), 1 the list in the console once (dbg help here), 2 the window once (dbg help win / window). A script,
 * the executor's batches and the remote console read the console's text: while the remote console is on (every
 * scripted session and every batch runs with it) the plain dbg help lists in the console whatever the style; an asked
 * win still opens the window (it says so on the console). The window is drawn in the console: from play the console
 * opens with it. Not enough memory for it: the list in the console. */
static int help_style_now(void) {return (int)help_style.value==1?1:2;}
static void help_show(char *word,int how) {
    int r;
    if(word){
        AW_HelpWinClose();
        if(!Q_strcasecmp(word,"mw")){AW_MwConsoleHelp();return;}   /* dbg help mw: the original's console commands */
    }
    if(how==2 || (how==0 && help_style_now()==2 && !AW_RemoteLogging())){
        pager_end();mwhelp_at=-1;
        r=AW_HelpWinOpen(word);
        if(r>0){if(key_dest!=key_console)Con_ToggleConsole_f();return;}
        if(!r){Con_Printf("No debug command starts with \"%s\" and no group is named so; use debug help\n",word);return;}
    }
    help_listing(word);
}
static void help_type(void) {
    char *v=Cmd_Argc()>2?Cmd_Argv(2):NULL;
    if(Cmd_Argc()>3 || (v && strcmp(v,"1") && strcmp(v,"2"))){
        Con_Printf("Usage: dbg help type 1 / 2 (1 the list in the console, 2 the help window)\n");return;
    }
    if(v)Cvar_SetValue(help_style.name,(float)(v[0]-'0'));
    Con_Printf("Help type %d: %s\n",help_style_now(),help_style_now()==1?"the list in the console, a screen at a time":
               "the help window");
}
/* dbg help find [WORDS] / dbg help index (HELPWIN-SEARCH-TOPICS-73): the window, whatever the help type (asked for, as
 * help win), with its find set to WORDS (joined by one space, at most what the find line takes) or at its topic index;
 * find alone: the find line takes the keys. Not enough memory for the window: the list in the console. */
static void help_find(int index) {
    char text[64];int i,n=Cmd_Argc(),r;size_t used=0,k;const char *a;
    if(index && n>2){Con_Printf("Usage: dbg help index\n");return;}
    text[0]=0;
    for(i=2;i<n && !index;i++){
        a=Cmd_Argv(i);k=strlen(a);
        if(used+k+2>sizeof(text))break;
        if(used)text[used++]=' ';
        memcpy(text+used,a,k);used+=k;text[used]=0;
    }
    pager_end();mwhelp_at=-1;
    r=index?AW_HelpWinOpenIndex():AW_HelpWinOpenFind(text);
    if(r>0){if(key_dest!=key_console)Con_ToggleConsole_f();return;}
    help_listing(NULL);
}
/* aw_console_help [here / win / window] [WORD], aw_console_help find [WORDS], aw_console_help index, aw_console_help
 * type [1 / 2]: the dbg help words reach it through the catalogue (route_format keeps the word after help) */
static void help_command(void) {
    int n=Cmd_Argc(),how=0,at=1;char *a=n>1?Cmd_Argv(1):"";
    if(n>1 && !Q_strcasecmp(a,"type")){help_type();return;}
    if(n>1 && (!Q_strcasecmp(a,"find") || !Q_strcasecmp(a,"index"))){help_find(a[0]=='i' || a[0]=='I');return;}
    if(n>1 && !Q_strcasecmp(a,"here")){how=1;at=2;}
    else if(n>1 && (!Q_strcasecmp(a,"win") || !Q_strcasecmp(a,"window"))){how=2;at=2;}
    if(n>at+1){
        Con_Printf("Usage: dbg help [here / win] [WORD]; dbg help find [WORDS]; dbg help index; dbg help type [1 / 2]\n");
        return;
    }
    help_show(n>at?Cmd_Argv(at):NULL,how);
}
void (*aw_dbg_script)(void);   /* aw_script.c: "dbg script ..." (NULL in the fixtures) */
/* DBG-SET-ATTRIBUTES-73: 20 words, so dbg setattr takes all eight attributes in one line (dbg, setattr, 8 x NAME VALUE,
 * uncapped: 19); 12 before */
#define DEBUG_ARGS 20
static void dispatch(void) {
    char *argv[DEBUG_ARGS],out[160];int i,n=Cmd_Argc(),r;
    /* dbg script: its words go to dbgscript as typed (a one-line script is longer than a route's 20 words and 160
     * characters, and its '|' and quotes must stay as written); DBG-SCRIPT-LOADFILE-73 */
    if(n>=2 && aw_dbg_script && !Q_strcasecmp(Cmd_Argv(1),"script")){aw_dbg_script();return;}
    if(n>DEBUG_ARGS){Con_Printf("Too many arguments; use debug help\n");return;}
    for(i=0;i<n;i++)argv[i]=Cmd_Argv(i);
    /* the line as typed too: a guided step of dbg autodialogue holds ':', which the tokenizer splits off
     * (AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74) */
    r=AW_DebugTranslateArgs(n,argv,Cmd_Args(),out,sizeof(out));
    if(r<0)catalogue_error();else if(r==2)help_show(NULL,0);else if(r==1)Cbuf_InsertText(out);
    else{
        /* MACRO-SHOT-AND-DONE-NOTIFY-74 (seen in play 2026-12-17, check3: dbg screenshot ../bad answered "Unknown debug
         * command"): a shot or log NAME with a character the route does not pass ('/', '!', ...) is answered with the
         * name rule (aw_shotlog.c); the batch step still fails, as no shot was taken and no log opened */
        if(n==3 && (!Q_strcasecmp(argv[1],"screenshot") || !Q_strcasecmp(argv[1],"logtofile")))
            Con_Printf("dbg %s: refused: \"%s\": a name has letters, digits, - and _ only, at most 26\n",argv[1],argv[2]);
        else Con_Printf("Unknown debug command; use debug help\n");
        /* a batch's command step fails, named by its first two words (CONSOLE-HOST-CHANNEL-FAST-73) */
        snprintf(out,sizeof(out),"%s%s%s",argv[0],n>1?" ":"",n>1?argv[1]:"");AW_ExecUnknown(out);
    }
}
static int integer(char *s,int maximum,int *out) {
    int n=0;if(!*s)return 0;
    while(*s){if(*s<'0'||*s>'9')return 0;n=n*10+*s++-'0';if(n>maximum)return 0;}
    *out=n;return 1;
}
int AW_UIColorUsable(int i);   /* aw_ui.c: not an entry of the textures' ice ramp (MENU-PALETTE-RED-CAST-68) */
static void set_colour(void) {
    int rgb[3],i,best=255;long distance,best_distance=0x7fffffff;char *s=Cmd_Argv(1);
    if(Cmd_Argc()==1) {
        i=(int)colour.value;if(i<0||i>255)i=255;
        Con_Printf("console bg palette %ld / RGB %ld %ld %ld\n",(long)i,
            (long)host_basepal[i*3],(long)host_basepal[i*3+1],(long)host_basepal[i*3+2]);return;
    }
    if(Cmd_Argc()==2 && !Q_strcasecmp(s,"black"))rgb[0]=rgb[1]=rgb[2]=0;
    else if(Cmd_Argc()==2 && !Q_strcasecmp(s,"blue")){rgb[0]=16;rgb[1]=24;rgb[2]=48;}
    else if(Cmd_Argc()==2 && (!Q_strcasecmp(s,"gray")||!Q_strcasecmp(s,"grey")))rgb[0]=rgb[1]=rgb[2]=48;
    else if(Cmd_Argc()==4 && integer(Cmd_Argv(1),255,&rgb[0]) &&
        integer(Cmd_Argv(2),255,&rgb[1]) && integer(Cmd_Argv(3),255,&rgb[2])){}
    else {Con_Printf("Color: black/blue/gray, or R G B (0..255)\n");return;}
    for(i=0;i<256;i++) {
        long r=host_basepal[i*3]-rgb[0],g=host_basepal[i*3+1]-rgb[1],b=host_basepal[i*3+2]-rgb[2];
        if(!AW_UIColorUsable(i))continue;
        distance=r*r+g*g+b*b;if(distance<best_distance){best=i;best_distance=distance;}
    }
    Cvar_SetValue(colour.name,best);
    Con_Printf("Console color uses nearest palette entry.\n");
}
static void set_size(void) {
    char *s=Cmd_Argv(1);
    if(Cmd_Argc()!=2 || (Q_strcasecmp(s,"small") && Q_strcasecmp(s,"normal"))) {
        Con_Printf("Usage: debug console font small/normal\n");return;
    }
    AW_ConsoleSetSmall(!Q_strcasecmp(s,"small"));
    Con_CheckResize();scr_copyeverything=1;
    Con_Printf("Console font: %s\n",s);
}
static void set_font(void) {
    byte data[16384];char *path,*name=Cmd_Argv(1);FILE *f=NULL;int size;
    if(Cmd_Argc()!=2 || (Q_strcasecmp(name,"readable") && Q_strcasecmp(name,"retro"))) {
        Con_Printf("Usage: debug font readable/retro (all UI text)\n");return;
    }
    path=!Q_strcasecmp(name,"retro")?"gfx/font-retro.lmp":"gfx/font-readable.lmp";
    size=COM_FOpenFile(path,&f);
    if(size!=sizeof(data) || !f){if(f)fclose(f);Con_Printf("Font missing or wrong size.\n");return;}
    if(fread(data,1,sizeof(data),f)!=sizeof(data)){fclose(f);Con_Printf("Font read failed.\n");return;}
    fclose(f);memcpy(draw_chars,data,sizeof(data));
    scr_copyeverything=1;Con_Printf("Font: %s\n",name);
}
void AW_ConsoleBackground(int lines) {
    int y,ink=(int)colour.value;
    if(lines<0)return;
    if(lines>(int)vid.conheight)lines=(int)vid.conheight;
    if(ink<0||ink>255)ink=255;
    for(y=0;y<lines;y++)
        memset(vid.conbuffer+y*vid.conrowbytes,ink,vid.conwidth);
    scr_copyeverything=1;
}
static void heap_audit(void){AW_HeapAuditReport(sv.worldmodel?sv.worldmodel->name:sv.name);}
void AW_ConsoleInit(void) {
    Cvar_RegisterVariable(&colour);
    Cmd_AddCommand("aw_heap_audit",heap_audit);
    Cmd_AddCommand("debug",dispatch);Cmd_AddCommand("dbg",dispatch);Cmd_AddCommand("aw",dispatch);
    Cmd_AddCommand("amiwind",dispatch);
    Cmd_AddCommand("aw_mw_help",mw_help);   /* dbg mw help (MW-CONSOLE-COMMANDS-62) */
    aw_console_pager_key=AW_ConsolePagerKey;   /* keys.c Key_Console (DBG-HELP-PAGER-62) */
    /* dbg help's window and its style (DBG-HELP-WINDOW-73) */
    Cvar_RegisterVariable(&help_style);
    Cmd_AddCommand("aw_console_help",help_command);
    aw_console_help_draw=AW_HelpWinDraw;
    aw_console_help_mouse=AW_HelpWinMouse;   /* in_amiga.c: the window's pointer (HELPWIN-SEARCH-TOPICS-73) */
    Cmd_AddCommand("aw_console_color",set_colour);
    Cmd_AddCommand("aw_console_font",set_font);
    Cmd_AddCommand("aw_console_size",set_size);
}
