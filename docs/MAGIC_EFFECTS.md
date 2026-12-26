# Magic effects

_Last updated with AmiWind v0.0.77-dev1 (26 December 2026)._

<!-- contents start -->
## Contents

- [What it shows](#what-it-shows)
  - [Which sound plays](#which-sound-plays)
  - [Shell shapes](#shell-shapes)
- [How it is made](#how-it-is-made)
  - [In step with the cast (v0.0.66)](#in-step-with-the-cast-v0066)
- [Console](#console)
- [Casting (v0.0.61)](#casting-v0061)
  - [Characters cast too (v0.0.66)](#characters-cast-too-v0066)
  - [Bound items on characters (v0.0.74)](#bound-items-on-characters-v0074)
  - [Magic items (v0.0.61)](#magic-items-v0061)
  - [Summoning (v0.0.62)](#summoning-v0062)
  - [Starting spells (v0.0.61)](#starting-spells-v0061)
  - [Always-active spells (v0.0.70)](#always-active-spells-v0070)
  - [Mark and Recall (v0.0.73)](#mark-and-recall-v0073)
  - [What ends Invisibility (v0.0.75)](#what-ends-invisibility-v0075)
  - [What reads the effects, and what stacks (v0.0.76)](#what-reads-the-effects-and-what-stacks-v0076)
  - [Reflect, Disintegrate and Command (v0.0.76)](#reflect-disintegrate-and-command-v0076)
  - [Areas around the hit (v0.0.76)](#areas-around-the-hit-v0076)
  - [Vampirism (v0.0.76)](#vampirism-v0076)
- [Every effect](#every-effect)

<!-- contents end -->

Morrowind draws its spells with a set of small effect meshes and textures of its own: a glow on the casting hands,
a burst at the caster, a bolt per school in flight, a burst where it hits and an orb where an area spell lands.
AmiWind shows them with Quake's own machinery, following the plan in the
[roadmap](ROADMAP.md#near-term-magic-effects-as-sprites-and-bitmap-planes-25-october-2026). From v0.0.66 the game
turns it on by default (`aw_magic_fx 1` in the game's default settings; `dbg magicfx 0` turns it off; a settings file saved by an earlier version with the look off is switched on once at
the first start, and a later `dbg magicfx 0` stays). This page covers the look of spells (`dbg magicfx`) and, from v0.0.61, how the player casts
them, what the effects do and how enchanted items work, which are on by default and do not need the look.

## What it shows

- **The caster's animation**: a character with a shared animation table plays its own spellcast group (the
  target, touch or self variant), and the spell leaves its hands on the group's release key, as in OpenMW; a
  failed cast plays the animation too. From v0.0.66 the player does the same: readying magic (R) raises the open
  hands of the original's spell stance in first person (`idlespell`; the fists of hand-to-hand stay with F), and the
  attack button plays the cast of the selected spell's first range (`spellcast` self, touch or target) with the spell
  leaving on its release key; a failed cast plays it too. The arms from parts show what is worn (a robe's sleeves,
  gloves, bracers) in the stance and the cast, with all three ranges; the baked arms (`dbg camera hands off`) carry
  the target cast for every range. In third person the parts body plays the same groups. Readying magic shows the
  open hands whatever is equipped (decided for the project, 14 November 2026): a drawn weapon is put away, and a
  carried torch, a held candle or lantern and a shield are put away too while magic is ready (no light from them),
  as in the original, where the spell is a two-handed stance that hides what the left hand carries (OpenMW 0.51, its
  weapon types and `updateCarriedLeftVisible`). Readying the weapon or lowering the magic brings them back. Before,
  with a lit torch or a held light the readied-magic hands showed the fist of hand-to-hand beside it. Every image
  checks this on the data it ships (`tools/ready_hands.py`, run by the image step): the spell stances' open hands
  against the fists, on both first-person paths, and the image stops if the two do not differ.
- **The shell**: the original's egg-shaped shell in the spell's colour that wraps the caster while casting and the
  character a spell lands on, from the feet to just above the head (see "Shell shapes" below), worn with the
  effect's own texture, with the effect's own hit model (levitation's rings, the lightning, the restoration stars)
  drawn into it in its place on the body. On the character a spell lands on it follows them and, for the effects
  whose record keeps their hit visual for the whole duration (shields, light ...), stays for that
  duration (`dbg cast NAME dur SECONDS`; 8 seconds by default), as in OpenMW. Levitation shows its own rings under
  the feet for its duration instead (v0.0.75, "Levitation's rings" below). Seen from the player's own eyes it
  is a faint tint of the effect's colour over the view (`dbg cast view veil` brings back the earlier veil, a sprite
  before the eye); `dbg cast orb 0|1|2|3` picks the type to compare: 0 the first prototype (the cast glow), 1 the
  bubble, 2 the bubble with small sprites swirling on its radius (the default), 3 the swirling sprites only.
- **Hand glow**: a small cloud of sparks before the caster's hands, in the colours of the spell's particle texture.
- **Cast**: the school's cast effect around the caster: its particles rising from the feet and a glowing orb as tall
  as the caster (seen from outside), or the burst before the hands (first person), and a glow sprite on each hand.
- **Bolt**: a sprite flying along the view with its trail of particles; with the light setting, a moving light.
- **Hit**: a growing, fading sprite and a burst of particles on the actor the bolt strikes. Since v0.0.70 every
  effect that lands on someone shows its own hit there, its hit sound and its shell, whatever brought it: a sprung
  trap's spell (the poison trap's green puff on the one who opened the lock), a potion drunk, a weapon's enchantment
  on a strike, a script's spell, as well as the spells themselves, as in OpenMW, which plays the effect record's hit
  model on the target when the effect first lands. A spell whose own cast already plays its hit shows it once. The
  look of a landing takes one of the six looks' places for its time and nothing more; `dbg cast` counts them.
- **A trapped soul** (v0.0.73): when a creature's soul goes into a gem, the game's soul trap look (the static
  `VFX_Soul_Trap`) plays where the creature died, beside the conjuration hit sound, as in OpenMW. It is the hit of
  that static's mesh, made by the same rules as an effect's hit, with no sound of its own and no shell. Game data
  without that static gets no look and keeps the sound alone, as the original does; the image step's log says
  which case it found. It takes one of the looks' places for its time.
- **Area**: an orb where the bolt lands (a target spell always makes one; a larger area adds a ring of sprites
  spreading to its size).
- **Sounds**: the cast, the bolt (looping and following the bolt in flight, stopped where it lands), the hit, the
  area burst, and the failed cast (`dbg cast NAME fail`: only the failure sound, no effect).

### Which sound plays

Every magic effect record may name its own cast, bolt, hit and area sounds; when a field is empty the school's
sound plays instead (`<school> cast`, `bolt`, `hit`, `area`). A failed cast always plays the school's
`Spell Failure <School>`. In the game data most effects take their school's sounds; shock and frost have their
own, and a few effects borrow another school's (for example the calm effects use alteration's, the absorb
effects restoration's). The bolt's sound loops while the bolt flies. These rules follow OpenMW
(`mwworld/store.cpp`, `mwmechanics/spellcasting.cpp`, `mwworld/projectilemanager.cpp`). Spells, enchantments,
scrolls and the script commands that make someone cast all go through the same casting, so they play the same
sounds; a potion plays the drinking sound (its effects' own sounds are still to check). The image step converts the sounds the
chosen effects use and writes the whole table, every effect's sound per phase, into the build report
(`magic-effects.json`).

The magicka, the cast chance and the effects on actors are in since v0.0.61 (see "Casting" below). Not yet in the look:
the shields and auras on characters in every case, the lightning rods of shock and the spell icons in the magic menu.

### Shell shapes

Every effect's shell is built in two numbered shapes, both baked into sprites when the image is built (the engine
draws one sprite either way, at the same cost per pixel):

| Shape | Name | What it looks like |
|---|---|---|
| 0 | egg (the default) | the original's "cosmic egg" for every effect: the Shield effect's hit model (`e\magic_hit_S.nif`), an upright shell about one and a half times as tall as wide, from the feet to above the head, worn with the effect's own texture and colour |
| 1 | sphere | a round, dotted see-through bubble in the effect's colour, strongest at its rim, with the hit model's pattern laid in (the first shell of v0.0.54, kept as its own shape for spells and effects that want it) |

The shape is chosen with `dbg cast shell egg|sphere` (saved with the orb type) or for one cast with
`dbg cast NAME ... shape sphere`. Shells seen close (the player's own seen from behind) use a finer 64-pixel copy of
the same shape.

**Where the egg comes from (v0.0.67).** Among all the magic effect visuals in the game data, only the shields' hit
models are shells around the body: `e\magic_hit_S.nif` (Shield), `e\fire_shield.nif`, `e\lightning_shield.nif` and
`e\frost_shield.nif`, each one textured shell about 100 units wide and 150 to 167 tall. The other effects' hit
models are particles, lightning rods, rings or a column. Before v0.0.67 each effect's egg was its own hit model's
outline, so the nine effects whose hit model has only particles (fire, frost, poison, drain, paralyze, light, dispel,
turn undead, summon) fell back to the round dotted sphere. The image step now bakes every effect's egg from the
Shield's hit model, and lays the effect's own textured hit model into it at its place on the body. The build report
(`magic-effects.json`) names the egg's model and, per effect, what its shell was made from.

**Where it stands on a character (v0.0.67).** The engine follows OpenMW's rule for an effect model on an actor
(`apps/openmw/mwrender/animation.cpp`, `Animation::addEffect`):

- The model stands at the actor's feet, at the actor's own scale. For the player this is the race's height; for a
  character it is the reference's scale.
- A creature's model is also fitted to the creature's own size. It is scaled by the largest of its width, its
  length and half its height, over 64 units, when that is above 1.
- A creature shorter than 128 units has its model lowered by the difference (a flying one by a twentieth of it).
- A creature that is wider than it is tall has its model lowered by its height over 128.

The creature's size is the box of the pose it is drawn in. Before v0.0.67 every shell was sized from the collision
box, which is the same human-sized box for every actor. A larger creature's shell, such as Dagoth Ur's, then
wrapped only the middle of its body.

**Seen from the player's own eyes (v0.0.67).** A held shell on the player shows in first person as a faint tint of
the effect's colour over the view, through Quake's own palette shift. It fades out at the shell's end. The earlier
veil was a shell sprite just before the eye: its coarse dots grew into a grid of squares across the view, and it
went on drawing after a switch to third person. That veil is kept as a choice: `dbg cast view veil`, back with
`dbg cast view tint`, saved. Whether the player's own shell shows as first person or third person is now decided
every frame.

**Levitation's rings (v0.0.75).** For Levitate the original's looping look is not a shell. Its hit model
(`e\magic_hit_Levitate.nif`) is three additive ring bands at and below the feet, and the original loops it for the
whole duration of the effect. The three bands are:

- 22 to 27.5 units round, from 19.3 to 11.8 units below the feet;
- 17.2 to 22.5 units round, from 10.4 to 3.9 units below the feet;
- 14.4 to 17.8 units round, from 2.8 below the feet to 2.6 above them.

Baked into the egg's square, which starts 8.5 units below the feet, the lowest band was cut off and only 62 % of the
middle one was kept: a sliver at the egg's foot. From v0.0.75 the image step bakes each band from above, whole, into
one sprite. The table's `rg` line gives each band's width and height. The engine draws the bands lying flat under the
character's feet for the effect's duration, at the actor's scale as OpenMW places a looping model. Each band faces the
eye from above or below. The egg shows only for the hit's moment, and in first person there is no tint. Every other
effect keeps its egg held for its duration.

`dbg cast` reports what the last frame drew, for example "Rings: 3 band(s) of levitate drawn last frame". The game's
palette has no purple, so the bands' purple shows in the palette's nearest colours, a pale grey and white. The cost is
one sprite of 49 KB in the image and up to three sprites a frame while the effect lasts.

## How it is made

Nothing is drawn by hand. The image step (`tools/prepare_magic.py`) reads the user's own game data: each chosen
magic effect's record (school, colour, particle texture, the cast, bolt, hit and area visuals and sounds) and the
effect meshes those name. From each mesh it takes the particle emitters (how many particles, their size, life,
speed, direction and spread, gravity, when they start and stop) and the texture each uses; from each texture a
Quake sprite (32 by 32 pixels, four fading frames, its glow kept as an ordered dither in the image palette) and a
ramp of eight colours for the particles. A phase without its own visual uses the game's default one, and an
effect's particle texture replaces a mesh's texture only where the mesh's root names that texture first, as in
OpenMW. Particle counts are capped for the 68040 (20 to 56 a phase, against up to several hundred in the original).
Beside the effects it reads the static `VFX_Soul_Trap`, when the game data has it, into the soul trap's look: an
entry of the table with its hit phase only and a number outside the magic effects' (1000), which nothing casts.

The engine (`aw_magic.c`) shows them with:

- Quake's particle pool (`r_part.c`): the emitters' particles, in the texture's colours;
- Quake sprites drawn as temporary entities (`cl_tent.c`, `r_sprite.c`): the hand glows, the bolt, the hit and the
  area burst, fullbright, with their fade frames and AmiWind's sprite scale;
- Quake's dynamic lights, only with `dbg magicfx 2`: the bolt's light and a short flash where it lands. A software
  dynamic light rebuilds every surface it touches, so it has its own setting.

With the setting off nothing is loaded, spawned or drawn. The setting's own value is 0; the game's default settings
set it to 1 (v0.0.66). A saved setting from an earlier version keeps its value.

### In step with the cast (v0.0.66)

A cast's look starts on the frame its cast animation starts: the hand glow, the cast sprites, the cast sound and the
orb or egg-shaped shell around the caster (seen from outside) begin together, for every kind of spell (self, touch,
target, summon), as OpenMW plays the casting effects when the spellcast group starts. The look then waits for the
spell itself: the bolt, the touch or the hit on the caster starts on the frame the spell leaves (the release key), and
a failed roll ends the look there with the school's failure sound. Casts without the hands' animation (an item used,
`dbg cast`) play their whole look at once, as before. `dbg cast` shows the shell shape (the egg is the default), the
count of such casts and the frame numbers of the last one: the animation, the look, the cast sound, the shell and the
release.

## Console

| Command | What it does |
|---|---|
| `dbg magicfx 0` / `1` / `2` | magic effects off / sprites and particles (the game's default, saved) / also their light |
| `dbg cast NAME` | cast NAME's look: hand glow, cast, a bolt along the view, its hit and area burst |
| `dbg cast NAME touch` / `self` | the hit within reach / on yourself instead of a bolt |
| `dbg cast NAME fail` | a failed cast: the school's failure sound only |
| `dbg cast NAME npc` | the actor most in front of you (within 600 units) casts NAME at you |
| `dbg cast orb 0` ... `3` | the orb type (see above; saved) |
| `dbg cast shell egg` / `sphere` | the shell shape of the effect set (see below; saved) |
| `dbg cast view tint` / `veil` | your own held shell seen from your eyes: a tint of its colour (the default) or the earlier veil (saved) |
| `dbg cast NAME ... shape egg` / `sphere` | the shell shape for this one cast |
| `dbg cast NAME ... dur SECONDS` | how long the hit shell stays on the character the spell lands on |
| `dbg cast NAME area FEET` | a larger area burst |
| `dbg cast NAME repeat` | cast again as each cast ends (for measurements), until `dbg cast stop` |
| `dbg cast list` | the effects in this image (fire, frost, shock, poison, drain, burden, levitate, shield, paralyze, light, dispel, heal, fortify, turnundead, summon), and the soul trap's look when the game data has it |
| `dbg cast soultrap` | the soul trap's look at the actor most in front of you (within 600 units) |
| `dbg cast` | the setting, the table and the particles and sprites of the last frame |

## Casting (v0.0.61)

The player casts the spells and powers he knows and the spells he made at a spellmaker. The rules follow OpenMW
0.51 (its spell utility, world and spell casting code), written independently.

- **Ready magic** (`R`, `dbg cast ready`): the hands come up open, whatever is equipped (the weapon, a torch or
  another light and a shield are put away while magic is ready); with magic ready the attack button casts the
  selected spell instead of striking, once per press. Readied magic stays readied through doors, teleports and cell
  changes, as the drawn weapon, the fists and a held light do (v0.0.68; from v0.0.65 to v0.0.67 a door's load took it
  for the player's death and the hands came out of the door in the weapon stance). `dbg hands` shows the stance kept.
- **The selected spell**: `dbg cast spell list` shows the known spells and powers (with their number, cost and the
  selection), `dbg cast spell N` selects spell N, `dbg cast spell mN` the made spell N, `dbg cast spell none` clears
  it.
- **The magicka** is paid when the cast starts; with too little the cast is refused ("You do not have enough
  Magicka to cast the spell."). A power costs nothing and works once a day (game hours).
- **The chance**: the effect with the lowest twice-the-school-skill minus its cost term gives the skill; the chance is
  that skill minus the spell's cost, plus a fifth of Willpower and a tenth of Luck, less the Sound effect's magnitude,
  times the fatigue term (1.25 minus 0.5 times the missing share of fatigue), from 0 to 100; Silence makes it 0. A
  roll from 0 to 99 below the chance succeeds; a failure keeps the magicka spent and says "You failed casting the
  spell.". A success gives the school's skill its use. In god mode (`dbg god on`) every cast succeeds and costs no
  magicka, as in OpenMW.
- **Delivery**: the Self effects land on the player; the Touch effects on the actor within a blow's reach in front;
  the Target effects fly as a bolt (the masters' bolt speed) and land on the actor in the line of the cast when the
  bolt reaches it (the fight's own aim test picks it at the cast; the world stops the bolt first if it is in the way)
  and, with an area, on every actor within the area's radius where it lands. A bolt carries its own spell: a later
  selection does not change it.
- **The effects** land through the active effects (each magnitude rolled once between its low and high, the
  duration on the game clock, kept in saved games; docs/MWSCRIPT_BYTECODE.md "Spell effects"). A harmful spell on an
  actor is an attack: it joins the fight, and its health falls with the damage until it dies as by a blow.
- **The effect system**: any of the 143 effects can be applied to any actor by reference (a table of 96 entries, 64 of
  them for the player), over time or once as the original does, with harmful effects told apart. The effects are kept
  in saved games (a block of their own; saves of before it still load, and since v0.0.61-dev3 the block is read at
  its real size, which dev2 got wrong and so lost the effects and the blocks stored after them on a load; a save with
  more than 32 effects on the player needs v0.0.75-dev13 or later, docs/SAVEGAME_PLAN.md). The effects
  of non-player actors run while they are loaded and their damage feeds the fight. Creatures ignore skill effects.
  Light lights the player; Resist Normal Weapons and Weakness to Normal Weapons are read by the combat code; Burden
  and Feather feed the carry weight (docs/INVENTORY.md).
- **The look** is this page's (with `dbg magicfx 1`, the default, or `2`): the cast, the bolt and the hit of the spell's first
  effect of that range (an effect without its own look takes the first of its school). The look's bolt is drawn
  apart from the spell's own; the failure sound plays only with the look on.

### Characters cast too (v0.0.66)

A character or creature that knows spells weighs them in a fight against its weapon at each of its reactions (about
four a second since v0.0.74, once a second before), by OpenMW 0.51's combat rules (written independently): each spell's
effects are rated by what they would do now against its enemy, the player or the character or creature it fights (a
harmful effect by its cost and the enemy's resistance, a summon when none stands by, a healing spell when it is
hurt, a bound weapon by its skill, Blind only on a player with a weapon ready, Silence and Sound only on one with magic
ready), times the game settings for spells (3, or 5 for Target effects) and the spell's chance to succeed. A melee
weapon is rated by its damage, the wielder's strength, its condition, the hit chance and its speed; fists and a
creature's own attacks rate nothing, so a creature or an unarmed caster casts whenever a spell is of use. The best
action wins. A spell is cast from its range (Touch within a blow's reach, the rest from up to 256 map units) with its
enemy in sight and faced (out of range the caster closes in to that range, without swinging its weapon meanwhile;
[COMBAT.md](COMBAT.md), "One decision per reaction"): the magicka is paid, the character's spellcast group plays
(self, touch or target by the first effect; since v0.0.76 from the spell stance, readied before the cast:
[ANIMKIT.md](ANIMKIT.md#an-npcs-spell-stance)), the look starts with it as for the player, and on the release key the
roll decides and the spell leaves as the player's do: its Self effects on the caster, Touch on its enemy in reach,
Target as a bolt from the caster's eye that lands on its enemy. `dbg combat spells off` keeps fighters to their
weapons (the earlier rule); `dbg combat` shows the choices and casts. Also rated as OpenMW rates them: Burden on a
player its magnitude would overburden (by the player's load), Feather on an overburdened caster (only the Burden and Feather on it count as its load: a
character's carried weight is not summed in a fight), Dispel by the harmful spell effects it would lift from the
caster or the helpful ones it would strip from the player, Cure Poison and Cure Paralyzation by each such effect on the
caster (above everything else), Restore Magicka and Absorb Magicka by the caster's need (a spell it knows costs more
than its magicka now), the bound weapons one at a time by the caster's skill in that weapon; the bound longbow only
with arrows, which no fighter carries yet, so it is never cast. The disease cures are never cast, as in OpenMW. Fights
between two characters use their spells, potions and enchanted items too since v0.0.74 (before, their weapons only).

Cost: a fighter's spells are read from the actor table once, at its first choice in the fight (the list, then for each
spell its row, its effects, its flags and each effect's record: 1 + 3n + e reads for n spells with e effects); every later choice, at each reaction, reads nothing from disk and only rates
the kept spells. Each of the 4 fight slots keeps up to 32 spells and 48 effects, about 1.6 KB a slot, 6.4 KB in all,
part of the combat slots for the whole session (no allocation); a new fight reads its fighter again. `dbg combat` shows
the count ("spell reads"). Not measured on the Pi yet: the think's rating cost per choice.

From v0.0.74 they also use their enchanted items against their enemy, by the same rules. With its potions, at each of
its reactions while it is ready for its next move, a fighter weighs every Cast When Used and Cast Once item it carries
by what the item's effects would do now, as a spell's are weighed but with no chance to fail; a When Used item rates
1.25 times that, so a rechargeable item is preferred to the same spell. A When Used item counts only when worn and
with charge left for one use at the wearer's Enchant skill. The character records mark no clothing as worn, so a ring
or an amulet counts as worn when the character carries no other of its kind (two rings), and a weapon or armour by
its equipped mark. An item whose spell is still on the caster (Self effects) or on its enemy for more than 3 seconds
(Touch and Target effects) waits. The best item is used when it rates above the best potion, the weapon and the spell
weighed at that moment: it stays the next action for 0.75 s and is cast from its range with its enemy in sight, with
the spellcast group and the look of its first effect as a spell, without magicka and without a roll. At the release a
When Used item's charge falls by the use's cost (nothing is cast if its charge was spent below that meanwhile), a
scroll leaves the inventory, and the effects go out as a spell's: Self on the caster, Touch on the player in reach,
Target as a bolt. The charge is kept by character and item, saved with the game and recharged over time, as a
striking weapon's is. Cast When Strikes and Constant Effect items are never used this way. `dbg combat items off`
stops it (the earlier rule); `dbg combat` counts the items taken up, cast, used up and short of charge. Cost: the items
are read with the potions, once a fight (one read of the enchantment table per enchanted item carried), and again only
when the inventory changes; each fight slot keeps up to 4 items and 10 of their effects, about 300 bytes a slot.
Fights between two characters use no items yet.

The Magic window (O) selects the spell too: Up and Down move, Enter or a click selects (docs/INVENTORY.md).

A spell flagged as always succeeding in the game data always succeeds.

The cast plays on the player's hands in first person and on the parts body in third person (v0.0.66): the magicka is
paid, the roll made and the spell sent on the cast's release key, not at the press; the refusals (no spell, too
little magicka, a power used today) come at the press, with no gesture.

Not yet: resistances from abilities, reflection, and some effects that need other systems to read their magnitude.
Levitate, Jump, Slowfall and Water Walking change the player's movement
([PLAYER_MOVEMENT.md](PLAYER_MOVEMENT.md#jumping-the-air-and-levitate)); since v0.0.75 Water Walking holds every other
person and creature on the water too, with its own magnitude (an ability included:
[PLAYER_MOVEMENT.md](PLAYER_MOVEMENT.md#water-walking)); since v0.0.72 Swift Swim raises his swim speed by
its magnitude in percent, and a Paralyze holds him: while its magnitude is above 0 (never in god mode) he does not walk,
swim, jump or fly (levitating, he falls), attack, cast, use a scroll from the inventory or activate anything, as in the
original. Every other person or creature under a Paralyze is held where it stands too: in a fight since v0.0.74 (no
swing, cast or step; `MAGIC-PARALYZE-DOES-NOT-HOLD-72`), and out of one since v0.0.76: no step of its wander, travel,
follow or escort and its standing pose held, until the effect ends; then it goes on from where it stood
(`ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76`). Not yet: his view still turns, a paralysed swimmer does not float up, and
out of a fight only a Paralyze that landed on the actor holds it, not an always-active spell's.
Since v0.0.72 a Shield effect softens the blows that land on its bearer, the player and every other person or creature:
its magnitude is added to the armour rating a blow is lowered by, read at each blow (before, only the inventory window
added it; `COMBAT-SHIELD-EFFECT-NO-ARMOR-61`), and a fighter's own Shield counts in the weapon rating it weighs against
fleeing. When a Fortify Attribute effect on the player ends, its modifier goes and no damage is left (since
v0.0.76; before, the stat sheet kept it as a raised modifier plus a drop counted as damage,
`PLAYER-FORTIFY-END-AS-DAMAGE-61`; see [What reads the effects, and what
stacks](#what-reads-the-effects-and-what-stacks-v0076)). Light lights the player with
Quake's own entity light while it lasts.

### Bound items on characters (v0.0.74)

A character or creature that casts a Bound spell on itself carries the item while the effect lasts (since v0.0.72)
and, since v0.0.74, puts it on at once, as OpenMW 0.53 does (apps/openmw/mwmechanics/spelleffects.cpp `addBoundItem`
and `removeBoundItem`; actionequip.cpp, inventorystore.cpp `equip` and `autoEquip`; read, written independently):

- The item takes the first slot of its kind (a weapon the right hand, a shield the left, the cuirass, helm and boots
  their own slots, the gauntlets both hands), and what the character's own list wore there is set aside, not dropped.
  Two bound items of one slot (two bound weapons): the later one holds it. The record answers so everywhere: the
  original's `HasItemEquipped` on that character says 1 for the bound item and 0 for the piece it replaced.
- In a fight the bound weapon goes into the hand at once, whatever its rating (a bound longbow only with arrows to
  shoot); its model is loaded with the caster when its spells hold a Bound weapon effect. The bound armour counts on
  the fight sheet: the armour rating changes by the slot's weight (cuirass 0.3; shield, helm, greaves, boots, each
  pauldron 0.1; each gauntlet 0.05) times the bound piece's rating less what the slot gave before (OpenMW's
  `getArmorRating`), a blow on that slot sounds as the bound piece's class, and a bound shield is the shield it blocks
  with, whole.
- At the effect's end, or its death, the item goes and its set is chosen again from what it carries (the original's
  `autoEquip`; since v0.0.74 by the whole rule, [ACTOR_STATE.md](ACTOR_STATE.md) "What a person wears"); in a fight
  its own weapon goes back into the hand. The fight sheet follows every armour piece it wears in the same way, its own
  and the ones given to it, not only the bound ones.
- The player is unchanged: since v0.0.72 the player's bound item is worn at once and the item worn before comes back
  at the end, through the inventory's own equip.

Not yet: the bound armour is not drawn on a character's body (a person's body is one model) nor a bound shield in its
hand; a beast race (Argonian, Khajiit) is given a bound helm or boots too, where OpenMW ends the effect at once; a
character spawned during play (`dbg gym spawn`) draws a held model only when the level has it loaded already.

`dbg cast spell list` counts the bound items given and taken and the fights that took up a bound weapon or put bound
armour on or off; `dbg combat` counts the bound weapons taken up, the sheets that wore bound armour and the bound weapon
models loaded with their casters. The check in play: `tools/engine_smoke.py --macro gym/tour_bound`.

Cost: each spell's effects are read once in a session and kept as two bytes a spell row (about 2.1 KB for the
three masters' 1,065 spells, taken at the first ask); after that a character's spawn reads its spell list (two actor
table reads) to load the models of its bound weapons; the record's answers look through its change list in memory (no
read); a fight reads its record's own list and one item row per changed slot once when a fighter's armour or
clothing comes or goes. CPU and DRAW: nothing per
frame. Not measured on the Pi yet.

### Magic items (v0.0.61)

The game's enchanted items work by their enchantment's kind, by OpenMW 0.51's rules (its spell casting, combat and
active spells code), written independently. The builder writes every enchantment of the masters into the actor table
(its kind, its cast cost before the user's Enchant skill, its full charge and its effects; docs/ACTOR_STATE.md); the
engine reads an item's enchantment by its id when the item is used, strikes or is put on, and keeps the last two.

- **Cast When Strikes**: a weapon blow that hits, or is blocked, casts the weapon's enchantment: its Touch and Target
  effects land on the one struck, its Self effects on the striker. Each strike takes charge: the enchantment's cost
  less one percent for each point of the striker's Enchant skill over 10, at least 1. With too little charge left
  nothing is cast and the player is told "Item does not have enough charge.". The player's strikes give Enchant its
  use; an NPC's or a creature's weapon works the same way on the player (its spent charge is kept for the session; this
path has not yet been seen in game, although 408 actors hold such a weapon). Weapons and shields with a Cast When
Strikes or Cast When Used enchantment can be equipped (before dev3, 191 strike weapons, 59 use weapons and 20 use
shields, the iron shardaxe among them, were refused); Constant Effect items are worn as before.
- **Cast When Used** and **Cast Once** (scrolls): select the item (in the Magic window's Magic Items since v0.0.64,
  or `aw_magic select ID` in the console; a scroll needs no charge to be selected), ready magic and press the
  attack button (or `dbg cast now`): it is cast without a success roll, paying its charge as above (a Cast Once item
  is used up instead); Self effects on the player, Touch on the actor in reach, Target as a bolt. A selected item and
  a selected spell exclude each other, as in the original. Since v0.0.67 a Cast Once scroll is also cast by its Use
  in the inventory window (E, Enter or a double-click; the window closes first): the same cast, without selecting it,
  refused while a script keeps magic switched off. The console prints `Used <name> (cast once): N effects, M left.`
  for each item cast this way or from the Magic window (see [INVENTORY.md](INVENTORY.md)).

For tests, `dbg give spell` (v0.0.67) gives the player spells and powers of the game data as the scripts' AddSpell
does, saved with the game: alone it opens a list box of them by name with Spells and Powers buttons (type to search,
Enter learns one); `dbg give spell ID` learns one by its record id; `dbg give spell all` learns every listed one in
its base form; `dbg give spell list [N]` prints page N of the list (20 a page) on the console. The list is the spells
the build's actor table holds (every spell a person, a creature, a script, the starting rule or a trap names), of the
kinds a player can know and cast; abilities, blights, diseases and curses are not given. The player's list keeps at
most 255 changes and the Magic window lists 32 rows, so `all` shows those limits (PLAYER-SPELL-CAP-58).
- **Constant Effect**: a worn item's effects are active while it is worn and end when it comes off (each magnitude
  rolled once when it is put on): a ring of Fortify Agility 30 takes Agility from 30 to 60 on and back to 30 off. They
  are kept in saved games and set again from what is worn after a load, each at the magnitude the save holds (a
  ranged magnitude is not rolled again by the load; since v0.0.75); an effect of a worn item that its wearer's own act
  ended (Invisibility) stays off through the save and the load until the item is put on again. A ring moved to the
  other hand counts as put on again. The worn Constant Effect items of non-player
  characters are not applied yet, and the item table holds the base game's items only (Tribunal and Bloodmoon items
  are not in it).
- **Charge**: the player's items keep their charge in saved games and recharge over time
  (`fMagicItemRechargePerSecond`); the HUD's magic box shows the selected item's charge. God mode spends none.

`dbg cast spell list` also shows the selected item's charge and how many items were used, refused for lack of
charge, how many strikes cast, and how many worn effects are active.

### Summoning (v0.0.62)

A summoning effect (Summon Scamp to Summon Storm Atronach, Summon Centurion Sphere) calls up the creature the
effect's game setting names (sMagicScampID and the others), by OpenMW 0.51's rules (its summoning and actors code),
written independently. It works from a spell, a scroll or an enchanted item alike, since it is an effect like any
other.

- The creature appears 120 game units in front of the caster, facing as the caster faces (where that spot is
  blocked, beside or behind), with a short flash, and stays while the effect lasts on the game clock. Since v0.0.77
  a spot where a person or creature already stands counts as taken too, and with all four taken the creature
  appears on a ring of spots around the caster, so it does not appear inside another one while a free spot is near
  (SPAWNED-ACTORS-STACK-ON-ONE-SPOT-77).
- It follows the player, comes back beside the player after a door or a loaded game while the effect lasts, and
  goes with the same flash when the effect ends.
- When it dies the effect ends at once and its body goes a few seconds later.
- It fights for its summoner (v0.0.74), by the original's rule as OpenMW 0.53 has it (actors.cpp `engageCombat`,
  npc.cpp `onHit`, combat.cpp `friendlyHit`): its summoner keeps the first one whose blow, shot or harmful spell
  reached it, or that it struck itself, and the summon fights that one at once, without waiting to see it; that record
  goes when that one dies, leaves, ends its fight or is out of range, and the next blow sets it again. A summon already
  in a fight keeps it until it ends (OpenMW turns to the nearest of several). It never turns on its summoner by
  itself: the player's own blows or harmful spells on his summon while it fights no one are friendly hits, and only
  the fourth makes it fight him; a shot is never friendly. Its fights are no crime of the player's.
- A person or creature that casts a summoning spell calls up its creature too (v0.0.74): it appears in front of its
  caster, follows it, fights the one its caster struck or was struck by at once and the one its caster fights once it
  sees and notices it (the player included), and goes when the effect ends, when its caster dies or when its caster
  leaves the loaded area. Two of the eight summons at once are always left for the player's own. A Calm on its caster
  ends only the caster's own fight. The summon fights on, and once the Calm has ended the caster joins its fight again.
  OpenMW 0.53's spelleffects.cpp stops only the calmed actor's own fight, and actors.cpp `engageCombat` makes an actor
  join an ally's fight unless a Calm is on it.
  Hours passed (a rest, a wait, a training, a paid ride, a jail stay) run its effect out with the caster's other
  effects, within OpenMW's actors processing range (since v0.0.75; see [RESTING.md](RESTING.md)).
- The creatures are the game's own records (the summoned scamp, clannfear, daedroth, dremora, golden saint, hunger,
  winged twilight, the flame, frost and storm atronachs, the ancestor ghost, the skeletal minion, the bonewalker and
  the greater bonewalker, the bonelord and the centurion sphere), drawn with the creature library's models of the
  same kind: the builder gives each a base in the actor table and writes the effects' creatures into
  `maps/chim-summons.txt`.

What it costs: one creature model while it stands (445 to 589 triangles; its model file 183 to 316 KB, the walking
model 358 to 472 KB when the same kind of creature is not already loaded nearby), about 2 KB of the engine's own
memory, a look over the active effect entries (96 at most) each frame while any effect is active, and a look over the eight
summon slots four times a second while one stands (its foe; no scan of the world's actors) and at each blow, shot or
harmful spell that reaches an actor.

Not yet: its record's script is not attached (the bonewalkers' disease script), the original's summon start and end
effect meshes are not converted (a Quake teleport flash stands in), a creature that is hostile by its Fight does not
yet attack the player's summon on sight (only once the summon fights it), and the player's friendly blow on his own
summon does it no harm here (in the original it does). None of it is checked in play yet.
`aw_mwscript_status` counts the summons, the foes they took and the friendly hits; `aw_mwscript_status summon EFFECT
SECONDS` lands a summoning effect on the player for SECONDS (a test route, as a cast's Self effect lands); with the
combat readout on (`dbg combat readout on`) each foe a summon takes is a console line ("Summon: NAME takes NAME as
its foe"). The play check: `dbg script run mechanics/spell-effects/summon_takes_attacker` (a scamp against a mudcrab
in the stats gym).

### Starting spells (v0.0.61)

A new character starts with the spells of the race and the birthsign and, as in the original, with the starting
spells the class and skills give: among the game's spells flagged as starting spells (in the masters' order), each
one the race does not give already, whose cost the character's magicka (Intelligence times fPCbaseMagickaMult) can
pay, whose chance (twice the weakest school's skill, less the cost, plus a fifth of Willpower and a tenth of Luck) is
at least fAutoPCSpellChance, and whose named attribute or skill is at least iAutoSpellAttSkillMin (OpenMW 0.51
autocalcspell.cpp). They are chosen from the character as character creation builds it, so they change with the
race, class and birthsign there and never later. `dbg cast start` lists them.

Which effect names a skill or an attribute, and which has no magnitude or no duration, comes from the effects' fixed
list, as in the original: the effect records carry none of these marks (OpenMW 0.51 loadmgef.cpp, its fixed flags).
Since v0.0.76 the rule reads them there, and from the character's base skills and attributes (an active Fortify does
not count). Before, no starting spell was ever refused for its attribute or skill: a Breton mage, healer or
spellsword also started with Feet of Notorgo (Fortify Speed), which the original refuses under a base Speed of 70.
A Breton mage of the Mage sign starts with 9 of them.

| Command | What it does |
|---|---|
| `dbg cast casting off` / `on` | casting off / on (default; not saved) |
| `dbg cast ready` (`R`) | ready or lower the magic |
| `dbg cast spell list` / `N` / `mN` / `ID` / `none` | the spells and the selection (`ID`: a known spell by its record id, such as `mark`) |
| `dbg cast spell grant N` | for tests: give the player spell N (the actor table's spell row) and select it |
| `dbg cast now` | cast the selected spell, or use the selected magic item, now (as the attack button with magic ready) |
| `dbg cast start` | the starting spells the class and the skills gave the character made in this session |
| `dbg cast strike` | for tests: the held weapon's Cast When Strikes as if its blow landed on the actor in reach |

These words live under the magic effects' own command (`aw_magicfx`), so casting adds no console command or setting
to the engine's resident registries. Burden and Feather on the player go to the encumbrance once the inventory's
encumbrance call is in the build.

### Always-active spells (v0.0.70)

An ability, a disease, a blight or a curse that a script adds to a character (`AddSpell`), the player included, acts
on that character for as long as it stays in the character's spell list, by OpenMW 0.53's rules (its active spells
and spell effects code), written independently:

- Only the spell's effects on the character itself count, and no resistance applies to them.
- A disease's or a blight's Drain lowers the attribute or the fatigue at once; a curse's Fortify raises it as a cast
  spell would. An ability changes the base values: its Fortify Attribute and Fortify Skill raise the attribute and the
  skill themselves (a vampire's Strength, a werewolf's), its Damage of health, magicka or fatigue lowers the maximum.
- Effects that act every second, such as a regeneration's Restore Health, act every second while the spell is there.
- Each magnitude is the middle of its range (the game data's abilities have one value; its diseases a range), the
  same value the engine has used for these spells' resistances since v0.0.62, so a removal takes away exactly what was
  given.
- `RemoveSpell` and a cure (Cure Common Disease, Cure Blight Disease, the cures of a Temple or Imperial Cult shrine)
  take a spell's effects away again: the drained attribute comes back.
- `GetEffect` reads these effects on any character, and `GetSpellEffects` reads 1 for every such spell in the list.
- A saved game keeps them: what they did to the stats, the list (the player's own spells, bought or given, are now
  saved too) and the effects that act every second.
- A vampire's Sun Damage hurts outdoors by day: each second it takes its magnitude times the sun's share, which is
  the sun's height (none before 6:00 and from 20:00, rising until 8:00, setting from 18:00, the times the game's
  settings ship with) times how much of the sun the weather lets through (a clear or cloudy sky all of it, fog a
  quarter, overcast, rain, snow and the storms none), but at least the sun's height times the game setting for a sun
  behind clouds (half in the game data). Indoors, at night and in god mode it hurts nothing. It lowers the current
  health only. A cast Sun Damage lands by the same rule.
- Corprus worsens with time: from the day it is caught, every 24 game hours its drains and fortifications act once
  more (weaker Intelligence, Willpower, Personality and Speed, stronger Strength and Endurance), and the player is
  told with the game's own line. A long wait or rest is caught up one worsening at a time. Cure Blight Disease does
  not cure it, as in the original. When it leaves the list, every drain comes back and what the worsenings added to
  Strength and Endurance stays. A saved game keeps each Corprus' worsenings and when the next one is due.
- Cure Corprus Disease (v0.0.76), by OpenMW 0.53's rule (it purges the Corprus effect), written independently: every
  Corprus in the character's list has its effects taken away as a removal takes them (every drain comes back, what
  the worsenings added to Strength and Endurance stays) and stops worsening, but the spell itself stays in the list:
  `GetSpell` and `GetSpellEffects` still read 1, a later `RemoveSpell` takes it out with nothing more to undo, and an
  `AddSpell` of it changes nothing. A saved game keeps it so. The effect's hit shows and sounds as it lands, whether
  there was a Corprus or not. The main quest's cure does not use this effect: Divayth Fyr's potion removes the spell
  (its dialogue result), as before. `dbg cast resist` counts the Corprus spells cured this way.
- The abilities, diseases, blights and curses in a character's own spell list in the game data act on it from the
  moment it is made: a quest character's fortified skills, a vampire's gains, a blighted creature's drains. A cure of
  such a disease or blight, or a `RemoveSpell` of such an ability, takes it away again, and an `AddSpell` of it brings
  it back. A character saved before this change keeps the stats it was saved with.
- The regenerations in a character's own spell list in the game data act every second, as in the original: an
  ability's Restore Health, Restore Magicka and Restore Fatigue bring the stat back by its magnitude (the middle of
  its range) a second, up to its maximum, while the character lives in the loaded world. In the masters 60 records
  have one: the bears, draugr, trolls, spriggans and bonewolves of Solstheim, the goblins, fabricants and ogrims, Lame
  Corprus, Almalexia and her Hands, Gaenor, Karrod, Gedna Relvel, the Imperfect, Karstaag and Hircine's aspects. In a
  fight the regeneration acts on the fight's own health, fatigue and magicka; a dead character does not regenerate;
  a `RemoveSpell` of such an ability stops it and an `AddSpell` of it back starts it again. The rates are kept by the
  character's reference, not as entries of the active effects, so the places there stay for the spells cast on
  people and creatures; a loaded game reads them again from the loaded characters' own lists. `dbg cast resist` lists
  the kept regenerations and each loaded one's health.
- A diseased creature's or person's blow passes its diseases on (v0.0.72), by OpenMW 0.53's rule (its disease contact
  code), written independently: every melee blow that gets past the hit chance, blocked or not, on the player or on
  another character, rolls each disease of the attacker's list the one struck does not have yet. The chance is
  2.5 % (the game setting `fDiseaseXferChance` times 100, of 10,000), lowered by the one struck's Resist Common
  Disease, Resist Blight Disease or Resist Corprus Disease and raised by its Weakness to the same kind, active spells
  and abilities alike: a spell with the Corprus effect counts as Corprus Disease, else a common disease or a blight by
  its type. A caught disease joins the list as `AddSpell` would, acting at once, and the player reads the game's own
  line, "You have contracted" and the disease's name. The player passes none on, and a shot passes none. Not yet: the
  looping particles on the one who caught it, and catching a disease from a body the player searches. `dbg combat`
  counts the blows that made a contact, `dbg cast resist` the rolls and the diseases caught.

### Mark and Recall (v0.0.73)

Mark keeps the place the player stands, and Recall takes him back there, by OpenMW 0.53's rules (its spell effects
code), written independently:

- They act on the player alone. Cast on someone else, they show their hit on that character and do nothing.
- Mark keeps one place: a newer Mark replaces the older one. Recall with no mark yet does nothing.
- While a script has turned teleporting off (`DisableTeleporting`: the game's scripts do it inside Sotha Sil's
  Clockwork City, inside the Mortrag Glacier and once Dagoth Ur's last form is met), neither acts, and the player who
  cast it reads the game's line
  `sTeleportDisabled`. Tribunal and Bloodmoon carry that line; a build of the base game alone shows their wording.
- Recall takes nobody along: followers stay where they were.
- They land the way every effect lands, so a spell, a scroll, an enchanted item and a potion act alike. A spell pays
  its magicka and rolls its chance first: a failed cast keeps and moves nothing, and plays the school's failure sound.
  A successful Mark or Recall spell is one use of Mysticism, as every successful spell is of its school; a failed one
  is none. The debug marks (`dbg mark`, `dbg recall`) cast nothing, so they cost no magicka and train no skill.
- The mark is part of the saved game (nine named facts of the world change list: the map, the place and the facing),
  so it outlasts saving, loading, travel and every master's area; New Game starts without one.
- Outdoors the mark keeps the original Morrowind position of the feet, and Recall travels as the coordinate teleport
  does: the map that holds the point, the first floor at or below it. In a room it loads that room and puts the player
  where he stood. The facing comes back with him.
- Their sounds and look are the original's: the records of Mark and Recall name no sound or visual of their own, so
  their school's play, as for every Mysticism effect without its own: `mysticism cast` with the cast, `mysticism hit`
  as it lands, `Spell Failure Mysticism` when the roll fails.
- Loading a place silences every sound, so with the magic looks on Recall leaves one second after it lands, as a
  door's load waits for its own sound: its hit is heard before the loading screen (OpenMW keeps the player's own
  sounds over the change of place, so there they are heard too). Meanwhile no door is used; a change of place in that
  second drops the Recall. With the looks off nothing plays and Recall leaves at once.
- A cast made just after arriving somewhere goes off: the one-cast-at-a-time lock and a cast still in the hands
  belong to the place they began in and end with a load (before v0.0.73 a cast could be dropped without a word when
  the new place's clock happened to stand within a cast's length after the last place's cast).

`dbg mark spell` shows the game's mark, whether the scripts allow teleporting now, and the counts of Marks and Recalls
since the start (docs/CAMERA_MARKS.md; the debug marks of `dbg mark` and `dbg recall` are a separate tool with no
counterpart in the game). `dbg cast spell mark` selects a known spell by its record id.

Since v0.0.76 it also names the last travel spell that landed on the player (Mark, Recall, Divine or Almsivi
Intervention) and judges where he stands now against it, so a test reads one line instead of comparing coordinates.
Its last three lines take these forms:

```
Last travel spell: EFFECT from PLACE: RESULT ...
Last travel spell, the place now: PLACE: verdict: VERDICT (A across, U up, within R).
Followers with you on this map: N.
```

- PLACE is the map, then outdoors the original coordinates of the feet with the map's own units after them as
  `local`, in a room (Mournhold's districts included) the origin in the room's units; then the facing, the tilt and
  the cell in words as the debug HUD shows it (`CELL -2,-9 Bitter Coast Region`, `INT Seyda Neen, Arrille's
  Tradehouse`).
- RESULT is `kept as the mark` (then whether the game's mark is still that place), `sent to the mark` or `sent to`
  the marker's cell with its reference (then the destination and the number of followers left behind), `refused: a
  script has disabled teleporting`, `no mark: nothing happened`, `no marker reached: nothing happened`, `to a place
  this image does not hold: nothing happened` or `not possible then: nothing happened`.
- VERDICT: a Recall or an Intervention that was sent is judged against the place it sent the player to:
  `arrived, at the destination` within R across (16 of a room's units, which is 64 of the original's; outdoors 64 of
  the original's, whatever map holds the point), else `did not arrive, away from the destination`. Everything else
  is judged against the place it was cast: `stayed, where it was cast` or `moved away, from where it was cast`. A
  different room, or a room against an outdoor place, is never at the place. The height U is shown, not judged: an
  arrival in a room settles onto the floor below the kept point. When a place cannot be read the verdict is
  `not judged, a place is not known`.
- Recall and the Interventions take nobody along, as in the original (OpenMW's teleport for them leaves the followers
  behind). As one is sent, one line names each follower it leaves: `Followers: ID (ref N), D units away: left behind,
  Recall takes nobody (it follows you)`. The last line counts the actors whose follow, escort or pursuit of the player
  runs on the loaded map, each named on a line of its own, so after the arrival it shows whether anyone came along.

The record is held from the start of the program, like the counts: a newer travel spell replaces it, and New Game
and loading a saved game keep it. It takes a few hundred bytes, is written only when one of these spells lands on
the player, and costs nothing on the frames.

### What ends Invisibility (v0.0.75)

Invisibility lasts its duration while its bearer only moves, and ends on the bearer's own act, as in the original
game (by OpenMW 0.53's rules, written independently):

- every use of something in the world with the use key, before the use does anything: a door, a container, a person
  or creature (so starting a conversation ends it; what is said in the open conversation window does not), an object,
  an item taken, a plant;
- a cast: its start, also a cast refused for too little magicka (a power already used today is no cast);
- an attack: a blow, a shot, a pick or probe used on a lock;
- an item used: a magic item or a scroll, a potion drunk, an ingredient eaten that takes;
- an item picked up from the world (before the take, so a witness sees who stole it) or dropped on the ground;
- an alchemy, repair or recharge try;
- a constant effect item put on.

The effects the act brings land after it: a potion of Invisibility drunk while invisible ends the old one and lands
its own. A worn item's constant Invisibility ends as well and stays off, through a save and its load, until that item
is taken off and put on again; with two sources (a worn ring and a potion), an act ends both and only the one put on
again or drunk again comes back. A script's own setting (`SetInvisible`) is not a spell on the actor and stays. Other
characters follow the same rule for their casts, attacks, magic items and potions. Before v0.0.75 Invisibility ended
only when its time ran out; in the first v0.0.75 builds a door, a container or a person used kept it, and a loaded
game put a worn item's broken Invisibility back on.
`dbg cast spell list` counts the Invisibility the player's own acts ended and names the last act; it lists each worn
item's effect held off (`worn slot S ITEM: effect 39 off until it is put on again`) and, after a load, how many worn
magnitudes came from the save and how many broken effects were left off.

### What reads the effects, and what stacks (v0.0.76)

A Fortify, Drain or Damage on an attribute or a skill counts wherever the original counts it (by OpenMW 0.53's
rules, written independently): the jump (an Icarian Flight scroll's Fortify Acrobatics), the carry limit (Fortify
Strength), the walk and run speed (Drain Speed), the hit chance, the damage and the evasion, the dialogue conditions,
the prices and the persuasion. A value moved below 0 counts as 0. Where the stat itself is worked on, the original
reads its base, without the effects:

- a skill rises with use against the requirement of its base, and its cap of 100 is the base's: a skill under a
  Fortify still trains and rises (before v0.0.76 a skill fortified to 100 or more did not rise at all while the
  effect lasted, and any Fortify raised the requirement);
- training: the price is worked from the base skill; a trainer teaches a skill the player's base has not reached in
  the trainer's own skill; a skill trains up to the governing attribute's value with its effects (a Fortify
  Intelligence lets Alchemy be trained further; before v0.0.76 the attribute's base was read, and the skill with its
  Fortify);
- a faction's rank requirement reads the base attributes and skills; the skill a jail stay lowers or raises is the
  base.

The player's character sheet keeps each attribute and each skill as three numbers, as OpenMW does: the base, the
modifier and the damage. A Fortify raises the modifier and its end lowers it again; a Drain, an Absorb taken from him
and a Damage are damage; a Drain's end and a Restore give back damage, as much as there is, whatever the modifier holds
(the race's and the birthsign's share, a Fortify still running). Before v0.0.76 the sheet kept one number and took it
apart by guess: a Fortify Attribute that ended stayed on the sheet as a raised modifier with as much damage, a Restore
gave nothing back over a birthsign's bonus or while a Fortify ran, and a Damage Skill went into the base, where no
Restore Skill reached it.

The skills' modifier and damage are saved with the game (only while one of them, or an attribute's damage, is not 0: a
save without them is byte for byte as before). An older save loads with each attribute's value kept: its damage is
worked out from the Drain effects it holds and the modifier the race, the birthsign and its running Fortify effects
give, and its skills' share from its effects, as before (there a Damage Skill that acted each second stays in the
base). A character set anew in play (a preset such as `dbg aw hors`) keeps the share of the effects still running.
Other characters and creatures keep one number per attribute and skill (the modifier less the damage), as before.
`dbg levelup` lists each attribute's base, modifier and damage, and each skill's base, its value with the effects and
its damage; `dbg cast spell list` lists what a Restore would give back on each of the player's attributes and skills,
by number. The stats window shows a value above its base in green and below it in red, the skills too (before, every
changed attribute was green and no skill was coloured).

A character's or creature's fight sheet takes its attributes (and a character's skills) with their effects at the
fight's start, whenever an effect lands on it, acts or ends, and when a script changes them; before v0.0.76 it kept the
values it started the fight with.

**What stacks.** Potions and ingredients stack: two Fortify Strength potions drunk give both. Two different spells
stack, and the same spell from two casters stacks. The same spell cast again on the same one by the same caster, a
second scroll of the same kind read, and the same enchanted item used or striking again renew it: the effects still
active from the last one end and the new ones land (before v0.0.76 every cast added its effects again, so two
Icarian Flight scrolls gave Acrobatics 2035 and a recast spell twice its Fortify). Effects of the same source that the
earlier one did not have join it. A cast by another character keeps its caster in the saved game, so it renews after
a load too (before v0.0.76 the next cast after a load added once more). A magic item another character uses lands with
that item's own source, so a second use renews it (before v0.0.76 every use added its effects again); the potions
another character drinks stack, as the player's. An effect that acts each second and is cast again first gives out the
last part of a point it had built up, as it does when it runs out. The player's own enchanted items are told apart by
their record, not by the copy: two copies of the same item used one after the other renew each other, where OpenMW
keeps each copy's effects apart. `dbg cast spell list` counts the casts that renewed an earlier one (its `Recast:`
line).

### Reflect, Disintegrate and Command (v0.0.76)

These effects did nothing before v0.0.76. They now follow OpenMW 0.53's rules, written independently:

- **Reflect.** A spell, scroll or item effect cast on someone else first meets the target's Spell Absorption and
  Reflect in turn: first the sums of the target's always-active spells, then its active effects in order. Each one
  rolls once against its magnitude, and the first that succeeds decides. A reflected effect lands on its caster
  instead, and is not rolled against the caster's own Reflect or Spell Absorption again. Lock, Open, Calm, Frenzy,
  Demoralize, Rally, Soultrap and Turn Undead are never reflected. A reflected Absorb takes nothing, as the original
  game's classic setting has it. The reflect look is not drawn yet.
- **Disintegrate Weapon and Disintegrate Armor.** Each second of the effect, its magnitude in condition points comes
  off the target's gear. The part below a point builds up and comes off with the next whole point. An effect without
  a duration takes all its magnitude at once.
  - Disintegrate Weapon wears the weapon in the right hand.
  - Disintegrate Armor wears the first piece worn, in this order: the shield, the cuirass, the left and right
    pauldron, the left and right gauntlet, the helmet, the greaves, the boots.
  - The player's piece wears the way a blow wears it: it never goes below 0, and at 0 it is taken off and kept to be
    repaired.
  - Another character's or creature's weapon or shield wears while it fights, and is put away at 0. Its armour
    pieces, and its gear out of a fight, keep no condition yet.
- **Command Creature and Command Humanoid.**
  - They land only when a character or creature cast them, the player among them, and never on the player.
    Command Creature lands only on a creature, and Command Humanoid only on a person.
  - When the magnitude reaches the target's level, the target follows its caster as long as a Command holds it.
    Its fight stops. It does not attack the player it follows, and it goes through doors with him.
  - The target's own package waits under the command: its wander, a script's travel or follow, or its record's
    list. That package goes on from where the target stands once no Command of its kind on it reaches its level any
    more, whether the time ran out, a Dispel took the command, or the command ended in some other way.
  - A script's own package given meanwhile takes the command's place for good.
  - A saved game keeps the package under the command. After the load the target follows again while its Command
    holds.
  - At most eight characters are commanded at once. Their allies and the caster's keep their own fights.

`dbg cast resist` counts the reflected effects and how many of them landed on their casters. It also counts the
condition points Disintegrate took, the pieces it broke and the steps that found nothing to wear. For Command it
counts the casts that held, the ones that landed below the target's level and the ones that were not valid where they
landed, and the followers that started, ended and gave way to another package.

### Areas around the hit (v0.0.76)

An effect with an area now reaches everyone in that area around the hit, not only the one struck. This follows OpenMW
0.53's rules, written independently. It covers:

- a Touch spell, the player's or another character's;
- an enchanted item used on Touch;
- a Cast When Strikes weapon, with its Touch and Target effects;
- an enchanted arrow, bolt or thrown weapon, with all its effects;
- a trap's spell, and a script's cast that lands at once.

How it lands:

- Each effect with an area shows its area look and plays its area sound at the hit: the effect's own sound, else its
  school's. It does so whether anyone is near or not.
- The effect then lands on every person and creature within its own area of the one struck, the player among them
  when another character cast it.
- It never lands on its caster, and never again on the one already struck.
- Someone in the reach of several effects gets them together, as one landing.
- A bolt bursts where it lands, as before.
- An enchanted arrow, bolt or thrown weapon that strikes a wall, the ground or an object, and no one, casts its
  enchantment where it stopped: its area effects land on everyone within their area of that point but the one who
  shot it, and the player's own round counts toward his Enchant skill, as a hit does.

Before v0.0.76, such effects landed on the one struck alone, and a round that met no one cast nothing. That covered a
dozen weapons and rounds, the Tribunal artifacts among them, and over forty Touch spells, traps and mines. Not yet
covered: a Touch on a door, a container or another object. `dbg cast spell list` counts the bursts and the others
they reached.

### Vampirism (v0.0.76)

Vampirism marks a vampire while its magnitude is on someone. It comes from the Vampire Sun Damage ability a vampire
gets, or from vampire dust eaten, for the dust's duration. This follows OpenMW 0.53's rules, written independently:

- The dialogue's PcVampire condition reads it among the player's effects, as before.
- From v0.0.76 a character with it on is no crime's victim: a blow against it, or its death, is no assault and no
  murder, as for a werewolf.
- A fighter never casts it.
- Resist and Weakness to Common Disease work against it.

Not yet: a character with it on does not take its race's vampire head (the masters' vampires have theirs in their
records).

## Every effect

One row for each of the game's 143 magic effects (the base game's, Tribunal's and Bloodmoon's), so that the count of
effects that work is a number anyone can check and that moves as the work goes on (v0.0.72). The table is generated by
`tools/magic_parity.py` from four kinds of fact; no state in it is written by hand:

- **The game data**: each effect's record in the three masters (its school and base cost) and how often the game data
  gives it, by source: spells, powers, scrolls (Cast Once), enchantments when used and on strike, constant effects,
  potions, ingredients, abilities, diseases, blights and curses.
- **OpenMW**: where OpenMW's game code names the effect (the file and the function), the reference for its rules.
- **The engine**: what the engine does with it, read from the engine's source at every check: the stat it moves, a
  summon, the resistance it gives (to an effect, or to a disease a blow passes on), and every function that reads its
  magnitude or tests for it by number; also the builder's own uses, where the image step settles an effect from the
  game data (a race's or a birthsign's magicka, a birthsign's stunted magicka).
- **The evidence** (`config/magic-parity-evidence.json`): the tests that prove an effect, the sightings in play (the
  build and the date), and the parts known to be missing, each tied to an open register entry or to the OpenMW place
  the engine does not have yet.

The state follows from them: **missing** when the engine does nothing with the effect (it may land on someone, but
nothing moves or reads it); **partial** when it acts but a part is known missing (an open register entry, an OpenMW
place it lacks, or always-active spells of the game data that give the effect while the engine reads only cast
effects for it); **in the engine, not checked in play** when it acts and nothing is known missing but nobody has seen
it in play yet; **works** when it acts, nothing is known missing, and a sighting in play is recorded. Every way of
bringing an effect (a spell, a scroll, a potion, an enchantment) lands it through the same active effects, so a row
holds for all of them; the always-active spells are the one way that differs, and the state says so.

`tools/magic_parity.py check` (run by the tests, `tests/test_magic_parity.py`) fails when an effect the engine names
is missing from the table or differs from it, when a cited test is not there, when a gap's register entry is no longer
open, or when this block is stale. The game data itself is not part of the repository: the table keeps only the
numbers it read from it, and `tools/magic_parity.py write --data-files DIR` reads them again.

<!-- every effect start -->

**Works: 4 of 143.** In the engine, not checked in play: 85. Partial: 53. Missing: 1.

| # | Effect | School, cost | What the engine does | OpenMW | In the game data | Tests | Seen in play | State |
|---|---|---|---|---|---|---|---|---|
| 0 | Water Breathing (`WaterBreathing`) | Alteration, 3 | aw_breath.c `water_breathing`; aw_drown.c `water_breathing` | actors.cpp `updateDrowning`; spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 4, scroll 2, strike 1, potion 1, ingredient 5 | test_breath.py | no | in the engine, not checked in play |
| 1 | Swift Swim (`SwiftSwim`) | Alteration, 2 | aw_move.c `AW_MovePlayerInputs` | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 3, scroll 1, potion 6, ingredient 4 | aga_move_rules_test.c, test_magic_parity.py | no | partial: 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Swimmer's Blessing (Swimmer's_Blessing), batch spells-self-8 try 24 in v0.0.74-dev6 (2026-12-15): up by 5 expected while it ran |
| 2 | Water Walking (`WaterWalking`) | Alteration, 3 | aw_move.c `water_walking`; aw_mwhost.c `AW_MwscriptLandFrom` | actorutil.cpp `hasWaterWalking`; magiceffects.cpp `truncate`; spelleffects.cpp `shouldRemoveEffect`; 5 more | spell 1, scroll 1, used 1, potion 1, ingredient 4, ability 3 | test_aga_native_source.py | v0.0.72-dev7 (2026-12-07, by hand): cast swimming at the surface of the sea south of Seyda Neen: it landed for its 60 s, the player rose onto the water and walked about 990 units on it at a steady height; magicka 9 a cast; v0.0.72-dev7 (2026-12-07, by hand): cast after a dive to about 245 units below the sea's level south of Seyda Neen: refused with the game's message that the effect cannot be cast right now, nothing landed, the 9 magicka paid; cast again at the surface: it landed and the player walked about 400 units on the water at a steady height | works |
| 3 | Shield (`Shield`) | Alteration, 2 | aw_combat.c `AW_CombatPlayerArmorRating`, `hit_effects`, `weapon_anti_flee` | creature.cpp `getArmorRating`; npc.cpp `getArmorRating`; statsextensions.cpp `installOpcodes` | spell 10, power 2, scroll 7, used 8, strike 1, constant 5, potion 1, ability 1 | aga_combat_rules_test.c, test_mwscript.py | no | partial: 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Eye of Talos (eye of talos), batch spells-self-9 try 53 in v0.0.74-dev6 (2026-12-15): up by 1-8 expected while it ran |
| 4 | Fire Shield (`FireShield`) | Alteration, 3 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | combat.cpp `applyElementalShields`; spellresistance.cpp `getEffectResistanceAttribute`; statsextensions.cpp `execute` | spell 5, scroll 1, used 9, constant 1, potion 5, ingredient 5, ability 1 | aga_combat_rules_test.c, test_magic_parity.py, test_mwscript.py | no | partial: 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Fire Barrier (fire_fathasa_unique), batch spells-self-14 try 2 in v0.0.74-dev6 (2026-12-15): it never showed among the active effects after the cast |
| 5 | Lightning Shield (`LightningShield`) | Alteration, 3 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | combat.cpp `applyElementalShields`; spellresistance.cpp `getEffectResistanceAttribute`; statsextensions.cpp `execute` | spell 5, scroll 1, used 11, strike 1, potion 5, ingredient 3, ability 2 | aga_combat_rules_test.c, test_magic_parity.py, test_mwscript.py | no | in the engine, not checked in play |
| 6 | Frost Shield (`FrostShield`) | Alteration, 3 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | combat.cpp `applyElementalShields`; spellresistance.cpp `getEffectResistanceAttribute`; statsextensions.cpp `execute` | spell 6, scroll 2, used 4, potion 5, ingredient 6, ability 1 | aga_combat_rules_test.c, test_magic_parity.py, test_mwscript.py | no | in the engine, not checked in play |
| 7 | Burden (`Burden`) | Alteration, 1 | aw_cast.c `AW_CastFrame`; aw_combat.c `load_effects` | actor.cpp `getEncumbrance`; spellpriority.cpp `rateEffect` | spell 18, scroll 2, used 2, strike 2, potion 5, ingredient 5 | none | no | in the engine, not checked in play |
| 8 | Feather (`Feather`) | Alteration, 1 | aw_cast.c `AW_CastFrame`; aw_combat.c `load_effects` | actor.cpp `getEncumbrance`; spellpriority.cpp `rateEffect` | spell 5, scroll 1, used 3, strike 1, constant 3, potion 4, ingredient 4 | none | no | in the engine, not checked in play |
| 9 | Jump (`Jump`) | Alteration, 3 | aw_fall.c `landed`; aw_move.c `AW_MovePlayerInputs`, `player_fall` | npc.cpp `getJump`; character.cpp `getFallDamage`; spellpriority.cpp `rateEffect`; 1 more | spell 2, scroll 1, used 1, potion 5 | aga_jump_test.c, test_aga_native_source.py | no | in the engine, not checked in play |
| 10 | Levitate (`Levitate`) | Alteration, 3 | aw_interact.c `levitate_words`; aw_move.c `AW_MoveLevitating`, `AW_MovePlayerInputs`, `levitating`, `levitation_forbidden`, `player_fall`; aw_printstats.c `stance` | creature.cpp `getMaxSpeed`; npc.cpp `getMaxSpeed`; aicombataction.cpp `canFight`; 4 more | spell 6, scroll 4, used 7, potion 5, ingredient 4 | test_aga_native_source.py, test_mwscript.py | v0.0.72-dev7 (2026-12-07, by hand): a cast of Levitate (10 for 30 s) in Seyda Neen: the player rose about 540 units looking up, flew about 590 units along the view in 3 s, held the height with no input (the same height read 4 s apart), sank looking down, and fell when it ended, from about 315 units with no damage; magicka 45 a cast | partial: 2 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Stop the Moon Blessings (shrine_stopmoon_sp), batch spells-partner-4 try 24 in v0.0.74-dev6 (2026-12-16): never on the partner after the cast |
| 11 | SlowFall (`SlowFall`) | Alteration, 3 | aw_fall.c `step`; aw_move.c `AW_MovePlayerInputs`, `player_fall`, `walk_fall` | spellpriority.cpp `rateEffect`; physicssystem.cpp `prepareSimulation`; worldimp.cpp `isSlowFalling` | spell 1, scroll 1, used 2, potion 3 | none | no | in the engine, not checked in play |
| 12 | Lock (`Lock`) | Alteration, 2 | aw_security.c `lock_effect_in`, `lock_effects` | spelleffects.cpp `applyMagicEffect`; spellpriority.cpp `rateEffect` | spell 2, scroll 1, used 2 | none | no | in the engine, not checked in play |
| 13 | Open (`Open`) | Alteration, 6 | aw_security.c `lock_effect_in`, `lock_effects` | spelleffects.cpp `applyMagicEffect`; spellpriority.cpp `rateEffect` | spell 5, power 1, scroll 2, used 2 | none | no | in the engine, not checked in play |
| 14 | Fire Damage (`FireDamage`) | Destruction, 5 | Damage of health (aw_effects.c `act`) | actors.cpp `adjustMagicEffects`; combat.cpp `applyElementalShields`; spelleffects.cpp `applyActorMagicEffect`; 1 more | spell 26, power 1, scroll 5, used 11, strike 25, potion 1 | test_mwscript.py | no | in the engine, not checked in play |
| 15 | Shock Damage (`ShockDamage`) | Destruction, 7 | Damage of health (aw_effects.c `act`) | actors.cpp `adjustMagicEffects`; combat.cpp `applyElementalShields`; spelleffects.cpp `applyActorMagicEffect`; 1 more | spell 24, power 1, scroll 3, used 9, strike 21 | none | no | in the engine, not checked in play |
| 16 | Frost Damage (`FrostDamage`) | Destruction, 5 | Damage of health (aw_effects.c `act`) | actors.cpp `adjustMagicEffects`; combat.cpp `applyElementalShields`; spelleffects.cpp `applyActorMagicEffect`; 1 more | spell 21, power 1, scroll 3, used 13, strike 26, constant 1, ingredient 3 | test_mwscript.py | no | in the engine, not checked in play |
| 17 | Drain Attribute (`DrainAttribute`) | Destruction, 1 | Drain of an attribute (aw_effects.c `act`) | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; 3 more | spell 50, power 1, scroll 6, used 4, strike 4, constant 6, potion 15, ingredient 65, disease 17, blight 5 | test_mwscript.py | v0.0.74-dev6 (2026-12-15): 1 cast passed it in the casting tracker (docs/magic-casting/); the newest, power Berserk (orc_beserk), batch powers-1 try 7: Agility 100 before, 0 during (-100), 100 after 65 s | partial: 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Grave Curse: Agilitiy (grave curse: agility), batch spells-partner-11 try 6 in v0.0.74-dev6 (2026-12-16): still on the partner after its duration |
| 18 | Drain Health (`DrainHealth`) | Destruction, 4 | Drain of health (aw_effects.c `act`) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect` | spell 12, scroll 1, used 6, strike 2, constant 1, ingredient 21 | none | no | in the engine, not checked in play |
| 19 | Drain Magicka (`DrainMagicka`) | Destruction, 4 | Drain of magicka (aw_effects.c `act`) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect` | spell 9, used 4, strike 2, constant 3, potion 1, ingredient 24 | test_mwscript.py | no | in the engine, not checked in play |
| 20 | Drain Fatigue (`DrainFatigue`) | Destruction, 2 | Drain of fatigue (aw_effects.c `act`) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect` | spell 11, used 6, strike 2, constant 1, ingredient 25, disease 3 | none | no | in the engine, not checked in play |
| 21 | Drain Skill (`DrainSkill`) | Destruction, 1 | Drain of a skill (aw_effects.c `act`) | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 55, strike 1, constant 2, ingredient 1, disease 1 | none | no | in the engine, not checked in play |
| 22 | Damage Attribute (`DamageAttribute`) | Destruction, 8 | Damage of an attribute (aw_effects.c `act`) | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `damageAttribute`; 1 more | spell 26, scroll 8, used 8, strike 33, potion 1, ingredient 1 | none | no | partial: on another character it does not count in the blows that character deals and takes |
| 23 | Damage Health (`DamageHealth`) | Destruction, 8 | Damage of health (aw_effects.c `act`) | actors.cpp `adjustMagicEffects`; spelleffects.cpp `applyActorMagicEffect` | spell 32, scroll 1, used 14, strike 15, potion 1, ingredient 5, disease 1 | test_mwscript.py | no | in the engine, not checked in play |
| 24 | Damage Magicka (`DamageMagicka`) | Destruction, 8 | Damage of magicka (aw_effects.c `act`) | spelleffects.cpp `applyActorMagicEffect` | spell 6, scroll 1, used 2, strike 2, ingredient 1 | none | no | in the engine, not checked in play |
| 25 | Damage Fatigue (`DamageFatigue`) | Destruction, 4 | Damage of fatigue (aw_effects.c `act`) | spelleffects.cpp `applyActorMagicEffect` | spell 24, power 1, used 6, strike 6, ingredient 1, disease 1 | none | no | in the engine, not checked in play |
| 26 | Damage Skill (`DamageSkill`) | Destruction, 8 | Damage of a skill (aw_effects.c `act`) | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `damageSkill`; 1 more | used 1 | none | no | partial: on another character it does not count in the blows that character deals and takes |
| 27 | Poison (`Poison`) | Destruction, 9 | Damage of health (aw_effects.c `act`); aw_mwhost.c `AW_MwscriptLandFrom` | actors.cpp `adjustMagicEffects`; spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 23, scroll 4, used 8, strike 23, ingredient 6 | none | no | in the engine, not checked in play |
| 28 | Weakness to Fire (`WeaknessToFire`) | Destruction, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | statsextensions.cpp `installOpcodes` | spell 3, scroll 3, used 1, strike 5, ingredient 2, ability 3 | test_mwscript.py | no | in the engine, not checked in play |
| 29 | Weakness to Frost (`WeaknessToFrost`) | Destruction, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | statsextensions.cpp `installOpcodes` | spell 2, scroll 1, used 1, strike 3, constant 1, ability 2 | test_mwscript.py | no | in the engine, not checked in play |
| 30 | Weakness to Shock (`WeaknessToShock`) | Destruction, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | statsextensions.cpp `installOpcodes` | spell 3, scroll 1, used 1, strike 4, ability 1 | test_mwscript.py | no | in the engine, not checked in play |
| 31 | Weakness to Magicka (`WeaknessToMagicka`) | Destruction, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | statsextensions.cpp `installOpcodes` | spell 3, used 1, constant 1, ability 2 | test_mwscript.py | no | in the engine, not checked in play |
| 32 | Weakness to Common Disease (`WeaknessToCommonDisease`) | Destruction, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`); the chance a blow passes on a Common Disease (aw_cast_rules.c `AW_CastDiseaseEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 1, used 1, strike 1 | test_magic_parity.py, test_mwscript.py | no | in the engine, not checked in play |
| 33 | Weakness to Blight Disease (`WeaknessToBlightDisease`) | Destruction, 4 | the chance a blow passes on a Blight Disease (aw_cast_rules.c `AW_CastDiseaseEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 1 | test_magic_parity.py | no | in the engine, not checked in play |
| 34 | Weakness to Corprus Disease (`WeaknessToCorprusDisease`) | Destruction, 4 | a resistance (aw_cast_rules.c `AW_CastResistEffects`); the chance a blow passes on a Corprus Disease (aw_cast_rules.c `AW_CastDiseaseEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 2 | test_magic_parity.py | no | in the engine, not checked in play |
| 35 | Weakness to Poison (`WeaknessToPoison`) | Destruction, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | statsextensions.cpp `installOpcodes` | spell 2, used 1, strike 4, ingredient 1, ability 1 | test_mwscript.py | no | in the engine, not checked in play |
| 36 | Weakness to Normal Weapons (`WeaknessToNormalWeapons`) | Destruction, 2 | aw_combat.c `normal_resistance` | combat.cpp `resistNormalWeapon`; statsextensions.cpp `installOpcodes` | constant 1 | test_mwscript.py | no | partial: another character's weapon always counts as an ordinary weapon against it |
| 37 | Disintegrate Weapon (`DisintegrateWeapon`) | Destruction, 6 | aw_effects.c `wears`; aw_mwhost.c `effect_wear` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 6, scroll 1, used 2 | test_magic_parity.py | no | partial: on a person or creature other than the player only while it fights (its weapon keeps no condition out of a fight here), and one that breaks is not replaced by another at once |
| 38 | Disintegrate Armor (`DisintegrateArmor`) | Destruction, 6 | aw_effects.c `wears` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 6, scroll 1, used 2, strike 6 | test_magic_parity.py | no | partial: on a person or creature other than the player only its shield while it fights: its armour pieces keep no condition here |
| 39 | Invisibility (`Invisibility`) | Illusion, 20 | aw_combat.c `hit_effects`; aw_mwhost.c `crime_thief`, `detect_thief` | activespells.cpp `update`; actorutil.cpp `isTargetMagicallyHidden`; character.cpp `setVisibility`; 6 more | spell 5, power 1, scroll 4, used 5, potion 5, ingredient 6 | none | no | partial: 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Sanil's Murdrum (sanil's murdrum), batch spells-self-8 try 20 in v0.0.74-dev6 (2026-12-15): up by 1 expected while it ran |
| 40 | Chameleon (`Chameleon`) | Illusion, 1 | aw_combat.c `hit_effects`; aw_mwhost.c `crime_thief`, `detect_thief` | actorutil.cpp `isTargetMagicallyHidden`; character.cpp `setVisibility`; combat.cpp `getHitChance`; 3 more | spell 9, scroll 2, used 12, strike 2, constant 1, potion 6, ability 4 | none | no | partial: 2 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Gaenor's Escape (gaenor_spell), batch spells-partner-5 try 13 in v0.0.74-dev6 (2026-12-16): up by 1 expected while it ran |
| 41 | Light (`Light`) | Illusion, 0.2 | aw_cast.c `AW_CastFrame` | character.cpp `updateMagicEffects`; spellpriority.cpp `rateEffect` | spell 1, scroll 1, used 1, strike 1, potion 5, ingredient 3 | test_mwscript.py | no | in the engine, not checked in play |
| 42 | Sanctuary (`Sanctuary`) | Illusion, 1 | a resistance (aw_cast_rules.c `AW_CastResistEffects`); aw_combat.c `hit_effects` | creaturestats.cpp `getEvasion`; statsextensions.cpp `installOpcodes` | spell 7, power 1, used 6, ability 2 | none | no | partial: 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Baleful Glower (baleful glower), batch spells-self-9 try 49 in v0.0.74-dev6 (2026-12-15): up by 1-8 expected while it ran |
| 43 | Night Eye (`NightEye`) | Illusion, 0.2 | aw_cast.c `AW_CastFrame` | spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect`; statsextensions.cpp `execute`; 1 more | spell 2, scroll 1, used 1, constant 4, potion 6, ingredient 12, ability 1 | test_magic_parity.py | no | partial: the console's GetPCVisionBonus, SetPCVisionBonus and ModPCVisionBonus are not carried out (no game script calls them) |
| 44 | Charm (`Charm`) | Illusion, 5 | aw_mwhost.c `disposition_charm` | dialoguemanagerimp.cpp `goodbyeSelected`; mechanicsmanagerimp.cpp `getDerivedDisposition`; spelleffects.cpp `applyActorMagicEffect`; 1 more | spell 2, power 1, scroll 2, used 2 | aga_dial_rules_test.c, test_magic_parity.py | no | in the engine, not checked in play |
| 45 | Paralyze (`Paralyze`) | Illusion, 40 | aw_ambient.c `paralysis_holds`; aw_cast.c `inventory_cast`; aw_combat.c `AW_CombatPlayerParalyzed`, `fight_warm`, `hit_effects`, `paralysis_holds`; aw_move.c `paralyzed`; aw_mwhost.c `AW_MwscriptLandFrom` | character.cpp `update`; creaturestats.cpp `isParalyzed`; spelleffects.cpp `applyActorMagicEffect`; 4 more | spell 10, power 1, scroll 5, used 5, strike 16, potion 5, ingredient 12, disease 1 | aga_combat_test.c, aga_interact_test.c, aga_jump_test.c, test_ambient_paralysis.py, test_combat_thinkcap.py, test_magic_parity.py | no | partial: a paralysed swimmer does not float up, the player's view still turns, and out of a fight a person or creature is held only by a Paralyze that landed on it, not by an always-active spell's; the player's movement, attack, casting and use are held, and a person or creature is held in a fight (MAGIC-PARALYZE-DOES-NOT-HOLD-72) and, since v0.0.76, out of one (ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76); 4 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Hunter's Venom (BM_paralyze_hirc), batch spells-partner-5 try 6 in v0.0.74-dev6 (2026-12-16): a paralysed partner swung: it should be held (OpenMW apps/openmw/mwmechanics/aicombat.cpp:146, creaturestats.cpp:207-214) |
| 46 | Silence (`Silence`) | Illusion, 40 | aw_cast.c `AW_CastChanceNow`; aw_combat.c `choose_spell`; aw_printstats.c `chance_of` | spellpriority.cpp `rateEffect`; spellutil.cpp `getSpellSuccessChance`; statsextensions.cpp `installOpcodes` | spell 3, scroll 1, used 5, strike 1, potion 5 | none | no | in the engine, not checked in play |
| 47 | Blind (`Blind`) | Illusion, 1 | aw_combat.c `hit_effects`; aw_mwhost.c `combat_noticed`, `crime_witness` | combat.cpp `getHitChance`; mechanicsmanagerimp.cpp `awarenessCheck`; spellpriority.cpp `rateEffect`; 2 more | spell 6, scroll 2, used 7, strike 8, constant 2, ingredient 2 | none | no | partial: 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Blind (blindself), batch spells-self-8 try 35 in v0.0.74-dev6 (2026-12-15): up by 10 expected while it ran |
| 48 | Sound (`Sound`) | Illusion, 3 | aw_cast.c `AW_CastChanceNow`; aw_combat.c `choose_spell`; aw_printstats.c `chance_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spelleffects.cpp `restoreMagicSound`; 3 more | spell 7, used 1, strike 1 | none | no | in the engine, not checked in play |
| 49 | Calm Humanoid (`CalmHumanoid`) | Illusion, 1 | aw_mwhost.c `ai_effects_of` | activespells.cpp `update`; actors.cpp `engageCombat`; actors.cpp `updateCrimePursuit`; 4 more | spell 2, scroll 1, strike 1 | aga_combat_rules_test.c | no | in the engine, not checked in play |
| 50 | Calm Creature (`CalmCreature`) | Illusion, 1 | aw_mwhost.c `ai_effects_of` | activespells.cpp `update`; actors.cpp `engageCombat`; combat.cpp `isAggressionCapable`; 3 more | spell 2, scroll 2 | aga_combat_rules_test.c | no | partial: 4 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Soothe the Savage Beast (soothe the savage beast), batch spells-partner-22 try 21 in v0.0.74-dev6 (2026-12-16): on the partner, a person: OpenMW apps/openmw/mwmechanics/spelleffects.cpp:56-66, 595-607 drops it there |
| 51 | Frenzy Humanoid (`FrenzyHumanoid`) | Illusion, 1 | aw_mwhost.c `ai_effects_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 2, scroll 1, strike 3 | aga_combat_rules_test.c | no | in the engine, not checked in play |
| 52 | Frenzy Creature (`FrenzyCreature`) | Illusion, 1 | aw_mwhost.c `ai_effects_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 2, scroll 1, strike 1 | aga_combat_rules_test.c | no | partial: 3 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Frenzy Creature (frenzy creature), batch spells-partner-22 try 6 in v0.0.74-dev6 (2026-12-16): on the partner, a person: OpenMW apps/openmw/mwmechanics/spelleffects.cpp:56-66, 591-594 drops it there |
| 53 | Demoralize Humanoid (`DemoralizeHumanoid`) | Mysticism, 1 | aw_mwhost.c `ai_effects_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 3, power 1, scroll 3, used 2, strike 2 | aga_combat_rules_test.c | no | in the engine, not checked in play |
| 54 | Demoralize Creature (`DemoralizeCreature`) | Illusion, 1 | aw_mwhost.c `ai_effects_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 2, scroll 2, used 2, strike 2 | aga_combat_rules_test.c | no | partial: 4 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Demoralize Creature (demoralize creature), batch spells-partner-21 try 20 in v0.0.74-dev6 (2026-12-16): on the partner, a person: OpenMW apps/openmw/mwmechanics/spelleffects.cpp:56-66, 608-611 drops it there |
| 55 | Rally Humanoid (`RallyHumanoid`) | Illusion, 0.2 | aw_mwhost.c `ai_effects_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 2, scroll 1, used 2, strike 1 | aga_combat_rules_test.c | no | in the engine, not checked in play |
| 56 | Rally Creature (`RallyCreature`) | Illusion, 0.2 | aw_mwhost.c `ai_effects_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 2, scroll 2 | aga_combat_rules_test.c | no | partial: 4 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Rally Creature (rally creature), batch spells-partner-17 try 11 in v0.0.74-dev6 (2026-12-16): on the partner, a person: OpenMW apps/openmw/mwmechanics/spelleffects.cpp:56-66, 612-615 drops it there |
| 57 | Dispel (`Dispel`) | Mysticism, 5 | aw_mwhost.c `AW_MwscriptLandFrom` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 7, scroll 3, used 5, strike 2, potion 1, ingredient 5 | test_magic_parity.py | no | in the engine, not checked in play |
| 58 | Soultrap (`Soultrap`) | Mysticism, 2 | aw_effects.c `AW_EffectsImport`, `AW_EffectsLandBy`, `AW_EffectsTrapCasters`; aw_mwhost.c `AW_MwscriptLandFrom`, `actor_killed`; aw_soulgem.c `AW_SoulGemTrap` | actors.cpp `soulTrap`; spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 1, scroll 2, used 2, strike 2 | test_magic_effects.py, test_soulgem.py | no | partial: a Soultrap cast by someone other than the player fills no gem of the caster's |
| 59 | Telekinesis (`Telekinesis`) | Mysticism, 1 | aw_scene.c `telekinesis_extra` | door.cpp `activate`; spellpriority.cpp `rateEffect`; worldimp.cpp `getFocusObject` | spell 1, scroll 1, used 2, constant 1, potion 2, ingredient 3 | aga_focus_pickup_test.c, aga_hinged_door_test.c, aga_scene_test.c, aga_telekinesis_test.c, test_telekinesis.py | no | in the engine, not checked in play |
| 60 | Mark (`Mark`) | Mysticism, 350 | aw_mwhost.c `AW_MwscriptLandFrom`; aw_spellmark.c `effect_name`, `trip_effect_name`; aw_spellmark_rules.c `AW_SpellMarkAction` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 1, scroll 1, used 2, potion 1 | aga_spellmark_test.c, test_spell_mark.py | v0.0.73-dev2 (2026-12-11, by hand): on the v0.0.73-dev2 image with the Mark and Recall branch's engine (c7f31b944), cast by the player: at a chance of 0 the cast failed, its 18 magicka paid, no mark kept, the Mysticism failure sound heard; at full chance in Seyda Neen the place was kept (outdoors, the original's coordinates and the facing) with the Mysticism hit sound heard; in the Royal Palace's Reception Area in Mournhold a second Mark replaced the first; a quick save made before that second Mark and loaded after it brought the first back; with teleporting disabled by the scripts the cast was refused with the game's line and the mark stayed; v0.0.73-dev2 (2026-12-11, by hand): the same again with the branch's engine eb19ccc8d: every step as before; Mysticism, a misc skill at 40, gained one use (2 % of the next raise) with each successful Mark and none with the failed one; the debug marks (dbg mark, dbg recall from Balmora) left it unchanged | works |
| 61 | Recall (`Recall`) | Mysticism, 350 | aw_mwhost.c `AW_MwscriptLandFrom`; aw_spellmark.c `trip_effect_name`; aw_spellmark_rules.c `AW_SpellMarkAction` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyMagicEffect`; spelleffects.cpp `shouldRemoveEffect`; 1 more | spell 1, scroll 1, used 2, potion 1, ingredient 1 | aga_spellmark_test.c, test_spell_mark.py | v0.0.73-dev2 (2026-12-11, by hand): on the v0.0.73-dev2 image with the Mark and Recall branch's engine (eb19ccc8d), cast by the player: from Balmora into the Royal Palace's Reception Area in Mournhold, arriving at the mark's place and facing; after a quick load that brought back the mark kept in Seyda Neen, to Seyda Neen outdoors at the mark's place; the Mysticism hit sound heard before the loading screen each time (with the engine before the one-second wait it was not heard); with teleporting disabled by the scripts refused with the game's line, the player not moved; each successful cast one use of Mysticism; v0.0.73-dev2 (2026-12-11, by hand): 50 Recalls in one session with 32 MB of Fast memory and the same engine, each cast 2 s after arriving in the Royal Palace's Reception Area, alternating with debug recalls there: every cast went off and arrived in Seyda Neen; over the 101 loads the map memory, the Fast and the Chip memory stayed the same at each arrival of the same place (Fast memory 512 bytes lower once, at the 38th load, then unchanged), so Recall keeps nothing; the small zone's total free memory stayed the same while its largest free block fell by about 108 bytes at every load, as it does for every load | works |
| 62 | Divine Intervention (`DivineIntervention`) | Mysticism, 150 | aw_intervention_rules.c `AW_InterventionKind`; aw_mwhost.c `AW_MwscriptLandFrom`; aw_spellmark.c `intervention_name`, `trip_effect_name` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyMagicEffect`; spelleffects.cpp `shouldRemoveEffect`; 1 more | spell 1, scroll 1, used 1 | aga_intervention_test.c, test_intervention.py | no | in the engine, not checked in play |
| 63 | Almsivi Intervention (`AlmsiviIntervention`) | Mysticism, 150 | aw_intervention_rules.c `AW_InterventionKind`; aw_mwhost.c `AW_MwscriptLandFrom` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyMagicEffect`; spelleffects.cpp `shouldRemoveEffect`; 1 more | spell 1, scroll 1, used 1, potion 1 | aga_intervention_test.c, test_intervention.py | no | in the engine, not checked in play |
| 64 | Detect Animal (`DetectAnimal`) | Mysticism, 0.75 | aw_detect.c `AW_DetectMarks` | spellpriority.cpp `rateEffect`; worldimp.cpp `listDetectedReferences` | spell 2, scroll 2, used 1, constant 2, potion 1, ingredient 5, ability 1 | test_magic_parity.py | v0.0.72-dev8 (2026-12-08, by hand): on the v0.0.72-dev8 image with the magic branch's engine (1c54291ea), cast by the player at magnitude 100 in Seyda Neen with two scribs spawned about 250 and 400 units ahead: both listed and drawn on the local map as two red squares north of the player's arrow; one killed, then only the other listed and one square drawn; the end of the effect was not seen in that session (the open map holds the spell's clock) | partial: the map shows each detected creature as a small red square drawn by the engine, not the game's own detect animal icon (the map window's addDetectionMarkers) |
| 65 | Detect Enchantment (`DetectEnchantment`) | Mysticism, 1 | aw_detect.c `AW_DetectMarks` | spellpriority.cpp `rateEffect`; worldimp.cpp `listDetectedReferences` | spell 2, scroll 1, used 2, constant 1, potion 1, ingredient 4 | test_magic_parity.py | no | partial: the map shows each enchanted thing as a small blue square drawn by the engine, not the game's own detect enchantment icon (the map window's addDetectionMarkers); the levelled entries of a person's or creature's own list are not looked at before they are rolled, and a spawned person or creature without a live record is not looked into |
| 66 | Detect Key (`DetectKey`) | Mysticism, 1 | aw_detect.c `AW_DetectMarks` | spellpriority.cpp `rateEffect`; worldimp.cpp `listDetectedReferences` | spell 3, scroll 1, used 1, potion 1, ingredient 5 | test_magic_parity.py | no | partial: the map shows each key as a small yellow square drawn by the engine, not the game's own detect key icon (the map window's addDetectionMarkers); the levelled entries of a person's or creature's own list are not looked at before they are rolled, and a spawned person or creature without a live record is not looked into |
| 67 | Spell Absorption (`SpellAbsorption`) | Mysticism, 10 | aw_mwhost.c `protection_chances` | spelleffects.cpp `absorbSpell`; spelleffects.cpp `applyProtections`; spellpriority.cpp `rateEffect` | spell 6, scroll 2, used 11, strike 1, constant 2, potion 5, ingredient 4, ability 1 | test_magic_parity.py | no | partial: the absorb look (VFX_Absorb) does not show on the target |
| 68 | Reflect (`Reflect`) | Mysticism, 10 | aw_mwhost.c `protection_chances` | activespells.cpp `updateActiveSpell`; spelleffects.cpp `applyProtections`; spellpriority.cpp `rateEffect` | spell 8, scroll 2, used 11, strike 1, constant 8, potion 5, ingredient 5, ability 11 | test_magic_parity.py | no | partial: the reflect look (VFX_Reflect) does not show on the one that reflects; 2 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell The Moth-Wing Mirror (the moth-wing mirror), batch spells-self-14 try 39 in v0.0.74-dev6 (2026-12-15): it never showed among the active effects after the cast |
| 69 | Cure Common Disease (`CureCommonDisease`) | Restoration, 300 | aw_mwhost.c `AW_MwscriptLandFrom` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 9, power 1, scroll 4, used 1, potion 6, ingredient 8 | test_script_cast.py, test_spell_store.py | no | in the engine, not checked in play |
| 70 | Cure Blight Disease (`CureBlightDisease`) | Restoration, 2000 | aw_mwhost.c `AW_MwscriptLandFrom` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 8, scroll 4, used 2, potion 1, ingredient 3 | test_script_cast.py, test_spell_store.py | no | in the engine, not checked in play |
| 71 | Cure Corprus Disease (`CureCorprusDisease`) | Restoration, 2500 | aw_mwhost.c `AW_MwscriptLandFrom` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 2 | test_spell_store.py | no | in the engine, not checked in play |
| 72 | Cure Poison (`CurePoison`) | Restoration, 100 | aw_mwhost.c `AW_MwscriptLandFrom` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 6, scroll 1, used 3, potion 3, ingredient 9 | test_script_cast.py | no | in the engine, not checked in play |
| 73 | Cure Paralyzation (`CureParalyzation`) | Restoration, 100 | aw_mwhost.c `AW_MwscriptLandFrom` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 1, scroll 1, used 1, potion 1, ingredient 4 | test_script_cast.py | no | in the engine, not checked in play |
| 74 | Restore Attribute (`RestoreAttribute`) | Restoration, 1 | Restore of an attribute (aw_effects.c `act`) | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 15, power 1, scroll 2, used 1, potion 40, ingredient 35 | none | no | in the engine, not checked in play |
| 75 | Restore Health (`RestoreHealth`) | Restoration, 5 | Restore of health (aw_effects.c `act`); aw_spellstore.c `info_of`, `regen_of_spell` | magicbindings.cpp `addActorMagicBindings`; spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 18, power 3, scroll 6, used 16, constant 4, potion 8, ingredient 11, ability 11 | test_mwscript.py, test_spell_store.py | v0.0.72-dev7 (2026-12-07, by hand): Hearth Heal cast with the health lowered from 40 to 20: back to 40 and not above; magicka 13 a cast; v0.0.74-dev6 (2026-12-16): 16 casts passed it in the casting tracker (docs/magic-casting/); the newest, spell Heal Companion (heal companion), batch spells-partner-4 try 5: on the partner after the cast: no; after 6 s: no; Health 31 before (lowered by 30), 46 after 6 s (+15) | partial: 7 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Veloth's Gift (veloth's gift), batch spells-partner-4 try 29 in v0.0.74-dev6 (2026-12-16): up by 10 x 1 s expected (up to the 30 taken off) |
| 76 | Restore Magicka (`RestoreMagicka`) | Restoration, 5 | Restore of magicka (aw_effects.c `act`); aw_spellstore.c `info_of`, `regen_of_spell` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | scroll 2, potion 6, ingredient 12, ability 2 | none | v0.0.74-dev6 (2026-12-15): 2 casts passed it in the casting tracker (docs/magic-casting/); the newest, scroll Scroll of Restoration (sc_restoration), batch scrolls-self-2 try 18: magicka 0/30 before, 30/30 after 35 s (+30), back to the maximum | works |
| 77 | Restore Fatigue (`RestoreFatigue`) | Restoration, 1 | Restore of fatigue (aw_effects.c `act`); aw_spellstore.c `info_of`, `regen_of_spell` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 2, power 1, scroll 6, used 9, strike 1, constant 4, potion 7, ingredient 12, ability 2, disease 3 | none | no | in the engine, not checked in play |
| 78 | Restore Skill (`RestoreSkill`) | Restoration, 1 | Restore of a skill (aw_effects.c `act`) | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 8 | none | no | in the engine, not checked in play |
| 79 | Fortify Attribute (`FortifyAttribute`) | Restoration, 1 | Fortify of an attribute (aw_effects.c `act`); tools/prepare_character.py `bonuses` | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; 2 more | spell 47, power 2, scroll 7, used 41, constant 33, potion 54, ingredient 43, ability 12, blight 1 | test_mwscript.py | v0.0.74-dev6 (2026-12-16): 28 casts passed it in the casting tracker (docs/magic-casting/); the newest, spell Lustidrike Cocktail (lustidrike_cocktail), batch spells-partner-5 try 4: on the partner after the cast: yes; after 35 s: no; Strength 55 before, 60 during, 55 after | partial: when it ends on the player, the character sheet keeps the drop as damage; on another character it does not count in the blows that character deals and takes; 23 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Vivec's Humility (vivec's humility), batch spells-partner-4 try 32 in v0.0.74-dev6 (2026-12-16): never on the partner after the cast |
| 80 | Fortify Health (`FortifyHealth`) | Restoration, 1 | Fortify of health (aw_effects.c `act`) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 7, power 2, used 8, constant 3, potion 6, ingredient 4, ability 1 | test_mwscript.py | v0.0.74-dev6 (2026-12-15): 3 casts passed it in the casting tracker (docs/magic-casting/); the newest, spell Blood Gift (blood gift), batch spells-self-7 try 14: health 920/920 before, 935/935 during, 920/920 after 65 s | partial: 4 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Roris's Bloom (roris's bloom), batch spells-self-10 try 43 in v0.0.74-dev6 (2026-12-15): maximum up by 5 expected while it ran (no active effect line after the cast) |
| 81 | Fortify Magicka (`FortifyMagicka`) | Restoration, 1 | Fortify of magicka (aw_effects.c `act`) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 4, scroll 2, used 5, constant 3, potion 5, ingredient 7 | none | v0.0.74-dev6 (2026-12-15): 1 cast passed it in the casting tracker (docs/magic-casting/); the newest, scroll Scroll of Mageweal (sc_mageweal), batch scrolls-self-1 try 16: magicka 30/30 before, 56/56 during, 30/30 after 65 s | partial: 3 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Veloth's Indwelling (veloth's indwelling), batch spells-partner-4 try 30 in v0.0.74-dev6 (2026-12-16): never on the partner after the cast |
| 82 | Fortify Fatigue (`FortifyFatigue`) | Restoration, 0.5 | Fortify of fatigue (aw_effects.c `act`) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 6, power 1, used 5, potion 6, ingredient 4 | none | v0.0.74-dev6 (2026-12-15): 4 casts passed it in the casting tracker (docs/magic-casting/); the newest, spell Vigor (vigor), batch spells-self-8 try 28: fatigue 400/400 before, 407/407 during, 400/400 after 35 s | partial: 3 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Spirit of Nerevar (spirit of nerevar), batch spells-partner-4 try 27 in v0.0.74-dev6 (2026-12-16): never on the partner after the cast |
| 83 | Fortify Skill (`FortifySkill`) | Restoration, 1 | Fortify of a skill (aw_effects.c `act`) | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 231, scroll 2, used 55, strike 2, constant 57, potion 1, ability 10 | test_mwscript.py | v0.0.72-dev7 (2026-12-07, by hand): the Scroll of Icarian Flight read on the console: Acrobatics 35 to 1035 for 7 s and back to 35; a standing jump with it climbs to about 45,000 units and the landing kills, a running jump carries about 96,500 units; v0.0.72-dev7 (2026-12-07, by hand): a cast of Fortify Alteration (10 for 60 s): Alteration read 100, then 110 with 57 s left; magicka 30 a cast; v0.0.74-dev6 (2026-12-15): 18 casts passed it in the casting tracker (docs/magic-casting/); the newest, spell Sanguine Horny Fist (dynamic horny fist), batch spells-self-7 try 27: Hand-to-hand 100 before, 110 during (+10), 100 after 35 s | partial: on another character it does not count in the blows that character deals and takes; 197 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell The Eight Gifts (the eight gifts), batch spells-self-10 try 65 in v0.0.74-dev6 (2026-12-15): up by 1-8 expected while it ran (no active effect line after the cast) |
| 84 | Fortify Maximum Magicka (`FortifyMaximumMagicka`) | Restoration, 4 | tools/prepare_character.py `bonuses` | creaturestats.cpp `recalculateMagicka`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; 1 more | scroll 1, constant 1, ingredient 1, ability 6 | none | no | partial: only the race's and the birthsign's own count, set when the character is made; from an item, a potion or a scroll it does not raise the most magicka |
| 85 | Absorb Attribute (`AbsorbAttribute`) | Mysticism, 2 | Drain of an attribute (aw_effects.c `act`); aw_effects.c `AW_EffectAbsorb` | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 23, scroll 8, used 4, strike 5 | test_magic_parity.py | no | in the engine, not checked in play |
| 86 | Absorb Health (`AbsorbHealth`) | Mysticism, 8 | Damage of health (aw_effects.c `act`); aw_effects.c `AW_EffectAbsorb` | actors.cpp `adjustMagicEffects`; spelleffects.cpp `applyActorMagicEffect` | spell 6, scroll 2, used 3, strike 1 | test_magic_parity.py | no | in the engine, not checked in play |
| 87 | Absorb Magicka (`AbsorbMagicka`) | Mysticism, 8 | Damage of magicka (aw_effects.c `act`); aw_effects.c `AW_EffectAbsorb` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | spell 2, scroll 1, strike 1 | test_magic_parity.py | no | in the engine, not checked in play |
| 88 | Absorb Fatigue (`AbsorbFatigue`) | Mysticism, 4 | Damage of fatigue (aw_effects.c `act`); aw_effects.c `AW_EffectAbsorb` | spelleffects.cpp `applyActorMagicEffect` | spell 5, power 1, used 1, strike 2 | test_magic_parity.py | no | in the engine, not checked in play |
| 89 | Absorb Skill (`AbsorbSkill`) | Mysticism, 2 | Drain of a skill (aw_effects.c `act`); aw_effects.c `AW_EffectAbsorb` | magiceffects.cpp `getMagicEffectString`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; 1 more | strike 1 | test_magic_parity.py | no | in the engine, not checked in play |
| 90 | Resist Fire (`ResistFire`) | Restoration, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `execute`; statsextensions.cpp `installOpcodes` | spell 5, scroll 2, used 7, constant 5, potion 5, ingredient 3, ability 8 | test_mwscript.py | no | in the engine, not checked in play |
| 91 | Resist Frost (`ResistFrost`) | Restoration, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `execute`; statsextensions.cpp `installOpcodes` | spell 6, scroll 2, used 5, constant 4, potion 5, ingredient 8, ability 11 | test_mwscript.py | no | in the engine, not checked in play |
| 92 | Resist Shock (`ResistShock`) | Restoration, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `execute`; statsextensions.cpp `installOpcodes` | spell 5, scroll 2, used 6, constant 3, potion 5, ingredient 2, ability 6 | test_mwscript.py | no | in the engine, not checked in play |
| 93 | Resist Magicka (`ResistMagicka`) | Restoration, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 5, used 7, strike 3, constant 6, potion 5, ingredient 3, ability 8 | test_mwscript.py | no | in the engine, not checked in play |
| 94 | Resist Common Disease (`ResistCommonDisease`) | Restoration, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`); the chance a blow passes on a Common Disease (aw_cast_rules.c `AW_CastDiseaseEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 6, used 1, constant 1, potion 5, ingredient 9, ability 5 | test_magic_parity.py, test_mwscript.py | no | partial: 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell The Dove's Promise (the dove's promise), batch spells-self-10 try 64 in v0.0.74-dev6 (2026-12-15): up by 1-30 expected while it ran |
| 95 | Resist Blight Disease (`ResistBlightDisease`) | Restoration, 5 | the chance a blow passes on a Blight Disease (aw_cast_rules.c `AW_CastDiseaseEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 5, constant 1, ability 2 | test_magic_parity.py | no | in the engine, not checked in play |
| 96 | Resist Corprus Disease (`ResistCorprusDisease`) | Restoration, 5 | a resistance (aw_cast_rules.c `AW_CastResistEffects`); the chance a blow passes on a Corprus Disease (aw_cast_rules.c `AW_CastDiseaseEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 10, ability 1 | test_magic_parity.py | no | partial: 5 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Meris's Warding (meris's warding), batch spells-self-10 try 31 in v0.0.74-dev6 (2026-12-15): up by 20 expected while it ran |
| 97 | Resist Poison (`ResistPoison`) | Restoration, 2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 6, used 4, constant 3, potion 5, ingredient 3, ability 6 | test_mwscript.py | no | in the engine, not checked in play |
| 98 | Resist Normal Weapons (`ResistNormalWeapons`) | Restoration, 5 | aw_combat.c `normal_resistance` | combat.cpp `resistNormalWeapon`; spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | constant 2, ability 8 | test_mwscript.py | no | partial: another character's weapon always counts as an ordinary weapon against it |
| 99 | Resist Paralysis (`ResistParalysis`) | Restoration, 0.2 | a resistance (aw_cast_rules.c `AW_CastResistEffects`) | spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 1, used 3, constant 3, ingredient 3, ability 14 | test_mwscript.py | no | in the engine, not checked in play |
| 100 | Remove Curse (`RemoveCurse`) | Restoration, 15 | aw_mwhost.c `AW_MwscriptLandFrom` | spelleffects.cpp `applyActorMagicEffect`; spellpriority.cpp `rateEffect` | none | test_script_cast.py | no | in the engine, not checked in play |
| 101 | Turn Undead (`TurnUndead`) | Conjuration, 0.2 | aw_mwhost.c `ai_effects_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 7, used 2 | aga_combat_rules_test.c | no | partial: 7 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Turn Undead (turn undead), batch spells-partner-23 try 2 in v0.0.74-dev6 (2026-12-16): on the partner, a person: OpenMW apps/openmw/mwmechanics/spelleffects.cpp:578-582 drops it there |
| 102 | Summon Scamp (`SummonScamp`) | Conjuration, 12 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, scroll 1, used 2, constant 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 103 | Summon Clannfear (`SummonClannfear`) | Conjuration, 22 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, used 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 104 | Summon Daedroth (`SummonDaedroth`) | Conjuration, 32 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 2, scroll 1, used 1 | test_mwscript.py, test_summon_fight.py | no | partial: 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Summon Hrelvesuu (sp_nchurdamzsummon), batch spells-self-14 try 38 in v0.0.74-dev6 (2026-12-15): it never showed among the active effects after the cast |
| 105 | Summon Dremora (`SummonDremora`) | Conjuration, 28 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, used 3 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 106 | Summon Ancestral Ghost (`SummonAncestralGhost`) | Conjuration, 7 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 2, used 3 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 107 | Summon Skeletal Minion (`SummonSkeletalMinion`) | Conjuration, 13 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 2, scroll 1, used 3 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 108 | Summon Bonewalker (`SummonBonewalker`) | Conjuration, 13 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, used 2 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 109 | Summon Greater Bonewalker (`SummonGreaterBonewalker`) | Conjuration, 15 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, used 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 110 | Summon Bonelord (`SummonBonelord`) | Conjuration, 25 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, used 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 111 | Summon Winged Twilight (`SummonWingedTwilight`) | Conjuration, 52 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, used 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 112 | Summon Hunger (`SummonHunger`) | Conjuration, 29 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, used 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 113 | Summon Golden Saint (`SummonGoldenSaint`) | Conjuration, 55 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, scroll 1, used 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 114 | Summon Flame Atronach (`SummonFlameAtronach`) | Conjuration, 23 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 3, scroll 1, used 3 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 115 | Summon Frost Atronach (`SummonFrostAtronach`) | Conjuration, 27 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1, scroll 1, used 2 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 116 | Summon Storm Atronach (`SummonStormAtronach`) | Conjuration, 38 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 3, used 3 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 117 | Fortify Attack (`FortifyAttack`) | Restoration, 1 | aw_combat.c `hit_effects` | combat.cpp `getHitChance`; spellpriority.cpp `rateEffect`; statsextensions.cpp `installOpcodes` | spell 5, power 1, scroll 1, used 5, strike 2, constant 7, potion 2, ingredient 2, ability 6 | none | no | partial: 2 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Vivec's Fury (vivec's fury), batch spells-partner-4 try 31 in v0.0.74-dev6 (2026-12-16): never on the partner after the cast |
| 118 | Command Creature (`CommandCreature`) | Conjuration, 15 | aw_cast_rules.c `AW_CastCommandRule`; aw_mwhost.c `AW_MwscriptLandFrom` | actors.cpp `isCommanded`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 2, power 1, scroll 4, used 2 | test_magic_parity.py | no | partial: the command is asked once a second, not at every update; eight are commanded at once at most; the commanded one's allies and the commander's keep their fights with each other (only its own fight stops, aisequence.cpp stack); 5 casts failed it in the casting tracker (docs/magic-casting/); the newest, spell Command Creature (command creature), batch spells-partner-15 try 12 in v0.0.74-dev6 (2026-12-16): on the partner, a person: OpenMW apps/openmw/mwmechanics/spelleffects.cpp:537-542 drops it there |
| 119 | Command Humanoid (`CommandHumanoid`) | Conjuration, 15 | aw_mwhost.c `AW_MwscriptLandFrom` | actors.cpp `isCommanded`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 3, scroll 3, used 2 | test_magic_parity.py | no | partial: the command is asked once a second, not at every update; eight are commanded at once at most; the commanded one's allies and the commander's keep their fights with each other (only its own fight stops, aisequence.cpp stack) |
| 120 | Bound Dagger (`BoundDagger`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, scroll 1, used 3 | test_actorstate.py, test_magic_parity.py | v0.0.72-dev8 (2026-12-08, by hand): on the v0.0.72-dev8 image with the magic branch's engine, cast by the player with an iron dagger worn: one bound dagger given and worn; after a quick save and a quick load while it lasted still one, none given again, its time left as saved; at its end the bound dagger taken and the iron dagger worn again in the right hand; v0.0.74-dev6 (2026-12-15): 1 cast passed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Dagger (bound dagger), batch spells-self-3 try 30: bound_dagger 0 before, 1 during, 0 after | partial: a person or creature that casts it holds the bound weapon at once (its fight takes it up whatever it rates; a bound bow when it has arrows) and its own weapon again at the end, by the engine and its tests since v0.0.74; not yet seen in play |
| 121 | Bound Longsword (`BoundLongsword`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, used 3 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 1 cast passed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Longsword (bound longsword), batch spells-self-4 try 4: bound_longsword 0 before, 1 during, 0 after | partial: a person or creature that casts it holds the bound weapon at once (its fight takes it up whatever it rates; a bound bow when it has arrows) and its own weapon again at the end, by the engine and its tests since v0.0.74; not yet seen in play |
| 122 | Bound Mace (`BoundMace`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, used 1 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 1 cast passed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Mace (bound mace), batch spells-self-4 try 5: bound_mace 0 before, 1 during, 0 after | partial: a person or creature that casts it holds the bound weapon at once (its fight takes it up whatever it rates; a bound bow when it has arrows) and its own weapon again at the end, by the engine and its tests since v0.0.74; not yet seen in play |
| 123 | Bound Battle Axe (`BoundBattleAxe`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, scroll 1, used 3 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 2 casts passed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Battle-Axe (bound battle-axe), batch spells-self-3 try 27: bound_battle_axe 0 before, 1 during, 0 after | partial: a person or creature that casts it holds the bound weapon at once (its fight takes it up whatever it rates; a bound bow when it has arrows) and its own weapon again at the end, by the engine and its tests since v0.0.74; not yet seen in play |
| 124 | Bound Spear (`BoundSpear`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, used 3 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 1 cast passed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Spear (bound spear), batch spells-self-4 try 7: bound_spear 0 before, 1 during, 0 after | partial: a person or creature that casts it holds the bound weapon at once (its fight takes it up whatever it rates; a bound bow when it has arrows) and its own weapon again at the end, by the engine and its tests since v0.0.74; not yet seen in play |
| 125 | Bound Longbow (`BoundLongbow`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, used 3 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 1 cast passed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Longbow (bound longbow), batch spells-self-4 try 3: bound_longbow 0 before, 1 during, 0 after | partial: a person or creature that casts it holds the bound weapon at once (its fight takes it up whatever it rates; a bound bow when it has arrows) and its own weapon again at the end, by the engine and its tests since v0.0.74; not yet seen in play |
| 126 | EXTRA SPELL (`ExtraSpell`) | Conjuration, 0 | not in the engine | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | none | none | no | missing |
| 127 | Bound Cuirass (`BoundCuirass`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, scroll 1, used 4 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 1 cast passed it in the casting tracker (docs/magic-casting/); the newest, scroll Scroll of Lord Mhas' Vengeance (sc_lordmhasvengeance), batch scrolls-self-1 try 15: bound_cuirass 0 before, 1 during, 0 after | partial: a person or creature that casts it wears it at once on its sheet (its armour rating by the slot's weight, the hit sounds of that slot) and its own piece again at the end, by the engine and its tests since v0.0.74, but its body does not show it (a person's body is one model); not yet seen in play; 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Cuirass (bound cuirass), batch spells-self-3 try 29 in v0.0.74-dev6 (2026-12-15): bound_cuirass not given while the effect ran |
| 128 | Bound Helm (`BoundHelm`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, scroll 1, used 2 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 2 casts passed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Helm (bound helm), batch spells-self-4 try 2: bound_helm 0 before, 1 during, 0 after | partial: a person or creature that casts it wears it at once on its sheet (its armour rating by the slot's weight, the hit sounds of that slot) and its own piece again at the end, by the engine and its tests since v0.0.74, but its body does not show it (a person's body is one model); not yet seen in play; a beast race (Argonian, Khajiit) cannot wear it: the effect ends at once when the slot refuses the item; the engine does not know a person's race there and gives it to them too (a fight also casts it for them) |
| 129 | Bound Boots (`BoundBoots`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, scroll 1, used 4 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 2 casts passed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Boots (bound boots), batch spells-self-3 try 28: bound_boots 0 before, 1 during, 0 after | partial: a person or creature that casts it wears it at once on its sheet (its armour rating by the slot's weight, the hit sounds of that slot) and its own piece again at the end, by the engine and its tests since v0.0.74, but its body does not show it (a person's body is one model); not yet seen in play; a beast race (Argonian, Khajiit) cannot wear it: the effect ends at once when the slot refuses the item; the engine does not know a person's race there and gives it to them too (a fight also casts it for them) |
| 130 | Bound Shield (`BoundShield`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyProtections`; spelleffects.cpp `removeMagicEffect`; 1 more | spell 1, scroll 1, used 1 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 1 cast passed it in the casting tracker (docs/magic-casting/); the newest, scroll Scroll of Lord Mhas' Vengeance (sc_lordmhasvengeance), batch scrolls-self-1 try 15: bound_shield 0 before, 1 during, 0 after | partial: a person or creature that casts it wears it at once on its sheet (its armour rating by the slot's weight; a bound shield is the shield it blocks with, whole, the hit sounds of that slot) and its own piece again at the end, by the engine and its tests since v0.0.74, but its body does not show it (a person's body is one model); not yet seen in play; 1 cast failed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Shield (bound shield), batch spells-self-4 try 6 in v0.0.74-dev6 (2026-12-15): bound_shield not given while the effect ran |
| 131 | Bound Gloves (`BoundGloves`) | Conjuration, 2 | aw_bound.c `item_of` | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; spellpriority.cpp `rateEffect` | spell 1, scroll 1, used 4 | test_actorstate.py, test_magic_parity.py | v0.0.74-dev6 (2026-12-15): 2 casts passed it in the casting tracker (docs/magic-casting/); the newest, spell Bound Gauntlets (bound gauntlets), batch spells-self-4 try 1: bound_gauntlet_left 0 before, 1 during, 0 after; bound_gauntlet_right 0 before, 1 during, 0 after | partial: a person or creature that casts it wears them at once on its sheet (its armour rating by the slot's weight, the hit sounds of that slot) and its own gauntlets again at the end, by the engine and its tests since v0.0.74, but its body does not show them (a person's body is one model); not yet seen in play |
| 132 | Corprus (`Corprus`) | Destruction, 2500 | aw_mwhost.c `AW_MwscriptLandFrom`, `carrier_diseases`; aw_spellstore.c `info_of` | filter.cpp `getSelectStructBoolean`; spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `applyMagicEffect`; 3 more | spell 3, blight 1 | test_spell_store.py | no | in the engine, not checked in play |
| 133 | Vampirism (`Vampirism`) | Destruction, 5 | aw_mwhost.c `crime_vampire`; aw_printstats.c `were` | filter.cpp `getSelectStructBoolean`; actors.cpp `killDeadActors`; character.cpp `updateMagicEffects`; 3 more | ingredient 1, ability 1 | test_crime.py, test_magic_parity.py | no | partial: a character with it on does not take the vampire head of its race (the masters' vampires have theirs in their records); at death a cast or eaten Vampirism ends with the other active effects, where actors.cpp 1845-1851 keeps it (an ability stays either way) |
| 134 | Summon Centurion Sphere (`SummonCenturionSphere`) | Conjuration, 25 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 135 | Sun Damage (`SunDamage`) | Destruction, 1 | Damage of health (aw_effects.c `act`); aw_effects.c `act_entry`, `landing` | actors.cpp `adjustMagicEffects`; spelleffects.cpp `applyActorMagicEffect` | constant 1, ability 1 | test_spell_store.py | no | in the engine, not checked in play |
| 136 | Stunted Magicka (`StuntedMagicka`) | Destruction, 1 | tools/prepare_levelup.py `rest_text` | actors.cpp `getHoursToRest`; actors.cpp `getStuntedMagickaDuration`; actors.cpp `restoreDynamicStats`; 1 more | ability 1 | none | no | in the engine, not checked in play |
| 137 | Summon Fabricant (`SummonFabricant`) | Conjuration, 10 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | used 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 138 | Call Wolf (`SummonWolf`) | Conjuration, 30 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 139 | Call Bear (`SummonBear`) | Conjuration, 30 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 140 | Summon Bonewolf (`SummonBonewolf`) | Alteration, 30 | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | spell 1 | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 141 | sEffectSummonCreature04 (`SummonCreature04`) | not in the masters | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | none | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |
| 142 | sEffectSummonCreature05 (`SummonCreature05`) | not in the masters | summons its creature (aw_mwhost.c) | spelleffects.cpp `applyActorMagicEffect`; spelleffects.cpp `removeMagicEffect`; summoning.cpp `isSummoningEffect` | none | test_mwscript.py, test_summon_fight.py | no | in the engine, not checked in play |

<!-- every effect end -->
