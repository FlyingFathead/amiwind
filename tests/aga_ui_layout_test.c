/* SPDX-License-Identifier: GPL-2.0-or-later
 * UI-NO-SHARED-LAYOUT-67: the shared layout (engine/aga/src/aw_layout.c) and THE CHECK that fails the gate. What a screen
 * draws through aw_ui.c is recorded (every box, button and line of text, the text by its painted pixels) and measured:
 * a text or button that touches or leaves its box, a button closer than the bottom margin to its box's bottom edge, two
 * texts on top of one another (the HUD included). The faults the maintainer saw in v0.0.67-dev1 are drawn as they were
 * drawn then and must be caught (the OK against the bottom edge, the two names on one spot under the view); the screens
 * on the helper must show none. The font is one of the shipped size (14 on a 16-pixel line). Runs in seconds. */
#include "aw_intro.c"
#include <assert.h>
#include "aw_msgbox.h"
#include "aw_layout.h"
#include "aw_iteminfo.h"
#include "aw_enchwin.h"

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
    *f=fmemopen(font_file,sizeof(font_file),"rb");
    return *f?(int)sizeof(font_file):-1;
}
void Con_Printf(char *s,...){}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
static cvar_t *pickup_setting;   /* aw_pickup_message (PICKUP-NAME-ONLY-BOX-67) */
void Cvar_RegisterVariable(cvar_t *c){c->value=atof(c->string);if(!strcmp(c->name,"aw_pickup_message"))pickup_setting=c;}
void Cvar_SetValue(char *s,float v){}
void Cmd_AddCommand(char *s,void(*fn)(void)){}
char *Cmd_Argv(int n){return "";}int Cmd_Argc(void){return 0;}
int AW_PhotoModeActive(void){return 0;}

static void make_font(void){
    int c;byte *m;
    memcpy(font_file,"AWF1",4);font_file[4]=14;font_file[5]=16;font_file[6]=21;font_file[7]=0;
    for(c=0;c<256;c++){
        m=font_file+8+c*8;
        if(c>32 && c<127){m[2]=6;m[3]=13;m[4]=0;m[5]=1;m[6]=7;}   /* ink rows 1..13 of the 16-pixel line */
        else m[6]=4;
    }
    memset(font_file+2056,0xFF,21);
}
static aw_layout_record_t record;
static void begin(void){memset(&record,0,sizeof(record));memset(frame,0,sizeof(frame));AW_LayoutRecording=&record;}
/* the faults of what was drawn since begin(), printed */
static int faults(const char *what){
    static char why[8192];int n;
    AW_LayoutRecording=NULL;
    n=AW_LayoutCheck(&record,why,sizeof(why));
    printf("%-46s %3d drawn, %d fault%s\n%s",what,record.count,n,n==1?"":"s",why);
    return n;
}
static const char *text_of(int n){
    static char out[256];int i;out[0]=0;
    for(i=0;i<n;i++)strcat(out,i?"\nThe next line of the box.":"The first line of the box.");
    return out;
}
/* the message box as aw_msgbox.c AW_MsgBoxDraw draws it: the frame, the text, the buttons laid out by the box's plan
 * (SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72) */
static void message_box(int lines,int count){
    static const char *const labels[3]={"Ok","Cancel","A longer answer"};int *f,i,lh=AW_UIHeight();aw_msgbox_plan_t p;
    AW_MsgBoxPlan(&p,count,labels,AW_UIWidth,lh,AW_UIWidth("The first line of the box."),lines,320,200);f=p.frame;
    assert(p.lines==lines);
    AW_UIBox(f[0],f[1],f[2],f[3]);
    AW_UICenteredLinesUpTo(f[0]+6,f[1]+4,f[2]-12,lines*lh+8,text_of(lines),lines);
    for(i=0;i<count;i++)AW_UIButton(p.rect[i][0],p.rect[i][1],p.rect[i][2],p.rect[i][3],labels[i],i==0,-1);
}

/* ENCHANT-WINDOW-73: the Enchanting window's pictures as the caller draws them (plain squares here: what is checked is
 * where they stand, recorded by the window), the title bar's art (aw_icons.c title_bar, its own test in
 * aga_hud_icons_test.c: drawn by the art, the window's contents measured here), an effect's description */
static void ew_item_pic(void *ctx,int slot,const char *id,int x,int y){(void)ctx;(void)slot;(void)id;AW_UIFill(x,y,16,16,AW_UIColor(90,80,60));}
static void ew_fx_pic(void *ctx,int effect,int large,int x,int y){(void)ctx;(void)effect;AW_UIFill(x,y,large?16:12,large?16:12,AW_UIColor(60,90,120));}
static const char *ew_describe(void *ctx,int effect){
    (void)ctx;(void)effect;
    return "This effect raises the subject's skill for the duration of the spell, and the line runs on, past what one row "
           "of the box holds, through several more lines of the description, to see that the box grows with it and "
           "that every word of it is shown.";
}
static int ew_title(int x,int y,int w,const char *t){(void)x;(void)y;(void)w;(void)t;return 1;}
/* one screen of the window drawn and measured: no fault, no text cut */
static void ew_screen(aw_enchwin_t *w,const aw_ew_draw_t *d,const char *what){
    begin();AW_EnchWinDraw(w,d,1.0);
    if(w->cut)printf("%s: %d texts cut\n",what,w->cut);
    assert(faults(what)==0 && w->cut==0);
}
/* the target named ID on the screen shown; NULL none */
static const aw_ew_target_t *ew_target(const aw_enchwin_t *w,const char *id){
    static aw_ew_target_t t[48];int n=AW_EnchWinTargets(w,t,48),i;
    for(i=0;i<n;i++)if(!strcmp(t[i].id,id))return &t[i];
    return NULL;
}
/* the first box drawn after the text that starts with WORDS (the effect's description after the picker's hint) lies over
 * no part of that text: a frame over all of a text hides it (the rows under the box), over a part of it cuts it (the
 * hint under the box's lower edge, which the overlap rule does not see) */
static void ew_box_leaves_whole(const char *words,const char *what){
    int i,box=-1,text=-1;const aw_layout_rect_t *b,*t;
    for(i=0;i<record.count && text<0;i++)
        if(record.rect[i].kind==AW_LAYOUT_TEXT && !strncmp(record.rect[i].label,words,strlen(words)))text=i;
    for(;i<record.count && box<0;i++)if(record.rect[i].kind==AW_LAYOUT_BOX)box=i;
    assert(box>=0 && text>=0);
    b=&record.rect[box];t=&record.rect[text];
    printf("%s: the box at %d,%d %dx%d, the text at %d,%d %dx%d\n",what,b->x,b->y,b->w,b->h,t->x,t->y,t->w,t->h);
    assert(b->x+b->w<=t->x || t->x+t->w<=b->x || b->y+b->h<=t->y || t->y+t->h<=b->y);
}

int main(void){
    int i,n;char label[64];
    for(i=0;i<256;i++)palette[i*3]=palette[i*3+1]=palette[i*3+2]=i;
    make_font();
    vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=frame;
    r_refdef.vrect.height=152;AW_UIInit();
    assert(AW_UIHeight()==16 && AW_UIButtonThick());   /* the shipped size; the regular thick button frame by default */
    sv.active=true;svs.maxclients=1;cls.state=ca_connected;cls.signon=SIGNONS;

    /* 1. THE HELPER, by number: a 300 x 100 box with a title row and two buttons */
    {
        aw_layout_t l;int w[2],h,bottom;
        w[0]=AW_UIWidth("OK");w[1]=AW_UIWidth("Cancel");
        AW_LayoutBox(&l,10,20,300,100,16,2,w,0);
        bottom=20+100-aw_layout_metrics.edge;                 /* the frame's inner bottom edge */
        assert(l.inner[0]==18 && l.inner[1]==28 && l.inner[2]==284 && l.inner[3]==84);
        assert(l.title[1]==28 && l.title[3]==16 && l.buttons==2);
        for(i=0;i<2;i++){
            assert(l.button[i][3]==aw_layout_metrics.button_h);
            assert(bottom-(l.button[i][1]+l.button[i][3])==aw_layout_metrics.bottom_margin);
            assert(l.button[i][2]>=aw_layout_metrics.button_min && l.button[i][2]>=w[i]+2*aw_layout_metrics.button_pad);
        }
        /* centred, the gap between them */
        assert(l.button[1][0]-(l.button[0][0]+l.button[0][2])==aw_layout_metrics.button_gap);
        n=(l.button[0][0]-10)-(10+300-(l.button[1][0]+l.button[1][2]));assert(n>=-1 && n<=1);
        /* the content between the title and the row, the gap kept */
        assert(l.content[1]==28+16+aw_layout_metrics.content_gap);
        assert(l.content[1]+l.content[3]==l.button[0][1]-aw_layout_metrics.content_gap);
        /* the height a box needs for its content gives exactly that content */
        h=AW_LayoutBoxHeight(50,16,1,0);AW_LayoutBox(&l,0,0,200,h,16,1,w,0);assert(l.content[3]==50);
        h=AW_LayoutBoxHeight(50,0,0,0);AW_LayoutBox(&l,0,0,200,h,0,0,NULL,0);assert(l.content[3]==50 && !l.buttons);
        /* the hit test is the drawing's rectangles */
        AW_LayoutBox(&l,10,20,300,100,16,2,w,0);
        assert(AW_LayoutButtonAt(&l,l.button[1][0],l.button[1][1])==1 && AW_LayoutButtonAt(&l,l.button[0][0]-1,l.button[0][1])==-1);
        /* a row wider than the box: equal shares inside it */
        {int wide[3]={200,200,200};AW_LayoutBox(&l,0,0,200,100,0,3,wide,0);
         assert(l.button[0][0]>=0 && l.button[2][0]+l.button[2][2]<=200 && !l.small);}
        /* UI-TEXT-FIT-ALL-BOXES-73: the fitting form; a row that fits keeps the game's font, a row too wide for the box
         * is laid out from the console glyphs' widths (SMALL), each button sized to its label so, centred */
        {int game[2]={14,217},small[2]={7,123};
         AW_LayoutBoxFit(&l,0,0,320,100,0,2,game,small,0);assert(!l.small && l.button[1][2]==217+2*aw_layout_metrics.button_pad);
         AW_LayoutBoxFit(&l,26,0,268,100,0,2,game,small,0);
         assert(l.small && l.button[0][2]==aw_layout_metrics.button_min && l.button[1][2]==123+2*aw_layout_metrics.button_pad);
         n=(l.button[0][0]-26)-(26+268-(l.button[1][0]+l.button[1][2]));assert(n>=-1 && n<=1);}
        printf("the helper: box, title, content and a centred button row %d rows above the bottom edge ok\n",
               aw_layout_metrics.bottom_margin);
    }
    /* 1a. CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: the stacked box (the class choice, a class question): the content under
     * the frame and the padding, the buttons the inner width wide one under another, the content gap between them, the
     * last the bottom margin above the frame's inner bottom edge; its height is the helper's; no content: buttons first */
    {
        aw_layout_t l;int bh[3]={22,30,25},bottom,in=aw_layout_metrics.edge+aw_layout_metrics.pad;
        AW_LayoutStack(&l,2,10,316,40,3,bh);
        assert(l.box[0]==2 && l.box[1]==10 && l.box[2]==316 && l.box[3]==AW_LayoutStackHeight(40,3,bh) && l.buttons==3);
        assert(l.content[0]==2+in && l.content[1]==10+in && l.content[2]==316-2*in && l.content[3]==40);
        assert(l.button[0][1]==l.content[1]+40+aw_layout_metrics.content_gap);
        for(i=0;i<3;i++){
            assert(l.button[i][0]==l.inner[0] && l.button[i][2]==l.inner[2] && l.button[i][3]==bh[i]);
            if(i)assert(l.button[i][1]==l.button[i-1][1]+bh[i-1]+aw_layout_metrics.content_gap);
        }
        bottom=10+l.box[3]-aw_layout_metrics.edge;
        assert(bottom-(l.button[2][1]+l.button[2][3])==aw_layout_metrics.bottom_margin);
        assert(AW_LayoutButtonAt(&l,l.button[1][0]+1,l.button[1][1]+1)==1);
        AW_LayoutStack(&l,0,0,200,0,4,NULL);
        assert(l.button[0][1]==in && l.button[3][3]==aw_layout_metrics.button_h && !l.content[3]);
        assert(l.box[3]-aw_layout_metrics.edge-(l.button[3][1]+l.button[3][3])==aw_layout_metrics.bottom_margin);
        printf("the stacked box: content, buttons one under another, %d rows above the bottom edge ok\n",
               aw_layout_metrics.bottom_margin);
    }
    /* 1b. MAP-VERSION-2-DEFAULT-68: a window title in the 308-pixel title bar (the map's place name): 288 pixels of text
     * (the bar less two 3-pixel end blocks and the plaque's 14); the game's font when the name fits, else the console
     * glyphs (4 pixels each: 72 fit), else 72 of them (the caller ends the name in "...") */
    {
        aw_layout_title_t t;
        assert(AW_LayoutTitle(&t,308,120,20)==AW_TITLE_GAME_FONT && t.room==288 && t.plaque==134 && t.chars==20);
        assert(AW_LayoutTitle(&t,308,288,40)==AW_TITLE_GAME_FONT && t.plaque==302);          /* exactly the room */
        assert(AW_LayoutTitle(&t,308,289,40)==AW_TITLE_CONSOLE && t.plaque==40*4+14 && t.chars==40);
        assert(AW_LayoutTitle(&t,308,400,72)==AW_TITLE_CONSOLE && t.plaque==302);
        assert(AW_LayoutTitle(&t,308,500,80)==AW_TITLE_CONSOLE_CUT && t.chars==72 && t.plaque==302);
        assert(AW_LayoutTitle(&t,10,5,1)==AW_TITLE_CONSOLE_CUT && t.room==0 && t.chars==0);   /* no room at all */
        printf("the title helper: game font up to 288 pixels, then the console glyphs, then cut ok\n");
    }

    /* 2. THE CHECK CATCHES EACH FAULT, drawn as v0.0.67-dev1 drew it */
    /* a. the message box's OK against the bottom edge (the layout before: the button's foot on the frame's inner edge) */
    begin();AW_UIBox(10,20,300,60);AW_UIButton(136,20+60-4-22,48,22,"Ok",1,-1);
    assert(faults("before: the OK against the bottom edge")==1);
    /* b. a line wider than its box */
    begin();AW_UIBox(10,10,100,30);AW_UIText(18,18,"A line far wider than its box",-1);
    assert(faults("before: a line out of its box")==1);
    /* c. the maintainer's picture: the person's name and the door's drawn on one spot under the view */
    begin();AW_UIObjectName("Sellus Gravius",1);AW_UIObjectName("Seyda Neen",1);
    assert(faults("before: two names on one spot under the view")==1);
    /* d. a text under a box drawn over it is hidden, not on top of the box's text */
    begin();AW_UIText(40,60,"Under the box",-1);AW_UIBox(20,40,280,80);AW_UIText(40,60,"On the box",-1);
    assert(faults("a box over a text hides it")==0);
    /* e. INVENTORY-ITEM-INFO-67: a picture is held to the text's rules: a text on it, a picture on the frame */
    begin();AW_UIBox(10,10,100,60);AW_LayoutRecord(AW_LAYOUT_PICTURE,18,18,32,32,"picture");AW_UIText(30,20,"Over",-1);
    assert(faults("a text on a picture")==1);
    begin();AW_UIBox(10,10,100,60);AW_LayoutRecord(AW_LAYOUT_PICTURE,12,20,32,32,"picture");
    assert(faults("a picture on its box's frame")==1);
    begin();AW_UIBox(10,10,100,60);AW_LayoutRecord(AW_LAYOUT_PICTURE,18,18,32,32,"picture");AW_UIText(54,20,"Beside",-1);
    assert(faults("a text beside a picture")==0);

    /* 3. THE SCREENS ON THE HELPER SHOW NONE */
    /* the message box: 1 to 6 lines, 1 to 3 buttons (aw_msgbox_rules.c on the shared metrics) */
    for(n=1;n<=6;n++)for(i=1;i<=3;i++){
        sprintf(label,"message box, %d line%s, %d button%s",n,n==1?"":"s",i,i==1?"":"s");
        begin();message_box(n,i);assert(faults(label)==0);
    }
    /* a box laid out by the helper: its title, three lines of content, two buttons */
    {
        aw_layout_t l;int w[2];
        w[0]=AW_UIWidth("OK");w[1]=AW_UIWidth("Cancel");
        AW_LayoutBox(&l,20,30,280,AW_LayoutBoxHeight(3*AW_UIHeight()+8,AW_UIHeight(),2,0),AW_UIHeight(),2,w,0);
        begin();AW_UIBox(l.box[0],l.box[1],l.box[2],l.box[3]);
        AW_UITextCentred(l.title[0],l.title[1],l.title[2],l.title[3],"The title",-1);
        AW_UICenteredLinesUpTo(l.content[0],l.content[1],l.content[2],l.content[3],text_of(3),3);
        AW_UIButton(l.button[0][0],l.button[0][1],l.button[0][2],l.button[0][3],"OK",1,-1);
        AW_UIButton(l.button[1][0],l.button[1][1],l.button[1][2],l.button[1][3],"Cancel",0,-1);
        assert(faults("a box on the helper: title, lines, two buttons")==0);
    }
    /* DIALOGUE-GOODBYE-BLOCKED-HINT-67: the dialogue window's hint over its box (aw_dialwin.c: BOX 8,6 304x188), laid
     * out by the helper: centred, one line wide enough for its text, the frame's edge and padding kept, no fault */
    {
        static const char hint[]="Continue the conversation first.";
        int h,bx,by,bw;
        begin();AW_UIBox(8,6,304,188);h=AW_UIHintBox(8,6,304,188,hint,2);
        assert(faults("the dialogue's hint box over the window")==0);
        assert(record.count>=3 && record.rect[1].kind==AW_LAYOUT_BOX);
        bx=record.rect[1].x;by=record.rect[1].y;bw=record.rect[1].w;
        assert(record.rect[1].h==h && h==AW_LayoutBoxHeight(record.rect[2].h,0,0,0));   /* one line of ink */
        assert(bw==AW_UIWidth(hint)+2*(aw_layout_metrics.edge+aw_layout_metrics.pad)+2);
        n=(bx-8)-(8+304-(bx+bw));assert(n>=-1 && n<=1);n=(by-6)-(6+188-(by+h));assert(n>=-1 && n<=1);
        printf("hint box: %dx%d at %d,%d, centred over the dialogue window ok\n",bw,h,bx,by);
        /* a text wider than the area wraps inside it and keeps every rule */
        begin();AW_UIBox(8,6,120,188);h=AW_UIHintBox(8,6,120,188,hint,3);
        assert(faults("the hint box in a narrow area")==0 && h>0 && record.rect[1].w==120);
        assert(AW_UIHintBox(8,6,304,188,"",2)==0);
    }
    /* INVENTORY-ITEM-INFO-67: the item information box (aw_iteminfo.c) on the helper, as the original's tooltip shows an
     * item (OpenMW 0.53 mwgui/tooltips.cpp createToolTip, mwclass/<kind>.cpp getToolTipInfo), with the maintainer's
     * design (ITEM-INFO-PICTURE-ENCHANT-ICONS-72): the caption (the name and the count) centred, the item's picture as
     * large as the box allows in a square on the right (the 32 x 32 icon three times, a 16 x 16 one six), the lines
     * centred left of it, an enchantment's effects at the left each beside its effect icon as the character windows
     * list them, the written text at the left, a weight or value of 0 left out, the box sized to what it shows and
     * centred in its area; a sword (OK and Equip), the Feather Belt (Cast When Used), Wraithguard (Constant Effect,
     * eight effects: the scroll bar between the lines and the square), a Cast Once scroll with a long text and no icons
     * (the scroll bar, at the top and at the end), armour (OK alone; the player's rating), a potion, gold, a thrown
     * weapon, an item with no line at all */
    {
        aw_inventory_item_t it;aw_iteminfo_extra_t x;aw_iteminfo_t *b;aw_layout_t l;static char body[6000];
        static unsigned char pic32[32*32],pic16[16*16],icons[AW_ITEMINFO_EFFECTS*AW_ITEMINFO_FX_PIXELS];
        unsigned char ok[AW_ITEMINFO_EFFECTS];int k,lines,t[4],sq[4],visible,px,py,first,icon_n,y;
        const aw_layout_rect_t *pic,*name,*r,*icon;
        for(k=0;k<32*32;k++)pic32[k]=(unsigned char)(1+k%250);
        for(k=0;k<16*16;k++)pic16[k]=(unsigned char)(1+k%250);
        for(k=0;k<(int)sizeof(icons);k++)icons[k]=(unsigned char)(3+k%200);
        memset(&it,0,sizeof(it));strcpy(it.id,"steel longsword");strcpy(it.name,"Steel Longsword");
        it.category=AW_INV_WEAPON;it.weapon=2;it.damage[0]=2;it.damage[1]=15;it.damage[2]=1;it.damage[3]=12;
        it.damage[4]=1;it.damage[5]=10;it.health=600;it.weight=24;it.value=96;it.flags=AW_INV_EQUIP;
        memset(&x,0,sizeof(x));x.condition_known=1;x.condition=.5f;x.count=1;
        x.picture=pic32;x.picture_w=x.picture_h=32;
        b=AW_ItemInfoOpen(&it,&x,"Equip");
        assert(b && b->lines<12 && !strcmp(b->title,"Steel Longsword"));
        assert(!strcmp(b->text,"Type: Long Blade, One Handed\nChop: 2 - 15\nSlash: 1 - 12\nThrust: 1 - 10\n"
                               "Condition: 300/600\nWeight: 24\nValue: 96"));
        /* sized to what it shows, centred in the area; the square three times the icon, the largest multiple of it the
         * area holds between the caption and the button row (120 rows) */
        assert(b->box[2]<AW_ITEMINFO_W && b->box[3]<AW_ITEMINFO_H && b->title_h==AW_ITEMINFO_TITLE_H);
        assert(b->square==96 && !b->scroll);
        assert(AW_ITEMINFO_H-AW_LayoutBoxHeight(0,AW_ITEMINFO_TITLE_H,1,0)==120);
        n=(b->box[0]-AW_ITEMINFO_X)-(AW_ITEMINFO_X+AW_ITEMINFO_W-(b->box[0]+b->box[2]));assert(n>=-1 && n<=1);
        n=(b->box[1]-AW_ITEMINFO_Y)-(AW_ITEMINFO_Y+AW_ITEMINFO_H-(b->box[1]+b->box[3]));assert(n>=-1 && n<=1);
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: a sword, its picture, OK and Equip")==0);
        /* the square: right in the content, at its top, inside the frame, above the button row; the lines left of it
         * (the gap between), as high as the square (more than the seven lines) */
        AW_ItemInfoLayout(b,&l,t,&visible);AW_ItemInfoSquare(b,&l,sq);
        assert(sq[2]==96 && sq[3]==96 && sq[0]+sq[2]==l.content[0]+l.content[2] && sq[1]==l.content[1]);
        assert(sq[0]>=b->box[0]+aw_layout_metrics.edge+1 && sq[0]+sq[2]<=b->box[0]+b->box[2]-aw_layout_metrics.edge-1);
        assert(sq[1]+sq[3]<=l.button[0][1]-aw_layout_metrics.content_gap && l.content[3]==96 && visible==7);
        assert(t[0]+t[2]+AW_ITEMINFO_SQUARE_GAP==sq[0]);
        for(pic=name=NULL,k=0;k<record.count;k++){
            r=&record.rect[k];
            if(r->kind==AW_LAYOUT_PICTURE && !strcmp(r->label,"picture"))pic=r;
            if(r->kind==AW_LAYOUT_TEXT && !strcmp(r->label,"Steel Longsword"))name=r;
            /* every line keeps left of the square */
            if(r->kind==AW_LAYOUT_TEXT && r->y>=t[1] && r->y<t[1]+t[3])assert(r->x+r->w<sq[0]);
        }
        assert(pic && name && pic->x==sq[0] && pic->y==sq[1] && pic->w==96 && pic->h==96);
        assert(name->y<l.content[1]);   /* the name alone in the caption's row */
        px=pic->x;py=pic->y;           /* every pixel of the icon three times */
        assert(frame[py*320+px]==pic32[0] && frame[(py+2)*320+px+2]==pic32[0] && frame[(py+3)*320+px+3]==pic32[33]);
        assert(frame[(py+95)*320+px+95]==pic32[32*32-1] && frame[(py+93)*320+px+93]==pic32[32*32-1]);
        /* the lines centred in their area */
        for(k=0;k<record.count;k++){
            r=&record.rect[k];
            if(r->kind!=AW_LAYOUT_TEXT || strncmp(r->label,"Weight: 24",10))continue;
            n=(r->x-t[0])-(t[0]+t[2]-(r->x+r->w+1));assert(n>=-1 && n<=1);
            break;
        }
        assert(k<record.count);
        assert(AW_ItemInfoKey(b,K_ESCAPE,0,0,0,0)==AW_ITEMINFO_CLOSE && AW_ItemInfoKey(b,'e',0,0,1,0)==AW_ITEMINFO_ACTION);
        /* ITEM-VIEW-ENTER-UNEQUIPS-67: Enter (one of the window's use keys) is the box's OK: it closes the box and never
         * acts on the item; before (4307f71f6) it did the item's action, an Unequip on a worn one */
        assert(AW_ItemInfoKey(b,K_ENTER,0,0,1,0)==AW_ITEMINFO_CLOSE && AW_ItemInfoKey(b,K_ENTER,0,0,0,0)==AW_ITEMINFO_CLOSE);
        AW_ItemInfoClose(b);
        /* three of them, and the inventory's 16 x 16 picture: six times its size in the same square */
        x.count=3;x.picture=pic16;x.picture_w=x.picture_h=16;
        b=AW_ItemInfoOpen(&it,&x,"Equip");assert(b && !strcmp(b->title,"Steel Longsword (3)") && b->square==96);
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: three swords, a 16 x 16 picture")==0);
        for(pic=NULL,k=0;k<record.count;k++)if(record.rect[k].kind==AW_LAYOUT_PICTURE)pic=&record.rect[k];
        assert(pic && pic->w==96);px=pic->x;py=pic->y;
        assert(frame[py*320+px]==pic16[0] && frame[(py+5)*320+px+5]==pic16[0] && frame[(py+6)*320+px+6]==pic16[17]);
        AW_ItemInfoClose(b);
        /* no picture: no square, the lines the box's whole width */
        x.picture=NULL;b=AW_ItemInfoOpen(&it,&x,"Equip");assert(b && !b->square);
        AW_ItemInfoLayout(b,&l,t,&visible);AW_ItemInfoSquare(b,&l,sq);assert(!sq[2] && t[2]==l.content[2]);
        AW_ItemInfoClose(b);
        /* the Feather Belt: Cast When Used, its one effect beside its icon (the character windows' 12 x 12, a 13-row line,
         * the text 14 pixels right of the icon's edge and 4 rows down), then its charge, centred */
        memset(&it,0,sizeof(it));strcpy(it.id,"feather belt");strcpy(it.name,"Feather Belt");it.category=AW_INV_CLOTHING;
        it.slots=1U<<AW_SLOT_BELT;it.weight=1;it.value=38;it.enchant_kind=AW_ENCH_USED;strcpy(it.enchantment,"feather_en");
        it.charge_max=50;it.flags=AW_INV_EQUIP;
        memset(&x,0,sizeof(x));x.count=1;x.picture=pic32;x.picture_w=x.picture_h=32;
        x.magic="Feather 20 pts for 10 secs on Self";x.effects=1;memset(ok,1,sizeof(ok));x.effect_icon=icons;x.effect_ok=ok;
        b=AW_ItemInfoOpen(&it,&x,"Equip");
        assert(b && !strcmp(b->text,"Weight: 1\nValue: 38\nCast When Used\nFeather 20 pts for 10 secs on Self\nCharge: 50/50"));
        assert(b->effects==1 && b->lines==5 && b->mark[3]==1 && !b->mark[2] && !b->mark[4]);
        assert(AW_ItemInfoRowHeight(b,3)==AW_ITEMINFO_FX_ROW && AW_ItemInfoRowHeight(b,2)==AW_ITEMINFO_ROW);
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: the Feather Belt, its effect's icon")==0);
        AW_ItemInfoLayout(b,&l,t,&visible);AW_ItemInfoSquare(b,&l,sq);
        assert(sq[2]==96 && t[0]+t[2]+AW_ITEMINFO_SQUARE_GAP==sq[0]);
        for(icon=NULL,icon_n=0,k=0;k<record.count;k++)
            if(record.rect[k].kind==AW_LAYOUT_PICTURE && !strcmp(record.rect[k].label,"effect icon")){icon=&record.rect[k];icon_n++;}
        y=t[1]+3*AW_ITEMINFO_ROW;   /* under Weight, Value and the kind */
        assert(icon_n==1 && icon->x==t[0] && icon->y==y && icon->w==12 && icon->h==12);
        assert(frame[y*320+t[0]]==icons[0] && frame[(y+11)*320+t[0]+11]==icons[143]);
        for(first=1,k=0;k<record.count;k++){
            r=&record.rect[k];
            if(r->kind!=AW_LAYOUT_TEXT)continue;
            if(!strncmp(r->label,"Feather 20",10)){assert(r->x==t[0]+AW_ITEMINFO_FX_TEXT && r->y==y+4);first=0;}
            if(!strncmp(r->label,"Charge: 50/50",13)){
                assert(r->y==y+AW_ITEMINFO_FX_ROW+1);n=(r->x-t[0])-(t[0]+t[2]-(r->x+r->w+1));assert(n>=-1 && n<=1);
            }
            if(!strncmp(r->label,"Cast When Used",14)){n=(r->x-t[0])-(t[0]+t[2]-(r->x+r->w+1));assert(n>=-1 && n<=1);}
        }
        assert(!first);
        AW_ItemInfoClose(b);
        /* an effect whose icon this build has not: the empty framed place the lists draw */
        ok[0]=0;b=AW_ItemInfoOpen(&it,&x,"Equip");assert(b && !b->effect_ok[0]);
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: an effect without its icon")==0);
        assert(frame[y*320+t[0]]==AW_UIColor(150,135,104) && frame[(y+1)*320+t[0]+1]==AW_UIColor(0,0,0));
        AW_ItemInfoClose(b);ok[0]=1;
        /* Wraithguard: Constant Effect, eight effects each beside its icon; the lines need more than the area's 120 rows,
         * so the box takes the area's height and the scroll bar stands between the lines and the square */
        memset(&it,0,sizeof(it));strcpy(it.id,"wraithguard");strcpy(it.name,"Wraithguard");it.category=AW_INV_ARMOUR;
        it.slots=1U<<AW_SLOT_RGAUNTLET;it.armor=80;it.health=400;it.shield_class=2;it.weight=15;it.value=500000;
        it.armor_skill_base=30;it.enchant_kind=AW_ENCH_CONSTANT;strcpy(it.enchantment,"wraithguard_en");it.flags=AW_INV_EQUIP;
        memset(&x,0,sizeof(x));x.count=1;x.picture=pic32;x.picture_w=x.picture_h=32;
        x.magic="Shield 10 pts\nResist Blight Disease 50%\nReflect 20%\nResist Shock 10%\nResist Fire 10%\n"
                "Resist Frost 10%\nResist Magicka 10%\nResist Poison 10%";
        x.effects=8;x.effect_icon=icons;x.effect_ok=ok;
        b=AW_ItemInfoOpen(&it,&x,"Equip");
        {static const char want[]="Armor Rating: 80\nCondition: 400/400\nWeight: 15 (Heavy)\nValue: 500000\nConstant Effect\n"
                                  "Shield 10 pts\nResist Blight Disease 50%";
         assert(b && !strncmp(b->text,want,strlen(want)));}
        assert(b->effects==8 && b->lines==13 && b->scroll && b->square==96);
        for(k=0;k<13;k++)assert(b->mark[k]==(k<5?0:k-4));
        assert(b->box[3]==AW_ITEMINFO_H && b->box[2]<AW_ITEMINFO_W);   /* 5 x 8 + 8 x 13 = 144 rows: the area's height */
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: Wraithguard at the top, scroll bar")==0);
        AW_ItemInfoLayout(b,&l,t,&visible);AW_ItemInfoSquare(b,&l,sq);
        assert(visible==11 && l.content[3]==120);   /* the five lines and six effects: 40 + 78 = 118 rows */
        assert(t[0]+t[2]+AW_ITEMINFO_BAR+AW_ITEMINFO_SQUARE_GAP==sq[0]);   /* the bar beside the lines, the square after */
        for(icon_n=0,k=0;k<record.count;k++){
            r=&record.rect[k];
            if(r->kind==AW_LAYOUT_PICTURE && !strcmp(r->label,"effect icon")){icon_n++;assert(r->x==t[0] && r->y+r->h<=t[1]+t[3]);}
            if(r->kind==AW_LAYOUT_TEXT && r->y>=t[1] && r->y<t[1]+t[3])assert(r->x+r->w<=t[0]+t[2]);
        }
        assert(icon_n==6);
        AW_ItemInfoKey(b,K_END,0,0,0,0);assert(b->top==3);   /* Value, the kind and the eight effects: 120 rows */
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: Wraithguard at its end")==0);
        AW_ItemInfoLayout(b,&l,t,&visible);assert(visible==10);
        for(icon_n=0,first=1,k=0;k<record.count;k++){
            r=&record.rect[k];
            if(r->kind==AW_LAYOUT_PICTURE && !strcmp(r->label,"effect icon")){icon_n++;assert(r->y+r->h<=t[1]+t[3]);}
            if(r->kind==AW_LAYOUT_TEXT && !strcmp(r->label,"Resist Poison 10%")){assert(r->x==t[0]+AW_ITEMINFO_FX_TEXT);first=0;}
        }
        assert(icon_n==8 && !first);
        AW_ItemInfoKey(b,K_DOWNARROW,0,0,0,0);assert(b->top==3);   /* the end holds */
        AW_ItemInfoKey(b,K_HOME,0,0,0,0);assert(b->top==0);
        AW_ItemInfoKey(b,K_PGDN,0,0,0,0);assert(b->top==3);         /* ten lines down, held at the end */
        AW_ItemInfoClose(b);
        /* a Cast Once scroll: its enchantment's kind after the value, its effect lines at the left (no effect numbers
         * given: no icons, the plain rows), its text after an empty line, at the left, which needs the scroll bar */
        memset(&it,0,sizeof(it));strcpy(it.id,"sc_icarianflight");strcpy(it.name,"Scroll of Icarian Flight");
        it.category=AW_INV_BOOK;it.weight=.2f;it.value=50;it.enchant_kind=AW_ENCH_ONCE;strcpy(it.enchantment,"icarian");
        for(k=0,body[0]=0;k<60;k++)strcat(body,"The words of the scroll run on, line after line, past the box's height. ");
        memset(&x,0,sizeof(x));x.magic="Jump 1000 pts for 3 secs on Self\nSlowfall 1 pt for 9 secs on Self";x.body=body;
        b=AW_ItemInfoOpen(&it,&x,"Use");
        assert(b && b->lines>15 && b->title_h==AW_ITEMINFO_TITLE_H);   /* no picture: the name alone */
        {static const char want[]="Weight: 0.2\nValue: 50\nCast Once\nJump 1000 pts for 3 secs on Self\n"
                                  "Slowfall 1 pt for 9 secs on Self\n\nThe words of the scroll";
         assert(!strncmp(b->text,want,strlen(want)));}
        assert(b->box[2]==AW_ITEMINFO_W && b->box[3]==AW_ITEMINFO_H);   /* the whole area, the lines scroll */
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: a scroll at the top, scroll bar")==0);
        AW_ItemInfoLayout(b,&l,t,&visible);assert(visible==15 && t[2]==l.content[2]-AW_ITEMINFO_BAR);
        for(first=1,k=0;k<record.count;k++){
            r=&record.rect[k];
            if(r->kind!=AW_LAYOUT_TEXT || r->y<t[1])continue;
            if(!strncmp(r->label,"Cast Once",9)){n=(r->x-t[0])-(t[0]+t[2]-(r->x+r->w+1));assert(n>=-1 && n<=1);}
            if(!strncmp(r->label,"Jump 1000",9) || !strncmp(r->label,"Slowfall",8))assert(r->x==t[0]);
            if(!strncmp(r->label,"The words",9) && first){assert(r->x==t[0]);first=0;}
        }
        assert(!first);
        lines=b->lines;
        AW_ItemInfoKey(b,K_END,0,0,0,0);assert(b->top>0 && b->top<lines);
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: the scroll at its end")==0);
        AW_ItemInfoKey(b,K_HOME,0,0,0,0);assert(b->top==0);
        AW_ItemInfoKey(b,K_PGDN,0,0,0,0);assert(b->top>0);
        AW_ItemInfoClose(b);
        /* armour: its rating, condition, the weight's class; nothing to do with it: OK alone */
        memset(&it,0,sizeof(it));strcpy(it.id,"iron_cuirass");strcpy(it.name,"Iron Cuirass");it.category=AW_INV_ARMOUR;
        it.slots=1U<<AW_SLOT_CUIRASS;it.armor=15;it.health=500;it.shield_class=2;it.weight=30;it.value=50;
        it.armor_skill_base=30;
        b=AW_ItemInfoOpen(&it,NULL,NULL);
        assert(b && !strcmp(b->text,"Armor Rating: 15\nCondition: 500/500\nWeight: 30 (Heavy)\nValue: 50"));
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: armour, OK alone")==0);
        assert(AW_ItemInfoKey(b,'e',0,0,1,0)==AW_ITEMINFO_CLOSE);   /* no action: the use key is OK */
        AW_ItemInfoClose(b);
        /* ITEM-INFO-ACTION-LABEL-CUT-73 (GEAR-DURABILITY-REPAIR-PLAY-73): EVERY action label the box can show (the
         * words of aw_inventory.c AW_InventoryActionWord and AW_InventoryItemActionWord; tests/test_ui_layout.py holds
         * this table to them) fits its button at the game's 320 x 200: the label kept whole, the button sized to it (its
         * painted text inside the button's frame), the box widened sideways and centred to hold the row, on the screen.
         * In play the hammer's button read "Use to repair i": the box kept 15 characters of the label. An item with a
         * short name and no lines, so the button row alone sets the box's width; an item of its own (IT stays the
         * armour for the rating below).
         * UI-TEXT-FIT-ALL-BOXES-73 (the maintainer, 11 December 2026: widen, else wrap, else the console font; never
         * cut): every one of them fits in the game's font (SMALL 0); the last, longer than any the game gives (the 31
         * characters the box keeps), is too wide for the widest box in the game's font, so its row is laid out and drawn
         * in the console glyphs, whole and inside its button (the equal shares cut it before).
         * INVENTORY-APPARATUS-ALCHEMY-WORD-74: an alchemy row's words, a potion's "Drink", an ingredient's "Eat", a piece
         * of apparatus's "Alchemy", are measured with them. */
        {static const char *const action_words[]={"Equip","Unequip","Use","Read","Use to repair items",
                                                   "Equip to pick locks","Equip to disarm","Drink","Eat","Alchemy",
                                                   "Use to repair armour and weapon"};
         enum {GAME_WORDS=10};
         aw_inventory_item_t tool;int widest_box=0,box_x=0;
         for(k=0;k<(int)(sizeof(action_words)/sizeof(action_words[0]));k++){
             const char *word=action_words[k];const aw_layout_rect_t *button=NULL,*label=NULL;
             memset(&tool,0,sizeof(tool));strcpy(tool.id,"w");strcpy(tool.name,"W");tool.category=AW_INV_MISC;
             b=AW_ItemInfoOpen(&tool,NULL,word);assert(b && !strcmp(b->action,word));   /* kept whole */
             begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: an action label")==0);
             for(n=0;n<record.count;n++){
                 r=&record.rect[n];
                 if(r->kind==AW_LAYOUT_BUTTON && !strcmp(r->label,word)){assert(!button);button=r;}
                 if(r->kind==AW_LAYOUT_TEXT && !strcmp(r->label,word))label=r;
             }
             assert(button && label);
             AW_ItemInfoLayout(b,&l,t,&visible);assert(l.buttons==2);
             if(k<GAME_WORDS){
                 assert(!l.small && l.button[1][2]>=AW_UIWidth(word)+2*aw_layout_metrics.button_pad);   /* sized to it */
             }else{
                 /* too wide for the widest box in the game's font: the row in the console glyphs, sized to them */
                 assert(b->box[2]==AW_ITEMINFO_W);
                 assert(AW_UIWidth("OK")+AW_UIWidth(word)+4*aw_layout_metrics.button_pad+aw_layout_metrics.button_gap>
                        l.inner[2]);
                 assert(l.small && l.button[1][2]>=(int)strlen(word)*aw_layout_metrics.console_char-1+
                                                    2*aw_layout_metrics.button_pad);
                 assert(label->h==5 && label->w==(int)strlen(word)*aw_layout_metrics.console_char-1);
             }
             assert(label->x>button->x && label->x+label->w<button->x+button->w);                     /* inside it */
             assert(label->y>button->y && label->y+label->h<button->y+button->h);
             assert(b->box[0]>=0 && b->box[0]+b->box[2]<=(int)vid.width);                              /* on screen */
             first=2*b->box[0]+b->box[2]-(2*AW_ITEMINFO_X+AW_ITEMINFO_W);assert(first>=-1 && first<=1);   /* centred */
             if(k<GAME_WORDS && b->box[2]>widest_box){widest_box=b->box[2];box_x=b->box[0];}
             assert(AW_ItemInfoKey(b,'e',0,0,1,0)==AW_ITEMINFO_ACTION);
             AW_ItemInfoClose(b);
         }
         printf("item information: %d action labels fit their buttons (the game's %d in its font, the widest box %d px "
                "at x %d; a longer one in the console glyphs)\n",k,GAME_WORDS,widest_box,box_x);
         /* the widest label widens the box past the plain one (sideways, not cut) */
         memset(&tool,0,sizeof(tool));strcpy(tool.id,"w");strcpy(tool.name,"W");tool.category=AW_INV_MISC;
         b=AW_ItemInfoOpen(&tool,NULL,"Use");assert(b && b->box[2]<widest_box);AW_ItemInfoClose(b);}
        /* the player's rating of it (mwclass/armor.cpp): 15 x a Heavy Armor of 45 / 30 = 22.5, its whole number; a
         * piece that weighs nothing keeps its own armour and has no weight line */
        memset(&x,0,sizeof(x));x.skill_known=1;x.skill=45;
        assert(AW_ItemInfoText(&it,&x,body,sizeof(body))>0 && !strncmp(body,"Armor Rating: 22\n",17));
        it.weight=0;assert(AW_ItemInfoText(&it,&x,body,sizeof(body))>0 && !strcmp(body,"Armor Rating: 15\nCondition: 500/500\nValue: 50"));
        /* a potion: its weight always, its value left out at 0, its effects centred */
        memset(&it,0,sizeof(it));strcpy(it.id,"p_restore_health_s");strcpy(it.name,"Standard Restore Health");
        it.category=AW_INV_POTION;it.flags=AW_INV_ALCHEMY;it.alchemy_kind=AW_ALCHEMY_POTION;
        memset(&x,0,sizeof(x));x.magic="Restore Health 10 pts for 5 secs";
        assert(AW_ItemInfoText(&it,&x,body,sizeof(body))>0 && !strcmp(body,"Weight: 0\nRestore Health 10 pts for 5 secs"));
        /* gold: the amount in the caption, no Value line; a thrown weapon: twice its damage, no condition */
        memset(&it,0,sizeof(it));strcpy(it.id,"Gold_001");strcpy(it.name,"Gold");it.category=AW_INV_MISC;it.value=1;
        AW_ItemInfoCaption(&it,250,label,sizeof(label));assert(!strcmp(label,"Gold (250)"));
        assert(AW_ItemInfoText(&it,NULL,body,sizeof(body))==0);
        memset(&it,0,sizeof(it));strcpy(it.id,"iron throwing knife");strcpy(it.name,"Iron Throwing Knife");
        it.category=AW_INV_WEAPON;it.weapon=12;it.damage[0]=2;it.damage[1]=4;it.health=100;it.weight=.1f;it.value=1;
        assert(AW_ItemInfoText(&it,NULL,body,sizeof(body))>0 && !strcmp(body,"Type: Marksman\nAttack: 4 - 8\nWeight: 0.1\nValue: 1"));
        /* an item with no line at all (no weight, no value): the caption and OK */
        memset(&it,0,sizeof(it));strcpy(it.id,"plain ring");strcpy(it.name,"Plain Ring");it.category=AW_INV_CLOTHING;
        b=AW_ItemInfoOpen(&it,NULL,NULL);assert(b && !b->lines && !b->text[0]);
        begin();AW_ItemInfoDraw(b,0,0);assert(faults("item information: no line, the caption and OK")==0);
        AW_ItemInfoClose(b);
        printf("item information box: the caption, the picture's square on the right, the effects beside their icons, the lines by kind, sized and centred, scroll bar, buttons on the helper ok\n");
    }
    /* INVENTORY-HOVER-NO-ITEM-INFO-73: the inventory's tip (aw_iteminfo.c AW_ItemTipOpen, AW_ItemTipPlace), the original's
     * item tooltip (OpenMW 0.53 mwgui/tooltips.cpp): the box's lines and caption without its buttons, picture or written
     * text, as wide as its widest line (at most AW_ITEMINFO_TIP_W), every line the screen's height holds (the rest
     * counted in cut, no scroll bar); placed 16 rows under the pointer, moved left by the pointer's share of the screen's
     * width, kept on the screen, above the pointer when it does not fit under it */
    {
        aw_inventory_item_t it;aw_iteminfo_extra_t x;aw_iteminfo_t *b;static char magic[2000];
        static unsigned char pic32[32*32];int k,n;
        for(k=0;k<32*32;k++)pic32[k]=(unsigned char)(1+k%250);
        memset(&it,0,sizeof(it));strcpy(it.id,"steel longsword");strcpy(it.name,"Steel Longsword");
        it.category=AW_INV_WEAPON;it.weapon=2;it.damage[0]=2;it.damage[1]=15;it.damage[2]=1;it.damage[3]=12;
        it.damage[4]=1;it.damage[5]=10;it.health=600;it.weight=24;it.value=96;it.flags=AW_INV_EQUIP;
        memset(&x,0,sizeof(x));x.condition_known=1;x.condition=.5f;x.count=1;
        x.picture=pic32;x.picture_w=x.picture_h=32;x.body="A written text the tip never shows.";
        b=AW_ItemTipOpen(&it,&x);
        assert(b && b->tip && !b->square && !b->scroll && !b->cut && !b->action[0] && !strcmp(b->title,"Steel Longsword"));
        assert(!strcmp(b->text,"Type: Long Blade, One Handed\nChop: 2 - 15\nSlash: 1 - 12\nThrust: 1 - 10\n"
                               "Condition: 300/600\nWeight: 24\nValue: 96") && b->lines==7);
        assert(b->box[2]<=AW_ITEMINFO_TIP_W && b->box[3]<AW_ITEMINFO_SCREEN_H);
        AW_ItemTipPlace(b,0,0);assert(b->box[0]==0 && b->box[1]==AW_ITEMINFO_CURSOR);
        AW_ItemTipPlace(b,160,60);assert(b->box[0]==160-160*b->box[2]/320 && b->box[1]==60+AW_ITEMINFO_CURSOR);
        AW_ItemTipPlace(b,319,190);
        assert(b->box[0]+b->box[2]<=320 && b->box[1]==190-b->box[3]-AW_ITEMINFO_TIP_ABOVE);
        begin();AW_ItemInfoDraw(b,-1,-1);assert(faults("item tip: a sword at the bottom right")==0);
        AW_ItemInfoClose(b);
        /* a potion with 30 effect lines: those the screen's height holds, the rest counted, on the screen */
        memset(&it,0,sizeof(it));strcpy(it.id,"p_restore_health_s");strcpy(it.name,"Standard Restore Health");
        it.category=AW_INV_POTION;it.flags=AW_INV_ALCHEMY;it.alchemy_kind=AW_ALCHEMY_POTION;
        for(k=n=0;k<30;k++)n+=snprintf(magic+n,sizeof(magic)-(size_t)n,"%sRestore Health %d pts for 5 secs",k?"\n":"",k+1);
        memset(&x,0,sizeof(x));x.magic=magic;
        b=AW_ItemTipOpen(&it,&x);assert(b && b->cut>0 && b->lines+b->cut==31 && !b->scroll);
        assert(b->box[3]<=AW_ITEMINFO_SCREEN_H);
        AW_ItemTipPlace(b,100,100);assert(b->box[1]>=0 && b->box[1]+b->box[3]<=AW_ITEMINFO_SCREEN_H);
        begin();AW_ItemInfoDraw(b,-1,-1);assert(faults("item tip: 30 effect lines, cut to the screen")==0);
        AW_ItemInfoClose(b);
        assert(!AW_ItemTipOpen(NULL,NULL));AW_ItemTipPlace(NULL,10,10);
        printf("item tip: the box's lines without buttons, picture or written text, sized to its widest line, cut to the screen, placed under the pointer or above it, on the screen ok\n");
    }
    /* ENCHANT-WINDOW-73: the Enchanting window (aw_enchwin.c), every screen as the game draws it, with the longest texts
     * it shows: the main screen empty and full (eight effects and the scroll bar, an item name and a soul gem that need
     * two lines, more used than the item holds), at an enchanter, a refusal in its box; the item, soul gem and effect
     * pickers with their scroll bars, the effect's description under the pointer and over the last row the keys chose;
     * the effect editor with its six rows and with three. No fault and no text cut on any. The titles fit the plaque in
     * the game's font; the Effects list's line against the original's two panes side by side, in characters */
    {
        static aw_ew_view_t v;static aw_enchwin_t ew;static aw_ew_target_t tg[48];aw_ew_draw_t d;aw_layout_title_t tt;
        static const char *const fx[8]={
            "Fortify Attribute: Intelligence 1 to 100 pts for 120 secs in 50 ft on Target",
            "Fortify Skill: Hand-to-hand 100 pts for 120 secs on Touch",
            "Resist Normal Weapons 100% for 120 secs on Self",
            "Restore Fatigue 1 to 100 pts for 120 secs in 50 ft on Target",
            "Absorb Attribute: Personality 1 to 100 pts for 120 secs in 50 ft on Target",
            "Drain Skill: Medium Armor 100 pts for 120 secs in 50 ft on Target",
            "Fire Damage 1 to 100 pts for 120 secs in 50 ft on Target",
            "Feather 100 pts for 120 secs on Self"};
        static const char *const items[12]={"Exquisite Robe of Unreasonable Length","Common Shirt",
            "Expensive Amulet","Glass Longsword","Daedric Tower Shield","Extravagant Ring","Silver Staff","Ebony Cuirass",
            "Common Pants","Iron Dagger","Exquisite Belt","Imperial Silver Helmet"};
        static const char *const titles[5]={"Enchanting","Select Item","Soul Gems with Souls","Magic Effects","Customize Effect"};
        const aw_ew_target_t *t;int one,two,k,n;
        memset(&d,0,sizeof(d));d.title=ew_title;d.item_icon=ew_item_pic;d.effect_icon=ew_fx_pic;d.describe=ew_describe;
        for(k=0;k<5;k++)assert(AW_LayoutTitle(&tt,308,AW_UIWidth(titles[k]),(int)strlen(titles[k]))==AW_TITLE_GAME_FONT);
        /* nothing chosen yet: the empty slots' hints, no effects */
        memset(&v,0,sizeof(v));v.chance=-1;strcpy(v.cast,"Cast When Used");v.cast_steps=1;
        AW_EnchWinOpen(&ew,&v);ew_screen(&ew,&d,"enchanting: nothing chosen yet");
        /* everything at its longest */
        strcpy(v.name,"A Name Typed To Its Last Letter");
        strcpy(v.item_id,"exquisite_robe_01");strcpy(v.item_name,"Exquisite Robe of the Long Name Over Two Lines");
        strcpy(v.gem_id,"misc_soulgem_grand");strcpy(v.gem_label,"Grand Soul Gem (3): Ascended Sleeper of the Sixth House");
        v.capacity=450;v.used=1460;v.cast_cost=1460;v.charge=400;strcpy(v.cast,"Constant Effect");v.cast_steps=3;
        for(k=0;k<8;k++){v.effect[k].effect=(short)k;v.effect[k].cost=99990+k;strcpy(v.effect[k].name,"Effect");strcpy(v.effect[k].line,fx[k]);}
        v.effects=8;AW_EnchWinRefresh(&ew);
        ew_screen(&ew,&d,"enchanting: eight effects, two-line names");
        AW_EnchWinKey(&ew,K_END,0,0);assert(ew.sel==7 && ew.top==4 && ew.focus==AW_EW_FOCUS_LIST);
        ew_screen(&ew,&d,"enchanting: the list at its end");
        n=AW_EnchWinTargets(&ew,tg,48);
        for(k=0;k<n && strcmp(tg[k].kind,"effect");k++);
        assert(k+2<n && !strcmp(tg[k+2].kind,"effect"));
        AW_EnchWinPointer(&ew,tg[k+2].rect[0]+4,tg[k+2].rect[1]+4);ew_screen(&ew,&d,"enchanting: a row under the pointer");
        assert((t=ew_target(&ew,"button:create")) && !t->on);   /* more used than the item holds: Create refused */
        v.service=1;v.price=123456;v.gold=99;ew_screen(&ew,&d,"enchanting at an enchanter: price and gold");
        assert(ew_target(&ew,"button:buy"));
        AW_EnchWinStatus(&ew,"You cannot put more than eight effects on one item. This line is long on purpose: it needs "
                             "a second and a third line in its box, and every word of it is shown.",5.0);
        ew_screen(&ew,&d,"enchanting: a refusal in its box");
        AW_EnchWinStatus(&ew,"",0);v.service=0;
        /* the item picker: twelve things, the scroll bar, a name in two lines */
        for(k=0;k<12;k++){
            memset(&v.row[k],0,sizeof(v.row[k]));strcpy(v.row[k].id,"item");strcpy(v.row[k].name,items[k]);
            strcpy(v.row[k].text,k%2?"Clothing":"Weapon");sprintf(v.row[k].mid,"%d",120*k);sprintf(v.row[k].right,"%d",k+1);
            v.row[k].effect=-1;
        }
        v.rows=12;AW_EnchWinShow(&ew,AW_EW_ITEMS);assert(ew.shown_count==12);
        ew_screen(&ew,&d,"select item: twelve, a name in two lines");
        AW_EnchWinKey(&ew,K_END,0,0);ew_screen(&ew,&d,"select item: at its end");
        /* the soul gems: a soul's name in two lines */
        for(k=0;k<9;k++){
            memset(&v.row[k],0,sizeof(v.row[k]));strcpy(v.row[k].id,"misc_soulgem_grand");
            sprintf(v.row[k].name,"Grand Soul Gem (%d)",k+1);strcpy(v.row[k].text,k?"Golden Saint":"Ascended Sleeper of the Sixth House");
            strcpy(v.row[k].right,"400");v.row[k].effect=-1;
        }
        v.rows=9;AW_EnchWinShow(&ew,AW_EW_SOULS);ew_screen(&ew,&d,"select soul gem: a soul in two lines");
        /* the known effects: twenty, the description under the pointer, and over the last row the keys chose */
        for(k=0;k<20;k++){
            memset(&v.row[k],0,sizeof(v.row[k]));strcpy(v.row[k].name,k%2?"Fortify Attribute":"Resist Normal Weapons");
            strcpy(v.row[k].text,"Restoration");strcpy(v.row[k].right,"10.00");v.row[k].effect=(short)k;
        }
        v.rows=20;AW_EnchWinShow(&ew,AW_EW_EFFECTS);ew_screen(&ew,&d,"magic effects: twenty, the scroll bar");
        n=AW_EnchWinTargets(&ew,tg,48);
        for(k=0;k<n && strcmp(tg[k].kind,"effect");k++);
        assert(k+2<n);
        AW_EnchWinPointer(&ew,tg[k+2].rect[0]+4,tg[k+2].rect[1]+4);ew_screen(&ew,&d,"magic effects: the description under the pointer");
        ew_box_leaves_whole("Type to filter","magic effects: the third row's box and the hint");
        /* the fifth row: a box under it would reach the hint line, so it stands over the row and the hint stays whole */
        assert(k+4<n && !strcmp(tg[k+4].kind,"effect"));
        AW_EnchWinPointer(&ew,tg[k+4].rect[0]+4,tg[k+4].rect[1]+4);ew_screen(&ew,&d,"magic effects: the fifth row's description");
        ew_box_leaves_whole("Type to filter","magic effects: the fifth row's box and the hint");
        AW_EnchWinPointer(&ew,-1,-1);AW_EnchWinKey(&ew,K_PGDN,0,0);assert(ew.keys && ew.sel-ew.top==7);
        ew_screen(&ew,&d,"magic effects: the description over the last row");
        /* the effect editor: all six rows and Delete (an effect on the item), then a new one on Self with three */
        memset(&v.custom,0,sizeof(v.custom));v.custom.effect=83;v.custom.editing=1;v.custom.cost=99999;
        strcpy(v.custom.name,"Fortify Attribute");strcpy(v.custom.school,"Restoration");v.custom.arg_is_skill=1;
        for(k=0;k<AW_EW_FIELDS;k++){
            v.custom.shown[k]=1;v.custom.low[k]=k==AW_EW_F_AREA?0:1;
            v.custom.high[k]=k==AW_EW_F_AREA?50:k==AW_EW_F_DURATION?120:100;v.custom.value[k]=v.custom.high[k];
        }
        v.custom.steps[AW_EW_F_RANGE]=3;v.custom.steps[AW_EW_F_ARG]=27;
        strcpy(v.custom.text[AW_EW_F_RANGE],"Target");strcpy(v.custom.text[AW_EW_F_ARG],"Hand-to-hand");
        strcpy(v.custom.text[AW_EW_F_MIN],"100 pts");strcpy(v.custom.text[AW_EW_F_MAX],"100 pts");
        strcpy(v.custom.text[AW_EW_F_DURATION],"120 secs");strcpy(v.custom.text[AW_EW_F_AREA],"50 ft");
        AW_EnchWinShow(&ew,AW_EW_CUSTOM);ew_screen(&ew,&d,"customize effect: six rows and Delete");
        assert(ew_target(&ew,"button:delete") && (t=ew_target(&ew,"bar:duration")));
        AW_EnchWinPointer(&ew,t->rect[0]+t->rect[2]/2,t->rect[1]+2);ew_screen(&ew,&d,"customize effect: a bar under the pointer");
        v.custom.editing=0;v.custom.shown[AW_EW_F_ARG]=v.custom.shown[AW_EW_F_DURATION]=v.custom.shown[AW_EW_F_AREA]=0;
        strcpy(v.custom.text[AW_EW_F_RANGE],"Self");AW_EnchWinRefresh(&ew);
        ew_screen(&ew,&d,"customize effect: a new one, three rows");
        assert(!ew_target(&ew,"button:delete") && !ew_target(&ew,"bar:area"));
        AW_EnchWinPaneChars(&one,&two);assert(one==62 && two==31);
        printf("enchanting window: five screens, no fault and no text cut; a line of the Effects list holds %d characters "
               "as one list, %d in the original's two panes side by side ok\n",one,two);
    }
    /* the HUD with ONE focus title (HUD-TEXTS-OVERLAP-67: aw_scene.c AW_SceneDraw draws one) */
    begin();AW_UIObjectName("Sellus Gravius",1);assert(faults("after: one title under the view")==0);
    /* PICKUP-NAME-ONLY-BOX-67: a pick-up says what happened, as the plants' harvest line does (the default); the
     * original's silence is the setting aw_pickup_message 0 */
    assert(pickup_setting && pickup_setting->value==1);
    AW_UIPickupTaken("Bottle",1,3);assert(AW_UISubtitleIs("Picked up Bottle."));
    AW_UIPickupTaken("Bottle",3,3);assert(AW_UISubtitleIs("Picked up 3 Bottle."));
    pickup_setting->value=0;AW_UIPickupTaken("Candle",1,3);assert(AW_UISubtitleIs("Picked up 3 Bottle."));
    pickup_setting->value=1;
    printf("pick-up line: Picked up NAME. / Picked up COUNT NAME.; none with aw_pickup_message 0 ok\n");
    /* DROP-NAME-ONLY-BOX-78: a drop says what was done (before: the item's name alone in the box), the same setting */
    AW_UIDropped("Bargain Restore Health",1,2);assert(AW_UISubtitleIs("Dropped Bargain Restore Health."));
    assert(!AW_UISubtitleIs("Bargain Restore Health"));
    AW_UIDropped("Arrow",4,2);assert(AW_UISubtitleIs("Dropped 4 Arrow."));
    pickup_setting->value=0;AW_UIDropped("Candle",1,2);assert(AW_UISubtitleIs("Dropped 4 Arrow."));
    pickup_setting->value=1;
    printf("drop line: Dropped NAME. / Dropped COUNT NAME.; none with aw_pickup_message 0 ok\n");
    printf("ui layout ok\n");
    return 0;
}
