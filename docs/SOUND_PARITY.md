# Sound parity: every sound of the original and where AmiWind plays it

_Last updated with AmiWind v0.0.73-dev6 (12 December 2026)._

<!-- contents start -->
## Contents

- [What the table is](#what-the-table-is)
- [How it is checked](#how-it-is-checked)
- [The routes](#the-routes)
- [Every sound record](#every-sound-record)

<!-- contents end -->

## What the table is

Every sound record (SOUN) of Morrowind, Tribunal and Bloodmoon, with every place the original game asks for it, and
where AmiWind asks for the same sound. The places come from the game data itself and from OpenMW's source, which is
the reference for how the original behaves:

- the records that name a sound: a light's loop, a door's opening and closing, a region's ambient sounds, a creature's
  sound generators, a magic effect's cast, bolt, hit and area sounds (and its school's, when the effect names none);
- the scripts (PlaySound, PlaySound3D, PlayLoopSound3D and their volume and pitch forms, StopSound,
  GetSoundPlaying) and the dialogue results;
- the sound keys of the animation files (a 'sound:' text key names a record);
- Morrowind.ini's weather and water sounds;
- every sound id OpenMW's engine code and its own scripts name, with the file and line.

`tools/sound_parity.py census` writes that list (config/sound-census.json). config/sound-parity.json holds the
routes: each one is an event of the game (a footstep, a door, a spell's cast), the uses it covers, its state in
AmiWind and the code that asks for the sound there. The tables below are generated from both
(`tools/sound_parity.py render`); they are not written by hand.

The states of a route:

- **plays**: AmiWind asks for the sound at that event; the file and line are given.
- **partial**: it plays in some of the original's cases; an open register entry holds the rest.
- **missing**: AmiWind plays nothing there; an open register entry holds it.
- **not-implemented**: the event itself is not in AmiWind yet; an open register entry holds it.
- **outside**: a use that is not the original game's (OpenMW's game pad support, its own script interface).
- **not-a-sound**: a name in OpenMW's code that equals a sound id but plays nothing (a weather's name).

A record's row is **plays** when every one of its uses in the game plays, **partly** when some do, **missing** when
none does.

## How it is checked

`tools/sound_parity.py check` runs at every gate (tests/test_sound_parity.py). It refuses:

- a use of a sound that no route covers (a new sound the original plays, with no counterpart and no entry);
- a route that covers nothing any more;
- a **plays** or **partial** route whose code is gone (the text it names is no longer in the file);
- a **partial**, **missing** or **not-implemented** route without an open register entry, or whose entry is fixed or
  closed (the sound plays now and the table says otherwise);
- a missing route whose expected code is in the engine now (the table is stale: the route moves to plays);
- a page whose tables differ from what the data renders.

The table says where the engine asks for a sound. Hearing it is a separate check, made in a session of the native
build with the sound list of that session.

## The routes

<!-- sound routes start -->

**49 routes.** plays: 25, partial: 12, missing: 9, outside: 2, not-a-sound: 1.

| Route | The event | In the original | Where AmiWind plays it | State | Register |
|---|---|---|---|---|---|
| `footsteps` | A person's footstep, the player's included: by the boots' armour class, in shallow water and swimming | OpenMW (mwclass/npc.cpp:77, mwclass/npc.cpp:78, mwclass/npc.cpp:83, mwclass/npc.cpp:84 and 8 more) | aw_anim.c:460 `SV_StartSound(emitting.e,AW_ANIM_FEET_CHANNEL,(char *)name,`; aw_glut.c:622 `S_StartSound(1,AW_ANIM_FEET_CHANNEL,sfx,p->v.origin,player_step_volume.value,1)` | plays: the player's own steps are off by default (Options > Audio, dbg footsteps) (12 uses) | - |
| `creature-generators` | A creature's sound generator at its animation's soundgen keys: its steps, swimming, moan, roar, scream and landing | creature sound generator LeftFoot; creature sound generator RightFoot; creature sound generator SwimLeft; creature sound generator SwimRight; creature sound generator Moan; creature sound generator Roar; creature sound generator Scream; creature sound generator Land | aw_anim.c:469 `aw_creature_sound(emitting.e,m,gen,sizeof(gen))` | plays: the generators that name no creature (the defaults) not checked; its register entry, still open, reads as done in the code (the soundgen moments are played) and is not checked in play (229 uses) | CREATURE-ANIM-SOUND-54 |
| `landing` | A person or the player lands after a jump or a fall: DefaultLand on the ground, DefaultLandWater in or on water | OpenMW (mwmechanics/character.cpp:2287, mwmechanics/character.cpp:2285) | aw_move.c:443 `if(land_air && !in_jump && !levitate && p->v.health>0)AW_GlutLand(p,water);`; aw_fall.c:120 `"aw_npc"))AW_GlutLand(e,water);`; aw_glut.c:638 `water?AW_SLOT_DEFAULT_LAND_WATER:AW_SLOT_DEFAULT_LAND` | plays: the player and people; a creature's landing is its sound generator's (2 uses) | - |
| `fall-damage` | A landing that costs health: Health Damage on the one who fell | OpenMW 'Health Damage' (mwmechanics/character.cpp:2261) | aw_move.c:430 `AW_CombatSoundPlay(AW_SND_HEALTH);   /* character.cpp: Health Damage on the fall damage */`; aw_fall.c:134 `play(e,AW_SND_HEALTH,1);` | plays (1 uses) | - |
| `world-hurt` | Lava, or an object that hurts whoever stands on or touches it: Health Damage while the actor is hurt | OpenMW (mwworld/worldimp.cpp:2424, mwworld/worldimp.cpp:2458) | aw_lava.c:64 `if(p->v.health<before)hurt_sound(p);`; aw_lava.c:54 `if(aw_lava_script_hurt!=script_hurt_seen){script_hurt_seen=aw_lava_script_hurt;hurt_sound(p);}` | partial: the player in the lava and under a script's HurtStandingActor; people, creatures and HurtCollidingActor not yet (2 uses) | LAVA-HURT-SOUND-SILENT-73 |
| `drown` | Drowning: the drown sound while the breath is gone | OpenMW 'drown' (mwmechanics/actors.cpp:1041) | aw_breath.c:222 `S_LocalSoundBeside(sound_path);sound_next=realtime+sound_seconds;`; aw_drown.c:62 `S_StartSound(NUM_FOR_EDICT(e),4,s,e->v.origin,1,1);` | plays (1 uses) | - |
| `underwater` | The camera under water: the underwater loop | OpenMW 'Underwater' (mwsound/soundmanagerimp.cpp:1209) | aw_breath.c:142 `if(under_sfx)AW_AreaLoopFlat(UNDER_SLOT,under_sfx,AW_AreaLoopRecordVolume(under_volume));`; prepare_combat.py:99 `UNDERWATER_SOUND = ('underwater', 'Underwater')` | plays: without OpenMW's underwater filter on the other sounds (1 uses) | - |
| `near-water` | The water's lapping near the sea, a lake or a room's water (Morrowind.ini [Water]) | Morrowind.ini Water.NearWaterIndoorID; Morrowind.ini Water.NearWaterOutdoorID | aw_breath.c:196 `if(near_sfx)AW_AreaLoopFlat(NEAR_SLOT,near_sfx,level*AW_AreaLoopRecordVolume(near_volume[which]));`; prepare_combat.py:788 `lines.append(f'breath nearwater {place} combat/{key}.wav {first(fields, "DATA")[0]}')` | partial: outdoors from the CHIM far layer's ground, indoors from the room's water plane; a map that is no CHIM world and a room with lava carved beside its water have none (2 uses) | NEAR-WATER-SOUND-SILENT-70 |
| `torch-out` | The water puts out the player's held light | OpenMW 'Torch Out' (mwmechanics/actors.cpp:1145) | aw_mwhost.c:10555 `light_out_row=console_sound_row("torch out");`; aw_inventory.c:1781 `if(aw_inventory_light_out_sound)aw_inventory_light_out_sound();` | plays (1 uses) | - |
| `werewolf` | The werewolf's own sounds: its run, its swing, its hit, putting on and the refusals of what a werewolf cannot use | OpenMW (mwclass/activator.hpp:41, mwclass/container.hpp:55, mwclass/creature.hpp:73, mwmechanics/character.cpp:1486 and 16 more) | MISSING | missing (58 uses) | WEREWOLF-FIGHT-RULES-LEFT-68 |
| `fight` | A fight: the swing's swish, a miss, the armour struck, Health Damage, a critical hit, a punch | OpenMW 'Weapon Swish'; OpenMW 'miss'; OpenMW 'Light Armor Hit'; OpenMW 'Medium Armor Hit'; OpenMW 'Heavy Armor Hit'; OpenMW 'Health Damage'; OpenMW 'critical damage'; OpenMW 'Hand To Hand Hit'; OpenMW 'Hand to Hand Hit 2' (mwclass/npc.cpp:654, mwmechanics/combat.cpp:288, mwmechanics/combat.cpp:527, scripts/omw/combat/local.lua:47 and 10 more) | aw_combat.c:843 `static void sound(int which) {if(which>=0 && which<AW_SND_COUNT && sound_path[which][0])S_LocalSoundBeside(sound_path[which]);}`; aw_combat.c:2668 `sound(out.critical?SND_CRITICAL:out.outcome==AW_HIT_HEALTH?SND_HEALTH:SND_PUNCH);` | plays (15 uses) | - |
| `shots` | A bow or crossbow drawn and shot (the shot groups' sound keys) | an animation key 'bowPull'; an animation key 'bowShoot'; an animation key 'crossbowPull'; an animation key 'crossbowShoot' (meshes/xbase_anim.1st.kf, meshes/xbase_anim.kf, meshes/xbase_animkna.kf) | aw_combat.c:3327 `if(weapon==10)ev=release?AW_SE_BOW_SHOOT:AW_SE_BOW_DRAW;` | plays: the player's shots; a person's shots not checked (12 uses) | - |
| `object-idle` | An animated object's idle sound keys: the silt striders' call, the Clockwork City's spike traps | an animation key 'Silt_1'; an animation key 'Silt_2'; an animation key 'SothaSpikes' (meshes/r/xsiltstrider.kf, meshes/i/xact_sotha_spikes.kf) | aw_mwhost.c:7099 `AW_AreaLoopPulse(AW_AREALOOP_OBJECT(r)` | plays (3 uses) | - |
| `object-movers` | The end game's collapse of Akulakhan's Chamber and its rope bridge (the groups a script plays on cut movers) | an animation key (meshes/i/xin_akulakhan00.kf, meshes/i/xin_dagoth_bridge00.kf) | aw_trackplay.c:256 `static void sound_at(const char *id,const float *at,int key){AW_MwscriptSoundAt(id,at,key);}` | plays (5 uses) | - |
| `object-groups` | The sound keys of an animated object's moves that a script plays: the Clockwork City's doors, levers, gears, steam and blades, a Dwemer cave-in, the silt strider's other call | an animation key; an animation key 'Silt_3' (meshes/i/xact_dwe_cavein00.kf, meshes/r/xsiltstrider.kf, meshes/i/xact_sotha_door.kf, meshes/i/xact_sotha_mach_door.kf and 5 more) | MISSING | missing (14 uses) | OBJECT-GROUP-SOUND-KEYS-SILENT-70 |
| `heart` | The Heart of Lorkhan struck and destroyed (its own groups' sound keys) | an animation key (meshes/r/xheart_akulakhan.kf) | aw_animkit.c:625 `if(j)AW_MwscriptKeySound(e,id);` | plays (5 uses) | - |
| `placed-objects` | An animated object a script places: the werewolf change's effect, a spriggan's summoning | an animation key 'werehowl'; an animation key 'sprigganmagic' (meshes/xspriggan_summon.kf, meshes/xwere_morph.kf, meshes/xwere_morph01.kf) | MISSING | missing (3 uses) | PLACED-ANIMATED-OBJECT-SOUND-SILENT-70 |
| `creature-keys` | A creature's own sound keys in its animations: the swish of its swing, the centurions' steam, the Imperfect's machinery, the wolves' howl | an animation key (meshes/r/xfabricant_imperfect.kf, meshes/r/xudyrfrykte.kf, meshes/r/xdaedroth.kf, meshes/r/xg_centurionspider.kf and 52 more) | MISSING | missing (66 uses) | CREATURE-SOUND-KEYS-SILENT-73 |
| `drink-eat` | Drinking a potion, eating an ingredient | OpenMW 'Drink'; OpenMW 'Swallow' (mwclass/potion.cpp:129, mwclass/ingredient.cpp:78) | aw_alchemy.c:200 `d=data_load();sound(d,S_DRINK);free(d);`; aw_alchemy.c:231 `sound(d,S_SWALLOW);free(d);` | plays (2 uses) | - |
| `potion-made` | A potion made or failed at the alchemy apparatus | OpenMW 'potion success'; OpenMW 'potion fail' (mwgui/alchemywindow.cpp:155, mwgui/alchemywindow.cpp:145) | aw_alchemy.c:422 `sound(win->d,S_SUCCESS);`; aw_alchemy.c:428 `sound(win->d,S_FAIL);` | plays (2 uses) | - |
| `harvest` | A plant picked | OpenMW 'Item Ingredient Up' (mwworld/actionharvest.cpp:24) | aw_harvest_runtime.c:28 `if(pickup_available>0)S_LocalSound(PICKUP_SOUND);`; aw_cstrip.c:78 `if(available>0)S_LocalSound(PLANT_PICK_SOUND);` | plays (1 uses) | - |
| `repair-self` | Repairing an item with a repair tool: the tool taken up, success and failure | OpenMW (mwgui/repair.cpp:66, mwmechanics/repair.cpp:107, mwmechanics/repair.cpp:75, mwmechanics/repair.cpp:80) | aw_security.c:552 `repaired++;ui_sound(S_REPAIR);`; aw_security.c:554 `}else{ui_sound(S_REPAIR_FAIL);`; aw_security.c:586 `ui_sound(S_REPAIR_UP);return 1;`; aw_security.c:561 `AW_InventorySetCondition(tool.id,1);ui_sound(S_REPAIR_UP);` | plays (4 uses) | - |
| `locks-traps` | A lock picked or opened by a spell, a trap disarmed or sprung, a locked door or chest tried | OpenMW 'Open Lock'; OpenMW 'Open Lock Fail'; OpenMW 'Disarm Trap'; OpenMW 'Disarm Trap Fail'; OpenMW 'LockedChest'; OpenMW 'LockedDoor' (mwclass/container.cpp:177, mwclass/door.cpp:168, mwmechanics/security.cpp:117, mwclass/container.cpp:199 and 12 more) | aw_security.c:220 `sound_at(r==AW_SEC_SUCCESS?S_OPEN:S_OPEN_FAIL,t->origin);`; aw_security.c:240 `sound_at(r==AW_SEC_SUCCESS?S_DISARM:S_DISARM_FAIL,t->origin);`; aw_security.c:386 `t->level=0;opened++;sound_at(S_OPEN,t->origin);`; aw_security.c:449 `locked_chest++;sound_at(S_LOCKED_CHEST,origin);`; aw_hinged_door.c:1287 `sounds[locked_sound].volume` | plays (16 uses) | - |
| `doors` | A door opens and closes (the door record's opening and closing sounds) | a door's opening sound; a door's closing sound | aw_hinged_door.c:504 `S_StartSound(sound_entity(d),HD_CHANNEL,s,d->origin,sounds[sample].volume,1);`; aw_door_audio.c:85 `S_StartSound(cl.viewentity,4,s,cl_entities[cl.viewentity].origin,p->volume[closing],0);` | partial: load doors and doors on a vertical hinge; gates, trapdoors and counter flaps do not move (27 uses) | DOOR-MOVERS-NOT-IN-55 |
| `item-up-down` | An item taken, put on, taken off or dropped: the item kind's up and down sounds, the gold's | OpenMW (mwworld/store.cpp:921, mwworld/store.cpp:922, mwclass/apparatus.cpp:76, mwclass/apparatus.cpp:70 and 40 more) | aw_worldui.c:801 `if(ok){AW_CombatEquipmentChanged();inventory_sound(sound);inventory_did(worn?"Unequipped":"Equipped",1,name);}`; aw_worldui.c:837 `if(ok){inventory_sound(up);inventory_sound(down);}`; aw_mwhost.c:10666 `Con_DPrintf("Hands: %s %s\n",id,ui_sound(id)` | partial: the inventory window's equip, unequip and drop (DBG-WINDOW-TARGETS-73, merged in the v0.0.73-dev3 line); a weapon, lockpick or probe readied and put away (PICKPROBE-HELD-MODEL-70, v0.0.73); a pick-up in the world, the containers, barter and the gold not yet (58 uses) | ITEM-UP-DOWN-SOUNDS-SILENT-73, INVENTORY-ACTIONS-NO-SOUND-73 |
| `books-journal` | A book, a scroll or the journal opened, its pages turned, closed; a book or scroll taken from its window | OpenMW 'book open'; OpenMW 'book close'; OpenMW 'book page'; OpenMW 'book page2'; OpenMW 'scroll'; OpenMW 'Item Book Up' (mwgui/journalwindow.cpp:655, scripts/omw/ui.lua:149, scripts/omw/ui.lua:146, mwgui/bookwindow.cpp:217 and 15 more) | MISSING | missing (19 uses) | BOOK-OPEN-SOUND-SILENT-73, BOOK-JOURNAL-SOUNDS-SILENT-73 |
| `barter-trade` | A trade on the Barter page closed: an offer accepted, a purchase or a sale | OpenMW 'Item Gold Up' (mwgui/tradewindow.cpp:479) | aw_dialwin.c:1535 `if(aw_worldui_sound)(void)aw_worldui_sound("Item Gold Up");` | plays (1 uses) | - |
| `merchant-repair` | A merchant's Repair service: a weapon or armour piece repaired for gold | OpenMW 'Repair' (mwgui/merchantrepair.cpp:161) | aw_dialwin.c:1686 `if(aw_worldui_sound)(void)aw_worldui_sound("Repair");` | plays (1 uses) | - |
| `dialogue-services` | A service of the dialogue: a spell bought, a spell made, the guild guide's travel | OpenMW 'Item Gold Up'; OpenMW 'Mysticism Hit'; OpenMW 'mysticism cast' (mwgui/spellbuyingwindow.cpp:197, mwgui/travelwindow.cpp:191, mwgui/spellcreationdialog.cpp:663) | MISSING | missing (3 uses) | DIALOGUE-SERVICE-SOUNDS-SILENT-73 |
| `enchanting` | An item enchanted, recharged with a soul gem, a soul trapped | OpenMW 'enchant success'; OpenMW 'enchant fail'; OpenMW 'conjuration hit' (mwmechanics/actors.cpp:226, mwgui/enchantingdialog.cpp:382, mwmechanics/recharge.cpp:84, mwgui/enchantingdialog.cpp:376 and 1 more) | MISSING | missing (5 uses) | ENCHANT-SOUNDS-SILENT-73 |
| `spell-school` | A spell cast, its bolt, its hit, its area and a failed cast: the school's sounds when the effect names none | magic effect CSND (the school's); magic effect BSND (the school's); magic effect HSND (the school's); magic effect ASND (the school's); OpenMW (scripts/omw/esmfallbacks.lua:90, scripts/omw/esmfallbacks.lua:91, scripts/omw/esmfallbacks.lua:92, scripts/omw/esmfallbacks.lua:94 and 1 more) | aw_magic.c:179 `if(sounds[fx][phase])S_StartSound(SOUND_ENT,channel,sounds[fx][phase],at,1,1);` | partial: with the spell look (on by default); the cast sound starts when the spell leaves (54 uses) | CAST-LOOK-AFTER-RELEASE-66 |
| `spell-own` | A spell cast, its bolt, its hit and its area: the effect's own sounds | magic effect CSND; magic effect BSND; magic effect HSND; magic effect ASND | aw_magic.c:179 `if(sounds[fx][phase])S_StartSound(SOUND_ENT,channel,sounds[fx][phase],at,1,1);` | partial (24 uses) | SPARK-CAST-PLAYS-DESTRUCTION-SOUNDS-72, CAST-LOOK-AFTER-RELEASE-66 |
| `sound-effect` | The Sound spell effect on its target | OpenMW 'magic sound' (mwmechanics/spelleffects.cpp:1062, mwmechanics/spelleffects.cpp:430) | MISSING | missing (2 uses) | MAGIC-SOUND-EFFECT-SILENT-73 |
| `skill-raise` | A skill raised | OpenMW 'skillraise' (scripts/omw/playerskillhandlers.lua:101) | aw_levelup.c:136 `if(raise_sound[0])S_LocalSoundBeside(raise_sound);` | plays (1 uses) | - |
| `menu-click` | A button of a window pressed with the mouse, a dialogue topic, answer or Goodbye chosen, a main menu choice | OpenMW 'Menu Click' (mwgui/dialogue.cpp:297, mwgui/dialogue.cpp:303, mwgui/dialogue.cpp:309, mwgui/mainmenu.cpp:172 and 1 more) | aw_worldui.c:1095 `inventory_sound("Menu Click");inventory_action(what[row]);return;}`; aw_worldui.c:880 `inventory_sound("Menu Click");count_box_ok();return;}` | partial: the inventory window's buttons, its count box (since v0.0.74 also over the alchemy window) and Tab (DBG-WINDOW-TARGETS-73, merged in the v0.0.73-dev3 line); the other windows, dialogue and the main menu not yet (5 uses) | MENU-CLICK-SOUND-MISSING-73, INVENTORY-ACTIONS-NO-SOUND-73 |
| `menu-size` | The menus opened (more than one window at once) | OpenMW 'Menu Size' (mwgui/windowmanagerimp.cpp:999) | MISSING | missing (1 uses) | MENU-SIZE-SOUND-SILENT-73 |
| `controller` | A game pad's buttons in the windows | OpenMW (mwgui/levelupdialog.cpp:390, mwgui/alchemywindow.cpp:561, mwgui/alchemywindow.cpp:620, mwgui/dialogue.cpp:182 and 23 more) | OpenMW's game controller support, not the original game's | outside (27 uses) | - |
| `lua-buttons` | A button of OpenMW's own script interface | OpenMW (scripts/omw/input/button.lua:40) | OpenMW's own script interface (its settings pages), not the original game's | outside (1 uses) | - |
| `dialogue-result` | A dialogue answer's result plays a sound | dialogue result PlaySound | aw_mwhost.c:395 `if(how==AW_MWSND_2D){entity=cl.viewentity;VectorCopy(r_origin,at);}` | plays (1 uses) | - |
| `script-sound` | A script plays a sound to the player (PlaySound) | script PlaySound | aw_mwhost.c:395 `if(how==AW_MWSND_2D){entity=cl.viewentity;VectorCopy(r_origin,at);}` | plays (33 uses) | - |
| `script-sound-vp` | A script plays a sound to the player at a volume and pitch (PlaySoundVP) | script PlaySoundVP | aw_mwhost.c:395 `if(how==AW_MWSND_2D){entity=cl.viewentity;VectorCopy(r_origin,at);}` | partial: the pitch is not applied (1 uses) | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| `script-sound-3d` | A script plays a sound at an object (PlaySound3D, PlaySound3DVP) | script PlaySound3D; script PlaySound3DVP | aw_mwhost.c:408 `S_StartSound(loops[slot].entity,CHAN_SCRIPT,s,at,gain,attenuation);` | partial (17 uses) | SCRIPT-SOUND3D-FALLOFF-LINEAR-70, MWSCRIPT-SOUND-NO-ENTITY-72 |
| `script-loop` | A script loops a sound at an object (PlayLoopSound3D, PlayLoopSound3DVP), the sound markers' among them | script PlayLoopSound3D; script PlayLoopSound3DVP | aw_mwhost.c:384 `AW_AreaLoopStart(AW_AREALOOP_SCRIPT(slot)` | partial (44 uses) | SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61, MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| `script-stop-ask` | A script stops a sound or asks whether it plays (StopSound, GetSoundPlaying) | script StopSound; script GetSoundPlaying | aw_mwhost.c:348 `if(how==AW_MWSND_STOP){`; aw_mwhost.c:432 `static int host_sound_playing(int instance,int target,int sound){` | partial (47 uses) | MWSCRIPT-SOUND-OWN-SCRIPT-ONLY-68 |
| `regions` | A region's random ambient sounds outdoors | a region's ambient sound | aw_regionsnd.c:92 `if((token=AW_AreaLoopOnce(next_sfx,next_level))!=0)played++;` | partial (42 uses) | REGION-SOUNDS-EMPTY-AT-FIRST-REGION-70 |
| `weather-loops` | A weather's loop: rain, a heavy rain, an ash storm, a blight storm, a blizzard (Morrowind.ini [Weather]) | Morrowind.ini Weather.Ambient Loop Sound ID; Morrowind.ini Weather.Rain Loop Sound ID; OpenMW (scripts/omw/esmfallbacks.lua:304) | aw_weathersnd.c:107 `AW_AreaLoopFlat(0,loops[0].sfx,(float)level*loops[0].record);` | plays: the open register entry WEATHER-SOUNDS-MISSING-68 waits for its check in play (6 uses) | - |
| `thunder` | A thunderstorm's strikes (Morrowind.ini [Weather] Thunder Sound ID) | Morrowind.ini Weather.Thunder Sound ID N | aw_weathersnd.c:74 `if(sounds && (!thunder.sfx \|\| !AW_AreaLoopOnce(thunder.sfx,thunder.record)))strikes_unheard++;` | plays (4 uses) | - |
| `lights` | A placed light that names a sound (fires, braziers, Dwemer lamps) loops it at its place | a light's sound | aw_mwhost.c:7063 `AW_AreaLoopStart(AW_AREALOOP_LIGHT(r)` | plays (6 uses) | - |
| `names` | A name equal to a sound id: a weather's, the Blight disease type's, a window's, a service's | OpenMW (scripts/omw/esmfallbacks.lua:207, scripts/omw/esmfallbacks.lua:318, scripts/omw/weather.lua:8, mwlua/contentbindings.cpp:490 and 9 more) | nothing is played there | not-a-sound (14 uses) | - |

<!-- sound routes end -->

## Every sound record

<!-- sound records start -->

**601 sound records, 554 used.** Every use mapped to a route. Played: 490 (every use), partly: 9, missing: 55, only outside the game: 0, unused: 47. The animation files' sound generator keys (soundgen, which name no record): land 83, land 0.3 2, land 0.5 6, land 0.7 2, left 81, left 0.5 3, left,, 2, moan 79, moan 0.1 1, moan 0.3 2, moan 0.4 3, moan 0.5 4, moan 0.5 1.0 2, moan 1.0 1, right 81, right 0.5 3, roar 68, scream 84, swimleft 4, swimright 4.

| Sound | File | Used by (the original) | Route and state in AmiWind | Row |
|---|---|---|---|---|
| alitMOAN | Cr\alit\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| alitROAR | Cr\alit\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| alitSCRM | Cr\alit\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Alma_att0 | Cr\alamlexia\alamATT01.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| Alma_hit0 | Cr\alamlexia\alamHIT01.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| Alma_hit1 | Cr\alamlexia\alamHIT02.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| alteration area | Fx\magic\altrA.wav | magic effect ASND x3; magic effect ASND (the school's) x14; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-own` partial; `spell-school` partial | plays |
| alteration bolt | Fx\magic\altrT.wav | magic effect BSND x3; magic effect BSND (the school's) x14; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-own` partial; `spell-school` partial | plays |
| alteration cast | Fx\magic\altrC.wav | magic effect CSND x3; magic effect CSND (the school's) x14; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-own` partial; `spell-school` partial | plays |
| alteration hit | Fx\magic\altrH.wav | magic effect HSND x3; magic effect HSND (the school's) x14; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94 | `spell-own` partial; `spell-school` partial | plays |
| Ambient Factory Ruins | Fx\envrn\factCREAK.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| ancestor ghost moan | Cr\ancghst\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ancestor ghost roar | Cr\ancghst\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ancestor ghost scream | Cr\ancghst\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| animalLARGEleft | Fx\FOOT\anmlLRGleft.wav | creature sound generator LeftFoot x8 | `creature-generators` plays | plays |
| animalLARGEright | Fx\FOOT\anmlLRGright.wav | creature sound generator RightFoot x8 | `creature-generators` plays | plays |
| animalSMALLleft | Fx\FOOT\anmlSMLleft.wav | creature sound generator LeftFoot x2 | `creature-generators` plays | plays |
| animalSMALLright | Fx\FOOT\anmlSMLright.wav | creature sound generator RightFoot x2 | `creature-generators` plays | plays |
| ash ghoul moan | Cr\ashgl\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ash ghoul roar | Cr\ashgl\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ash ghoul scream | Cr\ashgl\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| ash slave moan | Cr\ashslv\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ash slave roar | Cr\ashslv\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ash slave scream | Cr\ashslv\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| ash vampire moan | Cr\ashvamp\moan.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| ash vampire roar | Cr\ashvamp\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ash vampire scream | Cr\ashvamp\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| ash zombie moan | Cr\ashzm\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ash zombie roar | Cr\ashzm\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ash zombie scream | Cr\ashzm\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Ashstorm | Fx\envrn\wind_lt.wav | Morrowind.ini Weather.Ambient Loop Sound ID; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:207; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:318; OpenMW files/data-mw/scripts/omw/weather.lua:8 | `weather-loops` plays; `names` not-a-sound | plays |
| atroflame moan | Cr\atrofl\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| atroflame roar | Cr\atrofl\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| atroflame scream | Cr\atrofl\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| atrofrost moan | Cr\atrofr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| atrofrost roar | Cr\atrofr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| atrofrost scream | Cr\atrofr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| atrostorm moan | Cr\atrost\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| atrostorm roar | Cr\atrost\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| atrostorm scream | Cr\atrost\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| bear moan | Cr\bear\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| bear roar | Cr\bear\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| bear scream | Cr\bear\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| bell1 | Fx\envrn\bell1.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell2 | Fx\envrn\bell2.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell3 | Fx\envrn\bell3.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell4 | Fx\envrn\bell4.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell5 | Fx\envrn\bell5.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| bell6 | Fx\envrn\bell6.wav | script PlaySound3D | `script-sound-3d` partial | plays |
| Blight | Fx\envrn\wind_hvy.wav | Morrowind.ini Weather.Ambient Loop Sound ID; OpenMW apps/openmw/mwlua/contentbindings.cpp:490; OpenMW apps/openmw/mwlua/magicbindings.cpp:216; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:208; OpenMW files/data-mw/scripts/omw/weather.lua:8 | `weather-loops` plays; `names` not-a-sound | plays |
| BM big fire | Fx\bm_large_fire.wav | a light's sound | `lights` plays | plays |
| BM Blizzard | Fx\envrn\blight.wav | Morrowind.ini Weather.Ambient Loop Sound ID | `weather-loops` plays | plays |
| BM Nord attack | Fx\BM_nord_attack.wav | script PlaySound x3 | `script-sound` plays | plays |
| BM Nord attackF | Fx\BM_Nord_attack_F.wav | script PlaySound | `script-sound` plays | plays |
| BM pipe large | Fx\bm_pipe01.wav | script PlaySound x5 | `script-sound` plays | plays |
| BM pipe medium | Fx\bm_pipe00.wav | script PlaySound x7 | `script-sound` plays | plays |
| BM pipe small | Fx\bm_pipe02.wav | script PlaySound x7 | `script-sound` plays | plays |
| BM Sun | Fx\icecollapse.wav | script PlaySound | `script-sound` plays | plays |
| BM Wilderness | Fx\bm_amb00.wav | a region's ambient sound x5 | `regions` partial | plays |
| BM Wilderness2 | Fx\bm_amb01.wav | a region's ambient sound x4 | `regions` partial | plays |
| BM Wilderness3 | Fx\bm_amb02.wav | a region's ambient sound x3 | `regions` partial | plays |
| BM_Ice_Sheet | Fx\icecracking.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| boar moan | Cr\boar\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| boar roar | Cr\boar\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| boar scream | Cr\boar\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Boat Creak | Fx\envrn\dockCREAK.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Boat Hull | Fx\envrn\boat_waves.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Body Fall Large | Fx\bodyfallHVY.wav | creature sound generator Land x5 | `creature-generators` plays | plays |
| Body Fall Medium | Fx\bodyfallMED.wav | creature sound generator Land x3 | `creature-generators` plays | plays |
| Body Fall Small | Fx\bodyfallSML.wav | creature sound generator Land x4 | `creature-generators` plays | plays |
| bonelord moan | Cr\bnlrd\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| bonelord roar | Cr\bnlrd\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| bonelord scream | Cr\bnlrd\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| bonewalkerMOAN | Cr\bnwlk\moan.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| bonewalkerROAR | Cr\bnwlk\roar.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| bonewalkerSCRM | Cr\bnwlk\scrm.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| book close | Fx\item\bookclose.wav | OpenMW apps/openmw/mwgui/journalwindow.cpp:655; OpenMW files/data/scripts/omw/ui.lua:149 | `books-journal` missing | missing |
| book open | Fx\item\bookopen.wav | OpenMW files/data/scripts/omw/ui.lua:146 | `books-journal` missing | missing |
| book page | Fx\item\bookpag1.wav | OpenMW apps/openmw/mwgui/bookwindow.cpp:217; OpenMW apps/openmw/mwgui/journalwindow.cpp:439; OpenMW apps/openmw/mwgui/journalwindow.cpp:467; OpenMW apps/openmw/mwgui/journalwindow.cpp:499; OpenMW apps/openmw/mwgui/journalwindow.cpp:542; OpenMW apps/openmw/mwgui/journalwindow.cpp:558; 4 more | `books-journal` missing | missing |
| book page2 | Fx\item\bookpag2.wav | OpenMW apps/openmw/mwgui/bookwindow.cpp:206 | `books-journal` missing | missing |
| bowPull | Fx\item\bowpull.wav | an animation key meshes/xbase_anim.1st.kf; an animation key meshes/xbase_anim.kf; an animation key meshes/xbase_animkna.kf | `shots` plays | plays |
| bowShoot | Fx\item\bowshoot.wav | an animation key meshes/xbase_anim.1st.kf; an animation key meshes/xbase_anim.kf; an animation key meshes/xbase_animkna.kf | `shots` plays | plays |
| Bubbles | Fx\envrn\lava_flow2.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Cave Drip | Fx\envrn\cave_drip.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Cave Wind | Fx\envrn\cave_wind.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Cave_Waterfall | Fx\envrn\watrfallSML.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| cavein | Fx\REGN\rocks8.wav | script PlaySound | `script-sound` plays | plays |
| cent proj moan | Cr\centsphr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cent proj roar | Cr\centsphr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cent sphere moan | Cr\centsphr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cent sphere roar | Cr\centsphr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cent sphere scream | Cr\centsphr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| cent spider moan | Cr\centspd\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cent spider roar | Cr\centspd\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cent spider scream | Cr\centspd\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| cent steam fall | Cr\centstm\steamfall.wav | creature sound generator Land | `creature-generators` plays | plays |
| cent steam moan | Cr\centstm\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cent steam roar | Cr\centstm\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cent steam scream | Cr\centstm\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| chimes wood | Fx\envrn\woodchimes.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| clannfear moan | Cr\clannf\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| clannfear roar | Cr\clannf\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| clannfear scream | Cr\clannf\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| cliff racer moan | Cr\cliffr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| cliff racer roar | Cr\cliffr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| cliff racer scream | Cr\cliffr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| conjuration area | Fx\magic\conjA.wav | magic effect ASND; magic effect ASND (the school's) x31; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-own` partial; `spell-school` partial | plays |
| conjuration bolt | Fx\magic\conjT.wav | magic effect BSND; magic effect BSND (the school's) x31; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-own` partial; `spell-school` partial | plays |
| conjuration cast | Fx\magic\conjC.wav | magic effect CSND; magic effect CSND (the school's) x31; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-own` partial; `spell-school` partial | plays |
| conjuration hit | Fx\magic\conjH.wav | magic effect HSND; magic effect HSND (the school's) x31; OpenMW apps/openmw/mwmechanics/actors.cpp:226; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94; script PlaySound x11 | `spell-own` partial; `spell-school` partial; `enchanting` missing; `script-sound` plays | partly |
| corpDRAG | Cr\corp\corpDRAG.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| corpus stalker moan | Cr\corpstlk\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| corpus stalker roar | Cr\corpstlk\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| corpus stalker scream | Cr\corpstlk\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| corpuslameMOAN | Cr\corp\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| corpuslameROAR | Cr\corp\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| corpuslameSCRM | Cr\corp\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| critical damage | Fx\criticalDMG.wav | OpenMW apps/openmw/mwclass/npc.cpp:654; OpenMW apps/openmw/mwmechanics/combat.cpp:288 | `fight` plays | plays |
| crossbowPull | Fx\item\cbowpull.wav | an animation key meshes/xbase_anim.1st.kf; an animation key meshes/xbase_anim.kf; an animation key meshes/xbase_animkna.kf | `shots` plays | plays |
| crossbowShoot | Fx\item\cbowshoot.wav | an animation key meshes/xbase_anim.1st.kf; an animation key meshes/xbase_anim.kf; an animation key meshes/xbase_animkna.kf | `shots` plays | plays |
| crowd booing | Fx\boo.wav | script PlaySound x10 | `script-sound` plays | plays |
| Crystal Ringing | Fx\envrn\crystal1.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Daedric Chant | Fx\envrn\chant.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| daedroth moan | Cr\daed\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| daedroth roar | Cr\daed\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| daedroth scream | Cr\daed\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Dagoth Ur Moan | Cr\dagoth\Hit_DU016.wav | creature sound generator Roar | `creature-generators` plays | plays |
| Dagoth Ur Scream | Cr\dagoth\Hit_DU017.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Default Moan | Cr\alit\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| Default Roar | Cr\alit\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| Default Scream | Cr\alit\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| DefaultLand | Fx\bodyfallMED.wav | OpenMW apps/openmw/mwmechanics/character.cpp:2287 | `landing` plays | plays |
| DefaultLandWater | Fx\FOOT\splsh.wav | OpenMW apps/openmw/mwmechanics/character.cpp:2285 | `landing` plays | plays |
| destruction area | Fx\magic\destA.wav | magic effect ASND (the school's) x27; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-school` partial | plays |
| destruction bolt | Fx\magic\destT.wav | magic effect BSND (the school's) x27; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-school` partial | plays |
| destruction cast | Fx\magic\destC.wav | magic effect CSND (the school's) x27; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-school` partial | plays |
| destruction hit | Fx\magic\destH.wav | magic effect HSND (the school's) x27; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94 | `spell-school` partial | plays |
| Disarm Trap | Fx\disarm.wav | OpenMW apps/openmw/mwclass/container.cpp:177; OpenMW apps/openmw/mwclass/door.cpp:168; OpenMW apps/openmw/mwmechanics/security.cpp:117; script PlaySound; script PlaySound3D | `locks-traps` plays; `script-sound` plays; `script-sound-3d` partial | plays |
| Disarm Trap Fail | Fx\trans\lever.wav | OpenMW apps/openmw/mwclass/container.cpp:199; OpenMW apps/openmw/mwclass/door.cpp:180; OpenMW apps/openmw/mwmechanics/security.cpp:107 | `locks-traps` plays | plays |
| Dock Creak | Fx\envrn\dockCREAK.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Door Creaky Close | Fx\trans\drcreak_cls.wav | a door's closing sound x45 | `doors` partial | plays |
| Door Creaky Open | Fx\trans\drcreak_opn.wav | a door's opening sound x56; script PlaySound3D | `doors` partial; `script-sound-3d` partial | plays |
| Door Heavy Close | Fx\trans\drhvy_cls.wav | a door's closing sound x37 | `doors` partial | plays |
| Door Heavy Open | Fx\trans\drhvy_opn.wav | a door's opening sound x54 | `doors` partial | plays |
| Door Latched One Close | Fx\trans\drlatch_cls.wav | a door's closing sound x75 | `doors` partial | plays |
| Door Latched One Open | Fx\trans\drlatch_opn.wav | a door's opening sound x42 | `doors` partial | plays |
| Door Latched Two Close | Fx\trans\drlatch_cls2.wav | a door's closing sound x29 | `doors` partial | plays |
| Door Latched Two Open | Fx\trans\drlatch_opn2.wav | a door's opening sound x35 | `doors` partial | plays |
| Door Metal Close | Fx\trans\drmtl_cls.wav | a door's closing sound x18 | `doors` partial | plays |
| Door Metal Open | Fx\trans\drmtl_opn.wav | a door's opening sound x19 | `doors` partial | plays |
| Door Stone Close | Fx\trans\drstn_cls.wav | a door's closing sound x22; script PlaySound3D | `doors` partial; `script-sound-3d` partial | plays |
| Door Stone Open | Fx\trans\drstn_opn.wav | a door's opening sound x21; script PlayLoopSound3D x2; script PlaySound x9; script PlaySound3D x2; script PlaySound3DVP; script StopSound x2 | `doors` partial; `script-loop` partial; `script-sound` plays; `script-sound-3d` partial; `script-stop-ask` partial | plays |
| dremora moan | Cr\drem\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| dremora roar | Cr\drem\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| dremora scream | Cr\drem\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| dreugh moan | Cr\druegh\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| dreugh roar | Cr\druegh\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| dreugh scream | Cr\druegh\scrm.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| drgr moan | Cr\drgr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| drgr roar | Cr\drgr\roar.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| drgr scream | Cr\drgr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Drink | Fx\item\drink.wav | a door's opening sound; OpenMW apps/openmw/mwclass/potion.cpp:129 | `doors` partial; `drink-eat` plays | plays |
| drown | Fx\drown.wav | OpenMW apps/openmw/mwmechanics/actors.cpp:1041 | `drown` plays | plays |
| dwarven ghost moan | Cr\dwrvg\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| dwarven ghost roar | Cr\dwrvg\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| dwarven ghost scream | Cr\dwrvg\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Dwe_waterfall | Fx\envrn\watrfall.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Dwemer Door Close | Fx\trans\drfact_cls.wav | a door's closing sound x7; script PlaySound | `doors` partial; `script-sound` plays | plays |
| Dwemer Door Open | Fx\trans\drfact_opn.wav | a door's opening sound x5; script PlaySound x3; script PlaySound3D; script PlaySound3DVP x4 | `doors` partial; `script-sound` plays; `script-sound-3d` partial | plays |
| Dwemer Fan | Fx\envrn\Dwemer_Fan.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| enchant fail | Fx\magic\enchantFAIL.wav | OpenMW apps/openmw/mwgui/enchantingdialog.cpp:382; OpenMW apps/openmw/mwmechanics/recharge.cpp:84 | `enchanting` missing | missing |
| enchant success | Fx\magic\enchant.wav | OpenMW apps/openmw/mwgui/enchantingdialog.cpp:376; OpenMW apps/openmw/mwmechanics/recharge.cpp:78 | `enchanting` missing | missing |
| endboom1 | Fx\boom1.wav | an animation key meshes/i/xin_akulakhan00.kf | `object-movers` plays | plays |
| endboom2 | Fx\boom3.wav | an animation key meshes/i/xin_akulakhan00.kf | `object-movers` plays | plays |
| endboom3 | Fx\boom2.wav | an animation key meshes/i/xin_akulakhan00.kf | `object-movers` plays | plays |
| endboom4 | Fx\boom4.wav | an animation key meshes/i/xact_dwe_cavein00.kf; an animation key meshes/i/xin_akulakhan00.kf | `object-groups` missing; `object-movers` plays | partly |
| endrumble | Fx\envrn\endrumble.wav | script GetSoundPlaying; script PlayLoopSound3D | `script-stop-ask` partial; `script-loop` partial | plays |
| FabBossAlive | Cr\fabBoss\FabBossAlive.wav | script PlaySound | `script-sound` plays | plays |
| FabBossClank | Fx\FabBossClank.wav | an animation key meshes/r/xfabricant_imperfect.kf | `creature-keys` missing | missing |
| fabBossDead | Cr\fabBoss\FabBossDead.wav | creature sound generator Land | `creature-generators` plays | plays |
| FabBossGyro | Fx\FabBossGryo.wav | an animation key meshes/r/xfabricant_imperfect.kf | `creature-keys` missing | missing |
| fabBossLeft | Cr\fabBoss\FabBossStepLeft.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| fabBossRight | Cr\fabBoss\FabBossStepRight.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| FabBossRoar | Cr\fabBoss\FabBossRoar.wav | script PlaySound; creature sound generator Moan; creature sound generator Roar | `script-sound` plays; `creature-generators` plays | plays |
| FabBossWhir | Fx\FabBossWhir.wav | an animation key meshes/r/xfabricant_imperfect.kf | `creature-keys` missing | missing |
| FabHulkLeft | Cr\fabHulk\fabHulkFoot01.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| fabHulkMoan | Cr\fabHulk\fabHulkMoan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| FabHulkRight | Cr\fabHulk\fabHulkFoot02.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| fabHulkRoar | Cr\fabHulk\fabHulkRoar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| fabHulkScream | Cr\fabHulk\fabHulkScream.wav | creature sound generator Scream | `creature-generators` plays | plays |
| fabVermLeft | Cr\fabVerm\fabVermLeft.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| fabVermMoan | Cr\fabVerm\fabVermMoan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| fabVermRight | Cr\fabVerm\fabVermRight.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| fabVermRoar | Cr\fabVerm\fabVermRoar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| fabVermScream | Cr\fabVerm\fabVermScream.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Fire | Fx\envrn\fire.wav | a light's sound; script GetSoundPlaying x2; script PlayLoopSound3DVP x2 | `lights` plays; `script-stop-ask` partial; `script-loop` partial | plays |
| Fire 40 | Fx\envrn\fire.wav | a light's sound x52 | `lights` plays | plays |
| Fire 50 | Fx\envrn\fire.wav | a light's sound x37 | `lights` plays | plays |
| Flies | Fx\envrn\flies.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| FootBareLeft | Fx\FOOT\walkl_br.wav | OpenMW apps/openmw/mwclass/npc.cpp:77; creature sound generator LeftFoot x2 | `footsteps` plays; `creature-generators` plays | plays |
| FootBareRight | Fx\FOOT\walkr_br.wav | OpenMW apps/openmw/mwclass/npc.cpp:78; creature sound generator RightFoot | `footsteps` plays; `creature-generators` plays | plays |
| FootHeavyLeft | Fx\FOOT\walkl_hv.wav | OpenMW apps/openmw/mwclass/npc.cpp:83 | `footsteps` plays | plays |
| FootHeavyRight | Fx\FOOT\walkr_hv.wav | OpenMW apps/openmw/mwclass/npc.cpp:84 | `footsteps` plays | plays |
| FootLightLeft | Fx\FOOT\walkl_lt.wav | OpenMW apps/openmw/mwclass/npc.cpp:79 | `footsteps` plays | plays |
| FootLightRight | Fx\FOOT\walkr_lt.wav | OpenMW apps/openmw/mwclass/npc.cpp:80 | `footsteps` plays | plays |
| FootMedLeft | Fx\FOOT\walkl_md.wav | OpenMW apps/openmw/mwclass/npc.cpp:82 | `footsteps` plays | plays |
| FootMedRight | Fx\FOOT\walkr_md.wav | OpenMW apps/openmw/mwclass/npc.cpp:81 | `footsteps` plays | plays |
| FootWaterLeft | Fx\FOOT\swimLEFT.wav | OpenMW apps/openmw/mwclass/npc.cpp:75 | `footsteps` plays | plays |
| FootWaterRight | Fx\FOOT\swimRIGHT.wav | OpenMW apps/openmw/mwclass/npc.cpp:76 | `footsteps` plays | plays |
| frgiant moan | Cr\frgt\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| frgiant roar | Cr\frgt\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| frgiant scream | Cr\frgt\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| frgtLeft | Cr\frgt\frgtLeft.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| frgtRight | Cr\frgt\frgtRight.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| frost area | Fx\magic\frstA.wav | magic effect ASND | `spell-own` partial | plays |
| frost_bolt | Fx\magic\frstT.wav | magic effect BSND | `spell-own` partial | plays |
| frost_cast | Fx\magic\frstC.wav | magic effect CSND | `spell-own` partial | plays |
| frost_hit | Fx\magic\frstH.wav | magic effect HSND | `spell-own` partial | plays |
| ghostgate sound | Fx\envrn\forcefield.wav | script GetSoundPlaying; script PlayLoopSound3DVP; script StopSound | `script-stop-ask` partial; `script-loop` partial | plays |
| goblin large moan | Cr\gblnLRG\gblnLM.wav | creature sound generator Moan x4 | `creature-generators` plays | plays |
| goblin large roar | Cr\gblnLRG\gblnLR.wav | creature sound generator Roar x3 | `creature-generators` plays | plays |
| goblin large scream | Cr\gblnLRG\gblnLS.wav | creature sound generator Scream x4 | `creature-generators` plays | plays |
| goblin moan | Cr\gbln\gblnM.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| goblin roar | Cr\gbln\gblnR.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| goblin scream | Cr\gbln\gblnS.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| gold saint moan | Cr\gldsnt\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| gold saint roar | Cr\gldsnt\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| gold saint scream | Cr\gldsnt\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| gren moan | Cr\gren\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| gren roar | Cr\gren\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| gren scream | Cr\gren\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| greneat | Fx\eating.wav | an animation key meshes/r/xudyrfrykte.kf | `creature-keys` missing | missing |
| guar moan | Cr\guar\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| guar roar | Cr\guar\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| guar scream | Cr\guar\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Hand To Hand Hit | Fx\punch 1.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:527; OpenMW files/data-mw/scripts/omw/combat/local.lua:47 | `fight` plays | plays |
| Hand to Hand Hit 2 | Fx\punch 2.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:527 | `fight` plays | plays |
| Haunted | Fx\envrn\haunted.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Health Damage | Fx\body hit.wav | OpenMW apps/openmw/mwmechanics/character.cpp:2261; OpenMW apps/openmw/mwmechanics/combat.cpp:412; OpenMW apps/openmw/mwworld/worldimp.cpp:2424; OpenMW apps/openmw/mwworld/worldimp.cpp:2458; OpenMW files/data-mw/scripts/omw/combat/local.lua:110 | `fall-damage` plays; `fight` plays; `world-hurt` partial | plays |
| Heart | Fx\heart.wav | script GetSoundPlaying x3; script PlayLoopSound3D; script StopSound x2 | `script-stop-ask` partial; `script-loop` partial | plays |
| heartdead | Fx\heartdead.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| hearthit1 | Fx\hearthit1.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| hearthit2 | Fx\hearthit2.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| hearthit3 | Fx\hearthit3.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| hearthit4 | Fx\hearthit4.wav | an animation key meshes/r/xheart_akulakhan.kf | `heart` plays | plays |
| heartsunder | Fx\heart2.wav | script GetSoundPlaying x3; script PlayLoopSound3D; script StopSound x2 | `script-stop-ask` partial; `script-loop` partial | plays |
| Heavy Armor Hit | Fx\Heavy Armor Hit.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:148; OpenMW files/data-mw/scripts/omw/combat/local.lua:45 | `fight` plays | plays |
| hirc moan | Cr\hirc\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| hirc roar | Cr\hirc\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| hirc scream | Cr\hirc\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| howl1 | Fx\REGN\howl.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl2 | Fx\REGN\howl2.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl3 | Fx\REGN\howl3.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl4 | Fx\REGN\howl4.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl5 | Fx\REGN\howl5.wav | a region's ambient sound x3 | `regions` partial | plays |
| howl6 | Fx\REGN\howl6.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl7 | Fx\REGN\howl7.wav | a region's ambient sound x2 | `regions` partial | plays |
| howl8 | Fx\REGN\howl8.wav | a region's ambient sound x2 | `regions` partial | plays |
| hrkr moan | Cr\hrkr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| hrkr roar | Cr\hrkr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| hrkr scream | Cr\hrkr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| hrkRight | Cr\hrkr\hrkRight.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| ice troll moan | Cr\icet\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ice troll roar | Cr\icet\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ice troll scream | Cr\icet\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| illusion area | Fx\magic\illuA.wav | magic effect ASND (the school's) x12; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-school` partial | plays |
| illusion bolt | Fx\magic\illuT.wav | magic effect BSND (the school's) x12; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-school` partial | plays |
| illusion cast | Fx\magic\illuC.wav | magic effect CSND (the school's) x12; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-school` partial | plays |
| illusion hit | Fx\magic\illuH.wav | magic effect HSND (the school's) x12; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94 | `spell-school` partial | plays |
| Item Ammo Down | Fx\item\arrow2.wav | OpenMW apps/openmw/mwworld/store.cpp:921; OpenMW apps/openmw/mwworld/store.cpp:922 | `item-up-down` partial | plays |
| Item Ammo Up | Fx\item\arrow.wav | OpenMW apps/openmw/mwworld/store.cpp:921; OpenMW apps/openmw/mwworld/store.cpp:922 | `item-up-down` partial | plays |
| Item Apparatus Down | Fx\item\item.wav | OpenMW apps/openmw/mwclass/apparatus.cpp:76 | `item-up-down` partial | plays |
| Item Apparatus Up | Fx\item\item.wav | OpenMW apps/openmw/mwclass/apparatus.cpp:70 | `item-up-down` partial | plays |
| Item Armor Heavy Down | Fx\item\armrHVY.wav | OpenMW apps/openmw/mwclass/armor.cpp:213 | `item-up-down` partial | plays |
| Item Armor Heavy Up | Fx\item\armrHVY.wav | OpenMW apps/openmw/mwclass/armor.cpp:198 | `item-up-down` partial | plays |
| Item Armor Light Down | Fx\item\armrlite.wav | OpenMW apps/openmw/mwclass/armor.cpp:211 | `item-up-down` partial | plays |
| Item Armor Light Up | Fx\item\armrlite.wav | OpenMW apps/openmw/mwclass/armor.cpp:196 | `item-up-down` partial | plays |
| Item Armor Medium Down | Fx\item\armrmed.wav | OpenMW apps/openmw/mwclass/armor.cpp:212 | `item-up-down` partial | plays |
| Item Armor Medium Up | Fx\item\armrmed.wav | OpenMW apps/openmw/mwclass/armor.cpp:197 | `item-up-down` partial | plays |
| Item Book Down | Fx\item\bookclose.wav | OpenMW apps/openmw/mwclass/book.cpp:86 | `item-up-down` partial | plays |
| Item Book Up | Fx\item\bookopen.wav | OpenMW apps/openmw/mwclass/book.cpp:80; OpenMW apps/openmw/mwgui/bookwindow.cpp:146; OpenMW apps/openmw/mwgui/scrollwindow.cpp:116; OpenMW files/data/scripts/omw/ui.lua:148; OpenMW files/data/scripts/omw/ui.lua:152 | `item-up-down` partial; `books-journal` missing | partly |
| Item Clothes Down | Fx\item\clothes.wav | OpenMW apps/openmw/mwclass/clothing.cpp:134 | `item-up-down` partial | plays |
| Item Clothes Up | Fx\item\clothes.wav | OpenMW apps/openmw/mwclass/clothing.cpp:122; script PlaySound | `item-up-down` partial; `script-sound` plays | plays |
| Item Gold Down | Fx\item\money.wav | OpenMW apps/openmw/mwclass/misc.cpp:121 | `item-up-down` partial | plays |
| Item Gold Up | Fx\item\money.wav | OpenMW apps/openmw/mwclass/misc.cpp:111; OpenMW apps/openmw/mwgui/levelupdialog.cpp:390; OpenMW apps/openmw/mwgui/spellbuyingwindow.cpp:197; OpenMW apps/openmw/mwgui/tradewindow.cpp:479 | `item-up-down` partial; `controller` outside; `dialogue-services` missing; `barter-trade` plays | partly |
| Item Ingredient Down | Fx\item\item.wav | OpenMW apps/openmw/mwclass/ingredient.cpp:91 | `item-up-down` partial | plays |
| Item Ingredient Up | Fx\item\item.wav | OpenMW apps/openmw/mwclass/ingredient.cpp:85; OpenMW apps/openmw/mwworld/actionharvest.cpp:24 | `item-up-down` partial; `harvest` plays | plays |
| Item Lockpick Down | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/lockpick.cpp:88 | `item-up-down` partial | plays |
| Item Lockpick Up | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/lockpick.cpp:82 | `item-up-down` partial | plays |
| Item Misc Down | Fx\item\item.wav | OpenMW apps/openmw/mwclass/light.cpp:139; OpenMW apps/openmw/mwclass/misc.cpp:122 | `item-up-down` partial | plays |
| Item Misc Up | Fx\item\item.wav | OpenMW apps/openmw/mwclass/light.cpp:133; OpenMW apps/openmw/mwclass/misc.cpp:112 | `item-up-down` partial | plays |
| Item Potion Down | Fx\item\potion.wav | OpenMW apps/openmw/mwclass/potion.cpp:78 | `item-up-down` partial | plays |
| Item Potion Up | Fx\item\potion.wav | OpenMW apps/openmw/mwclass/potion.cpp:72 | `item-up-down` partial | plays |
| Item Probe Down | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/probe.cpp:87 | `item-up-down` partial | plays |
| Item Probe Up | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/probe.cpp:81 | `item-up-down` partial | plays |
| Item Repair Down | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/repair.cpp:77 | `item-up-down` partial | plays |
| Item Repair Up | Fx\item\shrtblad.wav | OpenMW apps/openmw/mwclass/repair.cpp:71; OpenMW apps/openmw/mwgui/repair.cpp:66; OpenMW apps/openmw/mwmechanics/repair.cpp:107 | `item-up-down` partial; `repair-self` plays | plays |
| Item Ring Down | Fx\item\ring.wav | OpenMW apps/openmw/mwclass/clothing.cpp:133 | `item-up-down` partial | plays |
| Item Ring Up | Fx\item\ring.wav | OpenMW apps/openmw/mwclass/clothing.cpp:121 | `item-up-down` partial | plays |
| Item Weapon Blunt Down | Fx\item\axeAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:902; OpenMW apps/openmw/mwworld/store.cpp:904; OpenMW apps/openmw/mwworld/store.cpp:906; OpenMW apps/openmw/mwworld/store.cpp:910; OpenMW apps/openmw/mwworld/store.cpp:912; OpenMW apps/openmw/mwworld/store.cpp:919 | `item-up-down` partial | plays |
| Item Weapon Blunt Up | Fx\item\axeOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:902; OpenMW apps/openmw/mwworld/store.cpp:904; OpenMW apps/openmw/mwworld/store.cpp:906; OpenMW apps/openmw/mwworld/store.cpp:910; OpenMW apps/openmw/mwworld/store.cpp:912; OpenMW apps/openmw/mwworld/store.cpp:919 | `item-up-down` partial | plays |
| Item Weapon Bow Down | Fx\item\bowAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:914 | `item-up-down` partial | plays |
| Item Weapon Bow Up | Fx\item\bowOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:914 | `item-up-down` partial | plays |
| Item Weapon Crossbow Down | Fx\item\cbowAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:916 | `item-up-down` partial | plays |
| Item Weapon Crossbow Up | Fx\item\cbowOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:916 | `item-up-down` partial | plays |
| Item Weapon Longblade Down | Fx\item\longbladAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:898; OpenMW apps/openmw/mwworld/store.cpp:900 | `item-up-down` partial | plays |
| Item Weapon Longblade Up | Fx\item\longbladOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:898; OpenMW apps/openmw/mwworld/store.cpp:900 | `item-up-down` partial | plays |
| Item Weapon Shortblade Down | Fx\item\shrtbladAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:896 | `item-up-down` partial | plays |
| Item Weapon Shortblade Up | Fx\item\shrtbladOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:896 | `item-up-down` partial | plays |
| Item Weapon Spear Down | Fx\item\spearAWAY.wav | OpenMW apps/openmw/mwworld/store.cpp:908 | `item-up-down` partial | plays |
| Item Weapon Spear Up | Fx\item\spearOUT.wav | OpenMW apps/openmw/mwworld/store.cpp:908 | `item-up-down` partial | plays |
| kagouti moan | Cr\kgout\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kagouti roar | Cr\kgout\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kagouti scream | Cr\kgout\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| kwama forager slither | Cr\kwamf\slither.wav | creature sound generator Land | `creature-generators` plays | plays |
| kwamaF left | Cr\kwamf\slither.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| kwamaF right | Cr\kwamf\slither.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| kwamF moan | Cr\kwamf\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kwamF roar | Cr\kwamf\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kwamF scream | Cr\kwamf\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| kwamQ moan | Cr\kwanq\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kwamQ roar | Cr\kwanq\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kwamQ scream | Cr\kwanq\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| kwamWK moan | Cr\kwamwk\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kwamWK roar | Cr\kwamwk\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kwamWK scream | Cr\kwamwk\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| kwamWR moan | Cr\kwamwr\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| kwamWR roar | Cr\kwamwr\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| kwamWR scream | Cr\kwamwr\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Lava Layer | Fx\envrn\lava_flow.wav | script GetSoundPlaying x2; script PlayLoopSound3DVP x2 | `script-stop-ask` partial; `script-loop` partial | plays |
| lich lord moan | Cr\lchlrd\lchlrdM.wav | creature sound generator Moan | `creature-generators` plays | plays |
| lich lord roar | Cr\lchlrd\lchlrdR.wav | creature sound generator Roar | `creature-generators` plays | plays |
| lich lord scream | Cr\lchlrd\lchlrdS.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Light Armor Hit | Fx\Light Armor Hit.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:144; OpenMW files/data-mw/scripts/omw/combat/local.lua:41 | `fight` plays | plays |
| LockedChest | Fx\trans\contnr_lokd.wav | OpenMW apps/openmw/mwclass/container.cpp:206 | `locks-traps` plays | plays |
| LockedDoor | Fx\trans\drlatch_lokd.wav | OpenMW apps/openmw/mwclass/door.cpp:114; script PlaySound x8 | `locks-traps` plays; `script-sound` plays | plays |
| Machinery | Fx\envrn\factory.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| magic sound | Fx\magic\sound.wav | OpenMW apps/openmw/mwmechanics/spelleffects.cpp:1062; OpenMW apps/openmw/mwmechanics/spelleffects.cpp:430 | `sound-effect` missing | missing |
| Medium Armor Hit | Fx\Medium Armor Hit.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:146; OpenMW files/data-mw/scripts/omw/combat/local.lua:43 | `fight` plays | plays |
| Menu Click | Fx\menu click.wav | OpenMW apps/openmw/mwgui/alchemywindow.cpp:561; OpenMW apps/openmw/mwgui/alchemywindow.cpp:620; OpenMW apps/openmw/mwgui/dialogue.cpp:182; OpenMW apps/openmw/mwgui/dialogue.cpp:297; OpenMW apps/openmw/mwgui/dialogue.cpp:303; OpenMW apps/openmw/mwgui/dialogue.cpp:309; 26 more | `controller` outside; `menu-click` partial; `lua-buttons` outside | plays |
| Menu Size | Fx\Maximize.wav | OpenMW apps/openmw/mwgui/windowmanagerimp.cpp:999 | `menu-size` missing | missing |
| miss | Fx\miss.wav | OpenMW files/data-mw/scripts/omw/combat/local.lua:120 | `fight` plays | plays |
| MournDayAmb | Fx\envrn\MournExtAmb.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| MournGates | Fx\envrn\MournGatesOpen.wav | a door's opening sound x3 | `doors` partial | plays |
| MournGatesClose | Fx\envrn\MournGatesClose.wav | a door's closing sound x3 | `doors` partial | plays |
| MournNightAmb | Fx\envrn\MournExtAmbN.wav | script GetSoundPlaying x2; script PlayLoopSound3DVP x2 | `script-stop-ask` partial; `script-loop` partial | plays |
| MournSpray | Fx\envrn\MournFountain.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| MournTempleAmb | Fx\envrn\MournTempleAmb.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| mud bubbles | Fx\envrn\mudbubbles.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| mudcrab moan | Cr\mdcrb\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| mudcrab roar | Cr\mdcrb\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| mudcrab scream | Cr\mdcrb\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| mysticism area | Fx\magic\mystA.wav | a door's closing sound x3; a door's opening sound x3; magic effect ASND x3; magic effect ASND (the school's) x13; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `doors` partial; `spell-own` partial; `spell-school` partial | plays |
| mysticism bolt | Fx\magic\mystT.wav | magic effect BSND x3; magic effect BSND (the school's) x13; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-own` partial; `spell-school` partial | plays |
| mysticism cast | Fx\magic\mystC.wav | dialogue result PlaySound x3; magic effect CSND x3; magic effect CSND (the school's) x13; OpenMW apps/openmw/mwgui/travelwindow.cpp:191; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92; script PlaySound | `dialogue-result` plays; `spell-own` partial; `spell-school` partial; `dialogue-services` missing; `script-sound` plays | partly |
| mysticism hit | Fx\magic\mystH.wav | magic effect HSND x3; magic effect HSND (the school's) x13; OpenMW apps/openmw/mwgui/spellcreationdialog.cpp:663; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94 | `spell-own` partial; `spell-school` partial; `dialogue-services` missing | partly |
| netchBET moan | Cr\ntchbt\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| netchBET roar | Cr\ntchbt\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| netchBET scream | Cr\ntchbt\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| netchBUL moan | Cr\ntchbl\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| netchBUL roar | Cr\ntchbl\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| netchBUL scream | Cr\ntchbl\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| nix hound moan | Cr\nix\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| nix hound roar | Cr\nix\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| nix hound scream | Cr\nix\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| ogrim moan | Cr\ogrim\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| ogrim roar | Cr\ogrim\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| ogrim scream | Cr\ogrim\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| oil bubbly | Fx\envrn\mudbubbles.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Open Lock | Fx\trans\chain_pul2.wav | OpenMW apps/openmw/mwmechanics/security.cpp:67; OpenMW apps/openmw/mwmechanics/spelleffects.cpp:1281; OpenMW apps/openmw/mwmechanics/spelleffects.cpp:1307; OpenMW files/data-mw/scripts/omw/spellcasting/lockable.lua:45; OpenMW files/data-mw/scripts/omw/spellcasting/lockable.lua:59; script PlaySound x2; 1 more | `locks-traps` plays; `script-sound` plays; `script-sound-3d` partial | plays |
| Open Lock Fail | Fx\trans\lever.wav | OpenMW apps/openmw/mwmechanics/security.cpp:57; OpenMW apps/openmw/mwmechanics/spelleffects.cpp:1317; OpenMW files/data-mw/scripts/omw/spellcasting/lockable.lua:64 | `locks-traps` plays | plays |
| potion fail | Fx\item\potionFAIL.wav | OpenMW apps/openmw/mwgui/alchemywindow.cpp:155 | `potion-made` plays | plays |
| potion success | Fx\item\potion.wav | OpenMW apps/openmw/mwgui/alchemywindow.cpp:145 | `potion-made` plays | plays |
| power hummer | Fx\envrn\forcefield.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Power Light | Fx\envrn\power_light.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Power light 50 | Fx\envrn\power_light.wav | a light's sound x8 | `lights` plays | plays |
| Rain | Fx\envrn\rain.wav | Morrowind.ini Weather.Rain Loop Sound ID; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:205; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:304 | `weather-loops` plays; `names` not-a-sound | plays |
| rain heavy | Fx\envrn\rainHVY.wav | Morrowind.ini Weather.Rain Loop Sound ID | `weather-loops` plays | plays |
| rat moan | Cr\rat\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| rat roar | Cr\rat\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| rat scream | Cr\rat\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| Repair | Fx\item\repair.wav | OpenMW apps/openmw/mwgui/merchantrepair.cpp:161; OpenMW apps/openmw/mwgui/repair.hpp:26; OpenMW apps/openmw/mwlua/types/servicesoffered.hpp:13; OpenMW apps/openmw/mwlua/types/types.cpp:36; OpenMW apps/openmw/mwlua/uibindings.cpp:57; OpenMW apps/openmw/mwmechanics/repair.cpp:75 | `merchant-repair` plays; `names` not-a-sound; `repair-self` plays | plays |
| repair fail | Fx\item\repairFAIL.wav | OpenMW apps/openmw/mwmechanics/repair.cpp:80 | `repair-self` plays | plays |
| restoration area | Fx\magic\restA.wav | magic effect ASND x7; magic effect ASND (the school's) x28; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:90 | `spell-own` partial; `spell-school` partial | plays |
| restoration bolt | Fx\magic\restT.wav | magic effect BSND x7; magic effect BSND (the school's) x28; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:91 | `spell-own` partial; `spell-school` partial | plays |
| restoration cast | Fx\magic\restC.wav | magic effect CSND x7; magic effect CSND (the school's) x28; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:92 | `spell-own` partial; `spell-school` partial | plays |
| restoration hit | Fx\magic\restH.wav | magic effect HSND x7; magic effect HSND (the school's) x28; OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:94; script PlaySound | `spell-own` partial; `spell-school` partial; `script-sound` plays | plays |
| riek moan | Cr\riek\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| riek roar | Cr\riek\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| riek scream | Cr\riek\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| RightM | Fx\FOOT\walkr_md.wav | an animation key meshes/r/xdaedroth.kf | `creature-keys` missing | missing |
| rmnt moan | Cr\rmnt\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| rmnt roar | Cr\rmnt\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| rmnt scream | Cr\rmnt\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| rock and roll | Fx\REGN\rocks4.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| rocks1 | Fx\REGN\rocks1.wav | a door's closing sound; a door's opening sound; a region's ambient sound x3 | `doors` partial; `regions` partial | plays |
| rocks2 | Fx\REGN\rocks2.wav | a door's opening sound; a region's ambient sound x3 | `doors` partial; `regions` partial | plays |
| rocks3 | Fx\REGN\rocks3.wav | a region's ambient sound x3 | `regions` partial | plays |
| rocks4 | Fx\REGN\rocks4.wav | a door's closing sound; a door's opening sound; a region's ambient sound x3 | `doors` partial; `regions` partial | plays |
| rocks5 | Fx\REGN\rocks5.wav | a region's ambient sound x3 | `regions` partial | plays |
| rocks6 | Fx\REGN\rocks6.wav | a region's ambient sound x3 | `regions` partial | plays |
| rocks7 | Fx\REGN\rocks7.wav | a region's ambient sound x3 | `regions` partial | plays |
| rocks8 | Fx\REGN\rocks8.wav | a region's ambient sound x3 | `regions` partial | plays |
| ropebridge | Fx\envrn\bridgebreak.wav | an animation key meshes/i/xin_dagoth_bridge00.kf | `object-movers` plays | plays |
| rumble1 | Fx\REGN\rumble.wav | a region's ambient sound x3 | `regions` partial | plays |
| rumble2 | Fx\REGN\rumble2.wav | a region's ambient sound x3 | `regions` partial | plays |
| rumble3 | Fx\REGN\rumble3.wav | a region's ambient sound x3 | `regions` partial | plays |
| rumble4 | Fx\REGN\rumble4.wav | a region's ambient sound x3 | `regions` partial | plays |
| scamp moan | Cr\scamp\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| scamp roar | Cr\scamp\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| scamp scream | Cr\scamp\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| scrib moan | Cr\scrib\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| scrib roar | Cr\scrib\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| scrib scream | Cr\scrib\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| scribLEFT | Cr\scrib\scribLEFT.wav | creature sound generator LeftFoot x2 | `creature-generators` plays | plays |
| scribRIGHT | Cr\scrib\scribRIGHT.wav | creature sound generator RightFoot x2 | `creature-generators` plays | plays |
| scroll | Fx\item\bookpag2.wav | OpenMW apps/openmw/mwgui/scrollwindow.hpp:26; OpenMW apps/openmw/mwlua/uibindings.cpp:54; OpenMW files/data/scripts/omw/ui.lua:153 | `names` not-a-sound; `books-journal` missing | missing |
| shalk moan | Cr\shalk\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| shalk roar | Cr\shalk\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| shock area | Fx\magic\shokA.wav | magic effect ASND | `spell-own` partial | plays |
| shock bolt | Fx\magic\shokT.wav | magic effect BSND; script PlaySound | `spell-own` partial; `script-sound` plays | plays |
| shock cast | Fx\magic\shokC.wav | magic effect CSND | `spell-own` partial | plays |
| shock hit | Fx\magic\shokH.wav | magic effect HSND | `spell-own` partial | plays |
| Silt_1 | Cr\silt\silt01.wav | an animation key meshes/r/xsiltstrider.kf | `object-idle` plays | plays |
| Silt_2 | Cr\silt\silt02.wav | an animation key meshes/r/xsiltstrider.kf | `object-idle` plays | plays |
| Silt_3 | Cr\silt\silt03.wav | an animation key meshes/r/xsiltstrider.kf | `object-groups` missing | missing |
| SkaalAttackNoise | Fx\SkaalWolfAttack.wav | script PlayLoopSound3D; script StopSound | `script-loop` partial; `script-stop-ask` partial | plays |
| skeleton moan | Cr\skel\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| skeleton roar | Cr\skel\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| skeleton scream | Cr\skel\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| skillraise | Fx\inter\levelUP.wav | OpenMW files/data-mw/scripts/omw/playerskillhandlers.lua:101 | `skill-raise` plays | plays |
| slaughterfish moan | Cr\slfish\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| slaughterfish roar | Cr\slfish\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| slaughterfish scream | Cr\slfish\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| sludgeworm fall | Cr\sludge\sludgeFALL.wav | creature sound generator Land x3 | `creature-generators` plays | plays |
| sludgeworm left | Cr\sludge\sludgeLEFT.wav | creature sound generator LeftFoot x3 | `creature-generators` plays | plays |
| sludgeworm moan | Cr\sludge\slydgeM.wav | creature sound generator Moan x3 | `creature-generators` plays | plays |
| sludgeworm right | Cr\sludge\sludgeRIGHT.wav | creature sound generator RightFoot x3 | `creature-generators` plays | plays |
| sludgeworm roar | Cr\sludge\sludgeR.wav | creature sound generator Roar x3 | `creature-generators` plays | plays |
| sludgeworm scream | Cr\sludge\sludgeS.wav | creature sound generator Scream x3 | `creature-generators` plays | plays |
| SothaAmbient | Fx\envrn\SothaAmbient.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| SothaBladeRoll | Fx\envrn\lava_flow.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| SothaDoorClose | Fx\envrn\SothaDoorClose.wav | an animation key meshes/i/xact_sotha_door.kf; an animation key meshes/i/xact_sotha_mach_door.kf; an animation key meshes/i/xact_sotha_oilbridge.kf; an animation key meshes/i/xact_sotha_pre_door.kf | `object-groups` missing | missing |
| SothaDoorOpen | Fx\envrn\SothaDoorOpen.wav | an animation key meshes/i/xact_sotha_door.kf; an animation key meshes/i/xact_sotha_mach_door.kf; an animation key meshes/i/xact_sotha_oilbridge.kf; an animation key meshes/i/xact_sotha_pre_door.kf | `object-groups` missing | missing |
| SothaFabMachine | Fx\envrn\SothaFabMachine.wav | script PlaySound | `script-sound` plays | plays |
| SothaGear | Fx\envrn\SothaGear.wav | an animation key meshes/i/xact_sotha_oilbridge.kf; script GetSoundPlaying; script PlayLoopSound3DVP | `object-groups` missing; `script-stop-ask` partial; `script-loop` partial | partly |
| SothaGiantBlade | Fx\envrn\SothaGiantBlade.wav | an animation key meshes/i/act_sotha_dicer.nif | `object-groups` missing | missing |
| SothaLab | Fx\envrn\SothaLabAmbient.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| SothaLever | Fx\envrn\SothaLever.wav | an animation key meshes/i/xact_sotha_lever.kf; script PlaySound | `object-groups` missing; `script-sound` plays | partly |
| SothaSpark | Fx\envrn\SothaSparks.wav | a light's sound x2; script GetSoundPlaying; script PlayLoopSound3DVP | `lights` plays; `script-stop-ask` partial; `script-loop` partial | plays |
| SothaSpikes | Fx\envrn\SothaSpikes.wav | an animation key meshes/i/xact_sotha_spikes.kf | `object-idle` plays | plays |
| Sound Test | Fx\Jetsons Doorbell.wav (no file) | script PlaySound; script PlaySound3D; script PlaySound3DVP; script PlaySoundVP | `script-sound` plays; `script-sound-3d` partial; `script-sound-vp` partial | plays |
| Sound Test Loop | Fx\enghum.wav | script GetSoundPlaying; script PlayLoopSound3D; script PlayLoopSound3DVP; script StopSound | `script-stop-ask` partial; `script-loop` partial | plays |
| Spell Failure Alteration | Fx\magic\altrFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Conjuration | Fx\magic\conjFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Destruction | Fx\magic\destFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Illusion | Fx\magic\illuFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Mysticism | Fx\magic\mystFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| Spell Failure Restoration | Fx\magic\restFAIL.wav | OpenMW files/data-mw/scripts/omw/esmfallbacks.lua:93 | `spell-school` partial | plays |
| spiderATTACK1 | Cr\centspd\spidATTACK1.wav | an animation key meshes/r/xg_centurionspider.kf | `creature-keys` missing | missing |
| spiderATTACK2 | Cr\centspd\spidATTACK2.wav | an animation key meshes/r/xg_centurionspider.kf | `creature-keys` missing | missing |
| spiderLEFT | Cr\centspd\spidLEFT.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| spiderRIGHT | Cr\centspd\spidRIGHT.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| Spirit Ambient Voices | Fx\envrn\hauntedWHSPR.wav | script GetSoundPlaying; script PlayLoopSound3DVP; script PlaySound | `script-stop-ask` partial; `script-loop` partial; `script-sound` plays | plays |
| spriggan moan | Cr\sggn\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| spriggan roar | Cr\sggn\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| spriggan scream | Cr\sggn\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| sprigganmagic | Fx\sggnmagic.wav | an animation key meshes/xspriggan_summon.kf | `placed-objects` missing | missing |
| Steam | Fx\envrn\steam.wav | an animation key meshes/i/xact_sotha_steam00.kf; script GetSoundPlaying; script PlayLoopSound3DVP; script PlaySound | `object-groups` missing; `script-stop-ask` partial; `script-loop` partial; `script-sound` plays | partly |
| steamATTACK1 | Cr\centstm\steamATTACK.wav | an animation key meshes/r/xsphere_centurions.kf; an animation key meshes/r/xspherearcher.kf | `creature-keys` missing | missing |
| steamATTACK2 | Cr\centstm\steamATTACK2.wav | an animation key meshes/r/xsphere_centurions.kf; an animation key meshes/r/xspherearcher.kf | `creature-keys` missing | missing |
| steamLEFT | Cr\centstm\steamLEFT.wav | creature sound generator LeftFoot | `creature-generators` plays | plays |
| steamRIGHT | Cr\centstm\steamRIGHT.wav | creature sound generator RightFoot | `creature-generators` plays | plays |
| steamROLL | Cr\centsphr\steamROLL.wav | an animation key meshes/r/xsphere_centurions.kf; an animation key meshes/r/xspherearcher.kf | `creature-keys` missing | missing |
| Stone Door Open 1 | Fx\Stone01.wav | script PlaySound | `script-sound` plays | plays |
| StoneSound | Fx\BMstone.wav | script PlaySound x6 | `script-sound` plays | plays |
| Swallow | Fx\item\swallow.wav | a door's opening sound; OpenMW apps/openmw/mwclass/ingredient.cpp:78 | `doors` partial; `drink-eat` plays | plays |
| Swim Left | Fx\FOOT\swimLEFT.wav | OpenMW apps/openmw/mwclass/npc.cpp:73; creature sound generator SwimLeft | `footsteps` plays; `creature-generators` plays | plays |
| Swim Right | Fx\FOOT\swimRIGHT.wav | OpenMW apps/openmw/mwclass/npc.cpp:74; creature sound generator SwimRight | `footsteps` plays; `creature-generators` plays | plays |
| SwishL | Fx\swoosh 3.wav | an animation key meshes/r/xatronach_fire.kf; an animation key meshes/r/xatronach_frost.kf; an animation key meshes/r/xatronach_storm.kf; an animation key meshes/r/xclannfear_daddy.kf; an animation key meshes/r/xdagothr.kf; an animation key meshes/r/xduskyalit.kf; 11 more | `creature-keys` missing | missing |
| SwishM | Fx\swoosh 1.wav | an animation key meshes/r/xancestorghost.kf; an animation key meshes/r/xashghoul.kf; an animation key meshes/r/xashslave.kf; an animation key meshes/r/xashvampire.kf; an animation key meshes/r/xashzombie.kf; an animation key meshes/r/xbonelord.kf; 18 more | `creature-keys` missing | missing |
| SwishS | Fx\swoosh 2.wav | an animation key meshes/r/xkwama forager.kf; an animation key meshes/r/xminescrib.kf; an animation key meshes/r/xpackrat.kf; an animation key meshes/r/xrust rat.kf; an animation key meshes/r/xshalk.kf | `creature-keys` missing | missing |
| Thunder0 | Fx\envrn\thndr_cls3.wav | Morrowind.ini Weather.Thunder Sound ID N; script PlaySound | `thunder` plays; `script-sound` plays | plays |
| Thunder1 | Fx\_Thunder0.wav | Morrowind.ini Weather.Thunder Sound ID N; script PlaySound x6 | `thunder` plays; `script-sound` plays | plays |
| Thunder2 | Fx\_Thunder1.wav | Morrowind.ini Weather.Thunder Sound ID N; script PlaySound x10 | `thunder` plays; `script-sound` plays | plays |
| Thunder3 | Fx\envrn\thndr_far2.wav | Morrowind.ini Weather.Thunder Sound ID N | `thunder` plays | plays |
| ThunderClap | Fx\_Thunder1.wav | script PlaySound x2 | `script-sound` plays | plays |
| Torch Out | Fx\envrn\trch_out.wav | OpenMW apps/openmw/mwmechanics/actors.cpp:1145; script PlaySound3D | `torch-out` plays; `script-sound-3d` partial | plays |
| Underwater | Fx\envrn\undrwatr.wav | OpenMW apps/openmw/mwsound/soundmanagerimp.cpp:1209 | `underwater` plays | plays |
| Water Layer | Fx\envrn\watr_wave.wav | Morrowind.ini Water.NearWaterIndoorID; Morrowind.ini Water.NearWaterOutdoorID | `near-water` partial | plays |
| waterfall small | Fx\envrn\watrfallSML.wav | script GetSoundPlaying; script PlayLoopSound3DVP | `script-stop-ask` partial; `script-loop` partial | plays |
| Weapon Swish | Fx\swoosh 1.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3070 | `fight` plays | plays |
| were moan | Cr\were\moan.wav | creature sound generator Moan x2 | `creature-generators` plays | plays |
| were roar | Cr\were\roar.wav | creature sound generator Roar x2 | `creature-generators` plays | plays |
| were scream | Cr\were\scrm.wav | creature sound generator Scream x2 | `creature-generators` plays | plays |
| werehowl | Fx\werehowl.wav | an animation key meshes/xwere_morph.kf; an animation key meshes/xwere_morph01.kf | `placed-objects` missing | missing |
| wind calm1 | Fx\REGN\wndCALM.wav | a region's ambient sound x8 | `regions` partial | plays |
| wind calm2 | Fx\REGN\wndCALM2.wav | a region's ambient sound x8 | `regions` partial | plays |
| wind calm3 | Fx\REGN\wndCALM3.wav | a region's ambient sound x8 | `regions` partial | plays |
| wind calm4 | Fx\REGN\wndCALM4.wav | a region's ambient sound x9 | `regions` partial | plays |
| wind calm5 | Fx\REGN\wndCALM5.wav | a region's ambient sound x8 | `regions` partial | plays |
| wind des1 | Fx\REGN\wndDES.wav | a region's ambient sound x4 | `regions` partial | plays |
| wind des2 | Fx\REGN\wndDES2.wav | a region's ambient sound x4 | `regions` partial | plays |
| wind des3 | Fx\REGN\wndDES3.wav | a region's ambient sound x4 | `regions` partial | plays |
| wind des4 | Fx\REGN\wndDES4.wav | a region's ambient sound x4 | `regions` partial | plays |
| wind low1 | Fx\REGN\wndLOW.wav | a region's ambient sound x2 | `regions` partial | plays |
| wind low2 | Fx\REGN\wndLOW2.wav | a region's ambient sound x2 | `regions` partial | plays |
| wind low3 | Fx\REGN\wndLOW3.wav | a region's ambient sound x2 | `regions` partial | plays |
| wind trees1 | Fx\REGN\wndTREE.wav | a region's ambient sound x7 | `regions` partial | plays |
| wind trees2 | Fx\REGN\wndTREE2.wav | a region's ambient sound x5 | `regions` partial | plays |
| wind trees3 | Fx\REGN\wndTREE3.wav | a region's ambient sound x5 | `regions` partial | plays |
| wind trees4 | Fx\REGN\wndTREE4.wav | a region's ambient sound x9 | `regions` partial | plays |
| wind trees5 | Fx\REGN\wndTREE5.wav | a region's ambient sound x6 | `regions` partial | plays |
| wind trees6 | Fx\REGN\wndTREE6.wav | a region's ambient sound x6 | `regions` partial | plays |
| wind trees7 | Fx\REGN\wndTREES7.wav | a region's ambient sound x6 | `regions` partial | plays |
| WindBag | Fx\BMWind.wav | script PlaySound | `script-sound` plays | plays |
| winged twil moan | Cr\wngtwl\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| winged twil roar | Cr\wngtwl\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| winged twil scream | Cr\wngtwl\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| wolf moan | Cr\wolf\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| wolf roar | Cr\wolf\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| wolf scream | Cr\wolf\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| WolfActivator1 | Cr\were\wolf pissed 10.wav | OpenMW apps/openmw/mwclass/activator.hpp:41 | `werewolf` missing | missing |
| WolfContainer1 | Cr\were\wolf pissed 03.wav | OpenMW apps/openmw/mwclass/container.hpp:55 | `werewolf` missing | missing |
| WolfContainer2 | Cr\were\wolf pissed 12.wav | OpenMW apps/openmw/mwclass/container.hpp:55 | `werewolf` missing | missing |
| WolfCreature1 | Cr\were\wolf pissed 02.wav | OpenMW apps/openmw/mwclass/creature.hpp:73 | `werewolf` missing | missing |
| WolfCreature2 | Cr\were\wolf pissed 10.wav | OpenMW apps/openmw/mwclass/creature.hpp:73 | `werewolf` missing | missing |
| WolfCreature3 | Cr\were\wolf pissed 07.wav | OpenMW apps/openmw/mwclass/creature.hpp:73 | `werewolf` missing | missing |
| WolfEquip1 | Cr\were\wolf growl 14.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` missing | missing |
| WolfEquip2 | Cr\were\wolf growl 01.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` missing | missing |
| WolfEquip3 | Cr\were\wolf growl 09.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` missing | missing |
| WolfEquip4 | Cr\were\wolf growl 12.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` missing | missing |
| WolfEquip5 | Cr\were\wolf growl 03.wav | OpenMW apps/openmw/mwmechanics/character.cpp:1486 | `werewolf` missing | missing |
| WolfHit1 | Cr\were\wolf hit 01.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:520 | `werewolf` missing | missing |
| WolfHit2 | Cr\were\wolf hit 02.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:520 | `werewolf` missing | missing |
| WolfHit3 | Cr\were\wolf hit 03.wav | OpenMW apps/openmw/mwmechanics/combat.cpp:520 | `werewolf` missing | missing |
| wolfhowl | Fx\wolfhowl.wav | an animation key meshes/r/xhircinewolf.kf; an animation key meshes/r/xiceminion.kf; an animation key meshes/r/xiceminion2.kf; an animation key meshes/r/xwolf_black.kf; an animation key meshes/r/xwolf_red.kf; an animation key meshes/r/xwolf_white.kf | `creature-keys` missing | missing |
| WolfItem1 | Cr\were\wolf pissed 02.wav | OpenMW apps/openmw/mwclass/apparatus.hpp:28; OpenMW apps/openmw/mwclass/armor.hpp:28; OpenMW apps/openmw/mwclass/book.hpp:26; OpenMW apps/openmw/mwclass/clothing.hpp:26; OpenMW apps/openmw/mwclass/ingredient.hpp:26; OpenMW apps/openmw/mwclass/light.hpp:41; 6 more | `werewolf` missing | missing |
| WolfItem2 | Cr\were\wolf pissed 03.wav | OpenMW apps/openmw/mwclass/apparatus.hpp:28; OpenMW apps/openmw/mwclass/armor.hpp:28; OpenMW apps/openmw/mwclass/book.hpp:26; OpenMW apps/openmw/mwclass/clothing.hpp:26; OpenMW apps/openmw/mwclass/ingredient.hpp:26; OpenMW apps/openmw/mwclass/light.hpp:41; 6 more | `werewolf` missing | missing |
| WolfItem3 | Cr\were\wolf pissed 07.wav | OpenMW apps/openmw/mwclass/apparatus.hpp:28; OpenMW apps/openmw/mwclass/armor.hpp:28; OpenMW apps/openmw/mwclass/book.hpp:26; OpenMW apps/openmw/mwclass/clothing.hpp:26; OpenMW apps/openmw/mwclass/ingredient.hpp:26; OpenMW apps/openmw/mwclass/light.hpp:41; 6 more | `werewolf` missing | missing |
| WolfNPC1 | Cr\were\wolf howl 01.wav | OpenMW apps/openmw/mwclass/npc.hpp:93 | `werewolf` missing | missing |
| WolfNPC2 | Cr\were\wolf howl 01.wav | OpenMW apps/openmw/mwclass/npc.hpp:93 | `werewolf` missing | missing |
| WolfNPC3 | Cr\were\wolf howl 01.wav | OpenMW apps/openmw/mwclass/npc.hpp:93 | `werewolf` missing | missing |
| WolfRun | Cr\were\wolf pant.wav | OpenMW apps/openmw/mwmechanics/character.cpp:62 | `werewolf` missing | missing |
| wolfskel moan | Cr\wosk\moan.wav | creature sound generator Moan | `creature-generators` plays | plays |
| wolfskel roar | Cr\wosk\roar.wav | creature sound generator Roar | `creature-generators` plays | plays |
| wolfskel scream | Cr\wosk\scrm.wav | creature sound generator Scream | `creature-generators` plays | plays |
| wolfskhowl | Fx\wolfskhowl.wav | an animation key meshes/r/xundeadwolf_2.kf | `creature-keys` missing | missing |
| WolfSwing | Cr\were\wolf attack 03.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3080 | `werewolf` missing | missing |
| WolfSwing1 | Cr\were\wolf attack 01.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3080 | `werewolf` missing | missing |
| WolfSwing2 | Cr\were\wolf attack 02.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3080 | `werewolf` missing | missing |
| WolfSwing3 | Cr\were\wolf attack 03.wav | OpenMW apps/openmw/mwmechanics/character.cpp:3080 | `werewolf` missing | missing |
| Wooden Door Close 1 | Fx\trans\drcreak_opn.wav | a door's closing sound x3 | `doors` partial | plays |
| Wooden Door Open 1 | Fx\trans\drcreak_cls.wav | a door's opening sound x3 | `doors` partial | plays |

Unused (47): Alma_att1, Alma_att2, Alma_hit2, bearsniff, blackoutin, BM Wind, boarsniff, boat docked, bonewalkerWAR moan, bonewalkerWAR roar, bonewalkerWAR scream, cent proj scream, cent proj shoot, chest close, chest open, Creeky Wood, CrowdBoo, drowning damage, FabBossHit, Flag, forcefield, Gate Large Locked, hrkLeft, hrkrbellow, Item Bodypart Down, Item Bodypart Up, LeftL, LeftM, LeftS, Pack, RightL, RightS, SatchelBlast, shalk scream, Sixth_Bell, SothaBlade, sound_boat_creak, spellmake fail, spellmake success, spriggan resurrect, swamp 1, swamp 2, swamp 3, volcano rumble, weregrowl, weresniff, Wind Light.

<!-- sound records end -->
