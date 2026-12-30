/* SPDX-License-Identifier: GPL-2.0-or-later
 * INVENTORY-ITEM-INFO-67: the item information box (aw_iteminfo.h). Its text by kind, the wrap, the size and the layout
 * through the shared helper, the drawing through aw_ui.c, the console font and its own copy of the picture, the keys.
 * No engine state: the window (aw_worldui.c) gathers what the box shows and owns when it opens and closes. */
#include "quakedef.h"
#include "aw_iteminfo.h"
#include "aw_tryalloc.h"

/* ---- the text ---- */
static void add(char *out,int size,int *at,const char *text){
    while(*text && *at<size-1)out[(*at)++]=*text++;
    out[*at]=0;
}
static void add_line(char *out,int size,int *at,const char *text){add(out,size,at,text);add(out,size,at,"\n");}
/* a weight or a quality the original's way: "2", "0.1", "15.25" */
static void number(char *out,int size,float v){
    int n;
    snprintf(out,(size_t)size,"%.2f",v);n=(int)strlen(out);
    while(n>0 && out[n-1]=='0')out[--n]=0;
    if(n>0 && out[n-1]=='.')out[--n]=0;
}
/* the skill a weapon type trains (WPDT 0..11; the original's sSkill words) */
static const char *const weapon_skill[12]={"Short Blade","Long Blade","Long Blade","Blunt Weapon","Blunt Weapon",
    "Blunt Weapon","Spear","Axe","Axe","Marksman","Marksman","Marksman"};
static const char *const enchant_word[5]={"","Cast Once","Cast When Strikes","Cast When Used","Constant Effect"};
static const char *const armour_class[3]={"Light","Medium","Heavy"};
/* gold (gold_001 and the other stacks): its amount is the caption's count and it has no Value line (OpenMW 0.53
 * mwclass/misc.cpp getToolTipInfo) */
static int is_gold(const char *id){
    static const char gold[]="gold_";int i,c;
    for(i=0;gold[i];i++){c=(unsigned char)id[i];if(c>='A' && c<='Z')c+='a'-'A';if(c!=gold[i])return 0;}
    return 1;
}
void AW_ItemInfoCaption(const aw_inventory_item_t *it,int count,char *out,int size){
    const char *name;
    if(!out || size<1)return;
    out[0]=0;
    if(!it)return;
    name=it->name[0]?it->name:it->id;
    if(count>1)snprintf(out,(size_t)size,"%s (%d)",name,count);
    else snprintf(out,(size_t)size,"%s",name);
}
static int compose_lines(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x,char *out,int size,int left[4],int *stolen_at){
    char t[160],w[24];int at=0,type,i;
    static const aw_iteminfo_extra_t none;
    if(stolen_at)*stolen_at=-1;
    if(left)for(i=0;i<4;i++)left[i]=-1;
    if(!out || size<1)return 0;
    out[0]=0;
    if(!it)return 0;
    if(!x)x=&none;
    /* a weapon's type and damage (mwclass/weapon.cpp; arrows and bolts, WPDT 12 and 13, show neither) */
    if(it->category==AW_INV_WEAPON && it->weapon>=1 && it->weapon<=12){
        type=it->weapon-1;
        if(type<=8){
            snprintf(t,sizeof(t),"Type: %s, %s",weapon_skill[type],AW_INV_TWO_HANDED(it->weapon)?"Two Handed":"One Handed");
            add_line(out,size,&at,t);
            snprintf(t,sizeof(t),"Chop: %d - %d",it->damage[0],it->damage[1]);add_line(out,size,&at,t);
            snprintf(t,sizeof(t),"Slash: %d - %d",it->damage[2],it->damage[3]);add_line(out,size,&at,t);
            snprintf(t,sizeof(t),"Thrust: %d - %d",it->damage[4],it->damage[5]);add_line(out,size,&at,t);
        }else{
            int k=type==11?2:1;   /* a thrown weapon is the weapon and the ammunition: twice its damage */
            snprintf(t,sizeof(t),"Type: %s",weapon_skill[type]);add_line(out,size,&at,t);
            snprintf(t,sizeof(t),"Attack: %d - %d",it->damage[0]*k,it->damage[1]*k);add_line(out,size,&at,t);
        }
    }
    /* an armour piece's rating for the player: its armour by the skill of its class / iBaseArmorSkill, its own armour
     * when it weighs nothing, the whole number (mwclass/armor.cpp getSkillAdjustedArmorRating) */
    if(it->category==AW_INV_ARMOUR && it->slots){
        float rating=it->armor;
        if(x->skill_known && it->weight>0 && it->armor_skill_base>0)
            rating=it->armor*(float)x->skill/(float)it->armor_skill_base;
        snprintf(t,sizeof(t),"Armor Rating: %d",(int)rating);add_line(out,size,&at,t);
    }
    /* the condition of what has health: armour, and a weapon but a thrown one and ammunition (weapon.cpp
     * hasItemHealth) */
    if(((it->category==AW_INV_WEAPON && it->weapon>=1 && it->weapon<=11) || it->category==AW_INV_ARMOUR) && it->health>0){
        float now=x->condition_known?x->condition*it->health:it->health;   /* the share of its full health */
        if(now<0)now=0;
        snprintf(t,sizeof(t),"Condition: %d/%d",(int)(now+.5f),(int)(it->health+.5f));add_line(out,size,&at,t);
    }
    if((it->flags&AW_INV_ALCHEMY) && it->alchemy_kind==AW_ALCHEMY_APPARATUS){
        number(w,sizeof(w),it->apparatus_quality);snprintf(t,sizeof(t),"Quality: %s",w);add_line(out,size,&at,t);
    }
    /* LOCKPICK-OPEN-67, REPAIR-WITH-TOOLS-70: a lockpick's, probe's or repair tool's uses left (its condition share of
     * them) and its quality, as the original's tooltip (OpenMW 0.53 mwclass/lockpick.cpp getToolTipInfo: sUses, sQuality) */
    if((it->flags&AW_INV_TOOL) && it->tool_kind!=AW_TOOL_NONE && it->health>0){
        float now=x->condition_known?x->condition*it->health:it->health;
        if(now<0)now=0;
        snprintf(t,sizeof(t),"Uses: %d",(int)(now+.5f));add_line(out,size,&at,t);
        number(w,sizeof(w),it->tool_quality);snprintf(t,sizeof(t),"Quality: %s",w);add_line(out,size,&at,t);
    }
    /* the weight: left out when it weighs nothing, a potion's always shown (ToolTips::getWeightString,
     * mwclass/potion.cpp); an armour piece's with its class */
    if(it->weight!=0 || it->category==AW_INV_POTION){
        number(w,sizeof(w),it->weight);
        if(it->category==AW_INV_ARMOUR && it->slots && it->shield_class>=0 && it->shield_class<=2)
            snprintf(t,sizeof(t),"Weight: %s (%s)",w,armour_class[it->shield_class]);
        else snprintf(t,sizeof(t),"Weight: %s",w);
        add_line(out,size,&at,t);
    }
    /* the value: left out at 0 (ToolTips::getValueString), and gold has none */
    if(it->value!=0 && !is_gold(it->id)){snprintf(t,sizeof(t),"Value: %d",it->value);add_line(out,size,&at,t);}
    /* Only inventory boxes request this property. Keep the offset so a book or effect with the same
     * words never gets the colour. Do not expose an owner's name or change the sorted item name. */
    if(stolen_at && x->stolen>0 && x->count>0){
        *stolen_at=at;
        if(x->count==1)add_line(out,size,&at,"Stolen");
        else{
            snprintf(t,sizeof(t),"Stolen: %d of %d",x->stolen,x->count);
            add_line(out,size,&at,t);
        }
    }
    /* an enchantment: its kind follows the lines (createToolTip), then its effects, left-aligned (createEffectWidgets
     * for an enchantment), then the charge */
    if(it->enchant_kind>AW_ENCH_NONE && it->enchant_kind<=AW_ENCH_CONSTANT){
        add_line(out,size,&at,enchant_word[it->enchant_kind]);
        if(x->magic && *x->magic){
            if(left)left[0]=at;
            add_line(out,size,&at,x->magic);
            if(left)left[1]=at;
        }
        if((it->enchant_kind==AW_ENCH_STRIKES || it->enchant_kind==AW_ENCH_USED) && it->charge_max>0){
            float now=x->charge_known?x->charge:it->charge_max;
            snprintf(t,sizeof(t),"Charge: %d/%d",(int)(now+.5f),(int)(it->charge_max+.5f));add_line(out,size,&at,t);
        }
    }else if(x->magic && *x->magic)add_line(out,size,&at,x->magic);   /* a potion's, an ingredient's effects, centred */
    if(x->body && *x->body){
        const char *p=x->body;
        add_line(out,size,&at,"");
        if(left)left[2]=at;
        for(;*p && at<size-1;p++){   /* a page break is a line break here; carriage returns go */
            if(*p=='\r')continue;
            out[at++]=*p=='\f'?'\n':*p;
        }
        out[at]=0;
        if(left)left[3]=at;
    }
    while(at>0 && out[at-1]=='\n')out[--at]=0;
    return at;
}
int AW_ItemInfoCompose(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x,char *out,int size,int left[4]){
    return compose_lines(it,x,out,size,left,NULL);
}
int AW_ItemInfoText(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x,char *out,int size){
    return AW_ItemInfoCompose(it,x,out,size,NULL);
}

/* ---- the box ---- */
/* the frame's edge and the padding, each side (aw_layout.c) */
#define INSET (aw_layout_metrics.edge+aw_layout_metrics.pad)
/* the room for the lines in the whole area: under the caption, over the button row (aw_layout.c) */
static int room_for_lines(void){return AW_ITEMINFO_H-AW_LayoutBoxHeight(0,AW_ITEMINFO_TITLE_H,1,0);}
/* how the text wraps: lines of CHARS characters; an enchantment's effect lines ([FROM, TO) of the text, the first
 * EFFECTS of them, each beside its icon) in lines of FX_CHARS */
typedef struct {int chars,fx_chars,from,to,effects;} wrap_rule_t;
static void wrap_width(wrap_rule_t *r,int width){
    r->chars=width/AW_ITEMINFO_CHAR;r->fx_chars=(width-AW_ITEMINFO_FX_TEXT)/AW_ITEMINFO_CHAR;
}
static int mark_height(int mark){return mark>=1 && mark<=AW_ITEMINFO_EFFECTS?AW_ITEMINFO_FX_ROW:AW_ITEMINFO_ROW;}
/* the wrapped lines of the text by rule R, broken at the last space (a longer word is cut), empty lines kept; into
 * LINE, LEN and MARK (aw_iteminfo_t mark) when not NULL; their height in pixels into HEIGHT; their count */
static int wrap(const char *t,const wrap_rule_t *r,int *line,unsigned char *len,unsigned char *mark,int *height){
    int at=0,n=0,size=(int)strlen(t),effect=-1,h=0;
    while(at<size && n<AW_ITEMINFO_LINES_MAX){
        int end=at,brk=-1,next,wrapped,chars=r->chars,first=at==0 || t[at-1]=='\n';unsigned char m=0;
        if(r->effects && at>=r->from && at<r->to){   /* an effect's line: its icon beside its first row */
            if(first)effect++;
            if(effect<r->effects){chars=r->fx_chars;m=first?(unsigned char)(1+effect):AW_ITEMINFO_FX_MORE;}
        }
        if(chars<8)chars=8;
        if(chars>255)chars=255;
        while(end<size && t[end]!='\n' && end-at<chars){if(t[end]==' ')brk=end;end++;}
        wrapped=end<size && t[end]!='\n';
        if(end<size && (t[end]=='\n' || t[end]==' '))next=end+1;
        else if(wrapped && brk>at){end=brk;next=brk+1;}
        else next=end;
        if(line){line[n]=at;len[n]=(unsigned char)(end-at);mark[n]=m;}
        h+=mark_height(m);
        n++;
        at=next;
        if(wrapped)while(at<size && t[at]==' ')at++;
    }
    if(height)*height=h;
    return n;
}
/* the widest line of the text in pixels, an effect's with its icon */
static int widest(const char *t,const wrap_rule_t *r){
    int at,start=0,effect=-1,most=0,w;
    for(at=0;;at++){
        if(t[at] && t[at]!='\n')continue;
        w=(at-start)*AW_ITEMINFO_CHAR;
        if(r->effects && start>=r->from && start<r->to && ++effect<r->effects)w+=AW_ITEMINFO_FX_TEXT;
        if(w>most)most=w;
        if(!t[at])break;
        start=at+1;
    }
    return most;
}
int AW_ItemInfoRowHeight(const aw_iteminfo_t *b,int k){
    return b && b->mark && k>=0 && k<b->lines?mark_height(b->mark[k]):AW_ITEMINFO_ROW;
}
/* how many lines from TOP fit in H pixels (at least one when a line is left) */
static int fit(const aw_iteminfo_t *b,int top,int h){
    int n=0,used=0,k,r;
    for(k=top<0?0:top;k<b->lines;k++){r=AW_ItemInfoRowHeight(b,k);if(n && used+r>h)break;used+=r;n++;}
    return n;
}
/* the lowest first line that still fills H pixels to the last line */
static int max_top(const aw_iteminfo_t *b,int h){
    int k=b->lines,used=0,r;
    while(k>0){r=AW_ItemInfoRowHeight(b,k-1);if(used+r>h)break;used+=r;k--;}
    return k==b->lines && k>0?k-1:k;
}
/* the buttons' labels, their widths in the game's font (W) and in the console glyphs (SMALL, NULL: not wanted) */
static int box_buttons(const aw_iteminfo_t *b,const char *labels[2],int w[2],int small[2]){
    int n=0;
    if(b->tip)return 0;   /* the tip has none: it goes when the pointer leaves the row */
    labels[n]="OK";w[n++]=AW_UIWidth("OK");
    if(b->action[0]){labels[n]=b->action;w[n]=AW_UIWidth(b->action);n++;}
    if(small){int i;for(i=0;i<n;i++)small[i]=(int)strlen(labels[i])*AW_ITEMINFO_CHAR-1;}
    return n;
}
/* the button row's width as the helper sizes its buttons (aw_layout.c AW_LayoutBox) */
static int row_width(const int *w,int n){
    int i,total=0,k;
    for(i=0;i<n;i++){
        k=w[i]+2*aw_layout_metrics.button_pad;
        total+=k<aw_layout_metrics.button_min?aw_layout_metrics.button_min:k;
    }
    return total+(n>1?(n-1)*aw_layout_metrics.button_gap:0);
}
/* a line that starts at START is left-aligned (an enchantment's effects, the written text), else centred */
static int left_aligned(const aw_iteminfo_t *b,int start){
    return (start>=b->left[0] && start<b->left[1]) || (start>=b->left[2] && start<b->left[3]);
}
/* UI-TEXT-FIT-ALL-BOXES-73: the button row as the helper lays it out; a row the widest box cannot hold in the game's
 * font is laid out from the console glyphs' widths (l->small) and drawn so (AW_UIButtonSmall), never cut */
void AW_ItemInfoLayout(const aw_iteminfo_t *b,aw_layout_t *l,int text[4],int *visible){
    const char *labels[2];int w[2],sw[2],n=box_buttons(b,labels,w,sw),side=b->square?b->square+AW_ITEMINFO_SQUARE_GAP:0;
    if(b->box[2]>0)AW_LayoutBoxFit(l,b->box[0],b->box[1],b->box[2],b->box[3],b->title_h,n,w,sw,0);
    else AW_LayoutBoxFit(l,AW_ITEMINFO_X,AW_ITEMINFO_Y,AW_ITEMINFO_W,AW_ITEMINFO_H,
                         b->title_h>0?b->title_h:AW_ITEMINFO_TITLE_H,n,w,sw,0);
    /* the lines left of the picture's square, the scroll bar (when they scroll) between them */
    text[0]=l->content[0];text[1]=l->content[1];text[3]=l->content[3];
    text[2]=l->content[2]-side-(b->scroll?AW_ITEMINFO_BAR:0);
    if(text[2]<0)text[2]=0;
    if(visible)*visible=fit(b,b->top,text[3]);
}
void AW_ItemInfoSquare(const aw_iteminfo_t *b,const aw_layout_t *l,int square[4]){
    square[0]=square[1]=square[2]=square[3]=0;
    if(!b || !b->square)return;
    square[0]=l->content[0]+l->content[2]-b->square;square[1]=l->content[1];square[2]=square[3]=b->square;
}
/* the enchantment's effect icons, copied (an effect line past them, or icons with no effect lines: none) */
static void copy_icons(aw_iteminfo_t *b,const aw_iteminfo_extra_t *x){
    int i;
    if(!x || x->effects<=0 || b->left[0]<0)return;
    b->effects=x->effects<AW_ITEMINFO_EFFECTS?x->effects:AW_ITEMINFO_EFFECTS;
    if(x->effect_icon && x->effect_ok)for(i=0;i<b->effects;i++)if(x->effect_ok[i]){
        b->effect_ok[i]=1;memcpy(b->effect_icon[i],x->effect_icon+i*AW_ITEMINFO_FX_PIXELS,AW_ITEMINFO_FX_PIXELS);
    }
}
aw_iteminfo_t *AW_ItemInfoOpen(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x,const char *action){
    aw_iteminfo_t *b;const char *labels[2];wrap_rule_t r;
    int size=2048,n,w[2],most,inner,lines,content,width,height,room,side;
    if(!it)return NULL;
    if(x && x->magic)size+=(int)strlen(x->magic);
    if(x && x->body)size+=(int)strlen(x->body);
    if(size>AW_ITEMINFO_TEXT_MAX)size=AW_ITEMINFO_TEXT_MAX;
    if(!(b=(aw_iteminfo_t *)AW_TryCalloc(1,sizeof(*b))))return NULL;
    if(!(b->text=(char *)AW_TryMalloc((unsigned long)size))){free(b);return NULL;}
    compose_lines(it,x,b->text,size,b->left,&b->stolen_at);
    AW_ItemInfoCaption(it,x?x->count:1,b->title,sizeof(b->title));
    snprintf(b->action,sizeof(b->action),"%s",action?action:"");
    room=room_for_lines();
    /* the picture, copied, and its square: the largest multiple of the original's icon size the area holds beside the
     * lines (ITEM-INFO-PICTURE-ENCHANT-ICONS-72: three times the 32 x 32 icon) */
    if(x && x->picture && x->picture_w>0 && x->picture_h>0 && x->picture_w<=AW_ITEMINFO_PICTURE &&
       x->picture_h<=AW_ITEMINFO_PICTURE){
        b->picture_w=x->picture_w;b->picture_h=x->picture_h;
        memcpy(b->picture,x->picture,(size_t)(b->picture_w*b->picture_h));
        b->square=room/AW_ITEMINFO_PICTURE*AW_ITEMINFO_PICTURE;
    }
    copy_icons(b,x);
    AW_UISmallBegin();b->title_w=AW_UIWidth(b->title);AW_UISmallEnd();
    b->title_h=AW_ITEMINFO_TITLE_H;
    /* the size, as the original's tooltip: as wide as its widest part (the caption, a line and the picture's square,
     * here also the button row), as high as its lines or its square, within the area; lines past the area scroll */
    most=AW_ITEMINFO_W-2*INSET;
    side=b->square?b->square+AW_ITEMINFO_SQUARE_GAP:0;
    n=box_buttons(b,labels,w,NULL);
    r.from=b->left[0];r.to=b->left[1];r.effects=b->effects;
    inner=widest(b->text,&r)+side;
    if(b->title_w>inner)inner=b->title_w;
    if(row_width(w,n)>inner)inner=row_width(w,n);
    if(inner>most)inner=most;
    wrap_width(&r,inner-side);
    lines=wrap(b->text,&r,NULL,NULL,NULL,&height);
    if(height>room){   /* the scroll bar beside the lines */
        b->scroll=1;
        inner+=AW_ITEMINFO_BAR;
        if(inner>most)inner=most;
        wrap_width(&r,inner-side-AW_ITEMINFO_BAR);
        lines=wrap(b->text,&r,NULL,NULL,NULL,&height);
    }
    b->chars=r.chars;
    b->line=(int *)AW_TryMalloc((unsigned long)(lines?lines:1)*sizeof(int));
    b->len=(unsigned char *)AW_TryMalloc((unsigned long)(lines?lines:1));
    b->mark=(unsigned char *)AW_TryMalloc((unsigned long)(lines?lines:1));
    if(!b->line || !b->len || !b->mark){AW_ItemInfoClose(b);return NULL;}
    b->lines=wrap(b->text,&r,b->line,b->len,b->mark,&height);
    content=height<room?height:room;
    if(content<b->square)content=b->square;
    width=inner+2*INSET;height=AW_LayoutBoxHeight(content,b->title_h,1,0);
    b->box[0]=AW_ITEMINFO_X+(AW_ITEMINFO_W-width)/2;b->box[1]=AW_ITEMINFO_Y+(AW_ITEMINFO_H-height)/2;
    b->box[2]=width;b->box[3]=height;
    return b;
}
void AW_ItemInfoClose(aw_iteminfo_t *b){
    if(!b)return;
    free(b->text);free(b->line);free(b->len);free(b->mark);free(b);
}
/* INVENTORY-HOVER-NO-ITEM-INFO-73: the tip (aw_iteminfo.h THE TIP). The same text as the box but the written text, the
 * same wrap and effect icons; its width the widest line or the caption, at most AW_ITEMINFO_TIP_W; all its lines but
 * those past the screen's height (counted in CUT) */
aw_iteminfo_t *AW_ItemTipOpen(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x){
    aw_iteminfo_t *b;aw_iteminfo_extra_t t;wrap_rule_t r;int size=AW_ITEMINFO_TIP_TEXT,inner,lines,height,room,used,k,h;
    if(!it)return NULL;
    if(x)t=*x;else memset(&t,0,sizeof(t));
    t.body=NULL;t.picture=NULL;   /* the original's item tooltip: no written text, no picture */
    if(t.magic)size+=(int)strlen(t.magic);
    if(!(b=(aw_iteminfo_t *)AW_TryCalloc(1,sizeof(*b))))return NULL;
    b->tip=1;
    if(!(b->text=(char *)AW_TryMalloc((unsigned long)size))){free(b);return NULL;}
    compose_lines(it,&t,b->text,size,b->left,&b->stolen_at);
    AW_ItemInfoCaption(it,t.count,b->title,sizeof(b->title));
    copy_icons(b,&t);
    AW_UISmallBegin();b->title_w=AW_UIWidth(b->title);AW_UISmallEnd();
    b->title_h=AW_ITEMINFO_TITLE_H;
    r.from=b->left[0];r.to=b->left[1];r.effects=b->effects;
    inner=widest(b->text,&r);
    if(b->title_w>inner)inner=b->title_w;
    if(inner>AW_ITEMINFO_TIP_W-2*INSET)inner=AW_ITEMINFO_TIP_W-2*INSET;
    wrap_width(&r,inner);
    lines=wrap(b->text,&r,NULL,NULL,NULL,&height);
    b->chars=r.chars;
    b->line=(int *)AW_TryMalloc((unsigned long)(lines?lines:1)*sizeof(int));
    b->len=(unsigned char *)AW_TryMalloc((unsigned long)(lines?lines:1));
    b->mark=(unsigned char *)AW_TryMalloc((unsigned long)(lines?lines:1));
    if(!b->line || !b->len || !b->mark){AW_ItemInfoClose(b);return NULL;}
    b->lines=wrap(b->text,&r,b->line,b->len,b->mark,&height);
    /* no scroll bar: the lines the screen's height holds under the caption, the rest left out and counted */
    room=AW_ITEMINFO_SCREEN_H-AW_LayoutBoxHeight(0,b->title_h,0,0);
    for(k=0,used=0;k<b->lines;k++){h=AW_ItemInfoRowHeight(b,k);if(used+h>room)break;used+=h;}
    b->cut=b->lines-k;b->lines=k;
    b->box[2]=inner+2*INSET;b->box[3]=AW_LayoutBoxHeight(used,b->title_h,0,0);
    return b;
}
void AW_ItemTipPlace(aw_iteminfo_t *b,int mouse_x,int mouse_y){
    int w,h,x,y;
    if(!b)return;
    w=b->box[2];h=b->box[3];
    x=mouse_x-mouse_x*w/AW_ITEMINFO_SCREEN_W;y=mouse_y+AW_ITEMINFO_CURSOR;
    if(x+w>AW_ITEMINFO_SCREEN_W)x=AW_ITEMINFO_SCREEN_W-w;
    if(y+h>AW_ITEMINFO_SCREEN_H)y=mouse_y-h-AW_ITEMINFO_TIP_ABOVE;
    if(x<0)x=0;
    if(y<0)y=0;
    b->box[0]=x;b->box[1]=y;
}
/* the picture in its square SQ: centred at the largest whole scale the square holds, every pixel repeated (the
 * original's 32 x 32 icon three times, a 16 x 16 one six), the rest of the square black; recorded for the layout check */
static void draw_picture(const aw_iteminfo_t *b,const int sq[4]){
    int x=sq[0],y=sq[1],s=sq[2],k,ox,oy,yy,xx,ky,kx;
    k=s/b->picture_w<s/b->picture_h?s/b->picture_w:s/b->picture_h;
    if(k<1)return;
    ox=(s-b->picture_w*k)/2;oy=(s-b->picture_h*k)/2;
    AW_LayoutRecord(AW_LAYOUT_PICTURE,x,y,s,s,"picture");
    if(!vid.buffer || x<0 || y<0 || x+s>(int)vid.width || y+s>(int)vid.height)return;
    if(ox || oy)AW_UIFill(x,y,s,s,AW_UIColor(0,0,0));
    for(yy=0;yy<b->picture_h;yy++)for(ky=0;ky<k;ky++){
        unsigned char *dst=vid.buffer+(y+oy+yy*k+ky)*vid.rowbytes+x+ox;
        const unsigned char *src=b->picture+yy*b->picture_w;
        for(xx=0;xx<b->picture_w;xx++)for(kx=0;kx<k;kx++)*dst++=src[xx];
    }
}
/* effect I's icon at X Y, as the character windows' lists draw it (aw_spelllist.c draw_list): the 12 x 12 picture, or
 * an empty framed place when this build has none; recorded for the layout check */
static void draw_effect_icon(const aw_iteminfo_t *b,int i,int x,int y,int frame){
    int s=AW_ITEMINFO_FX_ICON,yy;
    AW_LayoutRecord(AW_LAYOUT_PICTURE,x,y,s,s,"effect icon");
    if(!vid.buffer || x<0 || y<0 || x+s>(int)vid.width || y+s>(int)vid.height)return;
    if(b->effect_ok[i]){
        for(yy=0;yy<s;yy++)memcpy(vid.buffer+(y+yy)*vid.rowbytes+x,b->effect_icon[i]+yy*s,(size_t)s);
        return;
    }
    AW_UIFill(x,y,s,s,frame);AW_UIFill(x+1,y+1,s-2,s-2,AW_UIColor(0,0,0));
}
void AW_ItemInfoDraw(const aw_iteminfo_t *b,int mouse_x,int mouse_y){
    aw_layout_t l;const char *labels[2];int t[4],sq[4],visible,i,w[2],n,y,gold=AW_UIColor(223,199,144),hit;char row[256];
    if(!b)return;
    AW_ItemInfoLayout(b,&l,t,&visible);
    n=box_buttons(b,labels,w,NULL);
    AW_UIBox(l.box[0],l.box[1],l.box[2],l.box[3]);
    AW_UISmallBegin();AW_UITextBox(l.title[0],l.title[1],l.title[2],l.title[3],b->title,gold);AW_UISmallEnd();
    AW_ItemInfoSquare(b,&l,sq);
    if(sq[2])draw_picture(b,sq);
    for(i=0,y=t[1];i<visible && b->top+i<b->lines;i++){
        int k=b->top+i,m=b->len[k],mark=b->mark[k],h=AW_ItemInfoRowHeight(b,k),x;
        if(mark>=1 && mark<=b->effects)draw_effect_icon(b,mark-1,t[0],y,AW_UIColor(150,135,104));
        if(m){
            memcpy(row,b->text+b->line[k],(size_t)m);row[m]=0;
            /* centred as the original's lines (HCenter); an effect's text right of its icon, as the character windows'
             * lists; the effects of an enchantment without icons and the written text at the left */
            if(mark)x=t[0]+AW_ITEMINFO_FX_TEXT;
            else x=left_aligned(b,b->line[k])?t[0]:t[0]+(t[2]-m*AW_ITEMINFO_CHAR+1)/2;
            AW_SmallStringColor(x,y+(h==AW_ITEMINFO_FX_ROW?4:1),m*AW_ITEMINFO_CHAR,row,
                                b->line[k]==b->stolen_at?AW_UIColor(214,112,102):gold);
        }
        y+=h;
    }
    if(b->scroll)AW_UIScrollbar(t[0]+t[2]+2,t[1],t[3],b->lines,visible,b->top);
    hit=AW_LayoutButtonAt(&l,mouse_x,mouse_y);
    for(i=0;i<n;i++){
        if(l.small)AW_UIButtonSmall(l.button[i][0],l.button[i][1],l.button[i][2],l.button[i][3],labels[i],hit==i,gold);
        else AW_UIButton(l.button[i][0],l.button[i][1],l.button[i][2],l.button[i][3],labels[i],hit==i,gold);
    }
}
int AW_ItemInfoKey(aw_iteminfo_t *b,int key,int mouse_x,int mouse_y,int use_key,int info_key){
    aw_layout_t l;int t[4],visible,top,hit,most;
    if(!b)return AW_ITEMINFO_CLOSE;
    AW_ItemInfoLayout(b,&l,t,&visible);
    top=b->top;most=max_top(b,t[3]);
    if(key==K_MOUSE1){
        hit=AW_LayoutButtonAt(&l,mouse_x,mouse_y);
        if(hit==0)return AW_ITEMINFO_CLOSE;
        if(hit==1)return AW_ITEMINFO_ACTION;
        if(b->scroll){
            int s=AW_UIScrollHit(mouse_x,mouse_y,t[0]+t[2]+2,t[1],t[3],b->lines,visible,b->top);
            if(s>=0){
                b->top=s>most?most:s;
                if(mouse_y>=t[1]+10 && mouse_y<t[1]+t[3]-10)b->drag=1;   /* the rail holds it; the arrows step */
            }
        }
        return AW_ITEMINFO_KEEP;
    }
    /* ITEM-VIEW-ENTER-UNEQUIPS-67 (decided for the project 2026-11-20): Enter is the box's OK, it only closes it and
     * never acts on the item (the window's use key is E and Enter; since the box came, 4307f71f6 v0.0.67-dev3, Enter
     * unequipped the item being looked at). The other use key (E) and the action button still do the item's action. */
    if(key==K_ESCAPE || key==K_ENTER || info_key)return AW_ITEMINFO_CLOSE;
    if(use_key)return b->action[0]?AW_ITEMINFO_ACTION:AW_ITEMINFO_CLOSE;
    if(key==K_UPARROW)top--;
    else if(key==K_DOWNARROW)top++;
    else if(key==K_PGUP)top-=visible>1?visible-1:1;
    else if(key==K_PGDN)top+=visible>1?visible-1:1;
    else if(key==K_HOME)top=0;
    else if(key==K_END)top=most;
    else if(key==K_MWHEELUP)top-=3;
    else if(key==K_MWHEELDOWN)top+=3;
    if(top>most)top=most;
    if(top<0)top=0;
    b->top=top;
    return AW_ITEMINFO_KEEP;
}
void AW_ItemInfoDrag(aw_iteminfo_t *b,int mouse_y){
    aw_layout_t l;int t[4],visible,s,y,most;
    if(!b || !b->drag)return;
    AW_ItemInfoLayout(b,&l,t,&visible);
    y=mouse_y<t[1]+10?t[1]+10:mouse_y>t[1]+t[3]-11?t[1]+t[3]-11:mouse_y;
    s=AW_UIScrollHit(t[0]+t[2]+4,y,t[0]+t[2]+2,t[1],t[3],b->lines,visible,b->top);
    most=max_top(b,t[3]);
    if(s>=0)b->top=s>most?most:s;
}
