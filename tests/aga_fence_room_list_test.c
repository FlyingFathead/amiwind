/* SPDX-License-Identifier: GPL-2.0-or-later
 * The see-through list's length (FENCE-LIST-FULL-ROOM-FACES-SOLID-72). Up to v0.0.72-dev6, engine/aga/src/d_fence.c
 * listed 384 see-through faces a frame everywhere. A busy CHIM room's faces past them were drawn solid on the edge
 * list, with their holes in palette colour 255, which is black: the last waterfall sheet of the Foreign Quarter
 * Canalworks (vqi006, 2,642 see-through faces) was such a black panel.
 *
 * What the list does now:
 *   - in a room, it grows on demand up to AW_FENCE_ROOM_FACES;
 *   - outdoors, it keeps 384;
 *   - a growth the memory cannot give keeps the 384 (the faces past them are drawn solid, as before), is said once,
 *     and is not tried again until the next room;
 *   - the room's end (chim_room.c ChimRoom_End calls the hook D_FenceInit sets) releases the list.
 *
 * The real R_FenceAdd, D_DrawFences and D_FenceInit run here, and so does the hook. The face fixture is
 * aga_fence_placed_test.c's. The faces "behind" stand 480 units behind the eye: they are listed, but none of them is
 * on screen. The one face "ahead" stands 20 units in front of the eye; it is listed last and must be drawn. malloc is
 * wrapped (-Wl,--wrap=malloc) to count the allocations and to refuse one.
 */
#define main fence_placed_main
#include "aga_fence_placed_test.c"
#undef main

#define FIRST_FACES	384		/* d_fence.c AW_FENCE_FACES */
#define ROOM_FACES	6144		/* d_fence.c AW_FENCE_ROOM_FACES */

void *__real_malloc (size_t n);
void *__wrap_malloc (size_t n);
static int	refuse_malloc, mallocs;
void *__wrap_malloc (size_t n)
{
	mallocs++;
	return refuse_malloc ? NULL : __real_malloc (n);
}

/* what D_FenceInit sets: r_bsp.c, r_main.c and chim/chim_room.c hold these */
int	(*r_fence_add) (msurface_t *surf, entity_t *ent);
void	(*r_fence_begin) (void), (*r_fence_draw) (void);
void	(*chim_room_end_hook) (void);
void Cvar_RegisterVariable (cvar_t *variable) { (void)variable; }
void	D_FenceInit (void);
void	D_FenceRelease (void);

/* COUNT faces of ENT offered to the list in one frame: how many it took */
static int Listed (face_model_t *f, entity_t *ent, int count)
{
	int	i, taken = 0;

	for (i=0 ; i<count ; i++)
		taken += R_FenceAdd (&f->surf, ent);
	return taken;
}

/* one frame: BEHIND faces of the placement behind the eye, then the placement ahead; *TAKEN the faces listed. The
 * pass is drawn, and the result is the pixels written of the face ahead. */
static int LastDrawn (face_model_t *f, entity_t *behind, entity_t *ahead, int fillers, int *taken)
{
	int	i, n = 0;

	memset (view, 0, sizeof (view));
	memset (zbuf, 0, sizeof (zbuf));
	VectorCopy (base_vpn, vpn);
	VectorCopy (base_vright, vright);
	VectorCopy (base_vup, vup);
	VectorCopy (base_modelorg, modelorg);
	currententity = &cl_entities[0];
	*taken = Listed (f, behind, fillers);
	*taken += R_FenceAdd (&f->surf, ahead);
	D_DrawFences ();
	for (i=0 ; i<VIEW_W * VIEW_H ; i++)
		n += view[i] == TEXEL;
	assert (currententity == &cl_entities[0]);
	return n;
}

int main (void)
{
	static face_model_t	face;
	entity_t	*ahead = &cl_entities[7], *behind = &cl_entities[8];
	int		taken, before, lines;

	/* the view, the eye and the pass's state (and that fixture's own checks) */
	assert (fence_placed_main () == 0);
	FaceModel (&face, 0);
	ahead->model = behind->model = &face.model;
	ahead->origin[0] = 500;		/* 20 units ahead of the eye at x 480 */
	behind->origin[0] = 0;		/* its face 480 units behind the eye */
	aw_seethrough_placed.value = 2;	/* the default */
	D_FenceInit ();
	assert (r_fence_add == R_FenceAdd && chim_room_end_hook == D_FenceRelease);

	/* 1. In a room, 599 faces, then the 600th ahead: all are listed and the last is drawn where it stands.
	 * Before the fix, the 385th face on was refused, and the face ahead was drawn solid on the edge list. */
	room_loaded = 1;
	before = mallocs;
	assert (LastDrawn (&face, behind, ahead, 599, &taken) > 100);
	assert (taken == 600);
	assert (mallocs - before == 1);			/* 384 -> 768 */
	/* the next frame of the same room: the list is kept, nothing allocated */
	before = mallocs;
	assert (LastDrawn (&face, behind, ahead, 599, &taken) > 100 && taken == 600);
	assert (mallocs == before);

	/* 2. The most: AW_FENCE_ROOM_FACES. Past it a face is refused (drawn solid, as before), nothing said. */
	before = mallocs;
	lines = con_lines;
	assert (Listed (&face, behind, ROOM_FACES + 10) == ROOM_FACES);
	assert (mallocs - before == 3);			/* 768 -> 1536 -> 3072 -> 6144 */
	assert (con_lines == lines);
	D_DrawFences ();

	/* 3. The room goes (ChimRoom_End calls the hook). Outdoors: 384 a frame, as before. Outdoors the placed models'
	 * listed faces are drawn from the world origin (FENCE-PLACED-ORIGIN-68): a longer list would change the look. */
	chim_room_end_hook ();
	room_loaded = 0;
	before = mallocs;
	assert (Listed (&face, behind, 600) == FIRST_FACES);
	assert (mallocs == before);
	D_DrawFences ();

	/* 4. A room where the memory is not there. The 384 stay and are drawn; the rest are refused (drawn solid, as
	 * before). The refusal is said once and tried once. */
	room_loaded = 1;
	refuse_malloc = 1;
	before = mallocs;
	lines = con_lines;
	assert (Listed (&face, behind, 600) == FIRST_FACES);
	assert (mallocs - before == 1 && con_lines - lines == 1);
	assert (strstr (con_last, "no memory for a list of 768") != NULL);
	D_DrawFences ();
	/* the next frames of that room: no more tries and no more lines; the 384 are still listed and drawn */
	before = mallocs;
	assert (LastDrawn (&face, behind, ahead, FIRST_FACES - 1, &taken) > 100 && taken == FIRST_FACES);
	assert (Listed (&face, behind, 600) == FIRST_FACES);
	assert (mallocs == before && con_lines - lines == 1);
	D_DrawFences ();

	/* 5. The next room tries again. */
	chim_room_end_hook ();
	refuse_malloc = 0;
	before = mallocs;
	assert (Listed (&face, behind, 600) == 600);
	assert (mallocs - before == 1);
	D_DrawFences ();
	chim_room_end_hook ();

	puts ("The see-through list grows in a room up to 6,144 faces and keeps 384 outdoors; a growth the memory cannot "
	      "give keeps the 384, is said once and tried again in the next room; the room's end releases the list.");
	return 0;
}
