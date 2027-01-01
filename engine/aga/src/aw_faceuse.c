/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg rcount 5 (aw_rcount 5): where the faces sent to be drawn end (PRISON-SHIP-RENDER-COST-56). Quake's own counts
 * (the rcount line's q field) say how many faces were sent, how many reached the edge list and how many were drawn, not
 * what became of the others. Once a second the faces of ONE view are followed to their end and printed, per model:
 *   off      no edge is left after the clipping: the face is not put on the surface list
 *   line     all the edges left lie between two lines of the picture: no edge record, and not on the list either
 *   column   edge records, but on each of its lines it begins and ends between the same two columns
 *   hidden   covers at least one place of the picture (a column of a line), and another face is in front at each of
 *            them; the second number: in front at all of them was a face of the same model
 *   seen     in front at one place at least
 * Each face sent counts once, so the five add up to the faces sent. A face that is seen for a part is "seen".
 *
 * How: in a counted view the function that makes a row's spans is called through count_row below. It lets the row be
 * made as always, reads from the new spans which face is in front at each column, then walks the row's edges once more
 * in the order and with the rules of AW_GenerateMeshSpans: all edges of a column are taken before the stretch to the
 * next column counts. Nothing is kept from one row to the next but the surfaces' own two spare words, so the drawing
 * of the list in the middle of a view (a full span list) changes nothing here. The picture and the edge list stay as
 * they are. "check" is the number of faces for which the spans and the walk disagree, and of those on the list without
 * an edge record; it must be 0.
 *
 * What the numbers hold: a model's own off, line, column, hidden and seen stop at 65,535; its "sent" and the view's
 * totals do not. Places, looks and a model's lead in "behind" are ints, whole for up to 26,214 faces on the list, each of
 * 320 x 256 places; the shipped list holds 12,288 (r_maxsurfs, which can be set higher).
 *
 * No timer runs while aw_rcount is 5 and the rcount line is not printed: a counted view takes longer than the others,
 * so its time would say nothing. Counts and times of the same still view: aw_rcount 1, then 5.
 */
#include "quakedef.h"
#include "r_local.h"
#include "aw_faceuse.h"

#define MODELS 127      /* the models of one view that have a row of their own; further ones share the last */
#define PRINTED 24      /* rows printed: the models with the most faces not seen */

/* surf_t.pad[0]: what is known of the face; the column it began at in this row; its model's row below */
enum { LINE = 1, COLUMN = 2, SEEN = 4, OTHER = 8, SPAN = 16 };
#define BEGAN 8
#define BEGAN_MASK 0xfff
#define ROW 20
/* surf_t.pad[1]: AW_GenerateMeshSpans' spanstate, kept here because that one is 0 again once the row is made */

typedef struct {
    entity_t *ent;      /* NULL: the last row, once it is shared */
    int places;         /* places of the picture its faces cover, one for each face there */
    int shown;          /* of them, those it is seen at */
    int own;            /* of them, those lost to another face of the same model */
    int lead;           /* of the others, those lost to the model in front[] less those lost to all the rest */
    unsigned short off, line, column, hidden, hidden_own, seen;
} faceuse_t;

/* one face more, for the view and for its model, whose own number stops at the highest it can hold */
#define COUNT(u, what) do { all.what++; if ((u)->what != 0xffff) (u)->what++; } while (0)

extern edge_t edge_head, edge_tail;
extern espan_t *span_p;
extern int current_iv;

int aw_faceuse;
static faceuse_t use[MODELS];
static int sent[MODELS];            /* the row's faces, all of them */
static byte front[MODELS];          /* the row of the model most of its other places are lost to, while it has a lead */
static struct { int off, line, column, hidden, hidden_own, seen; } all;
static int used, shared, latest, started, steps, looks, odd, records, over, over_edges;
static int counted;                 /* a view waits for its report; below 0: one that was not counted */
static aw_row_t draw_row;

/* The model's row. The passes of one model follow each other, so the last one asked for is tried first. */
static int row_of(entity_t *ent)
{
    int i;

    if (latest < used && use[latest].ent == ent)
        return latest;
    for (i = 0; i < used; i++)
        if (use[i].ent == ent)
            return latest = i;
    if (used < MODELS) {
        use[used].ent = ent;
        return latest = used++;
    }
    shared = 1;
    use[MODELS - 1].ent = NULL;
    return MODELS - 1;
}

void AW_FaceUseOff(int on_view)
{
    int row = row_of(currententity);
    faceuse_t *u = &use[row];

    sent[row]++;
    if (on_view)
        COUNT(u, line);
    else
        COUNT(u, off);
}

/* All faces are on the list: each gets its model's row, and the mark LINE if an edge record names it (an edge taken
 * from the edge cache names both faces beside it). */
static void start_view(void)
{
    surf_t *s;
    edge_t *e;
    int i;

    for (s = &surfaces[2]; s < surface_p; s++) {
        s->pad[0] = row_of(s->entity) << ROW;
        s->pad[1] = 0;
    }
    for (e = r_edges; e < edge_p; e++)
        for (i = 0; i < 2; i++)
            if (e->surfs[i] > 1)
                surfaces[e->surfs[i]].pad[0] |= LINE;
    started = 1;
}

/* Face N covers the columns from where it began up to TO (not with it) in this row; NEAREST: who is in front at each. */
static void covers(surf_t *s, int n, int to, const unsigned short *nearest)
{
    int x = (s->pad[0] >> BEGAN) & BEGAN_MASK, row = s->pad[0] >> ROW, by;
    faceuse_t *u = &use[row];

    if (to <= x)
        return;
    s->pad[0] |= COLUMN;
    u->places += to - x;
    for (; x < to; x++) {
        by = nearest[x];
        if (by == n) {
            s->pad[0] |= SEEN;
            u->shown++;
        } else if (by > 1 && surfaces[by].entity == s->entity)
            u->own++;
        else {
            s->pad[0] |= OTHER;
            if (by < 2)
                continue;
            by = surfaces[by].pad[0] >> ROW;
            if (!u->lead)
                front[row] = by;
            if (front[row] == by)
                u->lead++;
            else
                u->lead--;
        }
    }
}

static void end_view(void)
{
    surf_t *s;
    faceuse_t *u;
    int f;

    for (s = &surfaces[2]; s < surface_p; s++) {
        f = s->pad[0];
        u = &use[f >> ROW];
        sent[f >> ROW]++;
        if (!(f & LINE))
            COUNT(u, line);
        else if (!(f & COLUMN))
            COUNT(u, column);
        else if (!(f & SEEN)) {
            COUNT(u, hidden);
            if (!(f & OTHER))
                COUNT(u, hidden_own);
        } else
            COUNT(u, seen);
        if (!(f & SEEN) != !(f & SPAN) || !(f & LINE))
            odd++;
    }
    records = edge_p - r_edges;
    over = r_outofsurfaces;
    over_edges = r_outofedges;
    aw_faceuse = 0;
    counted = 1;
}

static void count_row(void)
{
    unsigned short nearest[MAXWIDTH];
    espan_t *from = span_p, *span;
    edge_t *e;
    surf_t *s;
    const int left = r_refdef.vrect.x, right = r_refdef.vrectright;
    int i, n, x, at = left, open = 0;

    if (!started)
        start_view();
    draw_row();

    for (x = left; x < right; x++)
        nearest[x] = 1;
    for (e = edge_head.next; e != &edge_tail; e = e->next)
        for (i = 0; i < 2; i++) {
            n = e->surfs[i];
            if (n < 2)
                continue;
            s = &surfaces[n];
            /* its spans of this row are the first of its list: those made since the row began */
            for (span = s->spans; span && span >= from && span < span_p; span = span->pnext) {
                s->pad[0] |= SPAN;
                for (x = span->u; x < span->u + span->count; x++)
                    nearest[x] = n;
            }
        }

    for (e = edge_head.next; e != &edge_tail; e = e->next) {
        x = e->u >> 20;
        if (x >= right)
            break;
        if (x > at) {
            steps++;
            looks += open;
            at = x;
        } else
            x = at;
        n = e->surfs[0];
        if (n > 1) {
            s = &surfaces[n];
            if (--s->pad[1] == 0) {
                covers(s, n, x, nearest);
                open--;
            }
        }
        n = e->surfs[1];
        if (n > 1) {
            s = &surfaces[n];
            if (++s->pad[1] == 1) {
                s->pad[0] = (s->pad[0] & ~(BEGAN_MASK << BEGAN)) | (x << BEGAN);
                open++;
            }
        }
    }
    steps++;
    looks += open;
    for (e = edge_head.next; e != &edge_tail; e = e->next) {     /* those that go on to the right side */
        n = e->surfs[1];
        if (n > 1 && surfaces[n].pad[1] > 0) {
            covers(&surfaces[n], n, right, nearest);
            surfaces[n].pad[1] = 0;
        }
    }
    if (current_iv == r_refdef.vrectbottom - 1)
        end_view();
}

aw_row_t AW_FaceUseBegin(aw_row_t draw)
{
    /* each face on a full list covering the whole picture is the most that the places and the vote add up */
    if ((float)(surf_max - surfaces) * r_refdef.vrect.width * r_refdef.vrect.height >= 2147483648.0f) {
        aw_faceuse = 0;
        counted = -1;
        return draw;
    }
    memset(use, 0, sizeof use);
    memset(sent, 0, sizeof sent);
    memset(&all, 0, sizeof all);
    used = shared = latest = started = steps = looks = odd = 0;
    draw_row = draw;
    return count_row;
}

/* from the two numbers that do not stop: a list that AW_FaceUseBegin takes holds fewer faces than SEEN can */
static int unseen(int i)
{
    return sent[i] - use[i].seen;
}

static const char *name_of(const faceuse_t *u)
{
    return !u->ent ? "other-models" : u->ent->model ? u->ent->model->name : "no-model";
}

static void report(void)
{
    byte done[MODELS];
    faceuse_t *u;
    int i, n, best, blank = 0, blank_faces = 0, places = 0, shown = 0, own = 0;

    memset(done, 0, sizeof done);
    for (i = 0; i < used; i++) {
        u = &use[i];
        places += u->places;
        shown += u->shown;
        own += u->own;
        if (!u->seen) {
            blank++;
            blank_faces += sent[i];
        }
    }
    Con_Printf("rface all sent %d off %d line %d column %d hidden %d/%d seen %d | places %d shown %d own %d |"
        " records %d steps %d looks %d | models %d%s blank %d/%d | over %d/%d check %d\n",
        all.off + all.line + all.column + all.hidden + all.seen, all.off, all.line, all.column, all.hidden,
        all.hidden_own, all.seen, places, shown, own, records, steps, looks, used, shared ? "+" : "", blank, blank_faces, over, over_edges, odd);
    for (n = 0; n < PRINTED; n++) {
        best = -1;
        for (i = 0; i < used; i++)
            if (!done[i] && unseen(i) && (best < 0 || unseen(i) > unseen(best)))
                best = i;
        if (best < 0)
            break;
        done[best] = 1;
        u = &use[best];
        Con_Printf("rface %s at %d %d %d sent %d off %d line %d column %d hidden %d/%d seen %d |"
            " places %d shown %d own %d behind %s\n", name_of(u),
            u->ent ? (int)u->ent->origin[0] : 0, u->ent ? (int)u->ent->origin[1] : 0,
            u->ent ? (int)u->ent->origin[2] : 0, sent[best], u->off, u->line, u->column,
            u->hidden, u->hidden_own, u->seen, u->places, u->shown, u->own,
            u->lead ? name_of(&use[front[best]]) : "none");
    }
}

/* Once a host frame, after the view: prints the view counted last and, a second after the one before, asks for the
 * next one. */
void AW_FaceUseFrame(int on, double now)
{
    static double next;

    if (!on) {
        aw_faceuse = counted = 0;
        next = 0;
        return;
    }
    if (counted > 0)
        report();
    else if (counted)
        Con_Printf("rface not counted: a surface list of %d is too long for this picture's numbers\n", (int)(surf_max - surfaces));
    counted = 0;
    if (now >= next) {
        aw_faceuse = 1;
        next = now + 1;
    }
}
