/* SPDX-License-Identifier: GPL-2.0-or-later
 * The debug torch (test only): while AmiWind is a preview, the player leaves the census office
 * with the original torch (LIGH "torch", catalogue row AW_DEBUG_TORCH_ID) that never burns out
 * (the maintainer, 17 October 2026). aw_debug_torch 1 comes from the builder's game config and
 * stays on until the final game. The grant is one saved transaction (AW_DebugTorchGrant), so a
 * reload or a second census exit never gives a second torch. Equipped in the left hand (the
 * inventory's Equip), it lights the carried torch (aw_torch.c), as a torch does in Morrowind.
 */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_inventory.h"
#include "aw_msgbox.h"
#include "aw_textdef.h"
/* Not saved in config.cfg: the image's game config decides, a saved value never overrides it. */
static cvar_t aw_debug_torch={"aw_debug_torch","0"};
extern void (*aw_scene_census_exit)(void);
extern int (*aw_torch_item_lit)(void);
extern int (*aw_torch_debug_equip)(void);
static void census_exit(void)
{
    aw_inventory_item_t item;
    if(!aw_debug_torch.value)return;
    if(!AW_InventoryRead(AW_DEBUG_TORCH_ID,&item) || !(item.flags&AW_INV_LIGHT)){
        Con_Printf("Debug torch (test only) unavailable in this image's item catalogue.\n");return;
    }
    if(AW_DebugTorchGrant(&aw_state,1)){
        Con_Printf("%s received (never burns out; V with hands raised equips and lights it, or equip it in the inventory).\n",item.name);
        AW_UISubtitle("","Debug torch (test only) received.",4);
    }
}
static int item_lit(void)
{
    aw_inventory_item_t item;
    return AW_InventoryEquippedItem(AW_SLOT_LEFT,&item) && (item.flags&AW_INV_LIGHT);
}
/* DEBUG-TORCH-64 (aw_torch.c aw_torch_debug_equip): V with no light in the left hand. The debug torch carried: it is
 * equipped. Not carried while aw_debug_torch is 1 (the preview's game config): one is given and equipped. Otherwise
 * nothing (the original's rule: only an equipped light is carried, TORCH-HIDES-HELM-62). 1 when a light is equipped now. */
static int debug_equip(void)
{
    aw_inventory_item_t item;
    if(item_lit())return 1;
    if(!AW_InventoryRead(AW_DEBUG_TORCH_ID,&item) || !(item.flags&AW_INV_LIGHT))return 0;
    if(AW_StateGet(&aw_state,AW_ITEM,AW_DEBUG_TORCH_ID)<1){
        int given;
        if(!aw_debug_torch.value)return 0;
        AW_TX_CAUSE(("the debug torch (test only), given by V with no light"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        given=AW_ItemAdd(&aw_state,AW_DEBUG_TORCH_ID,1);
        AW_TX_CAUSE_END();
        if(!given)return 0;
        Con_Printf("%s added to your inventory (debug torch, test only).\n",item.name);
    }
    return AW_InventoryEquip(&aw_state,&item) && item_lit();
}
/* HELD-LIGHT-OWN-MODEL-61 (aw_torch.h aw_held_light_item): the light in the left hand and the torch record's radius,
 * the torch's catalogue row read once (the debug torch's row is the torch's record: the same radius). */
extern int (*aw_held_light_item)(char id[64],char model[64],int *radius,int *flags,int *torch_radius);
static int held_item(char id[64],char model[64],int *radius,int *flags,int *torch_radius)
{
    static int torch=-1;aw_inventory_item_t item;
    if(!AW_InventoryEquippedItem(AW_SLOT_LEFT,&item) || !(item.flags&AW_INV_LIGHT))return 0;
    if(torch<0){
        aw_inventory_item_t t;
        torch=AW_InventoryRead("torch",&t) && (t.flags&AW_INV_LIGHT)?t.light_radius:
              AW_InventoryRead(AW_DEBUG_TORCH_ID,&t) && (t.flags&AW_INV_LIGHT)?t.light_radius:0;
    }
    memcpy(id,item.id,64);id[63]=0;memcpy(model,item.model,64);model[63]=0;
    *radius=item.light_radius;*flags=item.light_flags;*torch_radius=torch;
    return 1;
}
/* dbg torch, dbg give dbgtorch, dbg give debugtorch (TORCH-HIDES-HELM-62): one more debug torch in the inventory, a
 * light of our own record that never burns out, equipped in the carried-left slot like any light; a message says so.
 * No resident command of its own: the dbg catalogue routes it to "aw_inventory give debugtorch" (aw_console.c). */
void AW_DebugTorchGive(void)
{
    aw_inventory_item_t item;char line[96];
    if(!sv.active || svs.maxclients!=1){Con_Printf("Start or load a game first.\n");return;}
    if(!AW_InventoryRead(AW_DEBUG_TORCH_ID,&item) || !(item.flags&AW_INV_LIGHT)){
        Con_Printf("Debug torch (test only) unavailable in this image's item catalogue.\n");return;
    }
    AW_DebugUse(AW_DEBUG_USE_ITEMS);   /* SAVE-ANCESTRY-75: the debug-use mark */
    AW_TX_CAUSE(("dbg torch: the debug torch (test only)"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    if(!AW_ItemAdd(&aw_state,AW_DEBUG_TORCH_ID,1)){AW_TX_CAUSE_END();Con_Printf("No room for the debug torch.\n");return;}
    AW_TX_CAUSE_END();
    Q_snprintf(line,sizeof(line),"%s added to your inventory.",item.name);
    Con_Printf("%s Now %ld carried (never burns out; equip it in the inventory).\n",line,
               (long)AW_StateGet(&aw_state,AW_ITEM,AW_DEBUG_TORCH_ID));
    AW_UISubtitle("",line,4);
}
/* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67 (aw_torch.c aw_torch_notice; decided for the project 2026-11-20): V after F
 * changes only the light in the left hand, and the notice box says what it did, with the light's name and the key the
 * player has bound to the light (the box pipeline, AW_MsgBoxShow; never a key written into the text) */
extern void (*aw_torch_notice)(int lit);
static int AW_LightNoticeText(char *out,int size,const char *name,const char *key,int lit)
{
    if(!out || size<1 || !name || !name[0])return 0;
    if(lit)Q_snprintf(out,size,key && key[0]?"Re-ignited %s. (%s to put it out)":"Re-ignited %s.",name,key);
    else Q_snprintf(out,size,key && key[0]?"Put out %s. (%s to re-ignite while unsheathed)":"Put out %s.",name,key);
    return 1;
}
static void light_notice(int lit)
{
    aw_inventory_item_t item;char text[160];
    if(!AW_InventoryEquippedItem(AW_SLOT_LEFT,&item) || !(item.flags&AW_INV_LIGHT))return;
    if(AW_LightNoticeText(text,sizeof(text),item.name,AW_TextBoundKeyForCommand("aw_torch"),lit))AW_MsgBoxShow(text,NULL,0);
}
void AW_DebugTorchInit(void)
{
    extern int AW_TorchHeldLit(void);   /* aw_torch.h (its inline helpers need the renderer's headers) */
    Cvar_RegisterVariable(&aw_debug_torch);
    aw_scene_census_exit=census_exit;aw_torch_item_lit=item_lit;aw_held_light_item=held_item;
    aw_torch_debug_equip=debug_equip;aw_torch_notice=light_notice;
    aw_inventory_light_lit=AW_TorchHeldLit;   /* TORCH-FUEL-29: the held light burns while it is lit (aw_inventory.c) */
}
