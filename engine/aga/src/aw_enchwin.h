/* SPDX-License-Identifier: GPL-2.0-or-later
 * ENCHANT-WINDOW-73: the Enchanting window (docs/ENCHANTING_WINDOW.md), for the enchanting service and for enchanting
 * from a filled soul gem. It fills the whole screen as the inventory window does (the same frame, skin and title bar,
 * the title in the game's font in the plaque, every other text in the console font), and its pickers and its effect
 * editor take the whole screen in its place while they are open (Esc goes back):
 *   Enchanting       the Name field, the Item and Soul slots (the icon and, beside it, the item's name or the gem and
 *                    its soul), the statistics (Enchantment used / capacity, Cast Cost, Charge; at an enchanter Price
 *                    and Gold; a Chance only when the caller gives one), the Effects list (the effect's icon, its sentence, its cost in a column of its own), the
 *                    cast type, Add Effect, Create (Buy) and Cancel;
 *   Select Item      the things that can take an enchantment: Name, Type, Enchant Pts, Count, a filter, by name;
 *   Select Soul Gem  the filled gems: Name, Soul, Charge;
 *   Select Effect    the effects the player knows that may go on an item: Name, School, Base Cost, a filter, and a box
 *                    with the effect's icon, name, school and the game's description for the row under the pointer;
 *   Customize Effect the effect's icon and name, its cost, Range, Skill or Attribute, Magnitude Min and Max, Duration
 *                    and Area with arrows and a bar, OK, Cancel and Delete.
 * Structure from the original's window and OpenMW 0.53 (mwgui/enchantingdialog.cpp, spellcreationdialog.cpp
 * EditEffectDialog and EffectEditorBase, files/data/mygui/openmw_enchanting_dialog.layout, openmw_edit_effect.layout),
 * written independently; the pickers, the description box and the sliders as the maintainer's reference pictures show
 * them. The original's two lists side by side (Magic Effects | Effects) do not fit readably at 320 x 200 in the console
 * font (AW_EnchWinPaneChars): the known effects are the Select Effect screen, opened by Add Effect.
 *
 * Only the drawing and the input are here: what the window shows is the caller's view (aw_dialwin.c fills it from the
 * enchanting logic, which stays there), and what the player does comes back as an action the caller carries out. Every
 * rectangle comes from the shared layout (aw_layout.h); the drawing goes through aw_ui.c and the console font, the
 * pictures through the caller's functions. No engine state: host tested (tests/aga_enchwin_test.c, the choices;
 * tests/aga_ui_layout_test.c, what is drawn). */
#ifndef AW_ENCHWIN_H
#define AW_ENCHWIN_H

#define AW_EW_MOST_EFFECTS 8     /* effects on one item (the original's limit, sNotifyMessage28) */
#define AW_EW_ROWS 64            /* rows of a picker */
#define AW_EW_LINE 96            /* an effect's sentence */
#define AW_EW_NAME_SIZE 48       /* a name's bytes */
#define AW_EW_FILTER 20
#define AW_EW_STATUS 96

/* the screens */
enum {AW_EW_MAIN,AW_EW_ITEMS,AW_EW_SOULS,AW_EW_EFFECTS,AW_EW_CUSTOM,AW_EW_SCREENS};

/* the words: the caller gives the game's where it has them (NULL: these defaults) */
enum {AW_EW_W_TITLE,AW_EW_W_ITEMS,AW_EW_W_SOULS,AW_EW_W_PICK_EFFECT,AW_EW_W_CUSTOM,AW_EW_W_NAME,AW_EW_W_ITEM,
      AW_EW_W_NO_ITEM,AW_EW_W_NO_SOUL,AW_EW_W_EFFECTS,AW_EW_W_NO_EFFECTS,AW_EW_W_COST,AW_EW_W_ENCHANTMENT,
      AW_EW_W_CAST_COST,AW_EW_W_CHARGE,AW_EW_W_CHANCE,AW_EW_W_PRICE,AW_EW_W_GOLD,AW_EW_W_ADD,AW_EW_W_CREATE,AW_EW_W_BUY,
      AW_EW_W_CANCEL,AW_EW_W_OK,AW_EW_W_DELETE,AW_EW_W_FILTER,AW_EW_W_PICKER_HINT,AW_EW_W_TYPE,AW_EW_W_POINTS,
      AW_EW_W_COUNT,AW_EW_W_SOUL,AW_EW_W_SCHOOL,AW_EW_W_BASE_COST,AW_EW_W_RANGE,AW_EW_W_SKILL,AW_EW_W_ATTRIBUTE,
      AW_EW_W_MIN,AW_EW_W_MAX,AW_EW_W_DURATION,AW_EW_W_AREA,AW_EW_W_EFFECT_COST,AW_EW_W_NO_ROWS,AW_EW_W_CUSTOM_HINT,
      AW_EW_W_MAIN_HINT,AW_EW_WORDS};

/* one effect on the item: EFFECT its number (the icon), LINE its sentence (OpenMW MWSpellEffect, aw_spelllist.h
 * AW_SpellEffectText), COST the points it adds to Enchantment */
typedef struct {short effect;int cost;char name[AW_EW_NAME_SIZE],line[AW_EW_LINE];} aw_ew_effect_t;
/* one row of a picker: ID the record (an item or a gem; "" for an effect), NAME, then the columns: TEXT (Type, Soul or
 * School), MID (Enchant Pts; "" none) and RIGHT (Count, Charge or Base Cost); EFFECT the effect's icon (-1: an item's
 * picture, from ID) */
typedef struct {char id[40],name[AW_EW_NAME_SIZE],text[40],mid[12],right[12];short effect;} aw_ew_row_t;
/* the effect editor's rows */
enum {AW_EW_F_RANGE,AW_EW_F_ARG,AW_EW_F_MIN,AW_EW_F_MAX,AW_EW_F_DURATION,AW_EW_F_AREA,AW_EW_FIELDS};
typedef struct {
    short effect;
    int editing;                         /* 1: an effect already on the item (Delete shown); 0 a new one */
    int cost;                            /* its cost (Effect Cost) */
    char name[AW_EW_NAME_SIZE],school[24];
    int shown[AW_EW_FIELDS];             /* 1: the row is shown (OpenMW updateBoxes: no magnitude, no duration ...) */
    int steps[AW_EW_FIELDS];             /* the range and skill rows: 1 when there is more than one choice */
    int value[AW_EW_FIELDS],low[AW_EW_FIELDS],high[AW_EW_FIELDS];
    char text[AW_EW_FIELDS][24];         /* the value as shown ("10 pts", "Touch", "Long Blade") */
    int arg_is_skill;                    /* the arg row says Skill (1) or Attribute (0) */
} aw_ew_custom_t;
typedef struct {
    int service;                         /* 1 at an enchanter: Buy, Price and Gold; 0 the player's own: Create, Chance */
    char name[32];                       /* the name typed */
    char item_id[40],item_name[AW_EW_NAME_SIZE];int capacity;   /* item_id "": no item */
    char gem_id[40],gem_label[64];       /* gem_id "": no soul */
    char cast[24];int cast_steps;        /* the cast type; cast_steps > 1: the button changes it */
    int used,cast_cost,charge,chance,price,gold;   /* chance < 0: not shown (the original shows none) */
    int effects;aw_ew_effect_t effect[AW_EW_MOST_EFFECTS];
    int rows;aw_ew_row_t row[AW_EW_ROWS];   /* the open picker's rows */
    aw_ew_custom_t custom;
    const char *word[AW_EW_WORDS];       /* NULL: the default */
} aw_ew_view_t;

/* the caller's pictures and texts: TITLE the title bar with its plaque at X Y, W wide (0: not drawn, the title is drawn
 * centred instead); ITEM_ICON a 16 x 16 item picture at X Y (SLOT: a place of the caller's cache, 0..9);
 * EFFECT_ICON the effect's small (12 x 12) or LARGE (16 x 16) icon (an empty framed place when it has none);
 * DESCRIBE the effect's description (NULL: none). */
typedef struct {
    int (*title)(int x,int y,int w,const char *text);
    void (*item_icon)(void *ctx,int slot,const char *id,int x,int y);
    void (*effect_icon)(void *ctx,int effect,int large,int x,int y);
    const char *(*describe)(void *ctx,int effect);
    void *ctx;
} aw_ew_draw_t;

/* the window's own state (zeroed by AW_EnchWinOpen) */
typedef struct {
    aw_ew_view_t *v;
    int screen;
    int focus;                           /* the main screen's key focus (AW_EW_FOCUS_*) */
    int sel,top;                         /* the list's selection and top row (main: the effects; a picker: its shown rows) */
    int main_sel,main_top;               /* the main list's, kept while a picker or the editor is open */
    int row;                             /* the editor's focused row (AW_EW_F_*) */
    char filter[AW_EW_FILTER+1];
    int shown[AW_EW_ROWS],shown_count;   /* the picker's rows the filter keeps, by name (A to Z) */
    int px,py;                           /* the pointer */
    int keys;                            /* the last input was a key (the description box follows the selection) */
    int drag;                            /* a held bar: 1 the list's scroll bar, 2 + AW_EW_F_* an editor's bar; 0 none */
    char status[AW_EW_STATUS];double status_until,now;
    int cut;                             /* texts of the last drawing that did not fit whole (the layout test asks 0) */
} aw_enchwin_t;
enum {AW_EW_FOCUS_NAME,AW_EW_FOCUS_ITEM,AW_EW_FOCUS_SOUL,AW_EW_FOCUS_LIST,AW_EW_FOCUS_CAST,AW_EW_FOCUS_ADD,
      AW_EW_FOCUS_CREATE,AW_EW_FOCUS_CANCEL,AW_EW_FOCUS_STOPS};

/* what the player did: the caller carries it out, fills the view again and calls AW_EnchWinShow for a new screen */
enum {AW_EW_NONE,          /* nothing for the caller (the window may have changed itself: a scroll, a filter, back) */
      AW_EW_CLOSE,         /* Cancel or Esc on the main screen */
      AW_EW_OPEN_ITEMS,AW_EW_OPEN_SOULS,AW_EW_OPEN_EFFECTS,   /* fill the rows, then AW_EnchWinShow */
      AW_EW_PICK_ITEM,AW_EW_PICK_SOUL,AW_EW_ADD_EFFECT,       /* INDEX: the row picked (of v->row) */
      AW_EW_EDIT,          /* INDEX: the effect to customise */
      AW_EW_SET,           /* FIELD (AW_EW_F_*) to VALUE */
      AW_EW_STEP,          /* FIELD (range or skill) one choice on, VALUE +1 or -1 */
      AW_EW_OK,AW_EW_CANCEL,AW_EW_DELETE,                      /* the editor's buttons (Esc: Cancel) */
      AW_EW_STYLE,         /* the cast type button */
      AW_EW_CREATE,        /* Create or Buy */
      AW_EW_NAME};         /* VALUE: a typed character, or -1 for one taken off the end */
typedef struct {int kind,index,field,value,click;} aw_ew_action_t;   /* click: a button or row was chosen (the click sound) */

void AW_EnchWinOpen(aw_enchwin_t *w,aw_ew_view_t *v);
/* SCREEN: a picker (its rows in the view) or the editor (the view's custom), or back to the main screen */
void AW_EnchWinShow(aw_enchwin_t *w,int screen);
/* after the caller filled the view again: the selections kept inside the rows */
void AW_EnchWinRefresh(aw_enchwin_t *w);
const char *AW_EnchWinWord(const aw_enchwin_t *w,int word);
/* a line for the player (a refusal: sNotifyMessage28, the game's create refusals) shown until UNTIL (the caller's clock) */
void AW_EnchWinStatus(aw_enchwin_t *w,const char *text,double until);
void AW_EnchWinDraw(aw_enchwin_t *w,const aw_ew_draw_t *d,double now);
void AW_EnchWinPointer(aw_enchwin_t *w,int px,int py);
/* a key (keys.h numbers; K_MOUSE1 a click at PX PY, the wheel too) */
aw_ew_action_t AW_EnchWinKey(aw_enchwin_t *w,int key,int px,int py);
/* the left button held and moved: a scroll bar or an editor's bar follows the pointer */
aw_ew_action_t AW_EnchWinDrag(aw_enchwin_t *w,int px,int py);

/* the screen report (aw_dial_rows in aw_dialwin.c; docs/ENCHANTING_WINDOW.md "The screen report"): the window's name for the screen shown
 * ("enchanting", "enchant-item", "enchant-soul", "enchant-effect", "enchant-customize") and its targets, from the
 * same rectangles the clicks are tested against: KIND, the logical ID ("button:create", "item:common shirt", lower case),
 * the label, the record (REC "" none), ON (it acts), HOVER (the pointer is on it, by the click test), SEL (the keyboard
 * is on it), KEY (the key that does the same, "" none). */
const char *AW_EnchWinName(const aw_enchwin_t *w);
typedef struct {char kind[12],id[AW_EW_NAME_SIZE+16],label[AW_EW_LINE],rec[40],key[8];int rect[4],on,hover,sel;} aw_ew_target_t;
int AW_EnchWinTargets(const aw_enchwin_t *w,aw_ew_target_t *out,int max);
/* the console characters a line of the Effects list holds on this layout: ONE as drawn (one list across the window),
 * TWO the original's arrangement (the known effects beside it); the report's numbers */
void AW_EnchWinPaneChars(int *one,int *two);
#endif
