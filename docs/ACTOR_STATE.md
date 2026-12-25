# The actor record

_Last updated with AmiWind v0.0.76-dev4 (24 December 2026)._

<!-- contents start -->
## Contents

- [Where the numbers come from](#where-the-numbers-come-from)
- [The file](#the-file)
- [In memory](#in-memory)
- [The calls](#the-calls)
- [What a person wears](#what-a-person-wears)
- [Health, magicka, fatigue and death: one authority](#health-magicka-fatigue-and-death-one-authority)
- [The fight sheet](#the-fight-sheet)
- [The scripts' actor functions](#the-scripts-actor-functions)
- [A body's things](#a-bodys-things)
- [Saved games](#saved-games)
- [Next](#next)
- [Credits](#credits)

<!-- contents end -->

Every NPC and creature of the three masters (Morrowind, Tribunal and Bloodmoon) has one compact record that the
engine owns from load: level, attributes, skills, health, magicka and fatigue, the behaviour ratings, disposition,
inventory and spells. Combat, behaviour and the compiled game scripts ([MWSCRIPT_BYTECODE.md](MWSCRIPT_BYTECODE.md)) all
read and change the same record, as OpenMW's script extensions do; play's changes are saved with the game. The
maintainer asked for it on 25 October 2026 ("the mwscript hook for each character's baselevel abilities, weapons,
stats, inventory"), with the starting stats of every character and of the player. What the values usually are, how
they are assigned and changed, the NPCs' sounds and movements and the item coverage are in
[NPC_DEFAULTS.md](NPC_DEFAULTS.md). Since v0.0.61 every being's stats, kept per record type and read with its area,
are described in [ACTOR_STATS.md](ACTOR_STATS.md).

Status: **in progress** (v0.0.54). The table is built in every build; the record, its calls and the compiled
scripts' actor functions are in the engine ([MWSCRIPT_BYTECODE.md](MWSCRIPT_BYTECODE.md), experimental with the
scripts, `dbg mwscript on`); the changed records are kept in saved games. Not checked in game yet.

## Where the numbers come from

The builder reads every NPC_ and CREA record of the masters (the last master's record of an id wins, as in the game)
and writes one row per actor:

- NPCs with their own stats (a 52-byte NPDT) keep them as the record holds them.
- NPCs with autocalculated stats (the 12-byte NPDT, 1,939 of 3,041) get them by the original autocalculation:
  attributes from race, sex, class and level, skills from race, class and specialization, health from Strength,
  Endurance, the class and the level; fatigue is Strength + Willpower + Agility + Endurance and magicka Intelligence
  times the game setting fNPCbaseMagickaMult. Rule from OpenMW (mwclass/npc.cpp autoCalculateAttributes and
  autoCalculateSkills, mwmechanics/creaturestats.cpp); the same code makes the combat sheets
  (`tools/prepare_combat.py`).
- Creatures keep their record's values; their 27 skills are the record's combat, magic and stealth values, each by
  the skill's specialization (rule from OpenMW mwclass/creature.cpp).
- Inventory: every carried entry, a levelled list resolved as the combat sheets do it (the highest entry at or below
  the actor's level), each entry an index into one shared item table (weapons with their damage, reach, speed,
  weight and condition, armour with its rating, clothing, other items), never a copy. The fight sheet's weapon and
  armour are the combat sheets' choice (the best melee weapon, the first armour piece of each slot, no shield with a
  two-handed weapon), drawn in the actor's hands. The set a person starts wearing is the original's own choice of its
  list (v0.0.74, [What a person wears](#what-a-person-wears)); a creature's is its sheet's. The scripts' gold coins (gold_005, gold_010, gold_025, gold_100) are one item, as in OpenMW, and the
  record's gold counts as it.
- Spells: the record's own, plus the race's powers and abilities for NPCs (as OpenMW adds them).
- The behaviour ratings Hello, Fight, Flee and Alarm (AIDT). The behaviour packages (wander, travel, follow, escort, activate)
  and the path grids are another table of their own, not part of this record.

The player's record is the character sheet the character creation makes (race, sex, class and birthsign:
`aw_character.c`); its starting stats follow the same rules, and the record calls read and write that sheet, so
there is one copy of the player's stats.

## The file

The table is written into `id1/mwscript.awm` by the `mwscript` builder stage (one unit keyed by the masters and the
compiler's source, which now includes `tools/mwscript/actors.py` and `tools/prepare_combat.py`), as six sections
after the script sections. Big-endian; the layout is in `tools/mwscript/actors.py`.

| Section | Row | Holds | Stays |
| --- | ---: | --- | --- |
| OACT | 2 | the actor each script object names (the scripts' targets) | in memory with the scripts |
| ACTB | 98 | one actor: id, kind, flags, level, attributes, skills, behaviour ratings, disposition, reputation, rank, health, magicka, fatigue, race, class, faction, gold, its inventory and spell lists, its weapon, creature type, attacks, soul (v0.0.74: bit 6 of the type byte marks a person of a beast race, bit 5 a person whose start set puts other armour on than its fight sheet), and since v0.0.76 the Hello rating whole (16 bits, at the row's end; the byte before it holds it cut at 255, as the 96-byte rows of an older table do, which are still read) | on disk |
| AINV | 6 | an inventory entry: item, count, flags (worn at the start, from a levelled list, restocks, on the fight sheet), and since v0.0.74 the slot a person's worn entry starts in (both ring slots for a pair) | on disk |
| AITM | 32 | a shared item: id, kind, type, condition, armour rating, damage, flags, weight, speed, reach, its enchantment (v0.0.61; 28 bytes before, still read), and the model an actor holding it is drawn with (v0.0.69: a weapon's and a shield's, the item model of its mesh, the one the player holds; none for every other item); since v0.0.74 an armour piece's weight class and a head or foot part in its flags, a piece of clothing's value in its speed field and its head or foot part in its flags, and row 0 (the gold) the three game settings of the unarmoured rating (fUnarmoredBase1, fUnarmoredBase2, iBaseArmorSkill) in its speed, reach and rating fields, and in its flags that the table marks the fight sheet's pieces apart from the start set | on disk |
| ASPT | 4 | a shared spell: id, type, its flags (autocalculated, a starting spell, always succeeds; v0.0.61); every spell of the masters has one (v0.0.74, below) | on disk |
| ASPL | 2 | a spell entry | on disk |
| ASPC | 4 | a spell's name and price cost (per ASPT row; the dialogue's Spells service) | on disk |
| ASPE / AEFF | 4 / 14 | a spell's effects (per ASPT row: the first entry and count; each effect as the record has it) | on disk |
| AMGE | 12 | a magic effect's flags, base cost and school (per effect index; Spellmaking and Enchanting) | on disk |
| AENC | 16 | an enchantment (every one of the masters, sorted by id): kind, autocalculated, cast cost, full charge, its effects in AEFF (v0.0.61; docs/MAGIC_EFFECTS.md "Magic items") | on disk |
| APCS | 16 + 2 | the starting-spell rule's game settings, then the spells flagged as starting spells, in the masters' order (v0.0.61) | on disk |

The masters hold 795 enchantments (361 Cast When Used, 171 Cast When Strikes, 143 Cast Once, 120 Constant Effect;
1,245 effects), so AENC is 12,720 bytes and its effects 17,430 bytes of AEFF; 12 spells are flagged as starting
spells (measured 6 November 2026). 408 NPCs and creatures hold a Cast When Strikes weapon.

Measured on the game data (27 October 2026): 3,437 actors (3,041 NPCs, 396 creatures), 20,596 inventory entries,
1,691 items, 629 spells, 14,276 spell entries; with the items, spells and objects the scripts name (v0.0.54's
script functions), 1,797 items (AITM 50,316 bytes), 660 spells (ASPT 2,640) and an OACT of 1,302 bytes.

| | Bytes |
| --- | ---: |
| ACTB | 329,952 |
| AINV | 123,576 |
| AITM | 47,348 |
| ASPT / ASPL | 2,516 / 28,552 |
| OACT (resident) | 976 |
| Names added to STRS | 74,000 (about) |
| All, on disk | 606,920 |

Every spell of the masters has its ASPT row (v0.0.74). Before, a spell had a row only when a character, a race, a
script, the starting rule, a trap or a birthsign named it: 779 of the 1,065 spells of the three masters. The 286
others (the shrine and skill blessings and the spells no character sells, knows or casts) now
follow every named row, in the masters' record order, so a named spell keeps its row number and a saved game made
before still names the same spells. Measured on the three masters (16 December 2026): ASPT, ASPC and ASPE 1,065
rows each (4,260 bytes each, 1,144 more), AEFF 310 more effects (4,340 bytes), the id index ASPX 572 bytes more, and
536 more names in STRS (13,674 bytes): 22,016 bytes more on disk, nothing more in memory.

For comparison, `combat/actors.txt` (the combat sheets, kept: nothing of it is removed) is about 480 KB of text for
the NPCs of Morrowind.esm only, without inventory, spells or creatures.

## In memory

The rows stay on disk. An actor's row is read when the actor is first needed (a script names it, a fight starts); its
live record then holds what play changes. Resident while the game runs:

| | Bytes |
| --- | ---: |
| The live records (a pool of 128, 268 bytes each, measured on the host build) and the player's | 34,572 |
| The dead counts (2 bytes an actor) | 6,874 |
| The worn records (v0.0.74: 42 bytes each on the Amiga, only for the records that wear another set than their start set; none until the first, room for 4, doubled when full; counted against the item and spell changes, 11 changes each) | 0 to 168 usually |
| OACT | 1,302 |
| The saved-game buffers (one for a save, one for a loaded save; `aw_save.c`) | 65,536 |

A live record that differs from its row is kept; an unchanged one may give its place to another and is read again
from its row when needed. Finding an actor by id is a binary search on disk (12 reads at most).

## The calls

`engine/aga/src/aw_actorstate.h`. Pure C, no engine headers; the host gives one read function for the file.

```c
int AW_ActorStateOpen(const unsigned char *head,uint32_t head_bytes,const aw_actorstate_io_t *io);
int AW_ActorFind(const char *id);                      /* the actor's row, by its id */
int AW_ActorOfObject(int object,const uint16_t *oact,int count);
int AW_ActorBase(int row,aw_actor_base_t *out);        /* the row as the builder wrote it */
int AW_ActorItem(int item,aw_item_t *out);             /* a shared item */
aw_actor_t *AW_ActorGet(uint32_t reference,int row,int create);   /* the live record of a placed actor */
aw_actor_t *AW_ActorPlayer(void);
float AW_ActorStat(const aw_actor_t *a,int stat);
void AW_ActorSetStat(aw_actor_t *a,int stat,float value);
void AW_ActorModStat(aw_actor_t *a,int stat,float value);
void AW_ActorModCurrent(aw_actor_t *a,int dynamic,float value);
float AW_ActorRatio(const aw_actor_t *a,int dynamic);
int AW_ActorOnDeath(aw_actor_t *a);
void AW_ActorKill(aw_actor_t *a);
int AW_ActorKillSaved(aw_actor_t *a);   /* a saved death put back: no OnDeath, no report */
int AW_ActorDeadCount(int row);
int AW_ActorItemCount(const aw_actor_t *a,int item);
int AW_ActorAddItem(aw_actor_t *a,int item,int count);
int AW_ActorRemoveItem(aw_actor_t *a,int item,int count);
int AW_ActorRemoveSpare(aw_actor_t *a,int item,int count);   /* a copy the player takes: spare ones first (v0.0.74) */
int AW_ActorEquipped(const aw_actor_t *a,int entry);
int AW_ActorWearsItem(const aw_actor_t *a,int item);
int AW_ActorWornSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]);   /* what it wears now (v0.0.74, below) */
float AW_ActorItemArmor(const aw_actor_t *a,const aw_item_t *it);       /* one piece's rating for A */
float AW_ActorUnarmoredRating(const aw_actor_t *a);
float AW_ActorArmorRating(const aw_actor_t *a,const int slots[AW_ACTOR_SLOTS]);
float AW_ActorArmorSkills(const aw_item_t *it,const unsigned char *skills,int *klass);
int AW_ActorSheetSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]);  /* the set its fight sheet was made with */
int AW_ActorWornChange(const aw_actor_t *a,const unsigned char *skills,float unarmored,int one_hand,
                       float (*rate)(int item,const unsigned char *skills,int *klass),aw_actor_worn_change_t *out);
int AW_ActorItemSlot(const aw_item_t *it);             /* an item's first slot, -1 none (v0.0.74) */
void AW_ActorBoundItem(int item);                      /* a bound item's row, named by the host */
int AW_ActorIsBoundItem(int item);
unsigned long AW_ActorBoundSlots(const aw_actor_t *a); /* the slots its bound items hold, a bit each */
int AW_ActorBoundEffects(const aw_actor_t *a);         /* the Bound effects of its castable spells, a bit each */
int AW_ActorHasSpell(const aw_actor_t *a,int spell);
int AW_ActorAddSpell(aw_actor_t *a,int spell);
int AW_ActorRemoveSpell(aw_actor_t *a,int spell);
int AW_ActorStateExport(unsigned char *out,int capacity);
int AW_ActorStateImport(const unsigned char *data,int bytes);
```

Stats: `AWA_ATTRIBUTE + 0..7` (Strength to Luck), `AWA_SKILL + 0..26` (Block to Hand-to-hand), `AWA_HEALTH`,
`AWA_MAGICKA`, `AWA_FATIGUE`, `AWA_LEVEL`, `AWA_HELLO`, `AWA_FIGHT`, `AWA_FLEE`, `AWA_ALARM`, `AWA_DISPOSITION`,
`AWA_DEAD`. The rules, OpenMW's (apps/openmw/mwscript/statsextensions.cpp, aiextensions.cpp,
containerextensions.cpp; apps/openmw/mwmechanics/stat.cpp), written independently:

- Get of an attribute or skill is the modified value (base plus fortify minus damage, never below 0); of health,
  magicka or fatigue the current value (magicka never below 0).
- Set of an attribute or skill sets the base and clears its modifier and damage; of a dynamic stat sets the base and
  the current value to it. Creatures have no skills of their own to set or change.
- Mod of an attribute or skill: the modified value goes up by the amount but not past 100 unless it is fortified,
  the base stays within 0 to 100 (OpenMW's modStat). Mod of a dynamic stat changes the base (not below 0, except
  fatigue) and the current value by the amount.
- ModCurrent of a dynamic stat changes the current value only, never above the base; fatigue may go below 0 (a
  knockdown).
- A current health under 1 is death, whatever the base (OpenMW's setDynamic), from a blow, a spell, a fall or a
  script alike: SetHealth 0 sets the base to 0 too and still kills. A script's health call that takes a living NPC or
  creature under 1 kills it as a blow would: the record's death once (OnDeath, the dead count, an essential
  character's box) and, when its place is loaded, the fight's death or the body a fight leaves. An actor that was
  already under 1 or dead dies no second time. Up to v0.0.66-dev10 a death needed the health at 0 or below and a
  script's kill also a base above 0, so a script's SetHealth 0 never killed.
- The ratio is current over base (1 when the base is 0).
- OnDeath reads 1 once after the actor died. The dead count of an actor id counts every death of it.
- A death already saved is no new death (since v0.0.76). When a load, a cell loaded again or a joining cell lays a
  dead body down from the change list, its record keeps the death as it was saved: OnDeath reads no second 1, and no
  soul trap, essential character's box or event line comes again. A mark saved before a script read it still reads 1
  once, as OpenMW keeps it with the actor (creaturestats.cpp writeState and readState). When the record does not hold
  the death (a save of other game data leaves the actor records and dead counts out), the body's record takes it
  first, dead and counted as the laying always counted it, with no mark (AW_ActorKillSaved, aw_combat.c
  AW_CombatLayCorpse). From v0.0.74-dev8 until this change in v0.0.76 that laying was a new death: a character's
  OnDeath script ran its death branch again after such a load (MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76).
- Item counts are the row's entries plus play's changes; AddItem and RemoveItem with a negative count read it as
  the unsigned 16-bit number it is, and 0 does nothing; RemoveItem takes at most what the actor has. A removal takes
  worn copies first, and the slot a removed piece held stays empty (v0.0.74, [What a person wears](#what-a-person-wears)).
- A bound item a Bound spell gave an NPC or creature is worn while it carries it, in the first slot of its kind (since
  v0.0.74; OpenMW 0.53 spelleffects.cpp `addBoundItem` 184-217, actionequip.cpp, inventorystore.cpp `equip`), and
  the item its own list wore in that slot is not; when the bound item goes, its own item is worn again
  (`removeBoundItem` 219-276, `autoEquip`). Two bound items of one slot: the later one in its change list holds it.
  The player's record is left to the inventory, which keeps the player's own. The bound rows are named by the host at
  their one lookup (`AW_ActorBoundItem`); `AW_ActorItemSlot` gives an item's first slot (OpenMW's slot order, the
  inventory's `AW_SLOT_*`), `AW_ActorBoundSlots` the slots an actor's bound items hold, and `AW_ActorBoundEffects` the
  Bound effects among its castable spells (each spell's effects read once a session, two bytes a spell row).
- AddSpell and RemoveSpell change the actor's own list; a spell added and removed again leaves no change behind.

Not yet: a script's explicit call on an actor placed more than once changing the record of every copy (OpenMW
does that for RemoveItem and the behaviour ratings), the derived disposition (Get reads the base), autocalculated NPCs'
spells by the original spell autocalculation, the abilities' effects on the stats (Fortify Maximum Magicka and the
like come with the magic work).

## What a person wears

Since v0.0.74 a person (an NPC other than the player) wears and holds what the original's rules give it, kept on its
record ([MWSCRIPT-ADDITEM-NO-EQUIP-68](bugs/MWSCRIPT-ADDITEM-NO-EQUIP-68.md); the rules read in OpenMW 0.53
apps/openmw/mwworld/inventorystore.cpp, nothing copied). Up to v0.0.74-dev8 a person always wore its list's worn
entries, so armour or clothing given to it by a script or a conversation stayed in its pack.

- The start set: what the rule below puts on from empty slots, as the original does when a person is made
  (mwclass/npc.cpp 383-389), chosen by the builder from its list (stock it sells included) and written per entry with
  its slot; worn while it still carries it. The engine's own rule chooses the same set from the same list: 3,041 of the
  masters' 3,041 persons agree. A creature starts with its fight sheet's pieces.
- Put on (`add` and `autoEquip`): when armour or clothing is added to a person, by a script's or a conversation's
  AddItem, the console's or a companion's share, the whole set is chosen again from what it carries. First the weapon
  of its best weapon skill among Long Blade, Axe, Spear, Short Blade, Marksman and Blunt Weapon (of that skill the one
  with the highest damage; a bow or a crossbow only with its rounds, else the next skill; nothing broken). Then each
  armour piece rated above the person's unarmoured rating and better than its slot's piece (armour of the same kind
  replaces by its rating; a gauntlet replaces a bracer, never the other way round), then clothing, which replaces only
  clothing, by its value. A person of a beast race wears nothing with a head or a foot part; a stack of two rings or
  more fills both hands. A creature, the player and a werewolf are not dressed this way, as in the original, and a
  bound item keeps its slot over the rest ([MAGIC_EFFECTS.md](MAGIC_EFFECTS.md)).
- Taken off (`remove`): a script's RemoveItem takes worn copies first, and the slot a removed piece held stays empty:
  nothing is put on in its place. A worn piece the player takes from a companion's share is replaced, as the original's
  inventory window asks for: the set is chosen again from what is left. A merchant never offers what it wears: its
  barter list and a sale count only its spare copies. When a bound item a person held goes, the set is chosen again.
- A piece's rating: its armour times the skill of its weight class over iBaseArmorSkill (a piece that weighs nothing:
  its armour); an empty slot, or one with clothing, the unarmoured rating, fUnarmoredBase1 x Unarmored x
  fUnarmoredBase2 x Unarmored (the table's settings, Morrowind's values when it has none). Item condition does not
  lower it yet.
- Kept: the record holds the set only where it differs from the start set, its worn record (42 bytes on the Amiga,
  counted against the item and spell changes); a person that wears its start set costs nothing. Saved with the record
  ([Saved games](#saved-games)).
- HasItemEquipped reads the set. The fight sheet follows it: the sheet is made by the builder with the first armour
  piece of each slot, and 214 of the masters' persons start in other armour (a piece rated at or under the unarmoured
  rating is left off, a better one of two is put on); at a fight's start, and whenever a fighter's armour or clothing
  changes, each armour slot whose piece differs
  adds its weight times the change of its rating (`getArmorRating`: the cuirass 0.3; the shield, the helmet, the
  greaves, the boots and each pauldron 0.1; each gauntlet or bracer 0.05), the struck slot's weight class follows the
  piece, and the shield in the left hand is the one worn now (with a two-handed weapon the sheet keeps no shield, a
  bound one aside).
  Varus Vatinius given the Lord's Mail: its rating for him 226.7 against his Dukesguard cuirass's 45.3, so his sheet
  gains 0.3 x 181.4 = 54.4. The weapon a fight holds is its sheet's, or the one the fight took up since, and so are
  its rounds: a thrower whose start set holds another kind of dart than its sheet throws the sheet's.

Kept by tests/test_actorstate.py on the masters' own rows (Fargoth's ring, Varus Vatinius, the Skaal hunters Bryngrim
and Toralf, Falura Llervu, Severia Gratius, Uvoo Llaren, a beast race, a bound helm, a trader, a companion's share, a
saved game and a save of the build before, the builder's start sets against the engine's rule, and the clothier Milie
Hastien, who wears the first trousers of her stock and offers only the second pair), and in play by the macro
`mechanics/mwscript-functions/additem_worn_fargoth_varus` ([MACROS.md](MACROS.md)). Not yet: a fight's own weapon
choice is the sheet's and is not written into the set, and the weapon and shield drawn in a person's hands are the
sheet's; a creature's start set is its sheet's, not the original's choice; Disintegrate Armor and Weapon.

## Health, magicka, fatigue and death: one authority

An NPC's or creature's health, magicka and fatigue (their maximum and current values) and its death belong to its
live record, as the original keeps them with the actor (a current health under 1 is death). A fight works on a copy,
the fight sheet; while an actor fights, the sheet is the newer of the two. The engine entity's own health field is the
player's only: the game's entity code sets none for a person or creature, so for them it reads 0.

Every part of the engine that asks whether an actor is alive, or how hurt it is, asks one module,
`engine/aga/src/aw_actorhealth.h`:

```c
int AW_ActorVitals(struct edict_s *e,aw_vitals_t *out);   /* current and maximum health, magicka, fatigue; dead; source */
int AW_ActorIsDead(struct edict_s *e);
int AW_ActorIsAlive(struct edict_s *e);
float AW_ActorHealth(struct edict_s *e);
int AW_ActorHurt(struct edict_s *e);
```

What each kind of entity reads:

| Entity | Health and death read from |
| --- | --- |
| The player | His entity's health and his character sheet; dead at 0 or below |
| A placed NPC or creature (one of the game data, a script's or a spell's summon, a debug spawn) | Its fight sheet while it fights, else its live record (dead when marked dead, or out of a fight when its health is under 1); with no record it never changed and is alive (the record is made from its row to read its values) |
| A body the game data places dead | Dead |
| An actor with no game reference (the arena's opponents, a role the builder made) | Its fight sheet while it fights; otherwise alive, with no values |

The record is found through a table indexed by the entity's number (checked against the record on every read), so a
question costs no search of the records. A source check (`tests/test_actor_health_guard.py`) refuses a new read of an
entity's health or death flag outside the module, and a death question asked of the fight alone, unless it is the
player's or Quake's own and is listed with its reason.

Up to v0.0.74-dev7 a place's unload gave every resident a change-list row as if hurt (the entity's health field read
as the actor's), and several checks of "alive" (the path finder's obstacles, the debug teleport's beings, the aim
follow, the debug fight, the companion pick, a creature count) asked the fight alone, so a death kept only on the
record (a script's kill, a body whose fight slot went to another fighter) read as alive. The tracker item is
ACTOR-HEALTH-STATES-74.

## The fight sheet

A fight takes an actor's values from its record and gives them back, so the record stays the one store:

- Every fight start fills the sheet from the actor's record (current and maximum health, magicka and fatigue): the
  player's blow, a shot, a harmful spell, being seen by a hostile actor, a scripted StartCombat, a crime, a companion's
  fight and a fight resumed after a place change alike. An actor already fighting keeps its sheet, and an actor whose
  record is dead starts no fight. Up to v0.0.74-dev7 the blow, the shot, the spell, sight and a resumed fight started
  from the actor's table values, so a hurt resident fought at its full health.
- Every frame each fight's sheet is written onto its record, whoever the fight is against. Up to v0.0.74-dev7 that
  happened only while someone fought the player, so a fight between two actors never reached either record.
- When a fight slot is let go (the fight ends, the place unloads, a save is made, a fallen fighter's slot goes to
  another fighter) its sheet is written onto the record first, and a death reaches the record at once, before it is
  handed on to the change list and the body's rules.
- A spell that lands on a fighter changes its record; the sheet then takes the record's values, so the magicka and
  fatigue the spell changed are kept.
- A script's read of a fighter (GetHealth and the other actor functions) answers the sheet's values and writes
  nothing; a change (SetHealth, ModHealth and the others) takes the sheet's values onto the record, makes the change
  and gives the result back to the sheet.
- The health share that picks a voice line and a greeting's state is the actor's own (its sheet while it fights, else
  its record), not only a fight's.

`dbg actorstate` shows the stores side by side for one actor (the one aimed at, or a reference number; `fights`:
every fighter): its record, its fight slot and sheet, its entity's own health field (filled only for the player),
what the one reading answers, and the AI package a script reads (none for a dead actor). It reads them directly
and writes nothing. `dbg actorstate counts` gives the frame number (two counts apart give the cost per frame),
the reading's reads and searches, the records a read made (a script's actor function or a read of an actor's
values makes the record of an actor that has none, from its base) and the fight sheets loaded and stored;
`dbg actorstate trace on` prints a line for each load and store of a fight sheet with its reason (engage, frame,
release, death, all, sync), a frame's store only when it changed the record or is the first after a load. It is
off by default; off, it costs one pointer test per load and store.

Every state and transition this covers, with what shows it, is listed in [ACTOR_HEALTH.md](ACTOR_HEALTH.md).

Three more native tests run the engine's own code on the real records. `tests/test_resident_package_native.py`: a
living resident's AI package through the script host's opcode path (its actor lookup, death test and package
query, the real interpreter), with the resident's entity health 0 as the game has it and 50 as a synthetic control,
in both nestings of the two package questions; against the death line the engine had before v0.0.74-dev7 (a
reconstruction of that one line) the real-shape resident reads no package and a walk that asks its end inside
"if ( GetCurrentAIPackage == 1 )" never ends, while the control passes. `tests/test_actor_capture_native.py`: the
change list's rows at a place's unload (aw_actors.c AW_ActorsCapture); before v0.0.74-dev8 every resident with a
record got a row at health 0, a hurt one's row said 0 and one killed on its record alone stayed alive in its row.
`tests/test_actor_health_native.py` also takes a hurt, a killed and an untouched resident through a save and its
load by the engine's own writer and reader of the records.

The native tests are `tests/test_fight_sheet.py` (every fight start, the frame's write, and a blow followed by the
fight's end, a place change, a save or a slot taken past the limit) and `tests/test_actor_health_native.py` (a
script's read writes nothing).

## The scripts' actor functions

The compiled scripts reach the record through five opcodes (ACTOR, ITEM, SPELL, COMBAT, DEADCOUNT; the table is in
[MWSCRIPT_BYTECODE.md](MWSCRIPT_BYTECODE.md)): every attribute, skill and dynamic stat call, the level, the
behaviour ratings, disposition, OnDeath, GetDeadCount, the items and spells of any actor, StartCombat and
StopCombat. Item and spell ids and the actor of GetDeadCount are resolved by the builder to rows of the shared
tables, so the engine reads no names while scripts run. The engine side (`aw_mwhost.c`):

- The target is the script's own actor (its edict's record id, found once), another object placed once (its
  reference and the OACT row), or the player (the character sheet, read before the call and written back after;
  the player's items are the game state the engine already keeps).
- While an NPC fights, its fighter sheet (`aw_combat.c`) holds its health, magicka and fatigue; the scripts' calls
  read and write both, and once a frame during a fight its health and its death reach the record (the dead count,
  OnDeath) and wake the scripts that read actors. Combat reading the record itself is the combat work's next step.
- StartCombat writes a fight order on the actor's record (that it fights, and whom: the player or another actor),
  unless either is dead (OpenMW), and starts the fight at once when the actor is loaded and a fight slot is free;
  otherwise the order waits and is taken up later ([COMBAT.md](COMBAT.md) "Fight orders"). The order is saved with
  the record: a record block whose orders name only the player is written as version 1, as before v0.0.68; an order
  against another actor makes it version 2, which adds that actor's reference to each record. Both are read.
  StopCombat ends the order and that actor's fight through the combat layer's per-actor end, and AIWander hands its arguments,
  read as OpenMW reads them, to the ambient tables' wander; both are hooks those parts of the engine fill
  (`aw_mwscript_combat_end`, `aw_mwscript_wander` in `quakedef.h`), and until they do the call is logged and does
  nothing. `AW_MwscriptSpeedAttribute` gives the ambient walk an actor's Speed from its record.
- The original's endgame scripts change `dagoth_ur_1` from afar after he is gone; those calls are ignored, as OpenMW
  does.
- `aw_mwscript_status` prints the record's counters (calls, records made, changed, dropped, disk reads, fights
  started and stopped, wanders).

## A body's things

A dead person's or creature's things are its record's: the list the game data gives it (its levelled entries picked
as the builder picks them), and every change since, whatever made it: a script's or a conversation's AddItem and
RemoveItem, a sale to a merchant, Companion Share. The body's search (E on a body, or `aw_placed body` in the console)
lists exactly that, and a take or a put changes the record, so a script's GetItemCount on the dead actor reads the
same. The record's barter gold is not on the body, as it is not in the original's inventory. This is the original's
rule as OpenMW keeps it: a dead actor's container is its one inventory store (apps/openmw/mwclass/npc.cpp and
creature.cpp getContainerStore, the store apps/openmw/mwscript/containerextensions.cpp changes, shown for a dead actor
by apps/openmw/mwgui/container.cpp). Taking from a body is never theft, and a respawn makes the record again from its
game data.

Up to v0.0.70 the search read the body's game-data list from the area tables, kept what was taken from it or put into
it apart on the world change list, and rolled its levelled entries again at the first search. What a script or
Companion Share gave the person was missing from the body (a hired companion's contract gold), and what a script had
taken from it could be taken again ([BODY-SEARCH-NOT-ACTOR-RECORD-70](bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)). A save
of then still holds those body changes: at the body's first search they move onto its record once (the rolls in place
of the record's own picks), and the world change list keeps no copy. A dead actor the actor table has no record for
shows its game-data list as before. Kept by tests/aga_body_search_test.c and tests/test_actorstate.py; not yet seen in
a running game.

## Saved games

The changed live records and the dead counts are saved as one block (AWAS1: the record's fixed 182 bytes plus 4
bytes per inventory or spell change; 4 bytes a dead count), kept by each actor's reference, in the save file as its
feature 16 (at most the setting `aw_save_block_kb`, 64 KB by default, 32 to 256, since v0.0.66; 32,768 bytes before;
a save over that is refused with a message and the earlier saves kept). A record
not changed by play is not saved; the player's stats are saved with the character. A save without changed actors
is the same bytes as before; an older engine refuses a save that has the block.

Since v0.0.72 a record's flags also keep whether the actor died in a fight holding its weapon and shield (its body
holds them again when its place is loaded, until they are taken: [COMBAT.md](COMBAT.md) "What a body holds"); a
record saved before has the flag clear. Every change of a record's items is told to the engine at once, so a held
item taken from an actor leaves its hands.

Since v0.0.74 a record that wears another set than its start set ([What a person wears](#what-a-person-wears))
carries its worn record: a block with such a record is written as version 3, and each of its records then ends with
one byte, the count of the slots that differ from its start set, and three bytes per such slot (the slot, then the
item row, 0xFFFF for an empty slot). A block without one is written as before (version 1, or 2 with a fight order
against another actor), so a save that changes no one's set is the same bytes. A record saved before wears its start
set, as it did: tests/test_actorstate.py loads a save written by the engine's writer before this change and finds every
person's set unchanged.

Since v0.0.76 a record keeps the Hello rating whole, 0 to 65,535, as the game data holds it (one person of the three
masters has 300); before, it was cut to 255 in the actor table, the live record and the save. A block with a record
whose Hello is above 255 is written as version 4: Hello takes two bytes where its byte stood (183 bytes of fixed part),
with the fight order and the worn record of versions 2 and 3. A block without one is written as before, so a save
in which no changed person has a Hello above 255 is the same bytes. A save written before holds each Hello in its
byte and loads with it unchanged: tests/test_actor_hello.py loads saves of each version written by the engine's
writer before this change.

Since v0.0.76 a save made with another build keeps its changed records and dead counts. Their rows are matched to
this build's table by reference and record id, as OpenMW does, instead of being dropped at the load
([SAVEGAME_PLAN.md](SAVEGAME_PLAN.md#saves-of-another-actor-table-v0076) "Saves of another actor table").

## Next

1. The in-game check in a MiniWind sandbox: a script's SetFight and StartCombat, OnDeath after a fight, a save and a
   load with a changed actor.
2. Combat reading its fighters from the record (one copy of the dynamic stats).
3. An explicit call on an id placed more than once, the derived disposition, autocalculated NPCs' spells.

## Credits

The rules of the stats, the autocalculation and the scripts' calls were learned by reading OpenMW 0.51's source
(GPL-3.0); AmiWind's builder and engine code are its own, nothing copied
([LICENSING_AND_CREDITS.md](LICENSING_AND_CREDITS.md)).
