"""
Blocked N-Queens with A* (Assignment 2, Problem 1).

Formulation (complete-state, see ../README.md):
  state   = tuple c, where c[r] is the column of the queen in row r (one queen per row)
  start   = every row gets a queen on a random NON-blocked cell (seeded)
  action  = move the queen of one row to another non-blocked cell of the same row
  cost    = 1 per move
  goal    = no two queens attack each other (same column or same diagonal)

A* returns the SMALLEST number of moves that turns the start board into a solution.

Heuristic (the admissible heuristic h4 proposed in the README), on the conflict graph
(queens = nodes, attacking pairs = edges):
  h4 = max( maximum matching , ceil(E / max degree) )
"""
import argparse
import heapq
import itertools
import os
import random
import re
import time

OFFICIAL_EXAMPLE = "num(1). num(2). num(3). num(4). block(1,1). block(2,2). block(4,3)."

# (name, n, share of blocked cells, seed) - generated with a planted solution, so they are solvable
BUILT_IN = [
    ("random-6", 6, 0.20, 1),
    ("random-8", 8, 0.15, 2),
    ("random-10", 10, 0.15, 3),
    ("random-12", 12, 0.10, 4),
]


# ----------------------------------------------------------------------------- instance

class Instance:
    def __init__(self, n, blocked, name):
        self.n = n
        self.name = name
        self.blocked = frozenset(blocked)                           # 0-indexed (row, col)
        self.free = [[c for c in range(n) if (r, c) not in self.blocked] for r in range(n)]


def parse_asp(text, name):
    """Reads the official input format: num(1). ... num(N). block(i,j). ..."""
    nums = [int(x) for x in re.findall(r"num\(\s*(\d+)\s*\)", text)]
    if not nums:
        raise ValueError("no num(..) facts found")
    n = max(nums)
    blocked = []
    for a, b in re.findall(r"block\(\s*(\d+)\s*,\s*(\d+)\s*\)", text):
        r, c = int(a), int(b)
        if not (1 <= r <= n and 1 <= c <= n):
            raise ValueError(f"block({r},{c}) is outside the {n}x{n} board")
        blocked.append((r - 1, c - 1))
    return Instance(n, blocked, name)


def to_asp(state):
    """Official output format: queen(row,col). with 1-indexed rows and columns."""
    return " ".join(f"queen({r + 1},{c + 1})." for r, c in enumerate(state))


def planted_solution(n, rng):
    """A random N-Queens solution (backtracking with shuffled columns)."""
    cols = [0] * n

    def place(r, used_c, used_d1, used_d2):
        if r == n:
            return True
        order = list(range(n))
        rng.shuffle(order)
        for c in order:
            if c in used_c or (r - c) in used_d1 or (r + c) in used_d2:
                continue
            cols[r] = c
            if place(r + 1, used_c | {c}, used_d1 | {r - c}, used_d2 | {r + c}):
                return True
        return False

    if not place(0, frozenset(), frozenset(), frozenset()):
        raise ValueError(f"N-Queens has no solution for n={n}")
    return cols


def generate(n, ratio, seed, name=None):
    """Random instance: block a share of the cells, but never the cells of a planted solution."""
    rng = random.Random(seed)
    sol = planted_solution(n, rng)
    cells = [(r, c) for r in range(n) for c in range(n) if c != sol[r]]
    blocked = rng.sample(cells, round(ratio * n * n))
    return Instance(n, blocked, name or f"random n={n} seed={seed}")


def random_start(inst, seed):
    rng = random.Random(seed)
    return tuple(rng.choice(inst.free[r]) for r in range(inst.n))


def quick_unsolvable(inst):
    """Necessary conditions. Returns a reason string if the instance surely has no solution."""
    n = inst.n
    for r in range(n):
        if not inst.free[r]:
            return f"row {r + 1} is fully blocked"
    for c in range(n):
        if all((r, c) in inst.blocked for r in range(n)):
            return f"column {c + 1} is fully blocked"
    # Relaxation "rooks" (ignore diagonals): every row needs its own free column -> bipartite matching
    match_col = [-1] * n

    def augment(r, seen):
        for c in inst.free[r]:
            if not seen[c]:
                seen[c] = True
                if match_col[c] == -1 or augment(match_col[c], seen):
                    match_col[c] = r
                    return True
        return False

    if sum(augment(r, [False] * n) for r in range(n)) < n:
        return "rows cannot get different free columns (rook matching < N)"
    return None


# ----------------------------------------------------------------------------- conflicts + heuristics

def conflict_graph(state):
    """adj[i] = bitmask of the queens that queen i attacks; edges = number of attacking pairs."""
    n = len(state)
    adj = [0] * n
    edges = 0
    for i in range(n):
        ci = state[i]
        for j in range(i + 1, n):
            cj = state[j]
            if ci == cj or abs(ci - cj) == j - i:            # same column or same diagonal
                adj[i] |= 1 << j
                adj[j] |= 1 << i
                edges += 1
    return adj, edges


def max_matching(adj):
    """Exact maximum matching of a small general graph (memoised search over vertex subsets)."""
    memo = {}

    def best(mask):
        if mask == 0:
            return 0
        if mask in memo:
            return memo[mask]
        v = (mask & -mask).bit_length() - 1                   # lowest vertex still in the set
        rest = mask & ~(1 << v)
        result = best(rest)                                   # option 1: v stays unmatched
        nb = adj[v] & rest
        while nb:                                             # option 2: v is matched with neighbour u
            u = (nb & -nb).bit_length() - 1
            nb &= nb - 1
            result = max(result, 1 + best(rest & ~(1 << u)))
        memo[mask] = result
        return result

    active = 0
    for i, a in enumerate(adj):
        if a:
            active |= 1 << i
    return best(active)


def degree_bound(adj, edges):
    """ceil(E / max degree): every move fixes at most max-degree attacking pairs."""
    if edges == 0:
        return 0
    max_deg = max(bin(a).count("1") for a in adj)
    return -(-edges // max_deg)


def heuristic(adj, edges):
    """h4 = max(maximum matching, ceil(E / max degree)). Admissible: never more than the real number of moves."""
    if edges == 0:
        return 0
    return max(max_matching(adj), degree_bound(adj, edges))


# ----------------------------------------------------------------------------- A*

def astar(inst, start, max_nodes):
    """A* (graph search with re-opening). f = g + h, ties broken by smaller h."""
    t0 = time.perf_counter()
    n = inst.n
    counter = itertools.count()
    info = {}                                                 # state -> (h value, number of conflicts)

    def evaluate(s):
        if s not in info:
            adj, edges = conflict_graph(s)
            info[s] = (heuristic(adj, edges), edges)
        return info[s]

    hs, _ = evaluate(start)
    open_list = [(hs, hs, next(counter), 0, start)]           # (f, h, id, g, state)
    best_g = {start: 0}
    parent = {start: None}                                    # state -> (previous state, row, old col, new col)
    st = {"expanded": 0, "generated": 1, "max_open": 1}

    while open_list:
        f, hv, _, g, s = heapq.heappop(open_list)
        if g > best_g[s]:                                     # stale entry, a cheaper path was found later
            continue
        if info[s][1] == 0:                                   # goal test when the state is POPPED
            moves = []
            while parent[s] is not None:
                prev, r, old, new = parent[s]
                moves.append((r, old, new))
                s = prev
            st.update(status="solved", cost=g, moves=moves[::-1], seconds=time.perf_counter() - t0)
            return st
        st["expanded"] += 1
        if st["expanded"] > max_nodes:
            st.update(status="limit", seconds=time.perf_counter() - t0)
            return st
        for r in range(n):
            for c in inst.free[r]:
                if c == s[r]:
                    continue
                t = s[:r] + (c,) + s[r + 1:]
                g2 = g + 1
                if g2 < best_g.get(t, float("inf")):
                    best_g[t] = g2
                    parent[t] = (s, r, s[r], c)
                    ht, _ = evaluate(t)
                    heapq.heappush(open_list, (g2 + ht, ht, next(counter), g2, t))
                    st["generated"] += 1
        st["max_open"] = max(st["max_open"], len(open_list))

    st.update(status="no solution", seconds=time.perf_counter() - t0)
    return st


def apply_moves(start, moves):
    s = list(start)
    for r, _, new in moves:
        s[r] = new
    return tuple(s)


def is_valid_solution(inst, state):
    if any((r, c) in inst.blocked for r, c in enumerate(state)):
        return False
    return conflict_graph(state)[1] == 0 and len(set(state)) == inst.n


# ----------------------------------------------------------------------------- printing

def board_lines(inst, state):
    lines = []
    for r in range(inst.n):
        row = []
        for c in range(inst.n):
            if (r, c) in inst.blocked:
                row.append("X")
            elif state[r] == c:
                row.append("Q")
            else:
                row.append(".")
        lines.append(" ".join(row))
    return lines


def side_by_side(inst, left, right):
    a, b = board_lines(inst, left), board_lines(inst, right)
    width = len(a[0])
    out = [f"{'start':<{width}}    goal"]
    out += [f"{x}    {y}" for x, y in zip(a, b)]
    return "\n".join(out)


def run(inst, seed, max_nodes):
    print(f"=== {inst.name}: N={inst.n}, {len(inst.blocked)} blocked cells ===")
    reason = quick_unsolvable(inst)
    if reason:
        print(f"No solution: {reason} (detected before the search).\n")
        return False
    start = random_start(inst, seed)
    adj, edges = conflict_graph(start)
    print(f"Start board (seed {seed}): {edges} attacking pairs, h4(start) = {heuristic(adj, edges)}")
    st = astar(inst, start, max_nodes)
    if st["status"] != "solved":
        print("\n".join(board_lines(inst, start)))
        msg = "node limit reached" if st["status"] == "limit" else "no solution exists"
        print(f"A* stopped: {msg} after {st['expanded']:,} expanded states ({st['seconds']:.2f} s)\n")
        return False
    goal = apply_moves(start, st["moves"])
    print(side_by_side(inst, start, goal))
    for i, (r, old, new) in enumerate(st["moves"], 1):
        print(f"  move {i}: queen of row {r + 1}: column {old + 1} -> {new + 1}")
    ok = is_valid_solution(inst, goal)
    print(f"A* (h4): {st['cost']} moves in {st['seconds']:.3f} s | {st['expanded']:,} expanded | "
          f"{st['generated']:,} generated | max OPEN {st['max_open']:,} | check: {'valid' if ok else 'NOT VALID'}")
    print(f"Output: {to_asp(goal)}\n")
    return ok


# ----------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Blocked N-Queens with A*")
    ap.add_argument("instance", nargs="?", help="file in the official format (num/block); without it: built-in instances")
    ap.add_argument("--seed", type=int, default=0, help="seed of the random start board")
    ap.add_argument("--random", nargs=2, metavar=("N", "RATIO"), help="random solvable instance, e.g. --random 8 0.15")
    ap.add_argument("--max-nodes", type=int, default=1_000_000)
    a = ap.parse_args()

    if a.instance:
        is_file = os.path.exists(a.instance)
        text = open(a.instance).read() if is_file else a.instance
        run(parse_asp(text, a.instance if is_file else "command-line instance"), a.seed, a.max_nodes)
        return
    if a.random:
        n, ratio = int(a.random[0]), float(a.random[1])
        run(generate(n, ratio, a.seed), a.seed, a.max_nodes)
        return

    solved = 0
    instances = [parse_asp(OFFICIAL_EXAMPLE, "official example")]
    instances += [generate(n, ratio, seed, name) for name, n, ratio, seed in BUILT_IN]
    for inst in instances:
        solved += run(inst, a.seed, a.max_nodes)
    print(f"Result: {solved}/{len(instances)} instances solved with A* (h4).")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped by user.")
