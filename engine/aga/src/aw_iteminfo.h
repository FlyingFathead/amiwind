/* SPDX-License-Identifier: GPL-2.0-or-later
 * INVENTORY-ITEM-INFO-67: the item information box over the inventory window. The maintainer's design (18 November
 * 2026): an information key (P here: I closes the inventory) opens an overlaid box with the selected item's properties
 * and its written description, a vertical scroll bar when it does not fit, and a button row: OK (back to the
 * inventory) and the item's action (Equip, Unequip, Use, Read). It shows the item as the original's tooltip does (rules
 * from OpenMW 0.53 apps/openmw/mwgui/tooltips.cpp createToolTip and apps/openmw/mwclass/<kind>.cpp getToolTipInfo,
 * written independently; v0.0.72: before, a fixed box with the name, left-aligned lines and no picture), with the
 * maintainer's own design where it differs (ITEM-INFO-PICTURE-ENCHANT-ICONS-72, 4 December 2026: the picture as large as
 * the box allows in a square on its right side, the effects with their icons as the character windows list them):
 *   the caption  the item's name, followed by " (N)" when N are carried, centred over the box
 *   the picture  a square on the right of the lines, under the caption: the item's picture (the original's 32 x 32 icon;
 *               an item with only the inventory's 16 x 16 picture shows that) at the largest whole scale the square
 *               holds, every pixel repeated (its own palette); the square is the largest multiple of the icon's size
 *               that the area holds between the caption and the button row (96 x 96: three times the icon); the lines
 *               keep to its left, their scroll bar beside them
 *   the lines    centred, in this order by kind:
 *   weapon      Type: <skill>[, One Handed | Two Handed]; Chop, Slash, Thrust (melee) or Attack (a bow, a crossbow;
 *               a thrown weapon twice its damage); Condition: now/full (not a thrown weapon's, nor ammunition's: they
 *               have none); arrows and bolts no type and no damage
 *   armour      Armor Rating (the player's: its armour by the skill of its class / iBaseArmorSkill, its own armour when
 *               it weighs nothing); Condition: now/full; Weight: w (Light | Medium | Heavy)
 *   apparatus   Quality
 *   lockpick, probe, repair tool   Uses, Quality
 *   every kind  Weight (left out when it weighs nothing, but a potion's always shown), Value (left out at 0, and for
 *               gold, whose amount is the caption's count)
 *   enchanted   the enchantment's kind (Cast Once, Cast When Strikes, Cast When Used, Constant Effect), then one line
 *               per effect, these left-aligned, each with its effect's icon at its left as the race and birthsign
 *               windows list a spell's effects (aw_spelllist.c: the same 12 x 12 icons of gfx/effects.awe, a 13-pixel
 *               row, the text 14 pixels right of the icon's edge; a longer line wraps under its text), then
 *               Charge: now/full (When Strikes, When Used)
 *   potion      its effects, centred (by the Alchemy skill: an effect the player cannot know yet shows "?")
 *   ingredient  its effects (the same rule)
 *   book, scroll  its text (books.awb), after an empty line, left-aligned (the original's tooltip has none: the
 *               maintainer's design asks for the item's written description)
 * The words are the original's English game settings (sType, sChop, sSlash, sThrust, sAttack, sCondition,
 * sArmorRating, sWeight, sValue, sQuality, sUses, sCharges, sItemCastOnce ... and the skills' names).
 * The box is sized to what it shows, as the original's tooltip is, within AW_ITEMINFO_X/Y/W/H and centred there, and
 * laid out by the shared layout helper (aw_layout.c: the frame, the caption as its title row, the content, the centred
 * button row its bottom margin above the frame's inner edge); it is drawn through aw_ui.c (the frame, the name in the
 * small font, the buttons, the scroll bar), the console font (the lines, 4 pixels a character, 8 a row) and its own
 * copies of the pictures, so the layout check measures all of it (tests/aga_ui_layout_test.c). Budget: nothing
 * resident; while open, the box (its picture, at most 32 x 32 = 1,024 bytes, and the effects' icons, at most 8 x 144
 * bytes, in it: about 2.4 KB), the text (its properties and a book's text, at most AW_ITEMINFO_TEXT_MAX bytes) and 6
 * bytes a wrapped line, all freed on close; one read of books.awb when a book's box opens, one picture read (a carried
 * item's from the area load's cache) and one open of gfx/effects.awe for an enchanted item's icons; per frame only the
 * lines in view, their icons and the one picture are drawn.
 * THE TIP (INVENTORY-HOVER-NO-ITEM-INFO-73, INVENTORY-ITEM-INFO-STYLE2-66): the same box in the form of the original's
 * tooltip, shown while the pointer rests on an inventory row (aw_worldui.c, inventory style 2): the caption and the
 * same lines with the effects' icons, no picture and no written text (OpenMW 0.53 mwgui/tooltips.cpp 194-201: an
 * item list's tooltip is getToolTipViaPtr(count, false), without its image; mwclass/book.cpp: no text), no buttons,
 * no scroll bar: lines past the screen's height are left out and counted. As wide as its widest line or caption, at
 * most AW_ITEMINFO_TIP_W; placed at the pointer as OpenMW's ToolTips::position (tooltips.cpp 322-337): under the
 * pointer by the pointer's height, moved left by the pointer's share of the screen width times its own width, held
 * inside the screen's right edge, and above the pointer when it would leave the bottom. Budget: nothing resident; while
 * shown, the box as above (its picture's 1,024 bytes unused) and the text (512 bytes and the effect lines), freed when
 * the pointer leaves the row. */
#ifndef AW_ITEMINFO_HEADER
#define AW_ITEMINFO_HEADER
#include "aw_inventory.h"
#include "aw_layout.h"

#define AW_ITEMINFO_TEXT_MAX 49152   /* the properties and a book's text (tools/prepare_books.py: 40000 bytes at most) */
#define AW_ITEMINFO_LINES_MAX 2048   /* a 40,000-byte book wraps to under 1,000 lines of 60 characters */
#define AW_ITEMINFO_ROW 8            /* a console-font line: 5 rows of glyph and 3 clear */
#define AW_ITEMINFO_CHAR 4           /* its advance */
#define AW_ITEMINFO_BAR 12           /* the scroll bar (10) and its gap, taken from the text's width when it shows */
/* where the box stands on the 320 x 200 screen, over the inventory window */
#define AW_ITEMINFO_X 26
#define AW_ITEMINFO_Y 10
#define AW_ITEMINFO_W 268
#define AW_ITEMINFO_H 180
#define AW_ITEMINFO_TITLE_H 12       /* the caption's row: the name in the small font */
#define AW_ITEMINFO_PICTURE 32       /* the picture read: the original's icon size (OpenMW ToolTipInfo imageSize) at most;
                                        the square is the largest multiple of it the area holds */
#define AW_ITEMINFO_SQUARE_GAP 4     /* between the lines (or their scroll bar) and the picture's square */
#define AW_ITEMINFO_EFFECTS 8        /* an enchantment's effects at most (the records hold 8) */
#define AW_ITEMINFO_FX_ICON 12       /* an effect's icon: the spell lists' (aw_spelllist.c; aw_fxrow.h AW_FX_HUD_ICON) */
#define AW_ITEMINFO_FX_PIXELS (AW_ITEMINFO_FX_ICON*AW_ITEMINFO_FX_ICON)
#define AW_ITEMINFO_FX_ROW 13        /* an effect's first row: the icon and a pixel (aw_spelllist.h AW_SL_EFFECT_H) */
#define AW_ITEMINFO_FX_TEXT 14       /* its text this far right of the icon's left edge (aw_spelllist.h AW_SL_ICON_W) */
#define AW_ITEMINFO_FX_MORE 255      /* a wrapped line's mark: a further row of an effect's line, under its text */
/* THE TIP: the screen it stands on, its widest (ours: 46 console letters a line; OpenMW's 300 pixels at its own
 * resolution, tooltips.cpp 363), and the pointer's height it stands under (gfx/cursor.awc and the original's pointer
 * read at 16 x 16, tools/prepare_ui.py CURSOR; OpenMW's 32 for its 32-pixel pointer, and 8 above it, both halved) */
#define AW_ITEMINFO_SCREEN_W 320
#define AW_ITEMINFO_SCREEN_H 200
#define AW_ITEMINFO_TIP_W 200
#define AW_ITEMINFO_TIP_TEXT 512     /* the tip's properties; the effect lines are added to it */
#define AW_ITEMINFO_CURSOR 16
#define AW_ITEMINFO_TIP_ABOVE 4

/* What the box shows beyond the item's catalogue row, gathered by the window when it opens (aw_worldui.c) */
typedef struct {
    int condition_known;float condition;    /* the carried copy's condition now, a share (0..1) of its full health */
    int charge_known;float charge;          /* its enchantment's charge now */
    const char *magic;                      /* its enchantment's, a potion's or an ingredient's effect lines, '\n' between */
    const char *body;                       /* its written text (a book's, a scroll's), NULL for none */
    int count;                              /* how many the player carries (the caption's " (N)" above 1) */
    int skill_known,skill;                  /* an armour piece: the player's skill of its class now */
    const unsigned char *picture;int picture_w,picture_h;   /* its picture (palette indices), NULL for none */
    int effects;                            /* an enchantment: how many of MAGIC's lines have an effect icon (the first
                                               ones, one per line; at most AW_ITEMINFO_EFFECTS), 0 none */
    const unsigned char *effect_icon;       /* their icons, AW_ITEMINFO_FX_PIXELS bytes each (NULL: none read) */
    const unsigned char *effect_ok;         /* 1 for each icon read (a 0: the empty framed place the lists draw) */
    int stolen;                  /* carried units marked stolen, zero hides the hint */
} aw_iteminfo_extra_t;

/* The box's text: the properties, one per line, then the enchantment, the effects and the written text, as above.
 * Pure. Its length (cut at SIZE). AW_ItemInfoCompose also gives the left-aligned stretches of it in LEFT (NULL: not
 * wanted): [0, 1) the enchantment's effect lines, [2, 3) the written text, each -1 -1 when there is none. */
int AW_ItemInfoText(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x,char *out,int size);
int AW_ItemInfoCompose(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x,char *out,int size,int left[4]);
/* The caption: the name, then " (N)" when COUNT is above 1 (OpenMW ToolTips::getCountString) */
void AW_ItemInfoCaption(const aw_inventory_item_t *it,int count,char *out,int size);

typedef struct {
    /* the caption; the action button's words (empty: OK alone), up to 31 characters: "Use to repair items" and
     * "Equip to pick locks" whole (GEAR-DURABILITY-REPAIR-PLAY-73; 15 cut them to "Use to repair i") */
    char title[112],action[32];
    char *text;                  /* the box's text (heap) */
    int *line;unsigned char *len;int lines;   /* each wrapped line's start and length (heap) */
    unsigned char *mark;         /* each wrapped line: 0 a line, 1 + i the first row of effect i's line (its icon
                                    beside it, AW_ITEMINFO_FX_ROW high), AW_ITEMINFO_FX_MORE a further row of one (heap) */
    int chars;                   /* the characters a line holds */
    int top;                     /* the first line in view */
    int drag;                    /* the scroll bar held */
    int scroll;                  /* 1 when the lines need more room than the box: the scroll bar beside them */
    int box[4];                  /* the frame, sized to what it shows (w 0: the whole area, a fixed box) */
    int title_h,title_w;         /* the caption's row height and the name's width in the small font */
    int left[4];                 /* the text's left-aligned stretches (AW_ItemInfoCompose) */
    int picture_w,picture_h;     /* the picture, 0 0 for none */
    int square;                  /* the picture's square's side, 0 for none */
    unsigned char picture[AW_ITEMINFO_PICTURE*AW_ITEMINFO_PICTURE];
    int effects;                 /* the effect icons' count */
    unsigned char effect_ok[AW_ITEMINFO_EFFECTS];
    unsigned char effect_icon[AW_ITEMINFO_EFFECTS][AW_ITEMINFO_FX_PIXELS];
    int tip;                     /* 1: the tip (AW_ItemTipOpen): no picture, no buttons, no scroll bar, at the pointer */
    int cut;                     /* the tip's wrapped lines left out: they did not fit the screen's height */
    int stolen_at;               /* offset of the generated hint in text, -1 when absent */
} aw_iteminfo_t;
enum {AW_ITEMINFO_KEEP,AW_ITEMINFO_CLOSE,AW_ITEMINFO_ACTION};
/* Open the box for IT (X its extras, NULL none; ACTION the action button's word, NULL or "" for OK alone): the text
 * composed and wrapped; NULL when there is no memory (nothing kept). */
aw_iteminfo_t *AW_ItemInfoOpen(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x,const char *action);
void AW_ItemInfoClose(aw_iteminfo_t *b);
/* The box's layout (aw_layout.c), its text area TEXT (x, y, w, h: left of the picture's square and of the scroll bar)
 * and how many lines it shows from the first in view */
void AW_ItemInfoLayout(const aw_iteminfo_t *b,aw_layout_t *l,int text[4],int *visible);
/* The picture's square in layout L (x, y, w, h; w 0 when there is none): right in the content, at its top */
void AW_ItemInfoSquare(const aw_iteminfo_t *b,const aw_layout_t *l,int square[4]);
/* The height of wrapped line K: an effect's first row AW_ITEMINFO_FX_ROW, any other AW_ITEMINFO_ROW */
int AW_ItemInfoRowHeight(const aw_iteminfo_t *b,int k);
/* Draw it; the pointer at MOUSE_X MOUSE_Y lights the button under it */
void AW_ItemInfoDraw(const aw_iteminfo_t *b,int mouse_x,int mouse_y);
/* A key or a click (the pointer at MOUSE_X MOUSE_Y); USE_KEY 1 when the key is one of the window's use keys, INFO_KEY
 * when it is the information key. Up/Down, Page Up/Down, Home/End and the wheel scroll; the use keys or the action
 * button act (AW_ITEMINFO_ACTION); Esc, the information key or OK close (AW_ITEMINFO_CLOSE; Esc and I are the
 * window's to send); a click on the scroll bar scrolls and holds it. */
int AW_ItemInfoKey(aw_iteminfo_t *b,int key,int mouse_x,int mouse_y,int use_key,int info_key);
/* The pointer moved to MOUSE_Y while the scroll bar is held */
void AW_ItemInfoDrag(aw_iteminfo_t *b,int mouse_y);
/* THE TIP (above): open it for IT (X its extras, NULL none; a picture or a written text in X is not shown), its size
 * set and its place 0 0; NULL when there is no memory. AW_ItemTipPlace puts it at the pointer MOUSE_X MOUSE_Y; it is
 * drawn by AW_ItemInfoDraw and freed by AW_ItemInfoClose. */
aw_iteminfo_t *AW_ItemTipOpen(const aw_inventory_item_t *it,const aw_iteminfo_extra_t *x);
void AW_ItemTipPlace(aw_iteminfo_t *b,int mouse_x,int mouse_y);

/* The window's sources for the extras (aw_worldui.c defines them; NULL in the fixtures: none shown): the carried
 * copy's condition (aw_inventory.c), an enchantment's effect lines and the effect of each line into EFFECTS (MAX at
 * most; it returns how many lines it wrote, 0 none: aw_cast.c), a potion's or an ingredient's lines (aw_alchemy.c),
 * a book's text in a fresh allocation the caller frees (aw_reader.c), an item's picture into the caller's MAX x MAX
 * buffer (aw_icons.c: the original's 32 x 32 icon, else the inventory's 16 x 16), the player's skill (aw_statswin.c:
 * the character sheet's, as the combat sheet reads it; -1 without a character), the small icons of N effects in one
 * read (aw_spelllist.c: aw_fxrow.c AW_FxSmallIcons, the character windows' own; OK[i] 1 for each read). The other
 * lines' and the picture's functions return 1 when they wrote any. */
extern int (*aw_worldui_condition)(const char *id,float *condition);
extern int (*aw_worldui_enchant_lines)(const aw_inventory_item_t *it,char *out,int size,short *effects,int max);
extern int (*aw_worldui_effect_icons)(const short *effects,int n,unsigned char (*out)[AW_ITEMINFO_FX_PIXELS],unsigned char *ok);
extern int (*aw_worldui_alchemy_lines)(const aw_inventory_item_t *it,char *out,int size);
/* ENCHANTING-61: a soul gem's lines, the soul of each filled copy with its value and the empty copies (aw_soulgem.c) */
extern int (*aw_worldui_soul_lines)(const aw_inventory_item_t *it,char *out,int size);
extern char *(*aw_worldui_book_text)(const char *id);
extern int (*aw_worldui_item_picture)(const char *id,int *w,int *h,unsigned char *pixels,int max);
extern int (*aw_worldui_player_skill)(int which);
#endif
