# Vivec route atlas for the AmiWind Toolkit

_Last updated with AmiWind v0.0.77-dev4 (27 December 2026)._

The atlas helps a route author point to the correct deck, entrance or path-grid node. It works as a separate offline page or inside the Toolkit Map. It changes no runtime code or game data.

## Build from your own data

Use the same Python environment as the terrain and scenery tools, with NumPy and PyFFI installed. From the repository root, set the paths to your own game data and an existing game-map folder containing index.json.

```bash
DATA="/path/to/Data Files"
MAP="/path/to/game-map"
python3 tools/vivec_map.py --data-files "$DATA" --game-map "$MAP" --html "$HOME/AmiWind-Vivec.html"
python3 tools/toolkit_serve.py --game-map "$MAP" --port 8123
```

Open [Map](http://127.0.0.1:8123/amiwind-toolkit/map.html) and click **Vivec**. An existing Toolkit server can keep running. Reload the page after patching. The embedded view needs the same origin as the Toolkit. On a machine without a server, open the generated HTML directly in a recent Firefox or Chromium with DecompressionStream support.

Either output flag works on its own. For a standalone page, the default is every game master present in Data Files. Use `--masters Morrowind.esm` for base only. The Toolkit option follows the map's master list, verifies the master and archive hashes and writes a private vivec.json in the map's versioned folder. It leaves the island map index intact. Regenerate after changing maps, loose meshes or the atlas generator. Loose mesh differences are outside the hash check.

**Keep both outputs private and out of git.** The HTML embeds the derived atlas, grid and lookup data. The patch ships only source, tests and documentation.

## Find the right level

- Click a district label or use the district menu. Pan by dragging and zoom at the cursor with the wheel. Global X increases east and Y increases north. Cells use floor division by 8192, including negative Y.
- Search by door reference, destination, NPC, class, or space-separated global coordinates. An interior result shows the exterior entrance and a chain of door refs with the fewest room transitions. Equal-length entrances can both appear. These links ignore locks, direction within a room, quest state and travel services. The atlas has no interior floor plans.
- Under **Find a bridge**, choose **Redoran – Arena · north**. At the same XY the lower and upper surface estimates are roughly Z 801 and 2048. The two Z buttons change both the inspection and the visible layer. **Copy location** includes the reference and coordinates.
- Use the height filter or the custom slice to separate overlapping structures. In the overview, canal and waist surfaces take precedence over roofs. A click on sampled geometry lists other heights there. A click directly on a marker selects the marker. Turn the grid or markers off to inspect beneath them.
- NPCs are exterior placements at the start of the game. A door's position can be well above the floor. Use **Set FIND** for the destination. Select a nearby grid node on the intended side of the door for the approach.

## Send a route to the coder

1. Select a white grid point and **Add point**. Select another point and **Trace grid** to append the shortest chain of directed editor links by 3D length. A missing link, including a gap between cells, stops the trace. The tool never guesses a connection. **Add point** or Shift-click can draw manual straight legs that still need checking.
2. Try **Trace Alvela → upper back door** for an example. It replaces the draft with a reversible copy of the grid path between the nodes nearest Alvela and the upper back door. It starts on the Ministry exterior. It does not cover levitation to the Ministry. The target is the door named by the main quest macro in this snapshot.
3. Use **Copy route** or download the .awpoint. The draft writes FOLLOWGROUND on, the only value the game's waypoint reader takes (tools/awpoint.py, the engine's twin), with each point's global XYZ on the level chosen in the atlas and a comment naming that level: the path grid node, the sampled surface's record and reference, or the land. In play the walker treats Z as a hint and follows the surface it moves on, so check the recorded floor at stacked crossings: an arrival at the right XY can be on the wrong level. The Map keeps the chosen Z of a vivec_draft file as the points' own for Validate, whether it comes by **Send to Map** or is loaded later. The page uses the existing map-core.js writer. Imported routes are editable copies. Export assigns a new draft name and title. Save before closing the offline page.
4. **Send to Map** adds a separate path to the parent editor and leaves the previous path intact. On first opening, a selected path touching the atlas is copied in. The dialog retains its draft when closed and reopened within the same map. To import later edits use **Load** with an exported .awpoint.
5. Run **Validate** with a configured CHIM build, then test the walk in play. Validate takes up to 64 points. The island editor's old convex-outline crossing hints can still report a canton as a blocker. Inspect any warning against the actual hull before changing the route.

## Model and checks

The generator uses the existing scenery reader, placement transforms and master parser. It samples upward faces of selected Vivec structures every 16 global units, keeps stacked hits, and uses the source AW_WALKABLE_Z slope threshold. Terrain is a coarser 128-unit estimate. A surface can be a parapet or roof, have inadequate clearance, or differ from collision geometry. The dots and white lines are original PGRD nodes and links. Neither source certifies a walk. PGRD IDs are shown as cell X,Y followed by the zero-based point number. District centres and bridge XY bookmarks target the base game's layout. The lookup uses English names.

The optional file is generated independently of the island build cache. No server endpoint or engine change is required.

### Check the samples against a build's standing hull

`--chim-world RUN` (a build run folder, or its chim-world) checks every sampled surface against that build's standing hull: the collision the engine traces the player's box through, read as tools/walk_route.py reads it, one frame at a time, on `--jobs` processes (about a minute and a half for Vivec on four cores). The box is set with its feet one step (34 units) above the sample and dropped two steps. A sample is **held** when the box comes to rest on a walkable surface within a step of it; otherwise it is **no room** (the box starts inside a hull: a wall, a railing or a roof too near), **steep**, **no floor** (no hull surface within a step) or **outside** (no frame holds its cell). The atlas paints a sample the hull does not hold dark red and never offers it as a deck: it is left out of the levels, the bridge menu and Shift-click; a click on it says it is not walkable on that build, with its reason and reference, and adds no point. A held surface shows the hull's Z beside the sampled one, and its route comment names both. The page's source line gives the held count. A box centred within its own half-width (about 29 units) of a wall is not held, so the edges of decks and walkways show a dark red rim; that is the hull's verdict for a box at that exact place, not a missing deck.

```bash
python3 -m unittest discover -s tests -p 'test_vivec_map.py'
python3 -m unittest discover -s tests -p 'test_toolkit_map.py'
python3 -m unittest discover -s tests -p 'test_map_paths.py'
```

For a private smoke test, check both decks at the Redoran–Arena north crossing. Search for Library of Vivec and check the two Hall of Wisdom entrances. Open the Ministry example, download and reopen it, then send it to Map. With the original English base master, expect 12 points ending at 30518 -99427 3520 and FIND door ref 117273. Check that the editor still shows those values after its terrain finishes loading. Check the downloaded file as the game reads it with `python3 tools/awpoint.py check FILE`; tests/test_vivec_map.py exports the example from a made-up atlas through the page's own code and reads it the same way.

## Try a changed route without rebuilding

From the repository root, run `python3 tools/waypoint_presets.py try FILE --out vivec.session`. It reads the file as the game reads it (tools/awpoint.py) and writes a harness session that carries the file into the session's remote folder and walks it once. Run the session with tools/engine_smoke.py against a compatible finished image and a suitable start (`--start`, `--place`). Confirm the logged file hash and the floor the walk recorded. Regenerate the session each time the file changes. No new image is needed to try a route.
