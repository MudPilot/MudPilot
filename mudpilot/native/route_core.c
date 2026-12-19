/* MudPilot route search core (12-18, Dan: "route planning in C for the long term" — most players run MudPilot on VMs
 * and cheap mini PCs).
 *
 * The same cheapest-path search as WorldDB._route in worlddb.py, step for step: the same costs added in the same order,
 * the same tie-break (cost, then room map, then room number), the same "plain exit" checks. Everything that's a game
 * rule — can_use for doors / text / items / gates, exit costs, danger, room spells, item teleports and random drops —
 * stays in Python and is asked through callbacks, only for the exits and rooms the search actually reaches (just as
 * the Python search asks). worlddb.py's own search stays as the fallback and the referee: tests run both and the
 * routes must match exactly.
 *
 * Loaded with ctypes (no Python headers, no per-Python-version build). Built by build_native.py. */
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif

#define RC_VERSION 3

typedef int32_t (*can_use_fn)(int32_t exit_i);                    /* 0 = no, else yes (cost it with cost_fn) */
typedef double (*cost_fn)(int32_t exit_i, int32_t cur);           /* _exit_cost(ex, cur, have) */
typedef int32_t (*room_fn)(int32_t node);                         /* danger(room): 1 = keep out */
typedef int32_t (*rs_fn)(int32_t exit_i);                         /* a plain exit into a room with a spell: the room's
                                                                     bits sea|HP wall|bounced, as _use_fn's ok(ex)
                                                                     works them out (and keeps them) for that exit */
typedef double (*hurt_fn)(int32_t room);                          /* hurt_cost(room, have) */
typedef int32_t (*extra_fn)(int32_t cur, double cost);            /* item teleports / random drops: fills buffers */

typedef struct {
    double cost;
    int32_t node;
} Entry;

typedef struct {
    Entry *a;
    int32_t n, cap;
    const int32_t *rmap, *rnum;
} Heap;

/* Python's heapq on (cost, (map, num)) tuples: cost first, then the room key */
static int less(const Heap *h, Entry x, Entry y) {
    if (x.cost < y.cost) return 1;
    if (x.cost > y.cost) return 0;
    if (h->rmap[x.node] != h->rmap[y.node]) return h->rmap[x.node] < h->rmap[y.node];
    return h->rnum[x.node] < h->rnum[y.node];
}

static int push(Heap *h, double cost, int32_t node) {
    if (h->n == h->cap) {
        int32_t nc = h->cap ? h->cap * 2 : 1024;
        Entry *na = (Entry *)realloc(h->a, sizeof(Entry) * (size_t)nc);
        if (!na) return 0;
        h->a = na;
        h->cap = nc;
    }
    int32_t i = h->n++;
    Entry e = {cost, node};
    while (i > 0) {
        int32_t p = (i - 1) / 2;
        if (!less(h, e, h->a[p])) break;
        h->a[i] = h->a[p];
        i = p;
    }
    h->a[i] = e;
    return 1;
}

static Entry pop(Heap *h) {
    Entry top = h->a[0];
    Entry last = h->a[--h->n];
    int32_t i = 0;
    for (;;) {
        int32_t l = 2 * i + 1, r = l + 1, m = i;
        Entry best = last;
        if (l < h->n && less(h, h->a[l], best)) { m = l; best = h->a[l]; }
        if (r < h->n && less(h, h->a[r], best)) { m = r; }
        if (m == i) break;
        h->a[i] = h->a[m];
        i = m;
    }
    if (h->n > 0) h->a[i] = last;
    return top;
}

EXPORT int32_t rc_version(void) { return RC_VERSION; }

/*
 * Graph (built once per map, read-only): n nodes (rooms, then rooms that exits lead to but the map doesn't have —
 * those have no exits and fail every plain check), each node's exits off[i]..off[i+1]-1 in the map's own order;
 * to[e] the node an exit leads to, plain[e] 1 for a plain 'normal' exit (no type text, actions or req), chance[e] 1 for
 * a chance exit, real[i] 1 for a room the map has.
 *
 * One search: goal/avoid/rs/extra flags per node, plain_block[e] (shut / refused door) and failed[e] (failed edge)
 * per exit, danger_on. rsx / hc / hc_set: room-spell answers and hurt costs, kept by the caller for as long as
 * Python keeps its own (one route() call) — -1 / unset = not asked yet. Returns 1 found (path_out[0..*path_len-1] = exit ids from start to goal, extras as
 * -(k+1) for extra_ref[k]), 0 = searched everything it could reach (reached_out[i] = 1 for rooms it reached),
 * touched_out[i] = 1 for those and every room one of their exits leads to), 2 = cut short by max_nodes,
 * -1 = out of memory, -2 = too long a path for path_out.
 */
EXPORT int32_t rc_search(int32_t n, const int32_t *rmap, const int32_t *rnum, const int32_t *off, const int32_t *to,
                         const uint8_t *plain, const uint8_t *chance, const uint8_t *real,
                         int32_t start, const uint8_t *goal, const uint8_t *avoid, const uint8_t *rs,
                         const uint8_t *extra, const uint8_t *plain_block, const uint8_t *failed, int32_t danger_on,
                         int32_t max_nodes,
                         can_use_fn can_use, cost_fn exit_cost, room_fn danger, rs_fn rs_check, hurt_fn hurt,
                         extra_fn extras, int32_t *ext_to, double *ext_cost, int32_t *ext_ref,
                         int32_t *path_out, int32_t path_cap, int32_t *path_len, uint8_t *reached_out,
                         uint8_t *touched_out, int8_t *rsx, double *hc, uint8_t *hc_set) {
    const double INF = 1e18;
    double *best = (double *)malloc(sizeof(double) * (size_t)n);
    int32_t *prev_node = (int32_t *)malloc(sizeof(int32_t) * (size_t)n);
    int32_t *prev_ref = (int32_t *)malloc(sizeof(int32_t) * (size_t)n);
    int8_t *dz = (int8_t *)malloc((size_t)n);       /* danger answer per room this search: -1 not asked */
    Heap h = {0, 0, 0, rmap, rnum};
    int32_t rc = 0, i;
    if (!best || !prev_node || !prev_ref || !dz) { rc = -1; goto done; }
    for (i = 0; i < n; i++) { best[i] = INF; prev_node[i] = -1; prev_ref[i] = 0; dz[i] = -1; }
    best[start] = 0.0;
    if (!push(&h, 0.0, start)) { rc = -1; goto done; }
    int32_t count = 0;
    while (h.n > 0 && count < max_nodes) {
        Entry top = pop(&h);
        double cost = top.cost;
        int32_t cur = top.node;
        if (cost > best[cur]) continue;
        count++;
        if (goal[cur]) {
            int32_t len = 0, node = cur;
            while (prev_node[node] >= 0) { len++; node = prev_node[node]; }
            if (len > path_cap) { rc = -2; goto done; }
            *path_len = len;
            node = cur;
            for (int32_t k = len - 1; k >= 0; k--) { path_out[k] = prev_ref[node]; node = prev_node[node]; }
            rc = 1;
            goto done;
        }
        if (!real[cur]) continue;                  /* (a room the map doesn't have: rooms_get(cur) is None) */
        double lo = cost + 1;
        for (int32_t e = off[cur]; e < off[cur + 1]; e++) {
            int32_t t = to[e];
            if (best[t] <= lo) continue;
            int32_t u;
            if (!plain[e]) {
                u = can_use(e) ? 2 : 0;
            } else {
                /* WorldDB._use_fn's ok() for a plain exit, in its order */
                u = 1;
                if (!real[t]) u = 0;
                else {
                    int in_goal = goal[t];
                    if (avoid[t] && !in_goal) u = 0;
                    else if (danger_on && !in_goal) {
                        if (dz[t] < 0) dz[t] = danger(t) ? 1 : 0;
                        if (dz[t]) u = 0;
                    }
                    if (u && plain_block[e]) u = 0;
                    if (u && rs[t]) {                        /* a room with a spell (ok's rsx: kept per Go to) */
                        if (rsx[t] < 0) rsx[t] = (int8_t)rs_check(e);
                        if (((rsx[t] & 1) && !in_goal) || (rsx[t] & 2) || (rsx[t] & 4)) u = 0;
                    }
                }
            }
            if (!u) continue;
            if (failed[e]) continue;
            double c2;
            if (u == 1 && !chance[e]) c2 = cost + 1;
            else c2 = cost + exit_cost(e, cur);
            if (rs[t]) {
                if (!hc_set[t]) { hc[t] = hurt(t); hc_set[t] = 1; }
                c2 += hc[t];
            }
            if (c2 < best[t]) {
                best[t] = c2;
                prev_node[t] = cur;
                prev_ref[t] = e;
                if (!push(&h, c2, t)) { rc = -1; goto done; }
            }
        }
        if (extra[cur]) {
            int32_t k = extras(cur, cost);
            for (int32_t j = 0; j < k; j++) {
                int32_t t = ext_to[j];
                double c2 = ext_cost[j];
                if (c2 < best[t]) {
                    best[t] = c2;
                    prev_node[t] = cur;
                    prev_ref[t] = -(ext_ref[j] + 1);
                    if (!push(&h, c2, t)) { rc = -1; goto done; }
                }
            }
        }
    }
    if (h.n == 0) {
        /* every room it could reach — and (WorldDB._fail_note) every room one of their map exits leads to */
        rc = 0;
        for (i = 0; i < n; i++) reached_out[i] = best[i] < INF;
        for (i = 0; i < n; i++) {
            if (!reached_out[i]) continue;
            touched_out[i] = 1;
            if (real[i])
                for (int32_t e = off[i]; e < off[i + 1]; e++) touched_out[to[e]] = 1;
        }
    } else {
        rc = 2;
    }
done:
    free(best); free(prev_node); free(prev_ref); free(dz); free(h.a);
    return rc;
}
