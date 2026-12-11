# What the debug features cost

_Last updated with AmiWind v0.0.73 (11 December 2026)._

The debug features cost nothing while they are off (the default): no per-frame work beyond what the game already does,
no memory held. This page keeps, for each feature, what it costs when off and when on, measured, with the build and the
commit that were measured, so a later change is compared with the line before it. A row is added by the change that
adds or changes the feature; a cost that is not measured yet says so.

| Feature | Command | Cost when off | Cost when on | How measured | Build | Commit |
|---|---|---|---|---|---|---|
| The screen report ([schema aw-screen 1](../DEBUG_SCREEN_REPORT.md)) | `dbg screen`, `dbg screen push on` | One pointer test a frame (the frame loop's after-screen call, NULL); one recorder pointer test per drawn box, button and text line (the small letters' two routines among them); no memory held | Push on with nothing changing: 1.1 to 23.5 us a frame (4.3 us in play, 1.1 in the conversation, 1.8 in the inventory in one session; 7.0 in play and 23.5 in the conversation in a second, with the emulated machine at about three quarters of its speed; the emulated frame is 66 to 80 ms). One report after its frame (`cost_us`): 0.27 to 1.5 ms for the view alone (once 4.4 ms), 0.8 to 2.3 ms with a notice, 2.9 to 3.8 ms for a message box, 2.0 to 6.7 ms for the inventory, 2.5 to 10.9 ms for the conversation, and 24.9 to 30.5 ms for three conversation reports (the first of each session among them). Apart (`dbg screen status`): putting a report together takes 1.2 to 2.3 ms, 4.3 to 5.5 ms for some conversation reports and 22.1 ms for the first one; printing its lines takes 0.3 ms (3 lines) to 8.3 ms (41 lines). The long first conversation report lies in putting it together, not in printing it; why is not measured yet. About 220 KB of free memory for the one frame, given back | `dbg screen status` (push's per-frame cost; each report's time put together and printed) and each report's `cost_us`, in the game at 32 MB Fast in Seyda Neen (play with the debug HUD, Fargoth's conversation, the census's last message box, the inventory), two sessions | v0.0.73-dev2 image; the engine of the screen report's first slice, then of the slice merged with the v0.0.73-dev3 line | cff0aca45, 295ef997a |
