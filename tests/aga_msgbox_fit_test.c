/* SPDX-License-Identifier: GPL-2.0-or-later
 * SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72: every message box with buttons laid out by the box's plan (aw_msgbox_rules.c
 * AW_MsgBoxPlan, OpenMW's InteractiveMessageBox rule) on the game's 320 x 200 screen and MEASURED: no label wider than
 * the inside of its button (each line of a label the plan wraps), no label cut by the box's storage, no button off the
 * screen or out of its box, no two buttons on one another, the pointer's hit test on the same rectangles, never fewer
 * text lines than the fixed layout showed, and no text line left out (CUT). UI-TEXT-FIT-ALL-BOXES-73: the box widens, a
 * label wraps, and only when neither fits, the text or the label is drawn in the console font: a fit, counted and
 * printed apart (SMALL). The same boxes in the fixed layout the game had until then (300 wide,
 * rows of three, a button at most its third of the row) must fail the label measure: the check would have caught the
 * shrine's and the soul gem's boxes.
 * No argument: the built-in boxes (the shrine's seven blessings, the soul gem's choice, the Companion Share's question,
 * a 49-character label, nine buttons, a riddle's shape, a notice and a word that fit only in the console font). An argument: a file of boxes, one a line, "text<TAB>button<TAB>button..." (the
 * test writes every MessageBox with buttons of the tester's own masters there; nothing of the game data is stored).
 * The font: one of the shipped size (14 on a 16-pixel line, every letter 7 wide), or AW_REAL_FONT, the font a build
 * ships (gfx/magicclear14.awf). AW_CLEARANCE_PICS: a folder for pictures of the built-in boxes, before and after. */
#include "aw_intro.c"
#include <assert.h>
#include <stdarg.h>
#include "aw_msgbox.h"

server_t sv;server_static_t svs;client_static_t cls;client_state_t cl;
keydest_t key_dest=key_game;viddef_t vid;refdef_t r_refdef;aw_story_t aw_story;
double host_frametime=.02,realtime;int scr_fullupdate,scr_copyeverything;
static byte palette[768],glyphs[16384],frame[64000];
byte *host_basepal=palette,*draw_chars=glyphs;
static byte font_file[2056+21];
int AW_CharacterActive(void){return 0;}int AW_ReaderActive(void){return 0;}
int AW_GalleryModal(void){return 0;}int AW_MovieActive(void){return 0;}
int AW_ReaderKey(int key){return 0;}int AW_CharacterKey(int key){return 0;}
void AW_CharacterDraw(void){}void AW_ReaderDraw(void){}
int AW_NavStart(edict_t *e,float *p){return 1;}
void IN_AWClearButtons(void){}
int COM_FOpenFile(char *s,FILE **f){
    *f=NULL;
    if(strcmp(s,"gfx/magicclear14.awf") && strcmp(s,"gfx/magic14.awf"))return -1;
    if(getenv("AW_REAL_FONT")){long n;*f=fopen(getenv("AW_REAL_FONT"),"rb");if(!*f)return -1;
        fseek(*f,0,SEEK_END);n=ftell(*f);rewind(*f);return (int)n;}
    *f=fmemopen(font_file,sizeof(font_file),"rb");
    return *f?(int)sizeof(font_file):-1;
}
void Con_Printf(char *s,...){}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Cvar_RegisterVariable(cvar_t *c){c->value=atof(c->string);}
void Cvar_SetValue(char *s,float v){}
void Cmd_AddCommand(char *s,void(*fn)(void)){}
char *Cmd_Argv(int n){return "";}int Cmd_Argc(void){return 0;}
int AW_PhotoModeActive(void){return 0;}

static void make_font(void){
    int c;byte *m;
    memcpy(font_file,"AWF1",4);font_file[4]=14;font_file[5]=16;font_file[6]=21;font_file[7]=0;
    for(c=0;c<256;c++){
        m=font_file+8+c*8;
        if(c>32 && c<127){m[2]=6;m[3]=13;m[4]=0;m[5]=1;m[6]=7;}
        else m[6]=4;
    }
    memset(font_file+2056,0xFF,21);
}
#define VW 320
#define VH 200
#define EDGE 4      /* the button's frame (AW_UIBox's skin edge): a label stays inside it */

/* THE FIXED LAYOUT, as the game had it until this fix (aw_msgbox_rules.c before SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72,
 * UI-TEXT-BOX-CLEARANCE-64): AW_MsgBoxLayout's frame, rows of three, each button its label's width but at most its
 * third of the row, the row centred */
static int old_sized(int share,int label){int w=label+2*AW_MSGBOX_BUTTON_PAD;if(w<AW_MSGBOX_BUTTON_MIN)w=AW_MSGBOX_BUTTON_MIN;return w<share?w:share;}
static void old_rect(int count,int i,const int f[4],const int *label_w,int rect[4]){
    int rows=(count+AW_MSGBOX_PER_ROW-1)/AW_MSGBOX_PER_ROW,row=i/AW_MSGBOX_PER_ROW,first=row*AW_MSGBOX_PER_ROW,k,total=0,x;
    int in_row=row==rows-1?count-first:AW_MSGBOX_PER_ROW;
    AW_MsgBoxButtonRect(count,i,f,rect);
    for(k=0;k<in_row;k++)total+=old_sized(rect[2],label_w[first+k]);
    total+=(in_row-1)*8;
    x=f[0]+(f[2]-total)/2;
    for(k=first;k<i;k++)x+=old_sized(rect[2],label_w[k])+8;
    rect[0]=x;rect[2]=old_sized(rect[2],label_w[i]);
}
/* the text as aw_msgbox.c box_frame counts it: its lines at the drawn width and the widest of them */
static int text_lines(const char *text,int *widest){
    char line[160];const char *rest;int n=0,w;
    *widest=0;
    for(rest=text;rest && *rest && n<AW_MSGBOX_LINES;n++){
        rest=AW_UILine(rest,300-12-16,line,sizeof(line));
        if((w=AW_UIWidth(line))>*widest)*widest=w;
    }
    return n;
}
static int inside(const int r[4],int x0,int y0,int x1,int y1){return r[0]>=x0 && r[1]>=y0 && r[0]+r[2]<=x1 && r[1]+r[3]<=y1;}
/* every line the test prints: a byte over 0x7E (the masters' texts are cp1252: 0x93 is a curly quote) as \xNN, so the
 * output is plain ASCII whatever reads it (the test's runner decodes it as text). Not "say": aw_intro.c, included
 * above, has its own. */
static void fit_say(const char *format,...){
    char out[4096];va_list a;const unsigned char *c;
    va_start(a,format);vsnprintf(out,sizeof(out),format,a);va_end(a);
    for(c=(const unsigned char *)out;*c;c++)if(*c>0x7E)printf("\\x%02X",*c);else putchar(*c);
}
static int boxes,old_over,old_cut,new_faults,lines_lost,one_row,stacked,columns,split_labels,small_labels,small_texts;
/* the plan of a box as aw_msgbox.c box_frame makes it: the UI font's lines, and when they do not all fit the screen the
 * text in the console font (UI-TEXT-FIT-ALL-BOXES-73 (3)); returns the text's lines in the font it is drawn in */
static int plan_box(aw_msgbox_plan_t *p,const char *text,const char *const *labels,int count){
    int n,widest,lh=AW_UIHeight();
    n=text_lines(text,&widest);
    AW_MsgBoxPlan(p,count,labels,AW_UIWidth,lh,widest,n,VW,VH);
    if(p->lines<n){int small_widest,small_lines_n=AW_MsgBoxSmallText(text,300-12-16,&small_widest);
        AW_MsgBoxPlanSmallText(p,count,labels,AW_UIWidth,lh,small_widest,small_lines_n,VW,VH);n=small_lines_n;}
    return n;
}
/* one box: the plan measured (every fault printed and counted), the fixed layout measured the same way */
static void check(const char *text,const char *const *labels,int count){
    aw_msgbox_plan_t p;int i,j,n,all,widest,lh=AW_UIHeight(),f[4],r[4],w[AW_MSGBOX_BUTTONS],old_lines,bad=0;
    char stored[AW_MSGBOX_LABEL],line[AW_MSGBOX_LABEL],cut[48];
    if(count<1)return;
    if(count>AW_MSGBOX_BUTTONS)count=AW_MSGBOX_BUTTONS;
    boxes++;
    n=text_lines(text,&widest);
    all=plan_box(&p,text,labels,count);
    if(p.rows==1 && count>1)one_row++;else if(p.per_row==1)stacked++;else columns++;
    /* UI-TEXT-FIT-ALL-BOXES-73: the console font is a fit, reported apart; a line left out is a fault */
    if(p.text_small){small_texts++;fit_say("SMALL text in the console font, %d lines (%d in the UI font): \"%s\"\n",all,n,text);}
    if(p.lines<all){fit_say("CUT  the text: %d of its %d lines shown%s: \"%s\"\n",p.lines,all,p.text_small?" in the console font":"",text);bad++;}
    for(i=0;i<count;i++){
        const int *b=p.rect[i];
        /* the label as the box stores it (aw_msgbox.c AW_MsgBoxOpen) is the whole label */
        strncpy(stored,labels[i],sizeof(stored)-1);stored[sizeof(stored)-1]=0;
        if(strcmp(stored,labels[i])){fit_say("CUT  \"%s\": %d characters, the box keeps %d\n",labels[i],(int)strlen(labels[i]),AW_MSGBOX_LABEL-1);bad++;}
        if(p.split[i])split_labels++;
        if(p.small[i]){
            int lw=AW_MsgBoxSmallWidth(stored);
            small_labels++;fit_say("SMALL label in the console font, %d px in a button %d wide: \"%s\"\n",lw,b[2],stored);
            if(p.split[i]){fit_say("BOTH \"%s\": in two lines and in the console font\n",stored);bad++;}
            if(lw>b[2]-2*EDGE){fit_say("OVER \"%s\" (the console font, %d px) in a button %d wide: \"%s\"\n",stored,lw,b[2],text);bad++;}
        }else for(j=0;j<(p.split[i]?2:1);j++){
            int lw=AW_UIWidth(AW_MsgBoxPlanLabelLine(&p,i,stored,j,line,sizeof(line)));
            if(lw>b[2]-2*EDGE){fit_say("OVER \"%s\" (line %d, %d px) in a button %d wide: \"%s\"\n",line,j+1,lw,b[2],text);bad++;}
        }
        if(p.split[i] && b[3]<AW_MSGBOX_BUTTON_H+lh){fit_say("LOW  \"%s\": two lines in %d rows\n",labels[i],b[3]);bad++;}
        if(!inside(b,0,0,VW,VH) || !inside(b,p.frame[0]+EDGE,p.frame[1]+EDGE,p.frame[0]+p.frame[2]-EDGE,p.frame[1]+p.frame[3]-EDGE)){
            fit_say("OFF  \"%s\" at %d,%d %dx%d, box %d,%d %dx%d: \"%s\"\n",labels[i],b[0],b[1],b[2],b[3],p.frame[0],p.frame[1],
                   p.frame[2],p.frame[3],text);bad++;}
        for(j=0;j<i;j++){
            const int *c=p.rect[j];
            if(b[0]<c[0]+c[2] && c[0]<b[0]+b[2] && b[1]<c[1]+c[3] && c[1]<b[1]+b[3]){fit_say("ON   \"%s\" and \"%s\"\n",labels[j],labels[i]);bad++;}
        }
        if(AW_MsgBoxPlanButtonAt(&p,b[0]+b[2]/2,b[1]+b[3]/2)!=i){fit_say("HIT  \"%s\": its middle picks another\n",labels[i]);bad++;}
        /* under the text as aw_msgbox.c draws it (its area from 4 rows below the frame's top, its lines and 8 rows) */
        if(b[1]<p.frame[1]+4+p.lines*p.line_h+8){fit_say("TEXT \"%s\" at row %d over the text's %d lines: \"%s\"\n",labels[i],b[1],p.lines,text);bad++;}
    }
    if(AW_MsgBoxPlanButtonAt(&p,p.frame[0]+p.frame[2]/2,p.frame[1]+6)!=-1){fit_say("HIT  the text picks a button: \"%s\"\n",text);bad++;}
    if(!inside(p.frame,0,0,VW,VH)){fit_say("OFF  the box: \"%s\"\n",text);bad++;}
    /* the fixed layout: its lines, frame and rectangles, the labels as it kept them (47 characters); in the console font
     * the plan shows the whole text (the CUT measure above), so its lines are not compared with the UI font's */
    old_lines=AW_MsgBoxLinesShown(n,(count+AW_MSGBOX_PER_ROW-1)/AW_MSGBOX_PER_ROW,VH,lh);
    if(!p.text_small && p.lines<old_lines){fit_say("LINES \"%s\": %d shown, %d before\n",text,p.lines,old_lines);bad++;lines_lost++;}
    AW_MsgBoxLayout(count,VW,VH,old_lines*lh,f);
    for(i=0;i<count;i++){strncpy(cut,labels[i],sizeof(cut)-1);cut[sizeof(cut)-1]=0;w[i]=AW_UIWidth(cut);
        if(strcmp(cut,labels[i]))old_cut++;}
    for(i=0;i<count;i++){
        old_rect(count,i,f,w,r);
        if(w[i]>r[2]-2*EDGE){old_over++;fit_say("before: OVER \"%s\" (%d px) in a button %d wide\n",labels[i],w[i],r[2]);}
    }
    new_faults+=bad;
}
/* a picture of a box (aw_msgbox.c AW_MsgBoxDraw, its buttons as button_draw), the fixed layout's when OLD */
static void picture(const char *name,const char *text,const char *const *labels,int count,int old){
    const char *dir=getenv("AW_CLEARANCE_PICS");char path[512],line[AW_MSGBOX_LABEL];FILE *o;aw_msgbox_plan_t p;
    int i,n,widest,lh=AW_UIHeight(),f[4],r[4],w[AW_MSGBOX_BUTTONS],h;
    if(!dir)return;
    memset(frame,0x30,sizeof(frame));
    n=text_lines(text,&widest);
    AW_MsgBoxPlan(&p,count,labels,AW_UIWidth,lh,widest,n,VW,VH);
    if(old){n=AW_MsgBoxLinesShown(n,(count+AW_MSGBOX_PER_ROW-1)/AW_MSGBOX_PER_ROW,VH,lh);AW_MsgBoxLayout(count,VW,VH,n*lh,f);}
    else{memcpy(f,p.frame,sizeof(f));n=p.lines;}
    AW_UIBox(f[0],f[1],f[2],f[3]);
    AW_UICenteredLinesUpTo(f[0]+6,f[1]+4,f[2]-12,n*lh+8,text,n);
    for(i=0;i<count;i++)w[i]=AW_UIWidth(labels[i]);
    for(i=0;i<count;i++){
        if(old)old_rect(count,i,f,w,r);else memcpy(r,p.rect[i],sizeof(r));
        AW_UIBox(r[0],r[1],r[2],r[3]);
        if(old || !p.split[i]){AW_UITextBox(r[0],r[1],r[2],r[3],labels[i],-1);continue;}
        h=(r[3]-8)/2;
        AW_UITextBox(r[0],r[1]+4,r[2],h,AW_MsgBoxPlanLabelLine(&p,i,labels[i],0,line,sizeof(line)),-1);
        AW_UITextBox(r[0],r[1]+4+h,r[2],h,AW_MsgBoxPlanLabelLine(&p,i,labels[i],1,line,sizeof(line)),-1);
    }
    snprintf(path,sizeof(path),"%s/%s.pgm",dir,name);
    o=fopen(path,"wb");assert(o);
    fprintf(o,"P5\n%d %d\n255\n",VW,VH);assert(fwrite(frame,1,VW*VH,o)==VW*VH);fclose(o);
}

int main(int argc,char **argv){
    int i;
    /* unbuffered: every fault line is out before an assert below aborts (abort() flushes nothing) */
    setvbuf(stdout,NULL,_IONBF,0);
    for(i=0;i<256;i++)palette[i*3]=palette[i*3+1]=palette[i*3+2]=i;
    make_font();
    vid.width=VW;vid.height=VH;vid.rowbytes=VW;vid.buffer=frame;
    r_refdef.vrect.height=152;AW_UIInit();
    assert(AW_UIHeight()==16);
    /* the fit helper alone: a label that fits stays one line; a longer one breaks at the word that leaves the lines most
     * even; a label without a space is never broken */
    assert(AW_MsgBoxLabelSplit("Cure Disease",264,AW_UIWidth)==0);
    {const char *l="Did your master have any interest in Ashlanders?";int s=AW_MsgBoxLabelSplit(l,264,AW_UIWidth);
     assert(s>0 && l[s-1]==' ' && AW_UIWidth(l+s)<=264);}
    assert(AW_MsgBoxLabelSplit("Averyveryveryveryveryveryveryveryveryverylongword",100,AW_UIWidth)==0);
    if(argc>1){
        /* the boxes of a file */
        static char row[2048];FILE *in=fopen(argv[1],"rb");assert(in);
        while(fgets(row,sizeof(row),in)){
            const char *labels[AW_MSGBOX_BUTTONS];char *p=row,*tab;int count=0;
            row[strcspn(row,"\r\n")]=0;
            if((tab=strchr(p,'\t'))==NULL)continue;
            *tab=0;
            while(tab && count<AW_MSGBOX_BUTTONS){p=tab+1;tab=strchr(p,'\t');if(tab)*tab=0;labels[count++]=p;}
            check(row,labels,count);
        }
        fclose(in);
        /* the masters hold the shrine's blessings: the fixed layout fails the measure on them */
        assert(boxes>0 && old_over>0);
    }else{
        static const char *const shrine[7]={"Cure Disease","Cure Blight","Cure Poison","Lady's Grace","Soul of Sotha Sil",
                                            "Vivec's Mystery","Almsivi Restoration"};
        static const char *const gem[2]={"Recharge Enchanted Item","Make an Enchanted Item"};
        static const char *const share[2]={"Let the mercenary quit.","Return to Companion Share display."};
        static const char *const long_one[2]={"Did your master have any interest in Ashlanders?","Goodbye."};
        static const char *const nine[9]={"One","Two","Three","Four","Five","Six","Seven","Eight","Nine"};
        static const char *const yes_no[2]={"Yes","No"};
        /* a riddle's box, made up with the shape of Bloodmoon's at Hrothmund's barrow: seven text lines, four one-word
         * answers and a long last one. One under another, or in rows of two, its last line went; in rows of three its
         * second row is 289 pixels, one more than a box of the screen less 16 holds: the box grows to the screen less 8
         * and keeps every line (the masters' run on the first plan: "6 shown, 7 before") */
        static const char *const riddle[5]={"Ashenfell","Coldwater","Stonefang","Whitemane","Say nothing, and walk off."};
        static const char riddle_text[]="The first line of a riddle,\nthe second,\nthe third,\nthe fourth,\nthe fifth,\n"
                                        "the sixth,\nand the seventh: what is my name?";
        /* UI-TEXT-FIT-ALL-BOXES-73 (3), the console font as the last resort: a notice of twelve lines, of which the UI
         * font keeps nine on the screen above its buttons, and a label of one 49-letter word (343 pixels in the test
         * font: wider than any button, and no space to wrap it at) */
        static const char long_notice[]="A notice of twelve lines,\nthe second,\nthe third,\nthe fourth,\nthe fifth,\n"
                                        "the sixth,\nthe seventh,\nthe eighth,\nthe ninth,\nthe tenth,\nthe eleventh,\n"
                                        "and the twelfth.";
        static const char *const one_word[2]={"Averyveryveryveryveryveryveryveryveryverylongword","No"};
        check("What blessing do you ask for?",shrine,7);
        check(riddle_text,riddle,5);
        check(long_notice,yes_no,2);
        check("Choose a word",one_word,2);
        if(!getenv("AW_REAL_FONT")){   /* the pixel counts above are the test font's (every letter 7 wide) */
         aw_msgbox_plan_t p;int widest,n=text_lines(riddle_text,&widest);
         AW_MsgBoxPlan(&p,5,riddle,AW_UIWidth,16,widest,n,VW,VH);
         assert(n==7 && p.lines==7 && p.per_row==3 && p.rows==2 && p.frame[2]>VW-16 && p.frame[2]<=VW-8);
         /* the notice: nine of its twelve lines in the UI font, all twelve in the console font */
         n=text_lines(long_notice,&widest);
         AW_MsgBoxPlan(&p,2,yes_no,AW_UIWidth,16,widest,n,VW,VH);
         assert(n==12 && p.lines==9);
         assert(plan_box(&p,long_notice,yes_no,2)==12 && p.text_small && p.lines==12 && p.line_h==AW_MSGBOX_SMALL_LINE);
         /* the word: one line in the console font, its button wide enough for it */
         assert(plan_box(&p,"Choose a word",one_word,2)==1 && !p.text_small && p.small[0] && !p.split[0] && !p.small[1]);
         assert(p.rect[0][2]-2*EDGE>=AW_MsgBoxSmallWidth(one_word[0]));
         /* the console font's line breaker: whole words, a longer one split, a new line at each line feed */
         {char line[160];const char *rest=AW_MsgBoxSmallLine("one two three",40,line,sizeof(line));
          assert(!strcmp(line,"one two") && !strcmp(rest,"three"));
          rest=AW_MsgBoxSmallLine("abcdefghijklmn",40,line,sizeof(line));
          assert(!strcmp(line,"abcdefghij") && !strcmp(rest,"klmn"));
          rest=AW_MsgBoxSmallLine("one\ntwo",40,line,sizeof(line));
          assert(!strcmp(line,"one") && !strcmp(rest,"two"));}}
        check("Do you want to",gem,2);
        check("Your mercenary is poorer now than when he contracted with you. Your mercenary will quit if you do not give "
              "him gold or goods to bring his Profit Value to a positive value.",share,2);
        check("Ask about it",long_one,2);
        check("Which one would you like to view?",nine,9);
        check("Do you want to rest here a while?",yes_no,2);
        check("Rest?",yes_no,2);
        picture("shrine_box_before",  "What blessing do you ask for?",shrine,7,1);
        picture("shrine_box_after",   "What blessing do you ask for?",shrine,7,0);
        picture("soul_gem_box_before","Do you want to",gem,2,1);
        picture("soul_gem_box_after", "Do you want to",gem,2,0);
        picture("long_label_box_after","Ask about it",long_one,2,0);
        picture("riddle_box_after",riddle_text,riddle,5,0);
        /* the fixed layout fails the measure on the shrine's and the soul gem's boxes; the plan on none */
        assert(old_over>=4);
    }
    printf("boxes %d: one row %d, one under another %d, in columns %d; labels in two lines %d\n",boxes,one_row,stacked,
           columns,split_labels);
    printf("in the console font (UI-TEXT-FIT-ALL-BOXES-73, a fit in the small font): %d labels, %d texts\n",small_labels,
           small_texts);
    printf("before the plan: %d labels over their buttons, %d labels cut; with the plan: %d faults, %d boxes with fewer "
           "text lines\n",old_over,old_cut,new_faults,lines_lost);
    assert(new_faults==0);
    printf("msgbox fit ok\n");
    return 0;
}
