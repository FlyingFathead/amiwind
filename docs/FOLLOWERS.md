# Followers and escorts

_Last updated with AmiWind v0.0.76-dev4 (24 December 2026)._

<!-- contents start -->
## Contents

- [The four packages](#the-four-packages)
- [Through a door](#through-a-door)
  - [The point through doors and maps (v0.0.76)](#the-point-through-doors-and-maps-v0076)
  - [Followers of followers (v0.0.76)](#followers-of-followers-v0076)
- [Keeping up (v0.0.76)](#keeping-up-v0076)
- [In a fight (v0.0.76)](#in-a-fight-v0076)
- [How it is checked](#how-it-is-checked)
- [The packages of the three masters](#the-packages-of-the-three-masters)
  - [How each kind runs](#how-each-kind-runs)
  - [The quests](#the-quests)

<!-- contents end -->

Several quests cannot be finished without someone walking with the player: Huleeya to Jobasha's Rare Books and
Sinnammu Mirpal to the Ald Daedroth shrine in the main quest, the rescued and the escorted of the guilds and the side
quests, the hunters and the guides of Solstheim. This page says how the game gives those packages, how AmiWind runs
them, and lists every one of them in the three masters, read from the records.

## The four packages

The original gives an actor one of four packages, from a script, from a dialogue answer's result, or in the actor's
own record (its package list in the construction set). AmiWind follows the rules of OpenMW 0.51 for each
(apps/openmw/mwmechanics/aifollow.cpp, aiescort.cpp; the followers through a door: mwworld/actionteleport.cpp and
mwmechanics/actors.cpp):

- **AiFollow TARGET DURATION X Y Z**: the actor follows the target (the player, or another actor). It starts once the
  target is near and in sight. It ends when its game hours run out (0: never), or, when it names a point (anything
  other than 0 0 0), when the actor comes within its follow distance of that point while the actor is in an exterior
  cell. Inside a room the point ends nothing.
- **AiFollowCell TARGET CELL DURATION X Y Z**: the same, but the point counts only in the named interior. A cell that is
  not an interior never ends it by its point.
- **AiEscort TARGET DURATION X Y Z**: the actor leads the target to the point, waiting while the target falls too far
  behind, and ends there (or when its hours run out). A package with no point (the editor writes the largest number
  there) ends as soon as the target is near.
- **AiEscortCell TARGET CELL DURATION X Y Z**: the same, waiting while the actor is not in the named cell.

The scripts that wait for the end read it with `GetAIPackageDone` and `GetCurrentAIPackage` (3 a follow, 2 an escort).

## Through a door

When the player goes through a load door, the actors that follow him come along: every AiFollow (or AiFollowCell) of
the player, and the followers of those followers, each within 800 units of the player, measured from feet to feet as
OpenMW does (since v0.0.76; before, from the middle of the player's body, so a follower on the player's floor just
inside 800 units was left behind, and one standing higher up was taken from a little beyond). An escort, a guard's pursuit,
an actor that fights the player, a dead one and one whose script sets `stayoutside` to 1 (going from the open world
into an interior) stay. A follower keeps its whole package through the door: its remaining hours, its point, its cell,
and whether it had started. It arrives behind the player, on the player's side of the door.

The same holds in a saved game, and when the player walks on into the next area map of the open world, with one
difference there: AmiWind cuts the open world into area maps, but the original's exterior is one world, where an
actor walking across a cell border keeps its packages. So at an area map's border an escort comes along too, by the
same rules (within reach, not fighting the player), and goes on leading the player to its point (since v0.0.76: before,
it stayed in the old area map as at a door, and the escort never reached its point, as The Swimmer's in the Ritual of
Water). Through a door, a travel or a script's move of the player, an escort stays, as in the original.

### The point through doors and maps (v0.0.76)

A follow's point is given in the original's units. Each AmiWind map keeps its own units: a room is the original at a
quarter scale (plus a shift for a few recentred rooms), and each area map of the open world has its own origin as
well. Before v0.0.76 the point was converted into the units of the map the follow started in and carried that way
through a door, a map load and a saved game, where it named another spot: Dandsa out of Abernanit, Ragash gra-Shuzgub
out of Arvs-Drelen, Tenyeminwe out of Dirty Muriel's Cornerclub and Nartise Arobar out of the Tel Naga Great Hall never
reached their point outdoors, and their scripts, which wait for that end, held their quest at its stage; Malexa, out
of the Ashalmawia shrine, followed on past hers. A follow inside a room also ended at its point there. Now the point is kept in the original's units while the follower is in a room and whenever its
package is carried, and is read in the units of the exterior it is in; inside a room it ends nothing, as in the
original.

### Followers of followers (v0.0.76)

Before v0.0.76 only the player's own followers came through a door; an actor following one of them (a pack guar behind
the merchant the player escorts) stayed behind. Now they come too, by the same rules.

## Keeping up (v0.0.76)

A follower walks toward the player while the player is farther than its follow distance and stands facing the player
when near: OpenMW's distance, 64 units plus half the player's width plus the follower's own width, with 30 units either
way before it starts and stops, measured from feet to feet (before v0.0.76, from the middle of the player's body, so
the follower stood a little too close). It runs while the player is farther than 450 units and walks again once nearer
than 325, keeping its pace in between, as OpenMW's follow does (before v0.0.76 it ran beyond twice its follow distance,
about 300 units, and walked under it). The walk and run speeds are AmiWind's own fixed speeds, both faster than a
walking player; OpenMW takes them from each actor's attributes and skills.

When the straight way to the player is shut (a corner, someone standing in the way, a crowd), the follower walks the
way the player walked, keeps to the player's floor (a stair down beside the way is not taken), and steps aside round
someone in its way as OpenMW's obstacle check does. A follower that stays held says so on the console with its place,
how far behind it is and what its search is doing, every few seconds.

## In a fight (v0.0.76)

A follower or an escort is on the side of the actor it goes with, and that actor's followers and escorts are on its
side, one level each way, as OpenMW's follow and escort packages side with their target. Once a second, an actor near
the player that does not fight yet and sees an actor on its side in a fight joins that fight against the same enemy:
the player's own followers and escorts take on anyone who fights the player. A guard's pursuit of the player to
arrest him is on no one's side: the guard walks after the player, as a follow does, but is not his follower. Before
v0.0.76 the pursuit was taken for one, so two guards who came after the player for the same crime ended up fighting
each other: the one pursuing joined the fight against the one the player was fighting.

The player's own melee blow or harmful spell on his follower or escort, while that actor fights no one, is a friendly
hit, as on his summons: the first three start nothing, and the fourth is an attack, so the follower fights him. The
count goes back to 0 when a fight of the follower's own has ended, and is not kept in a saved game (a load and a new
game start every count at 0); AmiWind keeps the counts of eight followers at once, the least hit giving way to a new
one. A shot is never a friendly hit, and an actor who is not on the player's side (a stranger, a guard pursuing him)
answers the first blow as before. Not yet as in the original: the follower says no line at a friendly hit (the
original's Hit lines for a friendly hit are not in the game's voice table), and the friendly blow does no damage
(the original's still does).

`dbg mwscript status` counts the fights joined by an ally's side and by a guard against a fighting creature, the
player's friendly hits on his followers and those that turned one on him; with the combat readout on
(`dbg combat readout`), each friendly hit prints a `Follower:` line with its count.

## How it is checked

- `tests/test_follow_final_point.py`: the point out of a room and across area maps of different origins, inside a
  room, in a saved game, a follower's follower through a door, and an escort across an area map's border and in a
  saved game, run through the real script host and ambient actor module (the routine bench).
- `tests/test_follow_through_door.py` and `tests/test_followers_door.py`: who comes through a door or across an area
  map's border (the distance feet to feet), where each arrives, and that a started follow goes on.
- `tests/test_companion_native.py` (the walk in `tests/aga_follow_walk_test.c`): a follower keeps up with the player on
  the escort's last leg in Vivec's Lower Waistworks, past a resident and through a crowd, to within the door's reach on
  the player's floor; it runs and walks at OpenMW's distances; a follower held for good says so.
- `tests/test_follow_kind.py`: what `GetCurrentAIPackage` and `GetAIPackageDone` read after a follow or an escort ends.
- `tests/test_escort_table.py`: the table below, read from the records.
- `tests/test_guard_sides.py` (the fights in `tests/aga_guard_sides_test.c`, run through the engine's own side rule,
  joins and friendly-hit hook): a guard pursuing the player sides with no one and never joins against the guard
  fighting the player, while a follower and an escort do; a guard still joins against a fighting creature; three
  friendly hits on a follower, the fourth an attack, the count back to 0 after a fight; a stranger and a pursuing guard
  answer the first blow. `tests/test_anim_table_keep.py`: a pursuing guard keeps its animation table while it walks
  after the player as a follower does.
- `mechanics/crime/guards_one_side` in the macro library: two guards of Seyda Neen after the player for one crime,
  each guard's fight, pursuit and blows logged for 30 s.
- The macro library's quest macros walk the escorts in play (docs/MACROS.md): the main quest's Huleeya (rung 10) and
  Sinnammu Mirpal (rung 52) escorts among them.

<!-- escort table start -->
## The packages of the three masters

_Written by `tools/escort_table.py --write` from `config/escort-table.json`, read from the masters' records (ids, names and numbers only)._

| Master | Packages | AiFollow | AiFollowCell | AiEscort | AiEscortCell | From scripts | From answers | From records | Through a door | Within one place | Route decides |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Morrowind.esm | 161 | 136 | 23 | 2 | 0 | 12 | 79 | 70 | 30 | 27 | 104 |
| Tribunal.esm | 32 | 32 | 0 | 0 | 0 | 6 | 10 | 16 | 0 | 0 | 32 |
| Bloodmoon.esm | 44 | 40 | 0 | 4 | 0 | 8 | 21 | 15 | 0 | 8 | 36 |

237 packages in all, 190 quest rows (a journal and an actor): main quest 6, tribunal main quest 4, bloodmoon main quest 22, guilds, houses and factions 45, side quests and the rest 113.

### How each kind runs

| Kind | Given by a script or an answer | Given by the actor's record | Starts | Ends | Through a door |
|---|---|---|---|---|---|
| AiFollow | aw_mwhost.c AWF_AIFOLLOW: aw_mwscript_follow, AW_AmbientFollow (aw_ambient.c) | aw_ambient.c: the placement's package list (AW_AmbientFollow with its point outdoors only) | the target in reach and in sight (aw_ambient.c follow_think) | its hours run out, or its point reached with the actor outdoors (AW_AmbientFollowDone); in a room and through a door, an area map or a save the point is kept in the original's units | aw_mwhost.c followers: AW_AmbientFollowersOf takes the player's followers, and theirs, through a door |
| AiFollowCell | aw_mwhost.c ai_package: aw_mwscript_package, AW_AmbientPackage kind 3 (aw_ambient.c) | aw_ambient.c: the placement's package list (AW_AmbientPackage kind 3) | the target in reach and in sight (aw_ambient.c follow_think) | its point reached in its cell, or its hours run out (AW_AmbientFollowDone) | aw_mwhost.c followers: AW_AmbientFollowersOf takes the player's followers, and theirs, through a door |
| AiEscort | aw_mwhost.c ai_package: aw_mwscript_package, AW_AmbientPackage kind 2 (aw_ambient.c) | aw_ambient.c: the placement's package list (AW_AmbientPackage kind 2) | at once; it waits while its target is too far behind (AW_AmbientEscortStep) | its point reached, or its hours run out (aw_ambient.c escort_think) | none: an escort goes through no door (OpenMW: only a follow takes its target's doors); across an area map's border of the open world it walks on with the player, its point in the original's units (AW_AmbientFollowersOf at a region crossing) |
| AiEscortCell | aw_mwhost.c ai_package: aw_mwscript_package, AW_AmbientPackage kind 2 with its cell | aw_ambient.c: the placement's package list (AW_AmbientPackage kind 2 with its cell) | at once; it waits outside its cell and while its target is too far behind | its point reached in its cell, or its hours run out (aw_ambient.c escort_think) | none: an escort goes through no door (OpenMW: only a follow takes its target's doors) |

### The quests

Each row is a journal and the actor its packages are given to; "door" is the most any of its packages asks: the destination in another place than where the masters put the actor (through a door), in the same one, or no destination (the quest's route decides).

#### Main quest (6)

| Journal | Quest | Actor | Packages | Door |
|---|---|---|---|---|
| `A1_7HuleeyaInformant` | Huleeya Informant | Huleeya (`huleeya`) | AiFollowCell | through a door |
| `B2_AhemmusaSafe` | Ahemmusa Nerevarine | Sinnammu Mirpal (`sinnammu mirpal`) | AiFollowCell | through a door |
| `B2_AhemmusaWalk` | Ahemmusa Nerevarine | Sinnammu Mirpal (`sinnammu mirpal`) | AiFollowCell | through a door |
| `B3_ZainabBride` | Zainab Nerevarine | Falura Llervu (`falura llervu`) | AiFollowCell | through a door |
| `B4_WarLoverKill` | Erabenimsun Nerevarine | Ahaz (`ahaz`) | AiFollow | the route decides |
| `B4_WarLoverKill` | Erabenimsun Nerevarine | Ulath-Pal (`ulath-pal`) | AiFollow | the route decides |

#### Tribunal main quest (4)

| Journal | Quest | Actor | Packages | Door |
|---|---|---|---|---|
| `TR08_Hlaalu` | Evidence of Conspiracy | Forven Berano (`Forven Berano`) | AiFollow | the route decides |
| `TR_Assassins` | An Assassination Attempt | Assassin (`hels_assassin2`) | AiFollow | the route decides |
| `TR_Assassins` | An Assassination Attempt | Assassin (`hels_assassin3`) | AiFollow | the route decides |
| `TR_ShrineDead` | The Shrine of the Dead | Urvel Dulni (`urvel dulni`) | AiFollow | the route decides |

#### Bloodmoon main quest (22)

| Journal | Quest | Actor | Packages | Door |
|---|---|---|---|---|
| `BM_BearHunt1` | The Ristaag | Rolf Long-Tooth (`rolf long-tooth`) | AiFollow | the route decides |
| `BM_Beasts` | The Ritual of Beasts | The Good Beast (`BM_bear_be_UNIQUE`) | AiFollow | the route decides |
| `BM_Draugr` | The Skaal Test of Strength | Draugr Lord Aesliip (`draugr_aesliip`) | AiFollow | the route decides |
| `BM_FrostGiant1` | The Castle Karstaag | Krish (`BM_riekling_Krish_UNIQU`) | AiFollow | the route decides |
| `BM_SkaalAttack` | The Siege of the Skaal Village | Werewolf (`BM_werewolf_skaal1B3`) | AiFollow | the route decides |
| `BM_SkaalAttack` | The Siege of the Skaal Village | Werewolf (`BM_werewolf_skaal1C3`) | AiFollow | the route decides |
| `BM_SkaalAttack` | The Siege of the Skaal Village | Werewolf (`BM_werewolf_skaal1D3`) | AiFollow | the route decides |
| `BM_SkaalAttack` | The Siege of the Skaal Village | Werewolf (`BM_werewolf_skaal1E3`) | AiFollow | the route decides |
| `BM_SkaalAttack` | The Siege of the Skaal Village | Werewolf (`BM_werewolf_skaal1F3`) | AiFollow | the route decides |
| `BM_SkaalAttack` | The Siege of the Skaal Village | Werewolf (`BM_werewolf_skaal1G3`) | AiFollow | the route decides |
| `BM_Smugglers` | The Frostmoth Smugglers | Gaea Artoria (`gaea artoria`) | AiFollow | the route decides |
| `BM_Smugglers` | The Frostmoth Smugglers | Saenus Lusius (`saenus lusius`) | AiFollow | the route decides |
| `BM_Trees` | The Ritual of Trees | Riekling (`BM_riekling_st_UNIQUE`) | AiFollow | the route decides |
| `BM_Trees` | The Ritual of Trees | Spriggan (`BM_spriggan_st_UNIQUE`) | AiFollow | the route decides |
| `BM_Trial` | The Skaal Test of Wisdom | Andrelheim (`andrelheim`) | AiFollow | the route decides |
| `BM_Trial` | The Skaal Test of Wisdom | Olfeigr the Fair (`olfeigr the fair`) | AiFollow | the route decides |
| `BM_Trial` | The Skaal Test of Wisdom | Rigmor Halfhand (`rigmor halfhand`) | AiFollow | the route decides |
| `BM_Water` | The Ritual of Water | The Swimmer (`BM_horker_swim_UNIQUE`) | AiEscort | within one place |
| `BM_WildHunt` | Hircine's Hunt | Captain Falx Carius (`falx carius2`) | AiFollow | the route decides |
| `BM_WildHunt` | Hircine's Hunt | Tharsten Heart-Fang (`tharsten heart-fang2`) | AiFollow | the route decides |
| `BM_WolfGiver` | Rite of the Wolf Giver | Fallaise of Glenmoril Wyrd (`glenmoril_witch_cave_2`) | AiFollow | the route decides |
| `BM_WolfGiver` | Rite of the Wolf Giver | Isobel of Glenmoril Wyrd (`glenmoril_witch_cave_3`) | AiFollow | the route decides |

#### Guilds, houses and factions (45)

| Journal | Quest | Actor | Packages | Door |
|---|---|---|---|---|
| `CO_1` | East Empire Company: Establish the Mine | Gamin Girith (`Gamin Girith`) | AiFollow | within one place |
| `CO_1` | East Empire Company: Establish the Mine | Gidar Verothan (`Gidar Verothan`) | AiFollow | the route decides |
| `CO_1` | East Empire Company: Establish the Mine | Sabinus Oranius (`Sabinus Oranius`) | AiFollow | within one place |
| `CO_10` | East Empire Company: Razing the Forest | Unel Lloran (`Unel Lloran`) | AiFollow | the route decides |
| `CO_3` | East Empire Company: Missing Supply Ship | Apronia Alfena (`Apronia Alfena`) | AiFollow | the route decides |
| `CO_3b` | East Empire Company: Missing Supply Ship | Apronia Alfena (`Apronia Alfena`) | AiFollow | the route decides |
| `CO_9a` | East Empire Company: Stop the Messenger | Hroldar the Strange (`Hroldar the Strange_b`) | AiEscort | within one place |
| `CO_9a` | East Empire Company: Stop the Messenger | Tirvel Balen (`Tirvel Balen`) | AiFollow | within one place |
| `CO_Estate` | - | Aldam Berendus (`Aldam Berendus`) | AiFollow | the route decides |
| `FG_DissaplaMine` | Fighters Guild: The Dissapla Mine | Teres Arothan (`teres arothan`) | AiFollow | the route decides |
| `FG_Nchurdamz` | Fighters Guild: Battle at Nchurdamz | Larienna Macrina (`Larienna Macrina`) | AiFollow | the route decides |
| `FG_Telasero` | Fighters Guild: Sondaale | Sondaale of Shimmerene (`sondaale of shimmerene`) | AiFollow | the route decides |
| `FG_Vas` | Fighters Guild: The Necromancer of Vas | Ulyne Henim (`ulyne henim`) | AiFollow | the route decides |
| `HH_EscortMerchant` | House Hlaalu: Escort Tarvyn Faren | Tarvyn Faren (`tarvyn faren`) | AiFollow | the route decides |
| `HH_GuardMerchant` | House Hlaalu: Guard Ralen Tilvur | Ralen Tilvur (`ralen tilvur`) | AiFollow | the route decides |
| `HH_Odirniran` | House Hlaalu: Telvanni at Odirniran | Vedelea Othril (`vedelea othril`) | AiFollow | the route decides |
| `HH_RentCollector` | House Hlaalu :Rent and Taxes | Corky (`guar_llovyn_unique`) | AiFollow | the route decides |
| `HH_Stronghold` | House Hlaalu: Stronghold | Fjorgeir (`Fjorgeir`) | AiFollow | the route decides |
| `HH_TwinLamps1` | House Hlaalu: The Twin Lamps | J'Saddha (`j_saddha`) | AiFollow | the route decides |
| `HH_TwinLamps1` | House Hlaalu: The Twin Lamps | Tul (`tul`) | AiFollow | within one place |
| `HH_TwinLamps3` | House Hlaalu: Free Hides-His-Foot | Hides-His-Foot (`hides_his_foot`) | AiFollow | within one place |
| `HH_TwinLamps3` | House Hlaalu: Free Hides-His-Foot | Tul (`tul`) | AiFollow | within one place |
| `HR_ArobarKidnap` | House Redoran: Miner Arobar's Support | Nartise Arobar (`nartise arobar`) | AiFollow | through a door |
| `HR_FindDalobar` | House Redoran: Find Mathis Dalobar | Mathis Dalobar (`mathis dalobar`) | AiFollow | the route decides |
| `HR_KoalCave` | House Redoran: Escort to Koal Cave | Deval Beleth (`deval beleth`) | AiFollow | the route decides |
| `HR_RansomMandas` | House Redoran: Delyna Mandas in Tel Fyr | Delyna Mandas (`delyna mandas`) | AiFollow | the route decides |
| `HR_RescueSarethi` | House Redoran: Rescue Varvur Sarethi | Varvur Sarethi (`varvur sarethi`) | AiFollow | the route decides |
| `HR_Stronghold` | House Redoran: Stronghold | Frelene Acques (`frelene acques`) | AiFollow | the route decides |
| `HT_DahrkMezalf` | House Telvanni: Dahrk Mezalf | Shock Centurion (`centurion_shock_baladas`) | AiFollow | the route decides |
| `IL_Damsel` | Imperial Legion: Rescue Dandsa | Dandsa (`Dandsa`) | AiFollow | through a door |
| `IL_ProtectEntius` | Imperial Legion: Saprius Entius | Saprius Entius (`saprius entius`) | AiFollowCell | through a door |
| `IL_RescueHermit` | Imperial Legion: Rescue Jocien Ancois | Assaba-Bentus (`assaba-bentus`) | AiFollow | within one place |
| `IL_RescuePilgrim` | Imperial Legion: Rescue Madura Seran | Madura Seran (`madura seran`) | AiFollowCell | through a door |
| `IL_RescueRagash` | Imperial Legion: Rescue Ragash gra-Shuzgub | Ragash gra-Shuzgub (`ragash gra-shuzgub`) | AiFollow | through a door |
| `MG_EscortScholar1` | Mages Guild: Escort Tenyeminwe | Tenyeminwe (`tenyeminwe`) | AiFollow | through a door |
| `MG_EscortScholar2` | Mages Guild: Escort Itermerel | Itermerel (`itermerel`) | AiFollowCell | through a door |
| `MT_WritBemis` | Mages Guild: Writ for Mathyn Bemis | Mathyn Bemis (`mathyn bemis`) | AiFollow | the route decides |
| `MT_WritBero` | Morag Tong: Writ for Dram Bero | Dram Bero (`dram bero`) | AiFollow | the route decides |
| `MT_WritMavon` | Morag Tong: Writ for Mavon Drenim | Mavon Drenim (`mavon drenim`) | AiFollow | the route decides |
| `MT_WritNavil` | Morag Tong: Writ for Navil and Ranes Ienith | Navil Ienith (`Navil Ienith`) | AiFollow | the route decides |
| `MT_WritSadus` | Morag Tong: Writ for Sarayn Sadus | Sarayn Sadus (`sarayn sadus`) | AiFollow | the route decides |
| `MT_WritVendu` | Morag Tong: Writ for Ethal Seloth and Idroso Vendu | Ethal Seloth (`ethal seloth`) | AiFollow | the route decides |
| `MT_WritVendu` | Morag Tong: Writ for Ethal Seloth and Idroso Vendu | Idroso Vendu (`idroso vendu`) | AiFollow | the route decides |
| `TG_SS_GreedySlaver` | Thieves Guild: Bal Molagmer, Brallion's Ring | Brallion (`brallion`) | AiFollow | the route decides |
| `TT_FalseIncarnate` | Temple: False Incarnate | Elvil Vidron (`elvil vidron`) | AiFollow | the route decides |

#### Side quests and the rest (113)

| Journal | Quest | Actor | Packages | Door |
|---|---|---|---|---|
| none | - | none named | AiFollow | the route decides |
| none | - | Abanji (`abanji`) | AiFollow | the route decides |
| none | - | Adharanji (`adharanji`) | AiFollow | the route decides |
| none | - | Affri (`affri`) | AiFollow | the route decides |
| none | - | Ah-Meesei (`ah-meesei`) | AiFollow | the route decides |
| none | - | Ahaht (`ahaht`) | AiFollow | the route decides |
| none | - | Ahdahni (`ahdahni`) | AiFollow | the route decides |
| none | - | Ahdni (`ahdni`) | AiFollow | the route decides |
| none | - | Ahdri (`ahdri`) | AiFollow | the route decides |
| none | - | Alvur Hleran (`alvur hleran`) | AiFollowCell | within one place |
| none | - | Anas Ulven (`anas ulven`) | AiFollow | the route decides |
| none | - | Anden Thilarvel (`anden thilarvel`) | AiFollow | the route decides |
| none | - | Hand Arnas Therethi (`arnas therethi`) | AiFollow | the route decides |
| none | - | Arvela Falas (`arvela falas`) | AiFollowCell | within one place |
| none | - | Bovkinna (`bovkinna`) | AiFollow | the route decides |
| none | - | Broris Fals (`broris fals`) | AiFollow | the route decides |
| none | - | Centurion Archer (`centurion_projectile_C`) | AiFollow | the route decides |
| none | - | Advanced Steam Centurion (`centurion_steam_A_C`) | AiFollow | the route decides |
| none | - | Guard (`chargen boat guard 2`) | AiEscort | within one place |
| none | - | Clendil (`clendil`) | AiFollow | the route decides |
| none | - | Cun (`cun`) | AiFollow | the route decides |
| none | - | Dals Sadri (`dals sadri`) | AiFollow | the route decides |
| none | - | Daral Thireloth (`daral thireloth`) | AiFollow | the route decides |
| none | - | Domba (`domba`) | AiFollow | the route decides |
| none | - | Hand Drals Indobar (`drals indobar`) | AiFollow | the route decides |
| none | - | Dreamer (`Dreamer_Talker12`) | AiFollow | the route decides |
| none | - | Dremora (`dremora_gothren_guard1`) | AiFollow | the route decides |
| none | - | Dremora (`dremora_gothren_guard2`) | AiFollow | the route decides |
| none | - | Dreynis Nothro (`dreynis nothro`) | AiFollow | the route decides |
| none | - | Eleedal-Lei (`eleedal_lei`) | AiFollow | the route decides |
| none | - | Emul-Ran (`emul-ran`) | AiFollow | the route decides |
| none | - | Endring (`endring`) | AiFollow | the route decides |
| none | - | Endroni Dalas (`endroni dalas`) | AiFollow | the route decides |
| none | - | Ervis Ules (`ervis ules`) | AiFollow | the route decides |
| none | - | Estinan (`estinan`) | AiFollow | the route decides |
| none | - | Hulking Fabricant (`fabricant_hulking_C`) | AiFollow | the route decides |
| none | - | Verminous Fabricant (`fabricant_verminous_C`) | AiFollow | the route decides |
| none | - | Fieryra (`fieryra`) | AiFollow | within one place |
| none | - | Foronir (`foronir`) | AiFollow | the route decides |
| none | - | Fothyna Herothran (`Fothyna Herothran`) | AiFollow | the route decides |
| none | - | Gnaw Tooth (`gnaw tooth`) | AiFollow | the route decides |
| none | - | Goblin Handler (`goblin_handler`) | AiFollow | the route decides |
| none | - | Corky (`guar_llovyn_unique`) | AiFollow | the route decides |
| none | - | Tarvyn's Guar (`guar_pack_tarvyn_unique`) | AiFollow | the route decides |
| none | - | Gulena Girith (`Gulena Girith`) | AiFollow | the route decides |
| none | - | Haakon (`haakon`) | AiFollow | the route decides |
| none | - | Hairan (`hairan`) | AiFollow | the route decides |
| none | - | Ilfhild (`ilfhild`) | AiFollow | the route decides |
| none | - | Irwaen (`irwaen`) | AiFollow | the route decides |
| none | - | Je Tee (`je tee`) | AiFollow | the route decides |
| none | - | Kar Alber (`kar alber`) | AiFollow | the route decides |
| none | - | Kardryn (`kardryn`) | AiFollow | the route decides |
| none | - | Kashtes Ilabael (`kashtes ilabael`) | AiFollow | within one place |
| none | - | Marasa Aren (`marasa aren`) | AiFollow | the route decides |
| none | - | Mitanne Limax (`mitanne limax`) | AiFollow | the route decides |
| none | - | Nelvon Radas (`Nelvon Radas`) | AiFollow | the route decides |
| none | - | Nevon Verilnith (`nevon verilnith`) | AiFollow | the route decides |
| none | - | Nurisea Selarys (`nurisea selarys`) | AiFollow | the route decides |
| none | - | Oisig (`oisig`) | AiFollow | the route decides |
| none | - | Omesu Hlarys (`omesu hlarys`) | AiFollowCell | within one place |
| none | - | Pack Rat (`Rat_pack_rerlas`) | AiFollow | the route decides |
| none | - | Rat (`Rat_rerlas`) | AiFollow | the route decides |
| none | - | Hand Sadas Mavandes (`sadas mavandes`) | AiFollow | the route decides |
| none | - | Salora Salobar (`salora salobar`) | AiFollow | the route decides |
| none | - | Salvas Areleth (`salvas areleth`) | AiFollow | the route decides |
| none | - | Sarvil Sadus (`sarvil sadus`) | AiFollow | the route decides |
| none | - | Sathasa Nerothren (`Sathasa Nerothren`) | AiFollow | the route decides |
| none | - | Hand Savor Hlan (`savor hlan`) | AiFollow | the route decides |
| none | - | Scrib (`scrib_rerlas`) | AiFollow | the route decides |
| none | - | Selvura Andrano (`selvura andrano`) | AiFollow | the route decides |
| none | - | Sloomalah (`sloomalah`) | AiFollow | the route decides |
| none | - | Sodrara Andalas (`sodrara andalas`) | AiFollow | the route decides |
| none | - | Sovor Trandel (`sovor trandel`) | AiFollow | the route decides |
| none | - | Tavynu Tedran (`tavynu tedran`) | AiFollow | within one place |
| none | - | Tinti (`tinti`) | AiFollow | the route decides |
| none | - | Tredere Llaren (`tredere llaren`) | AiFollow | the route decides |
| none | - | Uresa Omoril (`uresa omoril`) | AiFollow | the route decides |
| none | - | Uupse Fyr (`uupse fyr`) | AiFollow | the route decides |
| none | - | Vala Herennius (`vala herennius`) | AiFollow | the route decides |
| none | - | Hand Vonos Veri (`vonos veri`) | AiFollow | the route decides |
| none | - | Vulyne Rothari (`vulyne rothari`) | AiFollow | the route decides |
| none | - | Yagrum Bagarn (`yagrum bagarn`) | AiFollow | the route decides |
| `BM_Ingmar` | Ingmar in a Bind | Ingmar (`ingmar`) | AiFollow | the route decides |
| `BM_MeadHall` | The Mead Hall Massacre | Bergljot (`bm_bergljot`) | AiFollow | the route decides |
| `BM_Missionary` | The Missing Missionary | Mirisa (`mirisa`) | AiFollow | the route decides |
| `BM_WomanScorned` | A Woman Scorned | Erna the Quiet (`erna the quiet`) | AiFollow | the route decides |
| `Merc_Calvus` | - | Calvus Horatius (`Calvus Horatius`) | AiFollow | the route decides |
| `Merc_Calvus_Quit` | - | Calvus Horatius (`Calvus Horatius`) | AiFollow | the route decides |
| `MS_Adulterer` | Infidelities | Taren Andoren (`taren andoren`) | AiFollow | the route decides |
| `MS_ArenimTomb` | Search for Her Father's Amulet | Satyana (`Satyana`) | AiFollow | the route decides |
| `MS_BarbarianBook` | The Barbarian and the Book | Thrud (`thrud`) | AiFollow | the route decides |
| `MS_Hannat` | Hannat Zainsubani | Hannat Zainsubani (`hannat zainsubani`) | AiFollow | the route decides |
| `MS_HolyElf` | Wood Elf with a Grievance | High-Pockets (`high_pockets`) | AiFollow | the route decides |
| `MS_VampireCure` | A Cure for Vampirism | Nomeg Gwai (`atronach_frost_gwai_uni`) | AiFollow | the route decides |
| `MS_WhiteGuar` | Dreams of a White Guar | The White Guar (`guar_white_unique`) | AiEscort | within one place |
| `MV_AbusedHealer` | Recovering Cloudcleaver | Hlormar Wine-Sot (`hlormar wine-sot`) | AiFollow | the route decides |
| `MV_AbusedHealer` | Recovering Cloudcleaver | Sosia Caristiana (`sosia caristiana`) | AiFollow | the route decides |
| `MV_CultistVictim` | Kidnapped by Cultists | Malexa (`malexa`) | AiFollow | through a door |
| `MV_FakeSlave` | Tul's Escape | Tul (`tul`) | AiFollow | within one place |
| `MV_LostRing` | The Lady's Ring | Synette Jeline (`synette jeline`) | AiFollow | within one place |
| `MV_MissingCompanion` | Divided by Nix Hounds | Drerel Indaren (`drerel indaren`) | AiFollow | within one place |
| `MV_MonsterDisease` | The Man Who Spoke to Slaughterfish | Din (`din`) | AiFollowCell | through a door |
| `MV_PoorPilgrim` | Lead the Pilgrim to Koal Cave | Fonus Rathryon (`fonus rathryon`) | AiFollow | the route decides |
| `MV_RecoverWidowmaker` | Widowmaker | Botrir (`botrir`) | AiFollow | the route decides |
| `MV_RichPilgrim` | Viatrix, The Annoying Pilgrim | Viatrix Petilia (`viatrix petilia`) | AiFollow | within one place |
| `MV_RichTrader` | A Man and His Guar | Rollie the Guar (`guar_rollie_unique`) | AiFollow | within one place |
| `MV_RichTrader` | A Man and His Guar | Teris Raledran (`teris raledran`) | AiFollow | the route decides |
| `MV_RunawaySlave` | The Runaway Slave | Reeh-Jah (`reeh_jah`) | AiFollowCell, AiFollow | through a door |
| `MV_SlaveMule` | Rabinna's Inner Beauty | Rabinna (`Rabinna`) | AiFollow, AiFollowCell | through a door |
| `MV_StrayedPilgrim` | The Scholars and the Mating Kagouti | Edras Oril (`edras oril`) | AiFollow | the route decides |
| `MV_TraderAbandoned` | Pemenie and the Boots of Blinding Speed | Pemenie (`pemenie`) | AiFollow | within one place |
| `MV_TraderMissed` | An Escort to Molag Mar | Paur Maston (`paur maston`) | AiFollow | the route decides |
| `MV_WanderingPilgrim` | To the Fields of Kummu | Nevrasa Dralor (`nevrasa dralor`) | AiFollow | within one place |
<!-- escort table end -->
