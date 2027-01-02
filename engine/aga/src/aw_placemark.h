/* SPDX-License-Identifier: GPL-2.0-or-later
 * What a saved actor's place says about itself (OUTDOOR-CREATURES-REGRESSION-66, v0.0.79).
 *
 * A moved actor's place outdoors is kept as the island's. Engines before v0.0.79 stored a place on a town's map (Seyda
 * Neen, Balmora, Vivec) in that map's own units, and a save names no version, so the numbers alone do not say which of
 * the two they are. Since v0.0.79 the stored facing says it. Every reader of every version takes a facing from -720 to
 * 720 (the change entries since v0.0.47, aw_save_codec.c changes_fields; the world change list's actor rows since
 * v0.0.59, aw_ledger.c actor_row_fields), and every version wrote one from 0 up to below 360 (anglemod). So, outdoors:
 *
 *     360 up to below 720   the facing + 360: the place is the island's (this engine wrote it, or judged it)
 *     -360 up to below 0    the facing - 360: an earlier save's place, its actor not met yet: still to be judged
 *     0 up to below 360     no mark: an earlier engine wrote the place, or wrote the row again and took the mark off
 *
 * No new form of the list, no flag and no byte more, and an earlier engine reads such a save: an angle is the same a
 * turn on. What it then writes says nothing of its places, so a game played on with it does not come back whole
 * (docs/SAVEGAME_PLAN.md). An earlier engine writes the facing in the same step as the place (Capture, MoveTo,
 * PlaceRow), through anglemod, so a mark never outlives the place it was written for. It also takes the mark off an
 * untouched entry of an actor alive at the save (ToEntry): a row without a mark is therefore no proof of an old place
 * once this engine has written the game. AW_PLACES_FACT says that it has: a named fact of the world change list, 1 in
 * every save of this
 * engine and carried on by every engine that reads the list (v0.0.59 on). aw_actors.c SaveImport puts the two together.
 *
 * In memory the facing is always 0 up to below 360 and the mark is apart from it: in a row's UNUSED byte
 * (aw_ledger_actor_t, beside AW_LEDGER_ACTOR_SCENE), in an entry above the 16 flag bits a save holds (aw_change_t). The
 * two codecs put it into the facing they write, in a copy, and take it out of the facing they read. A facing no save may
 * hold (past 720 either way, infinite, no number) stays what it is for their range check to refuse, and the two marks at
 * once are refused. A room's place is the room's own and never carries one. Memory: 0. Guarded by
 * tests/test_aw_actors_native.py
 * test_this_versions_places_are_never_read_as_an_earlier_saves and test_the_mark_of_a_place_in_its_facing,
 * tests/test_save_changes.py. */
#ifndef AW_PLACEMARK_H
#define AW_PLACEMARK_H
#define AW_PLACES_FACT "amiwind:places"
#define AW_PLACE_ISLAND 2U              /* the place is the island's */
#define AW_PLACE_OLD 4U                 /* an earlier save's place, still to be judged when its actor takes it */
#define AW_PLACE_STATES 6U
#define AW_PLACE_BOTH(state) (((state)&AW_PLACE_STATES)==AW_PLACE_STATES)     /* no place is both: refused by both writers */
#define AW_PLACE_IN_ENTRY(state) ((uint32_t)(state)<<16)
#define AW_PLACE_OF_ENTRY(flags) ((unsigned)((flags)>>16)&AW_PLACE_STATES)
#define AW_PLACE_YAW_TOP 719.99994F     /* the largest float below 720 */

/* YAW from 0 up to below 360 */
static __inline__ float AW_PlaceYaw(float yaw)
{
    volatile float y=yaw;               /* a float in memory: the FPU's longer registers would compare another number */
    if(!(y>=-720 && y<=720))return 0;
    while(y<0)y+=360;
    while(y>=360)y-=360;
    return y;
}
/* the facing a save holds for YAW and its STATE (no state, or a YAW no save may hold: as it is, never made a good one
 * here). 359.99997, the largest float below 360, and 360 make 720 in a float, which no mark is: the largest float below it
 * instead, 0.00003 degrees less, the same at every save after that */
static __inline__ float AW_PlaceYawSaved(float yaw,unsigned state)
{
    volatile float y;
    if(!(state&AW_PLACE_STATES) || !(yaw>=-720 && yaw<=720))return yaw;
    y=AW_PlaceYaw(yaw);
    if(state&AW_PLACE_OLD)return y-360;
    y+=360;
    return y<720?y:AW_PLACE_YAW_TOP;
}
/* the state a save's facing *YAW says, and *YAW from 0 up to below 360. 720 and what lies below -360 were written by no
 * version: no mark */
static __inline__ unsigned AW_PlaceYawRead(float *yaw)
{
    float y=*yaw;
    *yaw=AW_PlaceYaw(y);
    return y>=360 && y<720?AW_PLACE_ISLAND:y<0 && y>=-360?AW_PLACE_OLD:0U;
}
#endif
