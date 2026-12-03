"""
Torso Decompositions (ESA SpOC 3, GECCO 2024) with metaheuristics (Assignment 2, Problem 4).

Solution  x = [p1, ..., pn, t]: a permutation of the vertices and a threshold t.
  - every edge {u, v} points from the vertex that comes first in the permutation to the other one;
  - scanning left to right, the out-neighbours of every vertex are joined into a clique (fill-in);
  - torso = the last n - t vertices; width = largest out-degree inside the torso.
Two objectives: torso size n - t as LARGE as possible, width as SMALL as possible.
A set of at most 20 solutions approximates the Pareto front; quality = hypervolume.

Pipeline (see ../README.md):
  1. GRASP: many randomised min-degree elimination orderings (half of the time)
  2. simulated annealing on the permutation, started from the best GRASP ordering (other half)
  3. archive of the best width for every t, Pareto filter, best 20 points by hypervolume
"""
import argparse
import json
import math
import os
import random
import subprocess
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_URL = "https://raw.githubusercontent.com/esa/SpOC3/main/Challenge%201%20Torso%20Decompositions/data/{}.gr"
CAP = 501                     # ESA: if any vertex of the permutation has out-degree > 500, the width counts as 501
INSTANCES = {"easy": "small-graph", "medium": "medium-graph", "hard": "large-graph"}


# ----------------------------------------------------------------------------- graph

def download(url, path):
    """Python first; if its SSL certificates are missing (common with python.org on macOS),
    fall back to the system curl, which uses the certificates of the operating system."""
    print(f"downloading {os.path.basename(path)} from the ESA SpOC3 repository ...")
    try:
        urllib.request.urlretrieve(url, path)
        return
    except Exception as e:
        print(f"  Python could not download it ({type(e).__name__}), trying curl ...")
        if os.path.exists(path):
            os.remove(path)
    if subprocess.run(["curl", "-sSfL", "-o", path, url]).returncode != 0:
        if os.path.exists(path):
            os.remove(path)
        raise SystemExit(f"Download failed. Download it by hand into {os.path.dirname(path)}:\n  {url}")


def load_graph(name_or_path):
    path = name_or_path
    if name_or_path in INSTANCES:
        path = os.path.join(HERE, "data", f"{name_or_path}.gr")
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            download(DATA_URL.format(name_or_path), path)
    edges = []
    with open(path) as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2 and not line.startswith("#"):
                edges.append((int(parts[0]), int(parts[1])))
    n = 1 + max(max(e) for e in edges)
    adj = [set() for _ in range(n)]
    for u, v in edges:
        if u != v:
            adj[u].add(v)
            adj[v].add(u)
    return n, [sorted(a) for a in adj], len(edges)


# ----------------------------------------------------------------------------- evaluation

def out_degrees(n, adj, perm):
    """Out-degree of the vertex at every position, INCLUDING the fill-in edges.

    Fast version of the elimination game with bitsets (Python ints, bit q = position q).
    higher[p] = out-neighbours (as positions) of the vertex at position p. When this vertex is
    processed its out-neighbours must become a clique. Instead of adding every pair, the set is
    handed to its FIRST out-neighbour q: all other out-neighbours become out-neighbours of q, and
    when q is processed it passes them on in the same way. This is the classic symbolic
    elimination (elimination tree) and gives exactly the same fill as adding all pairs.
    """
    pos = [0] * n
    for i, v in enumerate(perm):
        pos[v] = i
    bits = [1 << i for i in range(n)]
    higher = [0] * n
    for v in range(n):
        p = pos[v]
        m = 0
        for w in adj[v]:
            q = pos[w]
            if q > p:
                m |= bits[q]
        higher[p] = m
    out = [0] * n
    for p in range(n):
        h = higher[p]
        if h:
            out[p] = h.bit_count()
            low = h & -h                                   # first out-neighbour (smallest position)
            higher[low.bit_length() - 1] |= h ^ low
    return out


def out_degrees_slow(n, adj, perm):
    """Literal definition (adds every missing pair), only used to check the fast version."""
    pos = {v: i for i, v in enumerate(perm)}
    nb = [set(a) for a in adj]
    out = [0] * n
    for p, u in enumerate(perm):
        succ = [w for w in nb[u] if pos[w] > p]
        out[p] = len(succ)
        for i in range(len(succ)):
            for j in range(i + 1, len(succ)):
                nb[succ[i]].add(succ[j])
                nb[succ[j]].add(succ[i])
    return out


def width_curve(out):
    """W[t] = width of the torso that starts at position t = max out-degree in out[t:]."""
    n = len(out)
    w = [0] * n
    best = 0
    for t in range(n - 1, -1, -1):
        best = max(best, out[t])
        w[t] = best
    return w


def score(out, curve):
    """Value minimised by the local search.
    Main part: sum over all t of the (capped) width. Minimising it = maximising the hypervolume of
    all points (t, W[t]) of one permutation (reference point (n, 501)), because HV = sum(501 - W[t]).
    Smoothing part: most moves do not change any suffix maximum (flat landscape), so a small term
    that punishes large out-degrees tells the search which plateau moves go in the right direction."""
    main = sum(min(w, CAP) for w in curve)
    smooth = sum(o * o for o in out) / (len(out) * max(1, curve[0]))
    return main + 0.5 * smooth


def evaluate(n, adj, perm):
    out = out_degrees(n, adj, perm)
    curve = width_curve(out)
    return score(out, curve), out, curve


# ----------------------------------------------------------------------------- Pareto archive + hypervolume

class Archive:
    """Best width found so far for every threshold t, and a permutation that reaches it."""

    def __init__(self, n):
        self.n = n
        self.best = [math.inf] * n
        self.perm_of = [None] * n

    def add(self, perm, curve):
        snapshot = None
        for t, w in enumerate(curve):
            if w < self.best[t]:
                if snapshot is None:
                    snapshot = list(perm)
                self.best[t] = w
                self.perm_of[t] = snapshot

    def front(self):
        """Non-dominated points (t, width): a larger t must buy a strictly smaller width."""
        pts, last = [], math.inf
        for t in range(self.n):
            w = self.best[t]
            if w < last and w < CAP:
                pts.append((t, w))
                last = w
        return pts


def hypervolume(n, pts):
    """Area dominated by the points (t, w) up to the reference point (n, 501), both minimised.
    pts sorted by t. Returned as a share of the whole box n x 501."""
    area = 0.0
    for i, (t, w) in enumerate(pts):
        t_next = pts[i + 1][0] if i + 1 < len(pts) else n
        area += (t_next - t) * (CAP - w)
    return area / (n * CAP)


def esa_fitness(out, t):
    """ESA's evaluation of one solution x = [permutation, t] (same rules as ESA's evaluation code):
    fitness = [width, t], both minimised. ESA stops and returns width 501 as soon as ANY vertex of the
    whole permutation (also before position t) has out-degree > 500."""
    width = CAP if max(out) > CAP - 1 else max(out[t:])
    return width, t


def esa_score(n, fitness):
    """ESA leaderboard score: minus the hypervolume of the points (width, t), reference point (n, n).
    Every point covers the rectangle [width, n] x [t, n]; at level y of t the covered widths are
    [smallest width of the points with t <= y, n]. Best possible: -n * n."""
    pts = sorted(fitness, key=lambda f: f[1])
    area, best_w, i = 0, n, 0
    for y in range(n):
        while i < len(pts) and pts[i][1] <= y:
            best_w = min(best_w, pts[i][0])
            i += 1
        area += n - best_w
    return -area


def best_k(n, pts, k=20):
    """Choose at most k points of the front with the largest hypervolume (dynamic programming)."""
    m = len(pts)
    if m <= k:
        return pts
    gain = lambda i, end: (end - pts[i][0]) * (CAP - pts[i][1])
    g = [[-1.0] * (k + 1) for _ in range(m)]                # g[i][j]: best area from point i on, j points
    nxt = [[None] * (k + 1) for _ in range(m)]
    for i in range(m - 1, -1, -1):
        g[i][1] = gain(i, n)
        for j in range(2, k + 1):
            for l in range(i + 1, m):
                if g[l][j - 1] < 0:
                    continue
                v = gain(i, pts[l][0]) + g[l][j - 1]
                if v > g[i][j]:
                    g[i][j], nxt[i][j] = v, l
    i, j = max(((i, j) for i in range(m) for j in range(1, k + 1)), key=lambda ij: g[ij[0]][ij[1]])
    chosen = []
    while i is not None:
        chosen.append(pts[i])
        i, j = nxt[i][j], j - 1
    return chosen


# ----------------------------------------------------------------------------- construction

def min_degree_order(n, adj, rng):
    """Greedy: always eliminate (= put next) a vertex of SMALLEST current degree, then join its
    remaining neighbours into a clique. Ties are broken at random, so every call can give a new
    ordering. A vertex's degree at elimination is exactly its out-degree in the permutation."""
    nb = [0] * n
    for v in range(n):
        for w in adj[v]:
            nb[v] |= 1 << w
    alive = (1 << n) - 1
    deg = [len(a) for a in adj]
    left = set(range(n))
    order = []
    noise = [rng.random() for _ in range(n)]
    while left:
        u = min(left, key=lambda v: (deg[v], noise[v]))
        left.discard(u)
        alive &= ~(1 << u)
        order.append(u)
        h = nb[u] & alive
        x = h
        while x:
            low = x & -x
            v = low.bit_length() - 1
            x ^= low
            nb[v] = (nb[v] | h) & ~low & alive
            deg[v] = nb[v].bit_count()
    return order


# ----------------------------------------------------------------------------- local search

def grasp(n, adj, seconds, rng, archive):
    """GRASP-style restarts: repeat the randomised min-degree construction, keep the best ordering.
    Every ordering also goes into the archive (it may be the best one for some t)."""
    start, best, runs = time.perf_counter(), None, 0
    while runs == 0 or time.perf_counter() - start < seconds:
        order = min_degree_order(n, adj, rng)
        s, out, curve = evaluate(n, adj, order)
        archive.add(order, curve)
        runs += 1
        if best is None or s < best[0]:
            best = (s, order)
    return best[1], runs


def simulated_annealing(n, adj, start, seconds, rng, archive):
    """Simulated annealing on the permutation.

    Neighbourhood: move one vertex to another position (insert). In 70 % of the moves the vertex
    is one of the 20 positions with the LARGEST out-degree (the ones that define the width),
    otherwise any vertex; the new position is nearby or anywhere (50 / 50).
    Acceptance: better always, worse with probability exp(-delta / T), T cools geometrically."""
    perm = list(start)
    cur, out, curve = evaluate(n, adj, perm)
    archive.add(perm, curve)

    def move(p, out):
        q = list(p)
        if rng.random() < 0.7:
            i = rng.choice(sorted(range(n), key=lambda k: -out[k])[:20])
        else:
            i = rng.randrange(n)
        j = rng.randrange(n) if rng.random() < 0.5 else min(n - 1, max(0, i + rng.randint(-30, 30)))
        q.insert(j, q.pop(i))
        return q

    # starting temperature: a typical (lower quartile) worsening is accepted with probability 0.2
    worse = sorted(d for d in (evaluate(n, adj, move(perm, out))[0] - cur for _ in range(30)) if d > 1e-9)
    t0 = (worse[len(worse) // 4] if worse else 1.0) / -math.log(0.2)
    start_time, it, accepted = time.perf_counter(), 0, 0
    while (elapsed := time.perf_counter() - start_time) < seconds:
        temp = t0 * 0.01 ** (elapsed / seconds)                    # geometric cooling to 1 % of t0
        cand = move(perm, out)
        s, c_out, c_curve = evaluate(n, adj, cand)
        archive.add(cand, c_curve)
        it += 1
        d = s - cur
        if d < 0 or (d > 0 and rng.random() < math.exp(-d / temp)):
            perm, cur, out = cand, s, c_out
            accepted += 1
    return it, accepted


# ----------------------------------------------------------------------------- main

def summary(n, pts):
    hv = hypervolume(n, pts)
    shown = ", ".join(f"({n - t},{w})" for t, w in pts)
    return hv, shown


def run(name, n, adj, m, seconds, seed, submit=None, check=True):
    rng = random.Random(seed)
    print(f"=== {name}: {n} vertices, {m} edges, time {seconds:.0f} s, seed {seed} ===")
    archive = Archive(n)

    # 1) baseline: a random permutation
    perm = list(range(n))
    rng.shuffle(perm)
    rnd = Archive(n)
    rnd.add(perm, width_curve(out_degrees(n, adj, perm)))
    hv_rnd, _ = summary(n, best_k(n, rnd.front()))

    # 2) greedy: one min-degree ordering
    t0 = time.perf_counter()
    greedy = min_degree_order(n, adj, rng)
    g_curve = width_curve(out_degrees(n, adj, greedy))
    gr = Archive(n)
    gr.add(greedy, g_curve)
    archive.add(greedy, g_curve)
    hv_greedy, _ = summary(n, best_k(n, gr.front()))
    print(f"random permutation : HV = {hv_rnd:.4f}   (width of the whole graph: {width_curve(out_degrees(n, adj, perm))[0]})")
    print(f"greedy min-degree  : HV = {hv_greedy:.4f}   (width of the whole graph: {g_curve[0]}, {time.perf_counter() - t0:.1f} s)")

    # 3) GRASP: randomised min-degree restarts (half of the time)
    best_order, runs = grasp(n, adj, seconds / 2, rng, archive)
    hv_grasp, _ = summary(n, best_k(n, archive.front()))
    print(f"GRASP ({runs} runs)   : HV = {hv_grasp:.4f}   (width of the whole graph: {archive.best[0]})")

    # 4) simulated annealing from the best GRASP ordering (other half)
    iters, acc = simulated_annealing(n, adj, best_order, seconds / 2, rng, archive)
    pts = best_k(n, archive.front())
    hv, shown = summary(n, pts)
    print(f"+ simulated annealing: HV = {hv:.4f}   ({iters:,} moves evaluated, {acc:,} accepted)")
    print(f"Pareto front (torso size, width), {len(pts)} points: {shown}")

    # recompute every chosen solution independently and evaluate it with ESA's rules
    ok, fitness = True, []
    for t, w in pts:
        perm = archive.perm_of[t]
        out = out_degrees_slow(n, adj, perm) if check and n * m < 5e7 else out_degrees(n, adj, perm)
        ok &= max(out[t:]) == w and sorted(perm) == list(range(n))
        fitness.append(esa_fitness(out, t))
    esa = esa_score(n, fitness)
    if check:
        print(f"check of the {len(pts)} solutions (permutation + width recomputed): {'valid' if ok else 'NOT VALID'}")
    capped = sum(1 for w, _ in fitness if w == CAP)
    print(f"ESA score (leaderboard formula): {esa:,}   (best possible {-n * n:,}; "
          f"{capped} of {len(fitness)} solutions over the 500 limit)")
    if submit:
        vectors = [archive.perm_of[t] + [t] for t, _ in pts]
        with open(submit, "w") as f:
            json.dump([{"decisionVector": vectors, "problem": INSTANCES.get(name, name),
                        "challenge": "spoc-3-torso-decompositions"}], f)
        print(f"submission file written: {submit}")
    print()
    return hv_rnd, hv_greedy, hv_grasp, hv, esa


def main():
    ap = argparse.ArgumentParser(description="Torso decompositions with GRASP + simulated annealing")
    ap.add_argument("instance", nargs="?", help="easy, medium, hard or a .gr file; without it: all three")
    ap.add_argument("--time", type=float, help="seconds for GRASP + SA per instance (default: 30 / 60 / 120)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--submit", help="write the ESA submission JSON to this file")
    a = ap.parse_args()

    names = [a.instance] if a.instance else list(INSTANCES)
    default_time = {"easy": 30, "medium": 60, "hard": 120}
    for name in names:
        n, adj, m = load_graph(name)
        seconds = a.time if a.time is not None else default_time.get(name, 60)
        run(name, n, adj, m, seconds, a.seed, a.submit if a.instance else None)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped by user.")
