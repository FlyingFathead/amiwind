# Waypoint files: routes to walk

A waypoint file is a way meant to be walked: the points of a road, a path round an obstacle, the way through a
town. `dbg goto waypoint NAME` walks it point after point with the player's own movement (dbg goto's walk, the same
as `dbg goto route`), never a teleport. A route here that a recorded run walked to its end is a **preset**: the way
to take from one place to another when in doubt. Every file here ships in the game image (`awdbg/waypoints/`), with
the route index beside them. The format line by line, the commands, the index and what the walk prints:
[Waypoint paths](../../../docs/WAYPOINT_PATHS.md).

<!-- contents start -->
## Contents

- [The format](#the-format)
- [The library's files](#the-librarys-files)
- [How a macro walks one](#how-a-macro-walks-one)
- [Status: from the runs, never typed](#status-from-the-runs-never-typed)
- [The routes](#the-routes)

<!-- contents end -->

## The format

```
AWPOINT 1
TITLE Seyda Neen to Pelagiad using regular roads
# from: Seyda Neen, by the Balmora signpost
# to: Pelagiad, at the Balmora signpost west of the town
# drawn by: the map page (a role: the map page, a macro's points, a playtester)
EXTERIOR
FOLLOWGROUND on
-10768 -67728 243
NOTE requires swimming or Water Walking to get across here
-10640 -67792 216
```

Every line kind (`AWPOINT 1`, `TITLE`, `EXTERIOR` or `INTERIOR "MAP"`, `FOLLOWGROUND on`, the points, `NOTE`,
comments, the closing `FIND npc ...` or `FIND door ...`) and every refusal: [Waypoint
paths](../../../docs/WAYPOINT_PATHS.md#the-format-line-by-line).

## The library's files

- Named by lower-case words of a-z and 0-9 joined by `_`, at most 30 characters with `.awpoint` (the game disk's
  names): after the places at its ends, `FROM_to_TO.awpoint` (`seyda_neen_to_pelagiad.awpoint`), cut to fit, or a
  name of its own. The title holds the places in full. A second route between the same places, titled
  "FROM to TO (alternative N)", ends its name with `_N`, that same N (`balmora_to_balmora_2.awpoint`).
- The head comments name the start (`# from:`), the end (`# to:`) and who drew it (`# drawn by:`, a role, never a
  person's name). Coordinates only: no game data.
- Lines end with LF only. `python3 tools/waypoint_presets.py check` reads every file as the game reads it (the
  engine's reader and its host twin, tools/awpoint.py, are held to the same answers by tests/test_waypoint.py).
- Most routes here are public routes: paths drawn and saved on the Toolkit map, their points as saved, their titles
  and ends in the game's place names, their index descriptions generated from their points, and none of the words of
  whoever drew them (`# drawn by: the map page` and a `# public route:` line in the head). `tools/public_routes.py`
  makes them from a saved folder and checks them: [Public routes](../../../docs/TOOLKIT_MAP.md#public-routes).

## How a macro walks one

```
call quests/main/seg_waypoint seyda_neen_to_pelagiad "run path"
```

`quests/main/seg_waypoint FILE HOW` walks the file by `dbg goto waypoint FILE HOW`: `"run path"` the whole file,
`"run path to 88"` its first 88 points, `"run path from 89"` the rest; a point the walk does not reach is walked
again from that point (`resume`), a fight on the way first, never skipped and never a teleport. A walk the game
refuses before its first step stops the run: with nothing kept to resume, `resume` is the whole file from its first
point, its USE lines too. A session that runs a macro carries the waypoint files its macros name (`awpoint waypoints/NAME N`, tools/macro_library.py
session). At the console: `dbg goto waypoint ID|NAME|"TITLE" [walk|run] [path] [from N] [to M] [reverse]
[resume] [followground on]`, `dbg goto waypoint list [WORD ...] [N]` (the index, 20 routes a page; with words only
the routes that hold them), `dbg goto status`, `dbg goto stop`.

## Status: from the runs, never typed

A route's status comes from the tries ledger ([tests/macros/tries.json](../tries.json)), the record of every run
`tools/macro_library.py try` reads: **verified** when the newest try that walked this file's very bytes walked every
point to `goto: done: reached` (its build, date and run named; a file's FIND found counts as part of it), **failed at
point N** when it ended failed there (**failed at its FIND after point N** when only its FIND failed),
**drawn** when no try walked these bytes (a new file, or one edited since). `python3 tools/waypoint_presets.py find
FROM TO` prints the verified routes between two places; `--any` adds the others, marked not verified. The table below
is generated with the pages of the library (`tools/macro_library.py index write`); do not edit it.

## The routes

_Generated from `tests/macros/waypoints` with AmiWind v0.0.79-dev1._

| Id | Start | End | Title | Points | Status | The run behind it |
| --- | --- | --- | --- | --- | --- | --- |
| `r199` | Ahanibi-Malmus Egg Mine (cell 1,13, global 14962 108920) | Kogoruhn (cell 0,14, global 4171 118855) | Ahanibi-Malmus Egg Mine to Kogoruhn ([ahanibi_to_kogoruhn.awpoint](ahanibi_to_kogoruhn.awpoint)) | 21 | drawn |  |
| `r203` | Aharasaplit Camp, Zallay's Yurt (cell 4,19, global 35636 160993) | Dralas Ancestral Tomb (cell 5,19, global 46511 160568) | Aharasaplit Camp, Zallay's Yurt to Dralas Ancestral Tomb ([aharasaplit_to_dralas.awpoint](aharasaplit_to_dralas.awpoint)) | 14 | drawn |  |
| `r046` | Ahemmusa Camp (cell 11,16, global 93690 133670) | Zergonipal (cell 5,15, global 46910 127299) | Ahemmusa Camp to Zergonipal ([ahemmusa_to_zergonipal.awpoint](ahemmusa_to_zergonipal.awpoint)) | 67 | drawn |  |
| `r028` | Ald-ruhn (cell -2,6, global -12446 56745) | Bal Isra (cell -5,9, global -37402 77916) | Ald-ruhn to Bal Isra ([ald_ruhn_to_bal_isra.awpoint](ald_ruhn_to_bal_isra.awpoint)) | 32 | drawn |  |
| `r088` | Ald-ruhn (cell -1,5, global -8042 44857) | Ghostgate (cell 2,4, global 20801 38440) | Ald-ruhn to Ghostgate ([ald_ruhn_to_ghostgate.awpoint](ald_ruhn_to_ghostgate.awpoint)) | 20 | drawn |  |
| `r125` | Ald Sotha (cell 6,-9, global 55371 -71320) | Beshara (cell 6,-10, global 54043 -79832) | Ald Sotha to Beshara ([ald_sotha_to_beshara.awpoint](ald_sotha_to_beshara.awpoint)) | 18 | drawn |  |
| `r124` | Ald Sotha (cell 6,-9, global 54365 -70853) | Omani Manor (cell 7,-12, global 58551 -92236) | Ald Sotha to Omani Manor ([ald_sotha_to_omani.awpoint](ald_sotha_to_omani.awpoint)) | 38 | drawn |  |
| `r050` | Ald Redaynia (cell -4,21, global -26127 175155) | Assurdirapal (cell -1,21, global -545 172308) | Ald Redaynia to Assurdirapal ([ald_to_assurdirapal.awpoint](ald_to_assurdirapal.awpoint)) | 32 | drawn |  |
| `r012` | Ald-ruhn (cell -2,6, global -12470 54619) | Buckmoth Legion Fort (cell -2,5, global -13480 43070) | Ald-ruhn to Buckmoth Legion Fort ([ald_to_buckmoth_legion.awpoint](ald_to_buckmoth_legion.awpoint)) | 28 | drawn |  |
| `r089` | Ald-ruhn (cell 0,2, global 7923 22134) | Ghostgate (cell -2,6, global -12112 56841) | Ald-ruhn to Ghostgate (alternative 2) ([ald_to_ghostgate_2.awpoint](ald_to_ghostgate_2.awpoint)) | 68 | drawn |  |
| `r243` | below Arkngthand's gate: cell 0,-2, global 2032 -14032 2997 | Balmora, Guild of Fighters, its door (reference 32809): cell -3,-2, global -21885 -13718 660 | Arkngthand to the Balmora Guild of Fighters by the south bridge ([arkngthand_to_fighters.awpoint](arkngthand_to_fighters.awpoint)) | 124 | verified | v0.0.79-dev1, 2026-12-31, run `legs79b` (`quests/main/from_puzzle_box_to_hasphat_notes`) |
| `r233` | Arvel Plantation (cell 2,-6, global 22660 -43969) | Desolate Shipwreck, Cabin (cell 1,-6, global 12475 -45456) | Arvel Plantation to Desolate Shipwreck, Cabin ([arvel_to_desolate.awpoint](arvel_to_desolate.awpoint)) | 20 | drawn |  |
| `r135` | Arvel Plantation (cell 2,-6, global 22538 -44055) | Dren Plantation (cell 2,-7, global 21121 -53907) | Arvel Plantation to Dren Plantation ([arvel_to_dren.awpoint](arvel_to_dren.awpoint)) | 18 | drawn |  |
| `r127` | Ascadian Isles Region (cell 4,-6, global 39435 -42486) | Arvel Plantation (cell 2,-6, global 22654 -44025) | Ascadian Isles Region to Arvel Plantation ([ascadian_to_arvel.awpoint](ascadian_to_arvel.awpoint)) | 20 | drawn |  |
| `r193` | Ascadian Isles Region (cell 4,-6, global 39912 -42691) | Arvel Plantation (cell 2,-6, global 22947 -44082) | Ascadian Isles Region to Arvel Plantation (alternative 2) ([ascadian_to_arvel_2.awpoint](ascadian_to_arvel_2.awpoint)) | 16 | drawn |  |
| `r094` | Ascadian Isles Region (cell -2,-6, global -10808 -44302) | Lleran Ancestral Tomb (cell -3,-6, global -19296 -48971) | Ascadian Isles Region to Lleran Ancestral Tomb ([ascadian_to_lleran.awpoint](ascadian_to_lleran.awpoint)) | 13 | drawn |  |
| `r098` | Ascadian Isles Region (cell -2,-6, global -10637 -44340) | Lleran Ancestral Tomb (cell -3,-7, global -19577 -49773) | Ascadian Isles Region to Lleran Ancestral Tomb (alternative 2) ([ascadian_to_lleran_2.awpoint](ascadian_to_lleran_2.awpoint)) | 19 | drawn |  |
| `r134` | Ascadian Isles Region (cell 4,-5, global 39477 -39834) | Marandus (cell 4,-3, global 36876 -20482) | Ascadian Isles Region to Marandus ([ascadian_to_marandus.awpoint](ascadian_to_marandus.awpoint)) | 31 | drawn |  |
| `r192` | Ascadian Isles Region (cell 4,-5, global 39290 -40008) | Marandus (cell 4,-3, global 36906 -20433) | Ascadian Isles Region to Marandus (alternative 2) ([ascadian_to_marandus_2.awpoint](ascadian_to_marandus_2.awpoint)) | 66 | drawn |  |
| `r099` | Ascadian Isles Region (cell -2,-6, global -10665 -44386) | Shulk Egg Mine (cell -4,-4, global -31367 -27952) | Ascadian Isles Region to Shulk Egg Mine ([ascadian_to_shulk_egg.awpoint](ascadian_to_shulk_egg.awpoint)) | 72 | drawn |  |
| `r168` | Ashlands Region (cell 6,12, global 51450 105860) | Tin-Ahhe (cell 5,12, global 46815 103476) | Ashlands Region to Tin-Ahhe ([ashlands_region_to_tin.awpoint](ashlands_region_to_tin.awpoint)) | 39 | drawn |  |
| `r190` | Ashlands Region (cell 6,11, global 56823 97363) | Ashlands Region (cell 6,5, global 53113 43275) | Ashlands Region to Ashlands Region ([ashlands_to_ashlands.awpoint](ashlands_to_ashlands.awpoint)) | 107 | drawn |  |
| `r191` | Ashlands Region (cell 6,11, global 56755 95975) | Ashlands Region (cell 6,13, global 56284 107470) | Ashlands Region to Ashlands Region (alternative 2) ([ashlands_to_ashlands_2.awpoint](ashlands_to_ashlands_2.awpoint)) | 40 | drawn |  |
| `r217` | Ashlands Region (cell 6,11, global 56659 95281) | Elith-Pal Mine (cell 7,10, global 58861 85104) | Ashlands Region to Elith-Pal Mine ([ashlands_to_elith_pal.awpoint](ashlands_to_elith_pal.awpoint)) | 8 | drawn |  |
| `r154` | Ashlands Region (cell 0,2, global 7805 22249) | Ghostgate (cell 2,4, global 20771 38705) | Ashlands Region to Ghostgate ([ashlands_to_ghostgate.awpoint](ashlands_to_ghostgate.awpoint)) | 30 | drawn |  |
| `r187` | Ashlands Region (cell 6,12, global 52959 105445) | Maran-Adon (cell 6,12, global 52922 101458) | Ashlands Region to Maran-Adon ([ashlands_to_maran_adon.awpoint](ashlands_to_maran_adon.awpoint)) | 35 | drawn |  |
| `r148` | Ashurnabitashpi (cell -6,17, global -44266 146712) | Ashurnabitashpi (cell -5,17, global -37343 142453) | Ashurnabitashpi to Ashurnabitashpi ([ashurnabi_to_ashurnabi.awpoint](ashurnabi_to_ashurnabi.awpoint)) | 5 | drawn |  |
| `r183` | Ashurnabitashpi (cell -6,17, global -43495 145867) | Ibar-Dad (cell -6,18, global -43137 148595) | Ashurnabitashpi to Ibar-Dad ([ashurnabitashpi_to_dad.awpoint](ashurnabitashpi_to_dad.awpoint)) | 6 | drawn |  |
| `r182` | Ashurnabitashpi (cell -6,17, global -42639 144938) | Maar Gan (cell -2,13, global -12145 109478) | Ashurnabitashpi to Maar Gan ([ashurnabitashpi_to_gan.awpoint](ashurnabitashpi_to_gan.awpoint)) | 103 | drawn |  |
| `r031` | Bal Isra (cell -5,9, global -37438 77939) | Maar Gan (cell -3,12, global -23264 101602) | Bal Isra to Maar Gan ([bal_isra_to_maar_gan.awpoint](bal_isra_to_maar_gan.awpoint)) | 34 | drawn |  |
| `r010` | east of Balmora, by its signpost 323901: map balmora, Exterior, cell -2,-3, global -10352 -18864 620 | Caius Cosades' House, its door (reference 32637): map balmora, Exterior, cell -2,-2, global -15259 -12649 565 | East of Balmora to Caius Cosades' House by the town's streets ([balmora_east_to_caius.awpoint](balmora_east_to_caius.awpoint)) | 50 | drawn |  |
| `r008` | the road from Fort Moonmoth to Balmora, east of Balmora (cell -2,-3, global -10695 -18966) | Caius Cosades' House in Balmora, its door (reference 32637, cell -2,-2) | Over the hills east of Balmora to Caius Cosades' House ([balmora_hills_to_caius.awpoint](balmora_hills_to_caius.awpoint)) | 24 | drawn |  |
| `r030` | Balmora (cell -2,-2, global -8398 -8504) | Balmora (cell -2,-1, global -10621 -1612) | Balmora to Balmora ([balmora_to_balmora.awpoint](balmora_to_balmora.awpoint)) | 10 | drawn |  |
| `r238` | Balmora (cell -3,-3, global -22121 -17141) | Balmora (cell -3,-3, global -21122 -17041) | Balmora to Balmora (alternative 2) ([balmora_to_balmora_2.awpoint](balmora_to_balmora_2.awpoint)) | 63 | drawn |  |
| `r239` | Balmora (cell -3,-2, global -17404 -14588) | Balmora (cell -2,-2, global -15822 -16095) | Balmora to Balmora (alternative 3) ([balmora_to_balmora_3.awpoint](balmora_to_balmora_3.awpoint)) | 29 | drawn |  |
| `r013` | Balmora (cell -3,-2, global -20244 -14854) | Caldera (cell -2,2, global -11398 19774) | Balmora to Caldera ([balmora_to_caldera.awpoint](balmora_to_caldera.awpoint)) | 43 | drawn |  |
| `r085` | Balmora (cell -3,-3, global -21073 -16992) | Balmora, Council Club (cell -3,-3, global -21137 -16848) | Balmora to Balmora, Council Club ([balmora_to_council.awpoint](balmora_to_council.awpoint)) | 2 | drawn |  |
| `r237` | Balmora (cell -3,-3, global -21382 -18156) | Ghostgate (cell 2,4, global 20671 38127) | Balmora to Ghostgate ([balmora_to_ghostgate.awpoint](balmora_to_ghostgate.awpoint)) | 116 | drawn |  |
| `r234` | Balmora (cell -3,-2, global -21765 -12626) | Balmora, Hlaalu Council Manor (cell -4,-2, global -25047 -12502) | Balmora to Balmora, Hlaalu Council Manor ([balmora_to_hlaalu.awpoint](balmora_to_hlaalu.awpoint)) | 8 | drawn |  |
| `r169` | Balmora (cell -3,-2, global -19858 -9523) | Hlormaren (cell -6,-1, global -45061 -4098) | Balmora to Hlormaren ([balmora_to_hlormaren.awpoint](balmora_to_hlormaren.awpoint)) | 76 | drawn |  |
| `r097` | Balmora (cell -3,-3, global -21609 -17041) | Balmora, Dralasa Nithryon: Pawnbroker (cell -3,-2, global -24116 -16073) | Balmora to Balmora, Dralasa Nithryon: Pawnbroker ([balmora_to_pawnbroker.awpoint](balmora_to_pawnbroker.awpoint)) | 6 | drawn |  |
| `r018` | Balmora (cell -3,-3, global -21113 -17052) | Suran (cell 6,-7, global 56088 -50265) | Balmora to Suran ([balmora_to_suran.awpoint](balmora_to_suran.awpoint)) | 105 | drawn |  |
| `r235` | Balmora (cell -4,-2, global -24970 -12498) | Balmora, Temple (cell -3,-2, global -22181 -9214) | Balmora to Balmora, Temple ([balmora_to_temple.awpoint](balmora_to_temple.awpoint)) | 16 | drawn |  |
| `r096` | Balmora (cell -3,-2, global -20330 -14827) | Tharys Ancestral Tomb (cell -4,-3, global -27036 -19700) | Balmora to Tharys Ancestral Tomb ([balmora_to_tharys.awpoint](balmora_to_tharys.awpoint)) | 22 | drawn |  |
| `r077` | Berandas (cell -9,9, global -67606 78649) | Berandas (cell -10,9, global -77787 77821) | Berandas to Berandas ([berandas_to_berandas.awpoint](berandas_to_berandas.awpoint)) | 34 | drawn |  |
| `r078` | Berandas (cell -10,10, global -77362 83198) | Falas Ancestral Tomb (cell -10,10, global -76901 85371) | Berandas to Falas Ancestral Tomb ([berandas_to_falas.awpoint](berandas_to_falas.awpoint)) | 9 | drawn |  |
| `r207` | Bitter Coast Region (cell -5,2, global -36112 20603) | Bitter Coast Region (cell -5,0, global -36597 5258) | Bitter Coast Region to Bitter Coast Region ([bitter_coast_to_bitter.awpoint](bitter_coast_to_bitter.awpoint)) | 30 | drawn |  |
| `r108` | Bthuand (cell 4,16, global 37724 131079) | Valenvaryon (cell -1,18, global -4118 152545) | Bthuand to Valenvaryon ([bthuand_to_valenvaryon.awpoint](bthuand_to_valenvaryon.awpoint)) | 40 | drawn |  |
| `r114` | Buckmoth Legion Fort (cell -1,5, global -7873 45605) | Ghostgate (cell 2,4, global 20730 38295) | Buckmoth Legion Fort to Ghostgate ([buckmoth_to_ghostgate.awpoint](buckmoth_to_ghostgate.awpoint)) | 29 | drawn |  |
| `r241` | Caius Cosades' House (its door out, reference 57327, sets the player down at global -15263 -12790 541) | Arkngthand, Hall of Centrifuge, its round door (reference 83130): cell 0,-2, global 3360 -15807 3746 | Caius Cosades' House to Arkngthand by the south bridge ([caius_to_arkngthand.awpoint](caius_to_arkngthand.awpoint)) | 183 | drawn |  |
| `r245` | Caius Cosades' house | the Balmora Guild of Fighters | Caius Cosades' house to the Balmora Guild of Fighters by the Map routes ([caius_to_fighters.awpoint](caius_to_fighters.awpoint)) | 37 | drawn |  |
| `r244` | Caius Cosades' house | the Balmora Guild of Mages | Caius Cosades' house to the Balmora Guild of Mages by the Map routes ([caius_to_mages.awpoint](caius_to_mages.awpoint)) | 40 | verified | v0.0.79-dev1, 2026-12-31, run `legs79e` (`quests/main/from_sharn_orders_to_sharn_errand`) |
| `r255` | Caius Cosades' house | the silt strider of Balmora | Caius Cosades' house to the silt strider of Balmora by the Map routes ([caius_to_strider.awpoint](caius_to_strider.awpoint)) | 41 | drawn |  |
| `r251` | Caius Cosades' house | the Balmora Temple | Caius Cosades' house to the Balmora Temple by the Map routes ([caius_to_temple.awpoint](caius_to_temple.awpoint)) | 54 | drawn |  |
| `r095` | Caldera, Mining Company Office (cell -3,1, global -21608 13414) | Caldera Mine (cell -3,1, global -20504 11770) | Caldera, Mining Company Office to Caldera Mine ([caldera_mining_to_mine.awpoint](caldera_mining_to_mine.awpoint)) | 3 | drawn |  |
| `r016` | Caldera (cell -2,2, global -11946 19913) | Ald-ruhn (cell -2,6, global -15193 52402) | Caldera to Ald-ruhn ([caldera_to_ald_ruhn.awpoint](caldera_to_ald_ruhn.awpoint)) | 76 | drawn |  |
| `r110` | Caldera (cell -2,1, global -10473 15581) | Caldera Mine (cell -3,1, global -20514 11774) | Caldera to Caldera Mine ([caldera_to_caldera.awpoint](caldera_to_caldera.awpoint)) | 26 | drawn |  |
| `r087` | Caldera (cell -2,1, global -10498 15762) | Caldera, Mining Company Office (cell -3,1, global -21602 13424) | Caldera to Caldera, Mining Company Office ([caldera_to_company.awpoint](caldera_to_company.awpoint)) | 16 | drawn |  |
| `r025` | Caldera (cell -2,2, global -12342 20156) | Gnaar Mok (cell -7,3, global -57058 29229) | Caldera to Gnaar Mok ([caldera_to_gnaar_mok.awpoint](caldera_to_gnaar_mok.awpoint)) | 80 | drawn |  |
| `r019` | Caldera (cell -2,2, global -11965 20127) | Khuul (cell -9,16, global -67162 139205) | Caldera to Khuul ([caldera_to_khuul.awpoint](caldera_to_khuul.awpoint)) | 292 | drawn |  |
| `r066` | Urshilaku Camp (cell -4,18, global -29778 150770) | Valenvaryon (cell -1,18, global -3851 152263) | Urshilaku Camp to Valenvaryon ([camp_to_valenvaryon.awpoint](camp_to_valenvaryon.awpoint)) | 37 | drawn |  |
| `r107` | Cavern of the Incarnate (cell 6,13, global 51811 109070) | Tin-Ahhe (cell 5,12, global 47358 103082) | Cavern of the Incarnate to Tin-Ahhe ([cavern_of_to_tin_ahhe.awpoint](cavern_of_to_tin_ahhe.awpoint)) | 14 | drawn |  |
| `r009` | central Balmora, on the canal west of the Odai: map balmora, Exterior, cell -3,-2, global -20295 -14061 156 | Caius Cosades' House, its door (reference 32637): map balmora, Exterior, cell -2,-2, global -15259 -12649 565 | Balmora (central area) to Caius Cosades' House, one more route (checked) ([central_area_to_caius.awpoint](central_area_to_caius.awpoint)) | 21 | drawn |  |
| `r204` | Dagon Fel (cell 7,22, global 59701 182004) | Mzuleft (cell 6,21, global 54295 176289) | Dagon Fel to Mzuleft ([dagon_fel_to_mzuleft.awpoint](dagon_fel_to_mzuleft.awpoint)) | 27 | drawn |  |
| `r068` | Dagon Fel (cell 7,22, global 59581 181997) | Sheogorad Region (cell 6,24, global 53164 200824) | Dagon Fel to Sheogorad Region ([dagon_fel_to_sheogorad.awpoint](dagon_fel_to_sheogorad.awpoint)) | 52 | drawn |  |
| `r119` | Dagoth Ur (cell 2,8, global 20678 66442) | Dagoth Ur, Outer Facility (cell 2,8, global 19192 70296) | Dagoth Ur to Dagoth Ur, Outer Facility ([dagoth_to_dagoth_ur.awpoint](dagoth_to_dagoth_ur.awpoint)) | 22 | drawn |  |
| `r215` | Dagoth Ur (cell 3,8, global 25041 68850) | Dagoth Ur (cell 2,8, global 20332 66180) | Dagoth Ur to Dagoth Ur (alternative 2) ([dagoth_to_dagoth_ur_2.awpoint](dagoth_to_dagoth_ur_2.awpoint)) | 57 | drawn |  |
| `r223` | Dagoth Ur (cell 2,8, global 20489 67563) | Dagoth Ur (cell 2,8, global 19363 69083) | Dagoth Ur to Dagoth Ur (alternative 3) ([dagoth_to_dagoth_ur_3.awpoint](dagoth_to_dagoth_ur_3.awpoint)) | 33 | drawn |  |
| `r224` | Dagoth Ur (cell 2,7, global 20816 65274) | Dagoth Ur (cell 2,8, global 20692 66919) | Dagoth Ur to Dagoth Ur (alternative 4) ([dagoth_to_dagoth_ur_4.awpoint](dagoth_to_dagoth_ur_4.awpoint)) | 26 | drawn |  |
| `r226` | Dagoth Ur (cell 2,7, global 20756 64821) | Red Mountain Region (cell 3,8, global 24870 68746) | Dagoth Ur to Red Mountain Region ([dagoth_to_red_mountain.awpoint](dagoth_to_red_mountain.awpoint)) | 25 | drawn |  |
| `r164` | Dagoth Ur (cell 2,8, global 19655 70465) | Dagoth Ur, Outer Facility (cell 2,8, global 19294 70742) | Dagoth Ur to Dagoth Ur, Outer Facility (alternative 2) ([dagoth_ur_to_dagoth_2.awpoint](dagoth_ur_to_dagoth_2.awpoint)) | 19 | drawn |  |
| `r225` | Dagoth Ur (cell 2,8, global 19418 69154) | Dagoth Ur, Outer Facility (cell 2,8, global 19007 70335) | Dagoth Ur to Dagoth Ur, Outer Facility (alternative 3) ([dagoth_ur_to_dagoth_3.awpoint](dagoth_ur_to_dagoth_3.awpoint)) | 17 | drawn |  |
| `r161` | Dagoth Ur (cell 2,8, global 21317 65950) | Dagoth Ur (cell 2,8, global 23238 71114) | Dagoth Ur to Dagoth Ur ([dagoth_ur_to_dagoth_ur.awpoint](dagoth_ur_to_dagoth_ur.awpoint)) | 24 | drawn |  |
| `r227` | Dagoth Ur (cell 2,8, global 19698 70487) | Ghostgate (cell 2,7, global 20816 65516) | Dagoth Ur to Ghostgate ([dagoth_ur_to_ghostgate.awpoint](dagoth_ur_to_ghostgate.awpoint)) | 88 | drawn |  |
| `r220` | Dagoth Ur (cell 1,10, global 9116 86182) | Assalkushalit, Shrine (cell 2,11, global 20410 93568) | Dagoth Ur to Assalkushalit, Shrine ([dagoth_ur_to_shrine.awpoint](dagoth_ur_to_shrine.awpoint)) | 68 | drawn |  |
| `r218` | Dagoth Ur (cell 1,10, global 9035 86609) | Vemynal (cell 0,10, global 3142 88003) | Dagoth Ur to Vemynal ([dagoth_ur_to_vemynal.awpoint](dagoth_ur_to_vemynal.awpoint)) | 15 | drawn |  |
| `r219` | Dagoth Ur (cell 1,9, global 13961 77198) | Vemynal (cell 1,10, global 9025 86598) | Dagoth Ur to Vemynal (alternative 2) ([dagoth_ur_to_vemynal_2.awpoint](dagoth_ur_to_vemynal_2.awpoint)) | 27 | drawn |  |
| `r136` | Dren Plantation (cell 2,-7, global 21166 -53773) | Llovyn's Farmhouse (cell 1,-7, global 14721 -57248) | Dren Plantation to Llovyn's Farmhouse ([dren_to_llovyn_s.awpoint](dren_to_llovyn_s.awpoint)) | 9 | drawn |  |
| `r037` | Ebonheart (cell 2,-13, global 18572 -100039) | Vivec, Hlaalu (cell 2,-11, global 17264 -84955) | Ebonheart to Vivec, Hlaalu ([ebonheart_to_vivec.awpoint](ebonheart_to_vivec.awpoint)) | 29 | drawn |  |
| `r214` | Endusal, Kagrenac's study (cell 3,8, global 24927 68766) | Dagoth Ur (cell 1,7, global 13895 61248) | Endusal, Kagrenac's study to Dagoth Ur ([endusal_to_dagoth_ur.awpoint](endusal_to_dagoth_ur.awpoint)) | 113 | drawn |  |
| `r216` | Endusal, Kagrenac's study (cell 1,7, global 13888 61213) | Ghostgate (cell 2,5, global 20815 42466) | Endusal, Kagrenac's study to Ghostgate ([endusal_to_ghostgate.awpoint](endusal_to_ghostgate.awpoint)) | 80 | drawn |  |
| `r041` | Erabenimsun Camp (cell 13,-1, global 109089 -1687) | Tel Fyr (cell 15,1, global 124451 15917) | Erabenimsun Camp to Tel Fyr ([erabenimsun_to_tel_fyr.awpoint](erabenimsun_to_tel_fyr.awpoint)) | 31 | drawn |  |
| `r200` | Falasmaryon (cell -2,15, global -11646 129302) | Falasmaryon (cell -2,15, global -12293 126985) | Falasmaryon to Falasmaryon ([falasmary_to_falasmary.awpoint](falasmary_to_falasmary.awpoint)) | 8 | drawn |  |
| `r091` | Falasmaryon (cell -1,14, global -6886 117875) | Kogoruhn (cell 0,14, global 4141 118830) | Falasmaryon to Kogoruhn ([falasmaryo_to_kogoruhn.awpoint](falasmaryo_to_kogoruhn.awpoint)) | 9 | drawn |  |
| `r072` | Falensarano (cell 9,5, global 76577 48047) | Falensarano (cell 9,6, global 75433 52353) | Falensarano to Falensarano ([falensara_to_falensara.awpoint](falensara_to_falensara.awpoint)) | 8 | drawn |  |
| `r133` | Fields of Kummu (cell 2,-4, global 18386 -32158) | Alof's Farmhouse (cell 2,-5, global 17365 -33829) | Fields of Kummu to Alof's Farmhouse ([fields_of_to_alof_s.awpoint](fields_of_to_alof_s.awpoint)) | 6 | drawn |  |
| `r132` | Fields of Kummu (cell 2,-4, global 16505 -31479) | Sarano Ancestral Tomb (cell 1,-4, global 15264 -28363) | Fields of Kummu to Sarano Ancestral Tomb ([fields_of_to_sarano.awpoint](fields_of_to_sarano.awpoint)) | 6 | drawn |  |
| `r248` | the Balmora Guild of Fighters | Caius Cosades' house | The Balmora Guild of Fighters to Caius Cosades' house by the Map routes ([fighters_to_caius.awpoint](fighters_to_caius.awpoint)) | 39 | drawn |  |
| `r246` | the Balmora Guild of Fighters | The Razor Hole | The Balmora Guild of Fighters to The Razor Hole by the Map routes ([fighters_to_razor_hole.awpoint](fighters_to_razor_hole.awpoint)) | 8 | drawn |  |
| `r054` | Fort Frostmoth (cell -22,16, global -174021 136804) | Fort Frostmoth (cell -22,17, global -174550 141960) | Fort Frostmoth to Fort Frostmoth ([fort_frostmoth_to_fort.awpoint](fort_frostmoth_to_fort.awpoint)) | 17 | drawn |  |
| `r102` | Fort Frostmoth (cell -22,17, global -174653 141764) | Solstheim, Gandrung Caverns (cell -21,18, global -169043 148884) | Fort Frostmoth to Solstheim, Gandrung Caverns ([fort_to_gandrung.awpoint](fort_to_gandrung.awpoint)) | 26 | drawn |  |
| `r080` | Fort Frostmoth (cell -22,18, global -178778 147512) | Solstheim, Stormpfund Barrow (cell -23,18, global -183323 147520) | Fort Frostmoth to Solstheim, Stormpfund Barrow ([fort_to_solstheim.awpoint](fort_to_solstheim.awpoint)) | 10 | drawn |  |
| `r170` | Fort Frostmoth (cell -22,18, global -176789 151151) | Solstheim, Ulfgar the Unending's Dwelling (cell -23,20, global -185441 169849) | Fort Frostmoth to Solstheim, Ulfgar the Unending's Dwelling ([fort_to_solstheim_the.awpoint](fort_to_solstheim_the.awpoint)) | 41 | drawn |  |
| `r115` | Ghostgate (cell 0,2, global 7702 22249) | Abaelun Mine (cell -1,3, global -559 28999) | Ghostgate to Abaelun Mine ([ghostgate_to_abaelun.awpoint](ghostgate_to_abaelun.awpoint)) | 21 | drawn |  |
| `r015` | Ghostgate (cell 2,4, global 20769 38483) | Dagoth Ur (cell 2,8, global 19476 70378) | Ghostgate to Dagoth Ur (alternative 2) ([ghostgate_to_dagoth_2.awpoint](ghostgate_to_dagoth_2.awpoint)) | 54 | drawn |  |
| `r086` | Ghostgate (cell 2,4, global 20769 38483) | Dagoth Ur (cell 2,8, global 19476 70378) | Ghostgate to Dagoth Ur (alternative 3) ([ghostgate_to_dagoth_3.awpoint](ghostgate_to_dagoth_3.awpoint)) | 54 | drawn |  |
| `r014` | Ghostgate (cell 2,4, global 20769 38483) | Dagoth Ur (cell 2,8, global 20412 68035) | Ghostgate to Dagoth Ur ([ghostgate_to_dagoth_ur.awpoint](ghostgate_to_dagoth_ur.awpoint)) | 41 | drawn |  |
| `r165` | Ghostgate (cell 2,6, global 20796 52326) | Endusal, Kagrenac's study (cell 1,7, global 13920 61239) | Ghostgate to Endusal, Kagrenac's study ([ghostgate_to_endusal.awpoint](ghostgate_to_endusal.awpoint)) | 26 | drawn |  |
| `r188` | Ghostgate (cell 2,6, global 21375 56451) | Odrosal (cell 3,7, global 28750 61300) | Ghostgate to Odrosal ([ghostgate_to_odrosal.awpoint](ghostgate_to_odrosal.awpoint)) | 38 | drawn |  |
| `r076` | Gnaar Mok (cell -7,4, global -56410 37591) | Andasreth (cell -9,5, global -68374 45934) | Gnaar Mok to Andasreth ([gnaar_mok_to_andasreth.awpoint](gnaar_mok_to_andasreth.awpoint)) | 14 | drawn |  |
| `r029` | Gnaar Mok (cell -7,3, global -57071 29221) | Gnaar Mok (cell -8,3, global -60886 26866) | Gnaar Mok to Gnaar Mok ([gnaar_mok_to_gnaar_mok.awpoint](gnaar_mok_to_gnaar_mok.awpoint)) | 20 | drawn |  |
| `r157` | Gnisis (cell -11,11, global -83667 92216) | Gnisis, Barracks (cell -11,11, global -82939 92019) | Gnisis to Gnisis, Barracks ([gnisis_to_gnisis.awpoint](gnisis_to_gnisis.awpoint)) | 3 | drawn |  |
| `r155` | Gnisis (cell -11,11, global -86765 96579) | Gnisis, Almu Cave Dwelling (cell -11,11, global -86765 96579) | Gnisis to Gnisis, Almu Cave Dwelling ([gnisis_to_gnisis_almu.awpoint](gnisis_to_gnisis_almu.awpoint)) | 1 | drawn |  |
| `r158` | Gnisis (cell -11,11, global -85299 95081) | Gnisis, Tansumiran Cave Dwelling (cell -11,11, global -85517 95197) | Gnisis to Gnisis, Tansumiran Cave Dwelling ([gnisis_to_gnisis_cave.awpoint](gnisis_to_gnisis_cave.awpoint)) | 2 | drawn |  |
| `r156` | Gnisis (cell -11,11, global -87213 96806) | Gnisis, Mantiti Cave Dwelling (cell -11,11, global -88226 96888) | Gnisis to Gnisis, Mantiti Cave Dwelling ([gnisis_to_mantiti_cave.awpoint](gnisis_to_mantiti_cave.awpoint)) | 4 | drawn |  |
| `r090` | Grazelands Region (cell 10,12, global 88282 101558) | Yakaridan Camp, Kitbael's Yurt (cell 10,12, global 87269 101534) | Grazelands Region to Yakaridan Camp, Kitbael's Yurt ([grazelands_region_to_s.awpoint](grazelands_region_to_s.awpoint)) | 4 | drawn |  |
| `r194` | Grazelands Region (cell 13,8, global 110346 68350) | Massahanud Camp, Sargon's Yurt (cell 13,8, global 109823 70244) | Grazelands Region to Massahanud Camp, Sargon's Yurt ([grazelands_to_sargon_s.awpoint](grazelands_to_sargon_s.awpoint)) | 7 | drawn |  |
| `r064` | Grazelands Region (cell 10,9, global 84654 75104) | Zainab Camp (cell 9,9, global 78493 79611) | Grazelands Region to Zainab Camp ([grazelands_to_zainab.awpoint](grazelands_to_zainab.awpoint)) | 15 | drawn |  |
| `r240` | Balmora Guild of Mages (its door out, reference 41910, sets the player down at global -22067 -14040 621) | Arkngthand, Hall of Centrifuge, its round door (reference 83130): cell 0,-2, global 3360 -15807 3746 | Balmora Guild of Mages to Arkngthand by the south bridge ([guild_to_arkngthand.awpoint](guild_to_arkngthand.awpoint)) | 150 | drawn |  |
| `r232` | Arkngthand, Hall of Centrifuge (cell 0,-2, global 1077 -13469) | Ghostgate (cell 2,4, global 20744 38196) | Arkngthand, Hall of Centrifuge to Ghostgate ([hall_of_to_ghostgate.awpoint](hall_of_to_ghostgate.awpoint)) | 116 | drawn |  |
| `r197` | Hanud (cell 13,9, global 111599 77885) | Pinsun (cell 13,11, global 110385 91127) | Hanud to Pinsun ([hanud_to_pinsun.awpoint](hanud_to_pinsun.awpoint)) | 29 | drawn |  |
| `r022` | Hla Oad (cell -6,-5, global -47245 -37863) | Ashurnibibi (cell -7,-4, global -54837 -29031) | Hla Oad to Ashurnibibi ([hla_oad_to_ashurnibibi.awpoint](hla_oad_to_ashurnibibi.awpoint)) | 35 | drawn |  |
| `r151` | Hla Oad (cell -6,-5, global -48275 -33165) | Ashurnibibi (cell -7,-4, global -54617 -29948) | Hla Oad to Ashurnibibi (alternative 2) ([hla_to_ashurnibibi_2.awpoint](hla_to_ashurnibibi_2.awpoint)) | 26 | drawn |  |
| `r118` | Indoranyon (cell 14,9, global 119697 76012) | Indoranyon, Propylon Chamber (cell 14,9, global 118798 76907) | Indoranyon to Indoranyon, Propylon Chamber ([indoranyon_to_propylon.awpoint](indoranyon_to_propylon.awpoint)) | 4 | drawn |  |
| `r055` | Khuul (cell -8,16, global -65119 135887) | Ald Velothi (cell -11,15, global -86366 127079) | Khuul to Ald Velothi ([khuul_to_ald_velothi.awpoint](khuul_to_ald_velothi.awpoint)) | 61 | drawn |  |
| `r051` | Khuul (cell -9,16, global -65554 135782) | Derelict Shipwreck (cell -7,18, global -52119 151427) | Khuul to Derelict Shipwreck ([khuul_to_derelict.awpoint](khuul_to_derelict.awpoint)) | 28 | drawn |  |
| `r052` | Khuul (cell -9,17, global -67359 140315) | Solstheim, Hirstaang Forest (cell -19,18, global -148357 150045) | Khuul to Solstheim, Hirstaang Forest ([khuul_to_hirstaang.awpoint](khuul_to_hirstaang.awpoint)) | 27 | drawn |  |
| `r034` | Khuul (cell -9,16, global -67163 139220) | Khuul (cell -9,17, global -69226 142137) | Khuul to Khuul ([khuul_to_khuul.awpoint](khuul_to_khuul.awpoint)) | 13 | drawn |  |
| `r035` | Khuul (cell -9,16, global -66191 135504) | Khuul (cell -9,17, global -67383 140244) | Khuul to Khuul (alternative 2) ([khuul_to_khuul_2.awpoint](khuul_to_khuul_2.awpoint)) | 8 | drawn |  |
| `r129` | Khuul (cell -9,15, global -65936 128734) | Khuul (cell -9,15, global -67034 128674) | Khuul to Khuul (alternative 3) ([khuul_to_khuul_3.awpoint](khuul_to_khuul_3.awpoint)) | 3 | drawn |  |
| `r159` | Khuul (cell -9,17, global -67178 139301) | Khuul (cell -9,17, global -67206 139329) | Khuul to Khuul (alternative 4) ([khuul_to_khuul_4.awpoint](khuul_to_khuul_4.awpoint)) | 14 | drawn |  |
| `r128` | Khuul (cell -8,16, global -64183 131323) | Seran Ancestral Tomb (cell -9,16, global -68957 132908) | Khuul to Seran Ancestral Tomb ([khuul_to_seran.awpoint](khuul_to_seran.awpoint)) | 7 | drawn |  |
| `r130` | Khuul (cell -9,15, global -67216 125513) | Shashmanu Camp, Anit's Yurt (cell -9,15, global -68493 125442) | Khuul to Shashmanu Camp, Anit's Yurt ([khuul_to_shashmanu.awpoint](khuul_to_shashmanu.awpoint)) | 3 | drawn |  |
| `r160` | Khuul (cell -9,17, global -67743 142242) | Solstheim (cell -18,17, global -145327 146523) | Khuul to Solstheim ([khuul_to_solstheim.awpoint](khuul_to_solstheim.awpoint)) | 40 | drawn |  |
| `r017` | Moonmoth Legion Fort (cell -1,-3, global -4354 -22577) | Balmora (cell -3,-3, global -21253 -17043) | Moonmoth Legion Fort to Balmora ([legion_fort_to_balmora.awpoint](legion_fort_to_balmora.awpoint)) | 20 | drawn |  |
| `r033` | Maar Gan (cell -4,12, global -25732 100971) | Maar Gan (cell -3,12, global -20920 100222) | Maar Gan to Maar Gan ([maar_gan_to_maar_gan.awpoint](maar_gan_to_maar_gan.awpoint)) | 8 | drawn |  |
| `r139` | Maar Gan (cell -2,12, global -9889 104271) | Maar Gan (cell -3,12, global -23002 101783) | Maar Gan to Maar Gan (alternative 2) ([maar_gan_to_maar_gan_2.awpoint](maar_gan_to_maar_gan_2.awpoint)) | 42 | drawn |  |
| `r146` | Maar Gan (cell -2,13, global -12082 109844) | Shishi (cell -4,15, global -27369 123233) | Maar Gan to Shishi ([maar_gan_to_shishi.awpoint](maar_gan_to_shishi.awpoint)) | 14 | drawn |  |
| `r027` | Maar Gan (cell -3,12, global -20869 100208) | Urshilaku Camp (cell -4,18, global -28894 151444) | Maar Gan to Urshilaku Camp ([maar_to_urshilaku_camp.awpoint](maar_to_urshilaku_camp.awpoint)) | 89 | drawn |  |
| `r249` | the Balmora Guild of Mages | Caius Cosades' house | The Balmora Guild of Mages to Caius Cosades' house by the Map routes ([mages_to_caius.awpoint](mages_to_caius.awpoint)) | 41 | drawn |  |
| `r253` | the Balmora Guild of Mages | Nalcarya of White Haven's shop | The Balmora Guild of Mages to Nalcarya of White Haven's shop by the Map routes ([mages_to_nalcarya.awpoint](mages_to_nalcarya.awpoint)) | 22 | drawn |  |
| `r250` | the Balmora Guild of Mages | Ra'Virr's shop | The Balmora Guild of Mages to Ra'Virr's shop by the Map routes ([mages_to_ra_virr.awpoint](mages_to_ra_virr.awpoint)) | 2 | drawn |  |
| `r196` | Molag Amur Region (cell 8,1, global 73166 10353) | Zalkin-Sul Egg Mine (cell 8,2, global 69680 19334) | Molag Amur Region to Zalkin-Sul Egg Mine ([molag_amur_to_zalkin.awpoint](molag_amur_to_zalkin.awpoint)) | 16 | drawn |  |
| `r039` | Molag Mar (cell 12,-8, global 104655 -57542) | Molag Mar (cell 13,-8, global 107654 -61889) | Molag Mar to Molag Mar ([molag_mar_to_molag_mar.awpoint](molag_mar_to_molag_mar.awpoint)) | 9 | drawn |  |
| `r140` | Molag Mar (cell 13,-7, global 112540 -50745) | Nchardumz (cell 15,-5, global 126383 -38157) | Molag Mar to Nchardumz ([molag_mar_to_nchardumz.awpoint](molag_mar_to_nchardumz.awpoint)) | 26 | drawn |  |
| `r023` | Molag Mar (cell 13,-8, global 107630 -61869) | Suran (cell 6,-7, global 54694 -53651) | Molag Mar to Suran ([molag_mar_to_suran.awpoint](molag_mar_to_suran.awpoint)) | 77 | drawn |  |
| `r040` | Molag Mar (cell 12,-8, global 104156 -60883) | Erabenimsun Camp (cell 13,-1, global 109057 -1604) | Molag Mar to Erabenimsun Camp ([molag_to_erabenimsun.awpoint](molag_to_erabenimsun.awpoint)) | 119 | drawn |  |
| `r109` | Molag Mar (cell 13,-8, global 109037 -61912) | Zaintiraris, Shrine (cell 12,-10, global 105214 -75220) | Molag Mar to Zaintiraris, Shrine ([molag_to_zaintiraris.awpoint](molag_to_zaintiraris.awpoint)) | 21 | drawn |  |
| `r153` | Moonmoth Legion Fort (cell 0,-2, global 1352 -13407) | Arkngthand, Hall of Centrifuge (cell 0,-2, global 3564 -15801) | Moonmoth Legion Fort to Arkngthand, Hall of Centrifuge (alternative 2) ([moonmoth_fort_to_of_2.awpoint](moonmoth_fort_to_of_2.awpoint)) | 8 | drawn |  |
| `r145` | Moonmoth Legion Fort (cell 0,-2, global 1714 -13297) | Arkngthand, Hall of Centrifuge (cell 0,-2, global 3368 -15817) | Moonmoth Legion Fort to Arkngthand, Hall of Centrifuge ([moonmoth_to_arkngthand.awpoint](moonmoth_to_arkngthand.awpoint)) | 6 | drawn |  |
| `r003` | Fort Moonmoth, at the Balmora signpost of Fort Moonmoth (reference 363253, cell -1,-3) | Balmora, the door of the house of Caius Cosades (reference 32637, cell -2,-2) | Fort Moonmoth to Balmora using regular roads (from the macro's road points) ([moonmoth_to_balmora.awpoint](moonmoth_to_balmora.awpoint)) | 14 | drawn |  |
| `r011` | Fort Moonmoth, its Balmora signpost (reference 363253): map vf0940, Exterior, cell -1,-3, global -7138 -18973 972 | Caius Cosades' House, its door (reference 32637): map balmora, Exterior, cell -2,-2, global -15259 -12649 565 | Fort Moonmoth to Caius Cosades' House by road (from the macro's road points) ([moonmoth_to_caius.awpoint](moonmoth_to_caius.awpoint)) | 55 | drawn |  |
| `r152` | Moonmoth Legion Fort (cell 0,-2, global 1448 -13411) | Ghostgate (cell 0,2, global 7907 22367) | Moonmoth Legion Fort to Ghostgate ([moonmoth_to_ghostgate.awpoint](moonmoth_to_ghostgate.awpoint)) | 84 | drawn |  |
| `r257` | Nalcarya of White Haven's shop | the silt strider of Balmora | Nalcarya of White Haven's shop to the silt strider of Balmora by the Map routes ([nalcarya_to_strider.awpoint](nalcarya_to_strider.awpoint)) | 43 | drawn |  |
| `r141` | Nchardumz (cell 15,-6, global 125595 -43710) | Shashpilamat (cell 17,-5, global 142178 -35231) | Nchardumz to Shashpilamat ([nchardumz_to_shashpila.awpoint](nchardumz_to_shashpila.awpoint)) | 19 | drawn |  |
| `r100` | Odai Plateau (cell -4,-4, global -30132 -29372) | Odai Plateau (cell -5,-5, global -35473 -36764) | Odai Plateau to Odai Plateau ([odai_plateau_to_odai.awpoint](odai_plateau_to_odai.awpoint)) | 11 | drawn |  |
| `r208` | Odai Plateau (cell -5,-5, global -35457 -36823) | Odai Plateau (cell -5,-5, global -37770 -37260) | Odai Plateau to Odai Plateau (alternative 2) ([odai_plateau_to_odai_2.awpoint](odai_plateau_to_odai_2.awpoint)) | 12 | drawn |  |
| `r209` | Odai Plateau (cell -5,-5, global -37773 -37263) | Odai Plateau (cell -4,-4, global -30120 -29353) | Odai Plateau to Odai Plateau (alternative 3) ([odai_plateau_to_odai_3.awpoint](odai_plateau_to_odai_3.awpoint)) | 39 | drawn |  |
| `r210` | Odai Plateau (cell -4,-4, global -29486 -29642) | Odai Plateau (cell -5,-5, global -36716 -37684) | Odai Plateau to Odai Plateau (alternative 4) ([odai_plateau_to_odai_4.awpoint](odai_plateau_to_odai_4.awpoint)) | 47 | drawn |  |
| `r211` | Odai Plateau (cell -4,-4, global -29510 -29652) | Odai Plateau (cell -4,-4, global -26917 -30525) | Odai Plateau to Odai Plateau (alternative 5) ([odai_plateau_to_odai_5.awpoint](odai_plateau_to_odai_5.awpoint)) | 12 | drawn |  |
| `r212` | Odai Plateau (cell -4,-4, global -30094 -29317) | Tharys Ancestral Tomb (cell -4,-3, global -26782 -19821) | Odai Plateau to Tharys Ancestral Tomb ([odai_plateau_to_tharys.awpoint](odai_plateau_to_tharys.awpoint)) | 30 | drawn |  |
| `r213` | Odai Plateau (cell -5,-5, global -37715 -37357) | Hla Oad, Fadila Balvel's House (cell -6,-5, global -46811 -38286) | Odai Plateau to Hla Oad, Fadila Balvel's House ([odai_to_hla_oad_fadila.awpoint](odai_to_hla_oad_fadila.awpoint)) | 18 | drawn |  |
| `r138` | Pelagiad (cell 0,-7, global 1951 -54116) | Dren Plantation (cell 2,-7, global 21531 -53800) | Pelagiad to Dren Plantation ([pelagiad_to_dren.awpoint](pelagiad_to_dren.awpoint)) | 18 | drawn |  |
| `r036` | Pelagiad (cell 1,-9, global 9310 -69385) | Vivec, Foreign Quarter (cell 3,-10, global 29892 -76920) | Pelagiad to Vivec, Foreign Quarter ([pelagiad_to_foreign.awpoint](pelagiad_to_foreign.awpoint)) | 32 | drawn |  |
| `r002` | Pelagiad, at the Balmora signpost west of Pelagiad (reference 6130, cell -1,-7) | Fort Moonmoth, at the Balmora signpost of Fort Moonmoth (reference 363253, cell -1,-3) | Pelagiad to Fort Moonmoth using regular roads (from the macro's road points) ([pelagiad_to_moonmoth.awpoint](pelagiad_to_moonmoth.awpoint)) | 45 | drawn |  |
| `r137` | Pelagiad (cell -1,-7, global -4763 -52719) | Pelagiad (cell 0,-7, global 1475 -56746) | Pelagiad to Pelagiad ([pelagiad_to_pelagiad.awpoint](pelagiad_to_pelagiad.awpoint)) | 18 | drawn |  |
| `r020` | Pelagiad (cell -1,-9, global -1832 -69861) | Vivec, Hlaalu (cell 2,-11, global 17516 -85063) | Pelagiad to Vivec, Hlaalu ([pelagiad_to_vivec.awpoint](pelagiad_to_vivec.awpoint)) | 42 | drawn |  |
| `r021` | Pelagiad (cell 0,-9, global 1361 -66729) | Vivec, Hlaalu (cell 2,-11, global 17467 -85112) | Pelagiad to Vivec, Hlaalu (alternative 2) ([pelagiad_to_vivec_2.awpoint](pelagiad_to_vivec_2.awpoint)) | 38 | drawn |  |
| `r256` | Ra'Virr's shop | the silt strider of Balmora | Ra'Virr's shop to the silt strider of Balmora by the Map routes ([ra_virr_to_strider.awpoint](ra_virr_to_strider.awpoint)) | 22 | drawn |  |
| `r081` | Raven Rock (cell -25,20, global -201161 170989) | Solstheim, Bloodskal Barrow (cell -26,20, global -205808 169236) | Raven Rock to Solstheim, Bloodskal Barrow ([raven_to_solstheim.awpoint](raven_to_solstheim.awpoint)) | 4 | drawn |  |
| `r247` | The Razor Hole | the Balmora Guild of Mages | The Razor Hole to the Balmora Guild of Mages by the Map routes ([razor_hole_to_mages.awpoint](razor_hole_to_mages.awpoint)) | 10 | drawn |  |
| `r228` | Red Mountain Region (cell 2,8, global 17243 72400) | Dagoth Ur (cell 2,8, global 17091 70888) | Red Mountain Region to Dagoth Ur ([red_mountain_to_dagoth.awpoint](red_mountain_to_dagoth.awpoint)) | 10 | drawn |  |
| `r221` | Red Mountain Region (cell 4,11, global 36169 92747) | Assalkushalit, Shrine (cell 2,11, global 20445 93680) | Red Mountain Region to Assalkushalit, Shrine ([red_to_assalkushalit.awpoint](red_to_assalkushalit.awpoint)) | 67 | drawn |  |
| `r229` | Red Mountain Region (cell 3,11, global 26809 94643) | Dagoth Ur (cell 2,11, global 22633 96987) | Red Mountain Region to Dagoth Ur (alternative 2) ([red_to_dagoth_ur_2.awpoint](red_to_dagoth_ur_2.awpoint)) | 29 | drawn |  |
| `r120` | Red Mountain Region (cell 2,6, global 20923 53051) | Endusal, Kagrenac's study (cell 1,7, global 13876 61223) | Red Mountain Region to Endusal, Kagrenac's study ([red_to_endusal.awpoint](red_to_endusal.awpoint)) | 25 | drawn |  |
| `r163` | Red Mountain Region (cell 2,6, global 20823 52783) | Endusal, Kagrenac's study (cell 1,7, global 13912 61204) | Red Mountain Region to Endusal, Kagrenac's study (alternative 2) ([red_to_endusal_2.awpoint](red_to_endusal_2.awpoint)) | 31 | drawn |  |
| `r162` | Red Mountain Region (cell 2,7, global 20884 60709) | Odrosal (cell 3,7, global 28765 61258) | Red Mountain Region to Odrosal ([red_to_odrosal.awpoint](red_to_odrosal.awpoint)) | 19 | drawn |  |
| `r230` | Red Mountain Region (cell 2,7, global 20957 57725) | Odrosal (cell 3,7, global 28788 61285) | Red Mountain Region to Odrosal (alternative 2) ([red_to_odrosal_2.awpoint](red_to_odrosal_2.awpoint)) | 19 | drawn |  |
| `r231` | Red Mountain Region (cell 1,7, global 11533 58048) | Panabanit-Nimawia Egg Mine (cell 0,5, global 7278 45338) | Red Mountain Region to Panabanit-Nimawia Egg Mine ([red_to_panabanit.awpoint](red_to_panabanit.awpoint)) | 16 | drawn |  |
| `r121` | Red Mountain Region (cell 1,7, global 10391 63060) | Ularradallaku, Shrine (cell 1,8, global 11644 68837) | Red Mountain Region to Ularradallaku, Shrine ([red_to_ularradallaku.awpoint](red_to_ularradallaku.awpoint)) | 19 | drawn |  |
| `r117` | Grazelands Region (cell 12,8, global 102070 70819) | Indoranyon (cell 14,9, global 119689 75953) | Grazelands Region to Indoranyon ([region_to_indoranyon.awpoint](region_to_indoranyon.awpoint)) | 39 | drawn |  |
| `r202` | Rotheran (cell 7,19, global 57556 162538) | Aharasaplit Camp, Zallay's Yurt (cell 4,19, global 35636 160973) | Rotheran to Aharasaplit Camp, Zallay's Yurt ([rotheran_to_camp_yurt.awpoint](rotheran_to_camp_yurt.awpoint)) | 45 | drawn |  |
| `r048` | Rotheran (cell 6,19, global 53347 156346) | Dagon Fel (cell 7,22, global 63701 182508) | Rotheran to Dagon Fel ([rotheran_to_dagon_fel.awpoint](rotheran_to_dagon_fel.awpoint)) | 41 | drawn |  |
| `r166` | Rotheran (cell 7,19, global 57534 163123) | Sheogorad Region (cell 4,19, global 37633 163007) | Rotheran to Sheogorad Region ([rotheran_to_sheogorad.awpoint](rotheran_to_sheogorad.awpoint)) | 23 | drawn |  |
| `r006` | Seyda Neen (cell -2,-9, global -11931 -73397) | Caius Cosades' House in Balmora, its door (reference 32637, cell -2,-2) | Seyda Neen to Caius Cosades' House ([seyda_neen_to_caius.awpoint](seyda_neen_to_caius.awpoint)) | 193 | drawn |  |
| `r024` | Seyda Neen (cell -2,-9, global -11203 -70771) | Hla Oad (cell -6,-5, global -47115 -38002) | Seyda Neen to Hla Oad ([seyda_neen_to_hla_oad.awpoint](seyda_neen_to_hla_oad.awpoint)) | 95 | drawn |  |
| `r005` | Seyda Neen (cell -2,-9, global -11931 -73397) | Moonmoth Legion Fort (cell -1,-3, global -6558 -18278) | Seyda Neen to Moonmoth Legion Fort ([seyda_neen_to_moonmoth.awpoint](seyda_neen_to_moonmoth.awpoint)) | 138 | drawn |  |
| `r001` | Seyda Neen, by the Balmora signpost of Seyda Neen (reference 363698, cell -2,-9) | Pelagiad, at the Balmora signpost west of Pelagiad (reference 6130, cell -1,-7) | Seyda Neen to Pelagiad using regular roads (from the macro's road points) ([seyda_neen_to_pelagiad.awpoint](seyda_neen_to_pelagiad.awpoint)) | 22 | drawn |  |
| `r004` | Seyda Neen (cell -2,-9, global -11965 -73535) | Pelagiad (cell 0,-7, global 1543 -56698) | Seyda Neen to Pelagiad ([seyda_to_pelagiad.awpoint](seyda_to_pelagiad.awpoint)) | 62 | drawn |  |
| `r236` | Sha-Adnius (cell -6,16, global -43113 134502) | Assurnabitashpi, Shrine (cell -5,18, global -40592 150224) | Sha-Adnius to Assurnabitashpi, Shrine ([sha_to_assurnabitashpi.awpoint](sha_to_assurnabitashpi.awpoint)) | 22 | drawn |  |
| `r084` | Sheogorad Region (cell 7,19, global 57569 163376) | Dagon Fel (cell 7,22, global 59570 181987) | Sheogorad Region to Dagon Fel ([sheogorad_to_dagon_fel.awpoint](sheogorad_to_dagon_fel.awpoint)) | 32 | drawn |  |
| `r206` | Sheogorad Region (cell 8,20, global 66250 170665) | Sheogorad Region (cell 8,20, global 72011 170063) | Sheogorad Region to Sheogorad Region (alternative 2) ([sheogorad_to_region_2.awpoint](sheogorad_to_region_2.awpoint)) | 10 | drawn |  |
| `r205` | Sheogorad Region (cell 8,20, global 66357 170589) | Sheogorad Region (cell 8,20, global 72130 170066) | Sheogorad Region to Sheogorad Region ([sheogorad_to_sheogorad.awpoint](sheogorad_to_sheogorad.awpoint)) | 29 | drawn |  |
| `r065` | Sheogorad Region (cell -1,21, global -488 172348) | Vas (cell 0,22, global 7372 186461) | Sheogorad Region to Vas ([sheogorad_to_vas.awpoint](sheogorad_to_vas.awpoint)) | 24 | drawn |  |
| `r147` | Shishi (cell -4,15, global -27369 123338) | Sha-Adnius (cell -6,16, global -42989 134316) | Shishi to Sha-Adnius ([shishi_to_sha_adnius.awpoint](shishi_to_sha_adnius.awpoint)) | 13 | drawn |  |
| `r242` | east of Balmora, by its signpost 323901: map balmora, Exterior, cell -2,-3, global -10480 -18832 611 | Caius Cosades' House, its door (reference 32637): map balmora, Exterior, cell -2,-2, global -15259 -12649 565 | The signpost east of Balmora to Caius Cosades' House by the south bridge ([signpost_to_caius.awpoint](signpost_to_caius.awpoint)) | 97 | verified | v0.0.78-dev6, 2026-12-31, run `box8` (`quests/main/opening_seyda_to_caius`) |
| `r180` | Skaal Village (cell -20,25, global -158977 212638) | Skaal Village (cell -20,24, global -159100 201109) | Skaal Village to Skaal Village (alternative 2) ([skaal_to_skaal_2.awpoint](skaal_to_skaal_2.awpoint)) | 27 | drawn |  |
| `r178` | Skaal Village (cell -20,25, global -158975 212094) | Skaal Village, The Greathall (cell -20,25, global -158963 212604) | Skaal Village to Skaal Village, The Greathall (alternative 2) ([skaal_to_skaal_the_2.awpoint](skaal_to_skaal_the_2.awpoint)) | 3 | drawn |  |
| `r179` | Skaal Village (cell -20,25, global -158998 211795) | Skaal Village (cell -20,25, global -159137 208898) | Skaal Village to Skaal Village ([skaal_to_skaal_village.awpoint](skaal_to_skaal_village.awpoint)) | 91 | drawn |  |
| `r176` | Skaal Village (cell -20,25, global -159225 212527) | Solstheim, Skygge (cell -21,26, global -166442 219177) | Skaal Village to Solstheim, Skygge ([skaal_to_solstheim.awpoint](skaal_to_solstheim.awpoint)) | 22 | drawn |  |
| `r101` | Skaal Village (cell -21,25, global -164494 210896) | Thirsk (cell -20,23, global -155936 189957) | Skaal Village to Thirsk ([skaal_to_thirsk.awpoint](skaal_to_thirsk.awpoint)) | 16 | drawn |  |
| `r079` | Skaal Village (cell -20,25, global -159607 212788) | Raven Rock (cell -24,19, global -196594 159766) | Skaal Village to Raven Rock ([skaal_village_to_raven.awpoint](skaal_village_to_raven.awpoint)) | 79 | drawn |  |
| `r082` | Skaal Village (cell -20,25, global -159603 212787) | Skaal Village, The Greathall (cell -20,25, global -159065 212949) | Skaal Village to Skaal Village, The Greathall ([skaal_village_to_skaal.awpoint](skaal_village_to_skaal.awpoint)) | 5 | drawn |  |
| `r175` | Solstheim, Altar of Thrond (cell -23,24, global -183528 199898) | Solstheim, Bjorn (cell -23,24, global -180600 197942) | Solstheim, Altar of Thrond to Solstheim, Bjorn ([solstheim_of_to_bjorn.awpoint](solstheim_of_to_bjorn.awpoint)) | 5 | drawn |  |
| `r172` | Solstheim, Ulfgar the Unending's Dwelling (cell -23,21, global -180480 175155) | Solstheim, Eddard Barrow (cell -23,21, global -183621 175978) | Solstheim, Ulfgar the Unending's Dwelling to Solstheim, Eddard Barrow ([solstheim_s_to_barrow.awpoint](solstheim_s_to_barrow.awpoint)) | 5 | drawn |  |
| `r171` | Solstheim, Ulfgar the Unending's Dwelling (cell -23,20, global -185378 169806) | Solstheim, Fjell (cell -23,21, global -180515 175122) | Solstheim, Ulfgar the Unending's Dwelling to Solstheim, Fjell ([solstheim_the_to_fjell.awpoint](solstheim_the_to_fjell.awpoint)) | 13 | drawn |  |
| `r144` | Solstheim, Lukesturm Barrow (cell -19,21, global -153382 175162) | Solstheim, Connorflenge Barrow (cell -18,21, global -141899 177687) | Solstheim, Lukesturm Barrow to Solstheim, Connorflenge Barrow ([solstheim_to_barrow.awpoint](solstheim_to_barrow.awpoint)) | 11 | drawn |  |
| `r174` | Solstheim, Isinfier Plains (cell -22,24, global -179304 203892) | Solstheim, Domme (cell -25,24, global -203972 204677) | Solstheim, Isinfier Plains to Solstheim, Domme ([solstheim_to_domme.awpoint](solstheim_to_domme.awpoint)) | 81 | drawn |  |
| `r105` | Solstheim (cell -21,19, global -166763 161852) | Solstheim, Kolfinna's Dwelling (cell -21,19, global -167735 162633) | Solstheim to Solstheim, Kolfinna's Dwelling ([solstheim_to_dwelling.awpoint](solstheim_to_dwelling.awpoint)) | 4 | drawn |  |
| `r053` | Solstheim, Hirstaang Forest (cell -19,18, global -148298 150271) | Fort Frostmoth (cell -22,17, global -174261 142727) | Solstheim, Hirstaang Forest to Fort Frostmoth ([solstheim_to_fort.awpoint](solstheim_to_fort.awpoint)) | 80 | drawn |  |
| `r177` | Solstheim, Moesring Mountains (cell -22,25, global -178991 204824) | Solstheim, Frykte (cell -23,26, global -186255 214801) | Solstheim, Moesring Mountains to Solstheim, Frykte ([solstheim_to_frykte.awpoint](solstheim_to_frykte.awpoint)) | 22 | drawn |  |
| `r143` | Solstheim, Isinfier Plains (cell -19,20, global -155322 168963) | Solstheim, Lukesturm Barrow (cell -19,21, global -153452 174943) | Solstheim, Isinfier Plains to Solstheim, Lukesturm Barrow ([solstheim_to_lukesturm.awpoint](solstheim_to_lukesturm.awpoint)) | 11 | drawn |  |
| `r173` | Solstheim, Eddard Barrow (cell -23,21, global -183565 176008) | Solstheim, Moesring Mountains (cell -22,25, global -178409 205288) | Solstheim, Eddard Barrow to Solstheim, Moesring Mountains ([solstheim_to_mountains.awpoint](solstheim_to_mountains.awpoint)) | 78 | drawn |  |
| `r103` | Solstheim (cell -22,18, global -176718 151266) | Raven Rock (cell -25,19, global -196612 159840) | Solstheim to Raven Rock ([solstheim_to_raven.awpoint](solstheim_to_raven.awpoint)) | 12 | drawn |  |
| `r104` | Solstheim (cell -20,20, global -158311 166069) | Solstheim, Valbrandr Barrow (cell -20,20, global -159298 167112) | Solstheim to Solstheim, Valbrandr Barrow ([solstheim_to_solstheim.awpoint](solstheim_to_solstheim.awpoint)) | 2 | drawn |  |
| `r007` | Balmora's silt strider port (cell -3,-3, global -21325 -18170) | Caius Cosades' House in Balmora, its door (reference 32637, cell -2,-2) | Balmora Silt Strider port to Caius Cosades' House ([strider_port_to_caius.awpoint](strider_port_to_caius.awpoint)) | 31 | drawn |  |
| `r254` | the silt strider of Balmora | Caius Cosades' house | The silt strider of Balmora to Caius Cosades' house by the Map routes ([strider_to_caius.awpoint](strider_to_caius.awpoint)) | 42 | drawn |  |
| `r057` | Tel Vos (cell 9,13, global 78563 114274) | Nchuleft Ruin (cell 8,12, global 66296 104267) | Tel Vos to Nchuleft Ruin ([tel_to_nchuleft_ruin.awpoint](tel_to_nchuleft_ruin.awpoint)) | 42 | drawn |  |
| `r083` | Tel Fyr (cell 14,1, global 117210 10660) | Sobitbael Camp, Mal's Yurt (cell 14,1, global 116084 9940) | Tel Fyr to Sobitbael Camp, Mal's Yurt ([tel_to_sobitbael_camp.awpoint](tel_to_sobitbael_camp.awpoint)) | 5 | drawn |  |
| `r042` | Tel Fyr (cell 14,1, global 117544 10154) | Uvirith's Grave (cell 10,1, global 85707 11675) | Tel Fyr to Uvirith's Grave ([tel_to_uvirith_s_grave.awpoint](tel_to_uvirith_s_grave.awpoint)) | 32 | drawn |  |
| `r073` | Tel Fyr (cell 15,1, global 124517 15947) | Wolverine Hall (cell 18,3, global 151872 29823) | Tel Fyr to Wolverine Hall ([tel_to_wolverine_hall.awpoint](tel_to_wolverine_hall.awpoint)) | 40 | drawn |  |
| `r058` | Tel Vos (cell 9,13, global 78465 114265) | Tel Vos (cell 9,14, global 77567 116003) | Tel Vos to Tel Vos ([tel_vos_to_tel_vos.awpoint](tel_vos_to_tel_vos.awpoint)) | 5 | drawn |  |
| `r059` | Tel Vos (cell 9,14, global 77596 114721) | Tel Vos (cell 9,14, global 77582 118049) | Tel Vos to Tel Vos (alternative 2) ([tel_vos_to_tel_vos_2.awpoint](tel_vos_to_tel_vos_2.awpoint)) | 4 | drawn |  |
| `r252` | the Balmora Temple | the Balmora Guild of Mages | The Balmora Temple to the Balmora Guild of Mages by the Map routes ([temple_to_mages.awpoint](temple_to_mages.awpoint)) | 30 | drawn |  |
| `r142` | Thirsk (cell -20,23, global -155899 189896) | Solstheim, Uncle Sweetshare's Workshop (cell -20,21, global -159147 174049) | Thirsk to Solstheim, Uncle Sweetshare's Workshop ([thirsk_to_solstheim.awpoint](thirsk_to_solstheim.awpoint)) | 23 | drawn |  |
| `r026` | Tureynulal (cell 4,9, global 36402 75827) | Odrosal (cell 3,7, global 28801 61226) | Tureynulal to Odrosal ([tureynulal_to_odrosal.awpoint](tureynulal_to_odrosal.awpoint)) | 41 | drawn |  |
| `r049` | Urshilaku Camp (cell -4,18, global -28733 151836) | Ald Redaynia (cell -4,21, global -30146 179453) | Urshilaku Camp to Ald Redaynia ([urshilaku_camp_to_ald.awpoint](urshilaku_camp_to_ald.awpoint)) | 28 | drawn |  |
| `r201` | Urshilaku Camp (cell -4,18, global -27356 152169) | Madas Grotto (cell -3,19, global -23725 156059) | Urshilaku Camp to Madas Grotto ([urshilaku_to_madas.awpoint](urshilaku_to_madas.awpoint)) | 12 | drawn |  |
| `r067` | Urshilaku Camp (cell -4,18, global -29793 150767) | Urshilaku Camp (cell -4,18, global -28667 149149) | Urshilaku Camp to Urshilaku Camp ([urshilaku_to_urshilaku.awpoint](urshilaku_to_urshilaku.awpoint)) | 89 | drawn |  |
| `r195` | Uvirith's Grave (cell 10,1, global 85702 11705) | Serano Ancestral Tomb (cell 8,1, global 69352 12910) | Uvirith's Grave to Serano Ancestral Tomb ([uvirith_s_to_serano.awpoint](uvirith_s_to_serano.awpoint)) | 43 | drawn |  |
| `r043` | Uvirith's Grave (cell 11,2, global 91936 19300) | Zainab Camp (cell 9,10, global 77643 86450) | Uvirith's Grave to Zainab Camp ([uvirith_to_zainab_camp.awpoint](uvirith_to_zainab_camp.awpoint)) | 99 | drawn |  |
| `r184` | Valenvaryon (cell -1,18, global -3962 152437) | Valenvaryon (cell -1,18, global -3177 152612) | Valenvaryon to Valenvaryon ([valenvary_to_valenvary.awpoint](valenvary_to_valenvary.awpoint)) | 33 | drawn |  |
| `r093` | Valenvaryon (cell -1,18, global -2977 153524) | Valenvaryon, Propylon Chamber (cell -1,18, global -2493 153596) | Valenvaryon to Valenvaryon, Propylon Chamber ([valenvaryon_to_chamber.awpoint](valenvaryon_to_chamber.awpoint)) | 3 | drawn |  |
| `r185` | Valenvaryon (cell -1,18, global -4050 152020) | Ebernanit, Shrine (cell 0,17, global 4610 142986) | Valenvaryon to Ebernanit, Shrine ([valenvaryon_to_shrine.awpoint](valenvaryon_to_shrine.awpoint)) | 27 | drawn |  |
| `r222` | Vemynal (cell 1,9, global 13956 77274) | Dagoth Ur (cell 2,8, global 18025 70960) | Vemynal to Dagoth Ur ([vemynal_to_dagoth_ur.awpoint](vemynal_to_dagoth_ur.awpoint)) | 35 | drawn |  |
| `r181` | Skaal Village (cell -20,24, global -159010 201601) | Solstheim, Thirsk (cell -20,23, global -155762 189946) | Skaal Village to Solstheim, Thirsk ([village_to_solstheim.awpoint](village_to_solstheim.awpoint)) | 32 | drawn |  |
| `r038` | Vivec, Foreign Quarter (cell 3,-10, global 30007 -75159) | Ald Sotha (cell 6,-9, global 54811 -71196) | Vivec, Foreign Quarter to Ald Sotha ([vivec_foreign_to_ald.awpoint](vivec_foreign_to_ald.awpoint)) | 43 | drawn |  |
| `r150` | Vivec (cell 2,-8, global 23451 -65335) | Arano Plantation (cell 4,-7, global 36453 -50538) | Vivec to Arano Plantation ([vivec_to_arano.awpoint](vivec_to_arano.awpoint)) | 48 | drawn |  |
| `r126` | Vivec (cell 3,-10, global 30021 -74861) | Vivec (cell 3,-9, global 32255 -72178) | Vivec to Vivec ([vivec_to_vivec.awpoint](vivec_to_vivec.awpoint)) | 9 | drawn |  |
| `r045` | Vos (cell 11,13, global 93992 113886) | Ahemmusa Camp (cell 11,16, global 93552 133639) | Vos to Ahemmusa Camp ([vos_to_ahemmusa_camp.awpoint](vos_to_ahemmusa_camp.awpoint)) | 75 | drawn |  |
| `r063` | Vos (cell 11,13, global 93674 113852) | Tel Mora (cell 13,14, global 109514 115965) | Vos to Tel Mora ([vos_to_tel_mora.awpoint](vos_to_tel_mora.awpoint)) | 18 | drawn |  |
| `r113` | West Gash Region (cell -8,11, global -65211 91353) | Assarnud (cell -9,11, global -70357 95334) | West Gash Region to Assarnud ([west_gash_to_assarnud.awpoint](west_gash_to_assarnud.awpoint)) | 7 | drawn |  |
| `r071` | West Gash Region (cell -7,5, global -49308 43762) | Gnaar Mok (cell -8,3, global -60910 26856) | West Gash Region to Gnaar Mok ([west_gash_to_gnaar_mok.awpoint](west_gash_to_gnaar_mok.awpoint)) | 55 | drawn |  |
| `r056` | West Gash Region (cell -10,13, global -77326 114330) | Gnisis (cell -11,11, global -83314 91461) | West Gash Region to Gnisis ([west_gash_to_gnisis.awpoint](west_gash_to_gnisis.awpoint)) | 51 | drawn |  |
| `r111` | West Gash Region (cell -8,11, global -62059 94836) | Salothan Ancestral Tomb (cell -8,11, global -62320 90962) | West Gash Region to Salothan Ancestral Tomb ([west_gash_to_salothan.awpoint](west_gash_to_salothan.awpoint)) | 32 | drawn |  |
| `r149` | West Gash Region (cell -7,17, global -49466 141223) | Sheogorad Region (cell -7,18, global -52674 151160) | West Gash Region to Sheogorad Region ([west_gash_to_sheogorad.awpoint](west_gash_to_sheogorad.awpoint)) | 14 | drawn |  |
| `r069` | West Gash Region (cell -4,3, global -27742 29993) | West Gash Region (cell -5,4, global -40062 35031) | West Gash Region to West Gash Region (alternative 2) ([west_gash_to_west_2.awpoint](west_gash_to_west_2.awpoint)) | 24 | drawn |  |
| `r070` | West Gash Region (cell -5,4, global -33772 34969) | West Gash Region (cell -7,5, global -51175 41090) | West Gash Region to West Gash Region (alternative 3) ([west_gash_to_west_3.awpoint](west_gash_to_west_3.awpoint)) | 33 | drawn |  |
| `r075` | West Gash Region (cell -6,6, global -42838 50193) | West Gash Region (cell -6,6, global -41703 53428) | West Gash Region to West Gash Region (alternative 4) ([west_gash_to_west_4.awpoint](west_gash_to_west_4.awpoint)) | 6 | drawn |  |
| `r032` | West Gash Region (cell -7,7, global -52113 58613) | West Gash Region (cell -7,7, global -51844 63808) | West Gash Region to West Gash Region ([west_gash_to_west_gash.awpoint](west_gash_to_west_gash.awpoint)) | 7 | drawn |  |
| `r131` | West Gash Region (cell -11,13, global -88796 107968) | Arkngthunch-Sturdumz (cell -13,14, global -103665 116936) | West Gash Region to Arkngthunch-Sturdumz ([west_to_arkngthunch.awpoint](west_to_arkngthunch.awpoint)) | 27 | drawn |  |
| `r074` | West Gash Region (cell -6,5, global -42720 44340) | Drulene Falen's Hut (cell -7,6, global -52107 50570) | West Gash Region to Drulene Falen's Hut ([west_to_drulene_falen.awpoint](west_to_drulene_falen.awpoint)) | 15 | drawn |  |
| `r112` | West Gash Region (cell -8,10, global -57392 85902) | Salothan Ancestral Tomb (cell -8,10, global -58180 87299) | West Gash Region to Salothan Ancestral Tomb (alternative 2) ([west_to_salothan_2.awpoint](west_to_salothan_2.awpoint)) | 4 | drawn |  |
| `r122` | Wolverine Hall (cell 18,3, global 150008 31644) | Sadrith Mora, Trendrus Dral's House (cell 18,3, global 150001 31911) | Wolverine Hall to Sadrith Mora, Trendrus Dral's House ([wolverine_to_sadrith.awpoint](wolverine_to_sadrith.awpoint)) | 2 | drawn |  |
| `r116` | Zainab Camp (cell 10,9, global 85584 76615) | Hanud (cell 13,9, global 112322 78435) | Zainab Camp to Hanud ([zainab_camp_to_hanud.awpoint](zainab_camp_to_hanud.awpoint)) | 50 | drawn |  |
| `r189` | Zainab Camp (cell 10,9, global 85141 76209) | Hanud (cell 13,9, global 112113 78185) | Zainab Camp to Hanud (alternative 2) ([zainab_camp_to_hanud_2.awpoint](zainab_camp_to_hanud_2.awpoint)) | 38 | drawn |  |
| `r044` | Zainab Camp (cell 9,10, global 77551 86301) | Tel Vos (cell 10,14, global 88166 117916) | Zainab Camp to Tel Vos ([zainab_camp_to_tel_vos.awpoint](zainab_camp_to_tel_vos.awpoint)) | 41 | drawn |  |
| `r106` | Zainab Camp (cell 9,11, global 76856 90313) | Tin-Ahhe (cell 5,12, global 47283 103207) | Zainab Camp to Tin-Ahhe ([zainab_camp_to_tin.awpoint](zainab_camp_to_tin.awpoint)) | 43 | drawn |  |
| `r167` | Zainab Camp (cell 9,11, global 77103 90273) | Tin-Ahhe (cell 5,12, global 47246 103232) | Zainab Camp to Tin-Ahhe (alternative 2) ([zainab_camp_to_tin_2.awpoint](zainab_camp_to_tin_2.awpoint)) | 98 | drawn |  |
| `r123` | Zaintiraris (cell 12,-9, global 104845 -72663) | Tel Branora (cell 15,-13, global 123295 -102388) | Zaintiraris to Tel Branora ([zaintiraris_to_tel.awpoint](zaintiraris_to_tel.awpoint)) | 64 | drawn |  |
| `r186` | Zergonipal (cell 6,15, global 50950 129928) | Bthuand (cell 4,16, global 37531 131194) | Zergonipal to Bthuand (alternative 2) ([zergonipa_to_bthuand_2.awpoint](zergonipa_to_bthuand_2.awpoint)) | 13 | drawn |  |
| `r198` | Zergonipal (cell 6,15, global 49375 130184) | Ahanibi-Malmus Egg Mine (cell 2,13, global 20290 107647) | Zergonipal to Ahanibi-Malmus Egg Mine ([zergonipal_to_ahanibi.awpoint](zergonipal_to_ahanibi.awpoint)) | 172 | drawn |  |
| `r060` | Zergonipal (cell 6,16, global 55480 131498) | Ashlands Region (cell 7,14, global 60703 119078) | Zergonipal to Ashlands Region ([zergonipal_to_ashlands.awpoint](zergonipal_to_ashlands.awpoint)) | 9 | drawn |  |
| `r092` | Zergonipal (cell 6,15, global 49867 129949) | Bthuand (cell 4,15, global 36036 129734) | Zergonipal to Bthuand ([zergonipal_to_bthuand.awpoint](zergonipal_to_bthuand.awpoint)) | 9 | drawn |  |
| `r061` | Zergonipal (cell 6,16, global 55535 131245) | Ashlands Region (cell 6,14, global 55269 116122) | Zergonipal to Ashlands Region (alternative 2) ([zergonipal_to_region_2.awpoint](zergonipal_to_region_2.awpoint)) | 17 | drawn |  |
| `r062` | Zergonipal (cell 6,16, global 55876 131268) | Ashlands Region (cell 6,13, global 51807 109018) | Zergonipal to Ashlands Region (alternative 3) ([zergonipal_to_region_3.awpoint](zergonipal_to_region_3.awpoint)) | 29 | drawn |  |
| `r047` | Zergonipal (cell 6,15, global 51086 129927) | Rotheran (cell 6,19, global 53533 156472) | Zergonipal to Rotheran ([zergonipal_to_rotheran.awpoint](zergonipal_to_rotheran.awpoint)) | 34 | drawn |  |
