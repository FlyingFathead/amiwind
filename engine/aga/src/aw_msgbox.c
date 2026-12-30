/* SPDX-License-Identifier: GPL-2.0-or-later
 * The scripts' MessageBox in the game (v0.0.51; the rules: aw_msgbox_rules.c). A box without buttons is a timed
 * notice in the message line; a box with buttons stops the world (as the original's menus do) until the player
 * chooses: Left/Right (A/D, Up/Down) move between the buttons, Enter/Space/E or the mouse choose, 1-9 choose that
 * button. GetButtonPressed (aw_mwhost.c) takes the choice once.
 * The hooks (keys.c, screen.c, aw_ui.c) are set at the first box: builds and tests without scripts never call here.
 */
#include "quakedef.h"
#include "aw_msgbox.h"
#include "aw_screen.h"       /* DBG-SCREEN-REPORT-73: the box's part of the screen report */
#include "aw_events.h"       /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: dbg events box */

extern int (*aw_msgbox_key)(int key);
extern void (*aw_msgbox_draw)(void);
extern int (*aw_msgbox_active)(void);

static aw_msgbox_t box;
static int ready;
static int mouse_x=-1,mouse_y=-1;   /* the pointer over a box with buttons; -1: the screen's middle at the next draw */
static unsigned long opened;        /* boxes with buttons opened (the screen report's change mark) */
/* MULTIPLAYER-ARENA-DUEL-76: the engine's own question (AW_MsgBoxAsk, the Arena cable warning) is put in BOX, drawn and
 * keyed as any box, while a script's box and its pending choice wait in HELD; at its answer HELD comes back. Its choice
 * goes to its CHOSEN only, never to GetButtonPressed (AW_MsgBoxPressed takes HELD's while it is up). */
static aw_msgbox_t held;
static int asking;
static void (*ask_chosen)(int button);
static int (*ask_valid)(void);
static void ask_end(int button) {
    void (*chosen)(int)=ask_chosen;
    if(!asking)return;
    box=held;AW_MsgBoxReset(&held);asking=0;ask_chosen=NULL;ask_valid=NULL;
    if(chosen)chosen(button<0?0:button);
}
/* its moment has passed (VALID says so): closed as its button 0 */
static int ask_check(void) {
    if(!asking || !ask_valid || ask_valid())return 0;
    ask_end(0);
    return 1;
}

static void hook(void) {
    if(ready)return;
    AW_MsgBoxReset(&box);AW_MsgBoxReset(&held);
    aw_msgbox_key=AW_MsgBoxGameKey;aw_msgbox_draw=AW_MsgBoxDraw;aw_msgbox_active=AW_MsgBoxActive;
    aw_msgbox_mouse=AW_MsgBoxMouse;      /* the pointer over a box with buttons (MSGBOX-NO-CURSOR-62) */
    ready=1;
}
/* OPENING-TUTORIAL-KEYS-65 (aw_textdef.c sets it): a box that names a control or announces a window gets the player's
 * bound key (config/tutorial-texts.json); NULL in fixtures without it */
int (*aw_msgbox_tutorial)(const char *text,char *out,int capacity);
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 (aw_events.h; NULL while dbg events box is off): a box opened or a notice shown,
 * and a button pressed; RAISER the next box's (AW_MsgBoxRaisedBy), OWNER the open box's, for its press line */
void (*aw_event_box)(const char *who,const char *text,const char *const *buttons,int count);
void (*aw_event_box_pressed)(const char *who,int button,const char *label,int count);
static char raiser[96],owner[96];
void AW_MsgBoxRaisedBy(const char *who) {snprintf(raiser,sizeof(raiser),"%s",who?who:"");}
void AW_MsgBoxShow(const char *raw,const char *const *buttons,int count) {
    static char text[1024],keyed[1024];int row=0;
    hook();
    /* -1: a box its row hides (the original's second menu hint, which the box before it already says in our text,
     * TUTORIAL-BOX-SHOWN-TWICE-65); the script goes on as after its Ok (none of them reads the button) */
    if(aw_msgbox_tutorial && (row=aw_msgbox_tutorial(raw,keyed,sizeof(keyed)))<0){
        Con_DPrintf("MessageBox: not shown (said by the box before it)\n");raiser[0]=0;return;}
    if(aw_msgbox_tutorial && row>0)raw=keyed;
    AW_ExpandDialogue(text,sizeof(text),raw);    /* the text defines (BOOK-TEXT-MACROS-58), as OpenMW's message boxes */
    if(count<1){
        AW_UIPickupNotice(text,AW_MsgBoxSeconds(text));
        if(aw_event_box)aw_event_box(raiser[0]?raiser:"the engine",text,NULL,0);
        raiser[0]=0;return;
    }
    if(asking)ask_end(0);                        /* a script's box replaces the engine's question: answered as button 0 */
    AW_MsgBoxOpen(&box,text,buttons,count);opened++;
    mouse_x=mouse_y=-1;     /* the pointer starts in the middle of the screen (AW_MsgBoxDraw) */
    Con_DPrintf("MessageBox: %s (%d buttons)\n",text,count);
    if(aw_event_box){
        const char *labels[AW_MSGBOX_BUTTONS];int i;
        for(i=0;i<box.count && i<AW_MSGBOX_BUTTONS;i++)labels[i]=box.button[i];
        snprintf(owner,sizeof(owner),"%s",raiser[0]?raiser:"the engine");
        aw_event_box(owner,box.text,labels,i);
    }
    raiser[0]=0;
}
int AW_MsgBoxActive(void) {return ready && box.open;}
/* dbg watchpace (aw_watchpace.c, TOOLKIT-LIVE-TEST-VIEW-73): the open box's text, its reading pause's length; "" none */
const char *AW_MsgBoxText(void);
const char *AW_MsgBoxText(void) {return AW_MsgBoxActive()?box.text:"";}
/* DIALOGUE-MSGBOX-BEHIND-60: a box raised by a dialogue answer's result script (or under any world window) is shown
 * over that window and takes its keys first (OpenMW: message boxes are the top layer); elsewhere only in play */
static int box_here(void) {return key_dest==key_game || (key_dest==key_menu && AW_WorldUIActive());}
static int button_at(int px,int py);
/* a script's choice and its clearing (scripts off or paused clear it every frame) reach the script's box, the held one
 * while the engine's question is up */
int AW_MsgBoxPressed(void) {return ready?AW_MsgBoxTake(asking?&held:&box):-1;}
void AW_MsgBoxClear(void) {if(ready)AW_MsgBoxReset(asking?&held:&box);}
/* The engine's question (MULTIPLAYER-ARENA-DUEL-76): TEXT and COUNT buttons, button 0 selected; CHOSEN gets the button
 * pressed (Esc: 0) and VALID (may be NULL) is asked every frame whether it still stands, else it closes as 0. Another
 * question or a script's box with buttons replaces it (0 again); AW_MsgBoxAskClose closes it the same way. */
void AW_MsgBoxAsk(const char *text,const char *const *buttons,int count,void (*chosen)(int button),int (*valid)(void)) {
    if(count<1)return;
    hook();
    if(asking)ask_end(0);
    held=box;
    AW_MsgBoxOpen(&box,text,buttons,count);opened++;asking=1;
    ask_chosen=chosen;ask_valid=valid;
    mouse_x=mouse_y=-1;
    Con_DPrintf("Question: %s (%d buttons)\n",text,count);
}
void AW_MsgBoxAskClose(void) {if(ready)ask_end(0);}
int AW_MsgBoxAskOpen(void) {return ready && asking;}
int AW_MsgBoxGameKey(int key) {
    int k=0;
    if(ask_check())return 1;   /* discard the key meant for the expired question, even if a script box returns */
    if(!AW_MsgBoxActive() || !box_here())return 0;
    if(asking && key==K_ESCAPE){ask_end(0);return 1;}
    if(key==K_LEFTARROW || key==K_UPARROW || key=='a' || key=='A' || key=='w' || key=='W')k=AW_MSGKEY_PREVIOUS;
    else if(key==K_RIGHTARROW || key==K_DOWNARROW || key==K_TAB || key=='d' || key=='D' || key=='s' || key=='S')
        k=AW_MSGKEY_NEXT;
    else if(key==K_MOUSE1){
        /* a click chooses the button under the pointer; outside the buttons it does nothing (MSGBOX-NO-CURSOR-62) */
        int i=button_at(mouse_x,mouse_y);
        if(i<0)return 1;
        box.selection=i;k=AW_MSGKEY_CHOOSE;
    }
    else if(key==K_ENTER || key==K_SPACE || key=='e' || key=='E')k=AW_MSGKEY_CHOOSE;
    else if(key>='1' && key<='9')k=AW_MSGKEY_DIGIT+(key-'0');
    if(!k)return 0;
    if(asking){if(AW_MsgBoxKey(&box,k)>=0)ask_end(AW_MsgBoxTake(&box));return 1;}   /* the engine's: to CHOSEN only */
    if(AW_MsgBoxKey(&box,k)>=0){
        Con_DPrintf("MessageBox: button %d\n",box.pressed);
        if(aw_event_box_pressed && box.pressed>=0 && box.pressed<box.count)   /* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 */
            aw_event_box_pressed(owner[0]?owner:"the engine",box.pressed,box.button[box.pressed],box.count);
    }
    return 1;
}
/* The box's layout (aw_msgbox_rules.c AW_MsgBoxPlan: SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72, OpenMW's rule) from its text
 * as it is drawn and its buttons in the UI font; the drawing and the pointer's hit test use the same rectangles
 * (MSGBOX-NO-CURSOR-62). Returns the text's height. */
static int box_frame(aw_msgbox_plan_t *p,int *shown) {
    char line[160];const char *rest,*labels[AW_MSGBOX_BUTTONS];int lh,n=0,i,widest=0,lw,w=vid.width-16<300?vid.width-16:300;
    lh=AW_UIHeight();if(lh<8)lh=8;
    /* CRIME-RELEASE-LINE-CUT-62: the lines counted at the width they are drawn at (the text area less 16) and every one
     * shown while the box fits the screen (before: the drawing stopped after three, a jail release lost its skills) */
    for(rest=box.text;rest && *rest && n<AW_MSGBOX_LINES;n++){
        rest=AW_UILine(rest,w-12-16,line,sizeof(line));
        if((lw=AW_UIWidth(line))>widest)widest=lw;
    }
    for(i=0;i<box.count && i<AW_MSGBOX_BUTTONS;i++)labels[i]=box.button[i];
    AW_MsgBoxPlan(p,box.count,labels,AW_UIWidth,lh,widest,n,vid.width,vid.height);
    /* UI-TEXT-FIT-ALL-BOXES-73 (3): lines the UI font cannot keep on the screen: the whole text in the console font */
    if(p->lines<n){int small_widest,small_lines_n=AW_MsgBoxSmallText(box.text,w-12-16,&small_widest);
        AW_MsgBoxPlanSmallText(p,box.count,labels,AW_UIWidth,lh,small_widest,small_lines_n,vid.width,vid.height);}
    if(shown)*shown=p->lines;
    return p->lines*p->line_h;
}
/* UI-TEXT-FIT-ALL-BOXES-73 (3): a box's text in the console font, SHOWN lines WIDTH wide (as AW_MsgBoxSmallText counted
 * them), each centred in FRAME, the lines' area from 4 rows below its top; the Companion Share's question too */
void AW_MsgBoxSmallTextDraw(const int frame[4],const char *text,int width,int shown,int colour) {
    char line[160];const char *rest=text;int i,lw;
    for(i=0;rest && *rest && i<shown;i++){
        rest=AW_MsgBoxSmallLine(rest,width,line,sizeof(line));
        lw=AW_MsgBoxSmallWidth(line);
        AW_SmallStringColor(frame[0]+(frame[2]-lw)/2,frame[1]+4+5+i*AW_MSGBOX_SMALL_LINE,lw,line,colour);
    }
}
/* UI-TEXT-FIT-ALL-BOXES-73 (3): a label in the console font, centred in its button RECT */
void AW_MsgBoxSmallLabelDraw(const int r[4],const char *label,int colour) {
    int lw=AW_MsgBoxSmallWidth(label);
    if(lw>r[2]-8)lw=r[2]-8;
    AW_SmallStringColor(r[0]+(r[2]-lw)/2,r[1]+(r[3]-5)/2,lw,label,colour);
}
/* the mouse over a box with buttons: the pointer, a button under it is the selection (OpenMW: hover highlights) */
static int button_at(int px,int py) {
    aw_msgbox_plan_t plan;
    if(!box.open || box.count<1)return -1;
    box_frame(&plan,NULL);
    return AW_MsgBoxPlanButtonAt(&plan,px,py);
}
int AW_MsgBoxMouse(int dx,int dy) {
    int i;
    if(!AW_MsgBoxActive() || !box_here())return 0;
    if(mouse_x<0){mouse_x=vid.width/2;mouse_y=vid.height/2;}
    mouse_x+=dx;mouse_y+=dy;
    if(mouse_x<0)mouse_x=0;
    if(mouse_x>(int)vid.width-1)mouse_x=(int)vid.width-1;
    if(mouse_y<0)mouse_y=0;
    if(mouse_y>(int)vid.height-1)mouse_y=(int)vid.height-1;
    if((dx || dy) && (i=button_at(mouse_x,mouse_y))>=0)box.selection=i;
    return 1;
}
/* a box's button I in RECT: its frame, the selection's bar, its label (two lines centred one under the other when the
 * plan split it: SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72). The Companion Share's question draws its buttons the same way
 * (aw_cstrip.c ask_draw). */
static void button_draw(const aw_msgbox_plan_t *p,int i,const char *label,int lit) {
    const int *r=p->rect[i];char line[AW_MSGBOX_LABEL];int colour=lit?AW_UIColor(223,199,144):AW_UIColor(150,130,100),h;
    AW_UIBox(r[0],r[1],r[2],r[3]);
    if(lit)AW_UIFill(r[0]+3,r[1]+3,r[2]-6,r[3]-6,AW_UIColor(70,52,30));
    if(p->small[i]){AW_MsgBoxSmallLabelDraw(r,label,colour);return;}
    if(!p->split[i]){AW_UITextBox(r[0],r[1],r[2],r[3],label,colour);return;}
    h=(r[3]-8)/2;   /* inside the frame's 4-pixel edges, a line each */
    AW_UITextBox(r[0],r[1]+4,r[2],h,AW_MsgBoxPlanLabelLine(p,i,label,0,line,sizeof(line)),colour);
    AW_UITextBox(r[0],r[1]+4+h,r[2],h,AW_MsgBoxPlanLabelLine(p,i,label,1,line,sizeof(line)),colour);
}
void AW_MsgBoxDraw(void) {
    int i,*f,lines,shown,gold;aw_msgbox_plan_t plan;
    extern int scr_copyeverything;
    ask_check();            /* the engine's question whose moment has passed closes before it is drawn again */
    if(!AW_MsgBoxActive() || !box_here())return;
    scr_copyeverything=1;
    gold=AW_UIColor(223,199,144);
    lines=box_frame(&plan,&shown);f=plan.frame;
    AW_UIBox(f[0],f[1],f[2],f[3]);
    if(plan.text_small)AW_MsgBoxSmallTextDraw(f,box.text,(vid.width-16<300?vid.width-16:300)-12-16,shown,gold);
    else AW_UICenteredLinesUpTo(f[0]+6,f[1]+4,f[2]-12,lines+8,box.text,shown);
    for(i=0;i<box.count;i++)button_draw(&plan,i,box.button[i],i==box.selection);
    if(mouse_x<0){mouse_x=vid.width/2;mouse_y=vid.height/2;}
    if(!AW_UICursor(mouse_x,mouse_y)){AW_UIFill(mouse_x,mouse_y,2,6,gold);AW_UIFill(mouse_x,mouse_y,6,2,gold);}
}
/* DBG-SCREEN-REPORT-73 (aw_screen.h, docs/DEBUG_SCREEN_REPORT.md): the box with buttons in the screen report, while it is
 * drawn (box_here): its frame, each button with the rectangle a click takes (button_at, the drawing's), its label, its
 * digit key (1 to 9), lit when the pointer is on it, selected when Enter would press it, and the pointer. The text and
 * the labels themselves come from what the frame drew. Read only when a report is made. */
extern qboolean keydown[256];
void AW_MsgBoxPointer(int *x,int *y) {
    *x=mouse_x<0?(int)vid.width/2:mouse_x;*y=mouse_x<0?(int)vid.height/2:mouse_y;
}
unsigned long AW_MsgBoxScreenMark(void) {return AW_MsgBoxActive() && box_here()?(opened<<1)|1UL:0UL;}
void AW_MsgBoxScreen(const aw_screen_sink_t *k) {
    int r[4],i,px,py,under;char number[4],digit[2];aw_msgbox_plan_t plan;
    if(!AW_MsgBoxActive() || !box_here())return;
    /* the drawing's plan (AW_MsgBoxPlan), so the report's rectangles are the drawn ones and button_at's (V073-DEV4-73:
     * the report read the old fixed layout, which the plan replaced in the same snapshot) */
    box_frame(&plan,NULL);
    if(k->window(k->report,"messagebox",NULL,1,plan.frame)<0)return;
    AW_MsgBoxPointer(&px,&py);
    k->pointer(k->report,"messagebox",px,py,keydown[K_MOUSE1]!=0);
    under=button_at(px,py);
    for(i=0;i<box.count && i<AW_MSGBOX_BUTTONS;i++){
        memcpy(r,plan.rect[i],sizeof(r));
        number[0]=(char)(i+1>=10?'1':'0'+i+1);number[1]=(char)(i+1>=10?'0'+(i+1)%10:0);number[2]=0;
        digit[0]=(char)('1'+i);digit[1]=0;
        k->target(k->report,"messagebox","button","button",number,r,box.button[i],NULL,1,i==under,i==box.selection,
                  i<9?digit:NULL);
    }
}
