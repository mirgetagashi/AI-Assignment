"""
Killer Sudoku as a CSP (Assignment 2, Problem 3).

CSP model (see ../README.md):
  X = 81 cells, D = {1..9}
  C = AllDifferent(each row, column, 3x3 box, cage) + Sum(each cage) = cage total

Four solvers, each one adding one CSP technique to the previous:
  bt      backtracking (static order, only checks the constraints between assigned cells)
  fc      + forward checking (remove the value from the domains of the neighbours)
  fc+mrv  + dynamic ordering MRV (most constrained cell first)
  mac     + constraint propagation to a fixpoint (singletons + cage combinations), with MRV

The puzzles were taken from sudoku.com/killer (one per level, Nov 2026).
"""
import argparse
import itertools
import json
import time

# rows: cage letter of every cell | sums: cage letter -> total | givens: '.' = empty
PUZZLES = [
    {
        "name": "easy", "source": "sudoku.com/killer/easy #834",
        "cages": ["AABBCCDDE", "FABBGHHEE", "FIIJGKKLL", "MMJJNNOOP", "QQRSSTUUP",
                  "VRRWWTXYZ", "VaRbcTXYY", "VadbceeYY", "faddggggh"],
        "sums": {"A": 12, "B": 26, "C": 4, "D": 6, "E": 18, "F": 13, "G": 13, "H": 10, "I": 5, "J": 11,
                 "K": 16, "L": 6, "M": 10, "N": 8, "O": 14, "P": 10, "Q": 14, "R": 22, "S": 11, "T": 22,
                 "U": 4, "V": 8, "W": 8, "X": 15, "Y": 27, "Z": 4, "a": 21, "b": 10, "c": 6, "d": 12,
                 "e": 9, "f": 7, "g": 17, "h": 6},
        "givens": ["65..1....", "..7..4.8.", ".....7...", ".7.1.25..", "8.5.7..3.",
                   ".2.5.8...", "29.3.587.", "5......49", "...8.125."],
    },
    {
        "name": "medium", "source": "sudoku.com/killer/medium #1419",
        "cages": ["ABCCDDEEF", "ABGGDDEHF", "IIJGKDLLM", "NNOPQQRRM", "SSOPTTRMM",
                  "UOOVVVRWX", "UUYYYZZWX", "aabccZdee", "ffbgccdhh"],
        "sums": {"A": 7, "B": 14, "C": 13, "D": 23, "E": 14, "F": 17, "G": 17, "H": 2, "I": 11, "J": 3,
                 "K": 2, "L": 11, "M": 17, "N": 4, "O": 21, "P": 14, "Q": 9, "R": 25, "S": 13, "T": 4,
                 "U": 22, "V": 18, "W": 4, "X": 5, "Y": 10, "Z": 21, "a": 9, "b": 9, "c": 24, "d": 8,
                 "e": 9, "f": 8, "g": 2, "h": 15},
        "givens": ["...41..7.", "581.6.4..", "...9.85..", "1.5..2.8.", "........7",
                   ".2...96.3", "69...78..", "8.....7..", "........."],
    },
    {
        "name": "hard", "source": "sudoku.com/killer/hard #1484",
        "cages": ["ABCDEFGGH", "ABIIEJKLL", "AMMMJJKNN", "AOOPPJNNQ", "ARSSTTUUV",
                  "AWWXTYVVV", "ZZaXTYbbV", "caaXddeff", "cgggdeehh"],
        "sums": {"A": 27, "B": 10, "C": 1, "D": 4, "E": 3, "F": 7, "G": 11, "H": 8, "I": 17, "J": 18,
                 "K": 4, "L": 6, "M": 15, "N": 30, "O": 16, "P": 4, "Q": 5, "R": 2, "S": 11, "T": 30,
                 "U": 10, "V": 22, "W": 11, "X": 18, "Y": 5, "Z": 8, "a": 12, "b": 11, "c": 15, "d": 18,
                 "e": 18, "f": 6, "g": 12, "h": 10},
        "givens": ["......5..", "..8......", "...6.....", ".....2...", "........4",
                   "5........", "....7.9..", ".6.......", "....5...."],
    },
    {
        "name": "expert", "source": "sudoku.com/killer/expert #564",
        "cages": ["ABBCCCDDD", "EFFGHHIDJ", "EKKGLLIIJ", "EMNOLPPPQ", "MMNRRSTUQ",
                  "VVVRRSTUW", "XXYZabbWW", "cdYZaeeWW", "cdffggghh"],
        "sums": {"A": 5, "B": 14, "C": 6, "D": 22, "E": 19, "F": 10, "G": 12, "H": 17, "I": 14, "J": 9,
                 "K": 3, "L": 17, "M": 8, "N": 17, "O": 8, "P": 9, "Q": 6, "R": 14, "S": 15, "T": 15,
                 "U": 7, "V": 14, "W": 33, "X": 6, "Y": 4, "Z": 15, "a": 9, "b": 11, "c": 15, "d": 15,
                 "e": 5, "f": 9, "g": 18, "h": 4},
        "givens": ["........."] * 9,
    },
]

ALL = 0b1111111110                                     # bits 1..9 set: domain {1..9}
ROWS = [[r * 9 + c for c in range(9)] for r in range(9)]
COLS = [[r * 9 + c for r in range(9)] for c in range(9)]
BOXES = [[(br * 3 + r) * 9 + bc * 3 + c for r in range(3) for c in range(3)] for br in range(3) for bc in range(3)]


def digits(mask):
    return [d for d in range(1, 10) if mask >> d & 1]


def bit(d):
    return 1 << d


# ----------------------------------------------------------------------------- puzzle -> CSP

class Puzzle:
    def __init__(self, p):
        self.name, self.source = p["name"], p.get("source", "")
        self.cage_rows, self.sums = p["cages"], p["sums"]
        self.givens = [0 if ch == "." else int(ch) for ch in "".join(p.get("givens", ["." * 9] * 9))]
        letters = "".join(self.cage_rows)
        if len(self.cage_rows) != 9 or len(letters) != 81:
            raise ValueError("cages must be 9 rows of 9 letters")
        names = sorted(set(letters), key=letters.index)
        missing = [n for n in names if n not in self.sums]
        if missing:
            raise ValueError(f"no sum for cages {missing}")
        if sum(self.sums[n] for n in names) != 405:
            raise ValueError(f"cage sums add up to {sum(self.sums[n] for n in names)}, must be 405 (9 x 45)")
        self.cages = []                                    # list of (cells, total, combinations as bitmasks)
        self.cage_of = [0] * 81
        for k, n in enumerate(names):
            cells = [i for i in range(81) if letters[i] == n]
            combos = [sum(bit(d) for d in c) for c in itertools.combinations(range(1, 10), len(cells))
                      if sum(c) == self.sums[n]]
            if not combos:
                raise ValueError(f"cage {n}: no {len(cells)} different digits add up to {self.sums[n]}")
            self.cages.append((cells, self.sums[n], combos))
            for i in cells:
                self.cage_of[i] = k
        # neighbours that must be different: same row, column, box or cage
        self.peers = [set() for _ in range(81)]
        for unit in ROWS + COLS + BOXES + [c[0] for c in self.cages]:
            for i in unit:
                self.peers[i].update(j for j in unit if j != i)
        self.peers = [sorted(p) for p in self.peers]


def check(pz, grid):
    """Independent check of a full grid against all Killer Sudoku rules."""
    if any(v not in range(1, 10) for v in grid):
        return False
    for unit in ROWS + COLS + BOXES:
        if sorted(grid[i] for i in unit) != list(range(1, 10)):
            return False
    for cells, total, _ in pz.cages:
        vals = [grid[i] for i in cells]
        if len(set(vals)) != len(vals) or sum(vals) != total:
            return False
    return all(g == 0 or g == v for g, v in zip(pz.givens, grid))


# ----------------------------------------------------------------------------- solvers

class Limit(Exception):
    pass


class Solver:
    """One backtracking search; the flags switch the CSP techniques on."""

    def __init__(self, pz, forward_check, mrv, propagate, max_nodes, max_solutions=1):
        self.pz, self.fc, self.mrv, self.prop = pz, forward_check, mrv, propagate
        self.max_nodes, self.max_solutions = max_nodes, max_solutions
        self.nodes = self.backtracks = 0
        self.solutions = []

    # --- plain backtracking: check only constraints between already assigned cells
    def consistent(self, grid, i, v):
        if any(grid[p] == v for p in self.pz.peers[i]):
            return False
        cells, total, _ = self.pz.cages[self.pz.cage_of[i]]
        s = v + sum(grid[c] for c in cells if c != i)
        filled = 1 + sum(1 for c in cells if c != i and grid[c])
        return s == total if filled == len(cells) else s < total

    # --- forward checking on the cage: only digits that still fit some combination
    def cage_filter(self, dom, k):
        """Restrict the cage's cells to digits of combinations that are still possible.
        Returns False if a domain becomes empty. Changed cells are returned in a list."""
        cells, _, combos = self.pz.cages[k]
        fixed = 0
        for c in cells:
            if dom[c] & (dom[c] - 1) == 0:                 # single value
                fixed |= dom[c]
        union_all = 0
        for c in cells:
            union_all |= dom[c]
        allowed = 0
        for combo in combos:
            if combo & fixed != fixed or combo & ~union_all:
                continue
            if all(dom[c] & combo for c in cells):
                allowed |= combo
        changed = []
        for c in cells:
            nd = dom[c] & allowed
            if nd != dom[c]:
                if not nd:
                    return False, changed
                dom[c] = nd
                changed.append(c)
        return True, changed

    def propagate_all(self, dom, queue):
        """Constraint propagation to a fixpoint (AC-3 style): a cell with one value removes it
        from its peers, and every changed cage is filtered by its combinations again."""
        while queue:
            i = queue.pop()
            if dom[i] & (dom[i] - 1) == 0:                 # singleton -> remove from all peers
                for p in self.pz.peers[i]:
                    if dom[p] & dom[i]:
                        dom[p] &= ~dom[i]
                        if not dom[p]:
                            return False
                        queue.append(p)
            ok, changed = self.cage_filter(dom, self.pz.cage_of[i])
            if not ok:
                return False
            queue.extend(changed)
        return True

    def assign(self, dom, i, v):
        """Forward checking after the assignment cell i = v."""
        dom[i] = bit(v)
        if self.prop:
            return self.propagate_all(dom, [i])
        for p in self.pz.peers[i]:
            if dom[p] & bit(v):
                dom[p] &= ~bit(v)
                if not dom[p]:
                    return False
        return self.cage_filter(dom, self.pz.cage_of[i])[0]

    def choose(self, grid, dom):
        free = [i for i in range(81) if not grid[i]]
        if not free:
            return None
        if self.mrv:
            return min(free, key=lambda i: (bin(dom[i]).count("1"), -len(self.pz.peers[i])))
        return free[0]

    def search(self, grid, dom):
        i = self.choose(grid, dom)
        if i is None:
            self.solutions.append(grid[:])
            return len(self.solutions) >= self.max_solutions
        for v in digits(dom[i]):
            self.nodes += 1
            if self.nodes > self.max_nodes:
                raise Limit
            if not self.fc and not self.consistent(grid, i, v):
                continue
            new = dom[:]
            if self.fc and not self.assign(new, i, v):
                self.backtracks += 1
                continue
            grid[i] = v
            if self.prop:                                  # propagation may fix other cells too
                fixed = [j for j in range(81) if not grid[j] and new[j] & (new[j] - 1) == 0]
                for j in fixed:
                    grid[j] = digits(new[j])[0]
            if self.search(grid, new):
                return True
            grid[i] = 0
            if self.prop:
                for j in fixed:
                    grid[j] = 0
            self.backtracks += 1
        return False

    def solve(self):
        grid = [0] * 81
        dom = [ALL] * 81
        t0 = time.perf_counter()
        status = "ok"
        try:
            for i, g in enumerate(self.pz.givens):
                if g:
                    if not self.fc and not self.consistent(grid, i, g):
                        raise ValueError("givens break a rule")
                    if self.fc and not self.assign(dom, i, g):
                        raise ValueError("givens break a rule")
                    grid[i] = g
            if self.prop:                                  # initial propagation (cage combinations)
                if not self.propagate_all(dom, list(range(81))):
                    raise ValueError("no solution")
                for j in range(81):
                    if not grid[j] and dom[j] & (dom[j] - 1) == 0:
                        grid[j] = digits(dom[j])[0]
            elif self.fc:
                for k in range(len(self.pz.cages)):
                    if not self.cage_filter(dom, k)[0]:
                        raise ValueError("no solution")
            self.search(grid, dom)
        except Limit:
            status = "limit"
        except ValueError:
            status = "no solution"
        self.seconds = time.perf_counter() - t0
        if status == "ok" and not self.solutions:
            status = "no solution"
        self.status = status
        return self


SOLVERS = {
    "bt": dict(forward_check=False, mrv=False, propagate=False),
    "fc": dict(forward_check=True, mrv=False, propagate=False),
    "fc+mrv": dict(forward_check=True, mrv=True, propagate=False),
    "mac": dict(forward_check=True, mrv=True, propagate=True),
}


# ----------------------------------------------------------------------------- printing

def show(pz, grid=None):
    """Cage map with sums (left) and the grid (right)."""
    left = []
    for r in range(9):
        row = pz.cage_rows[r]
        left.append(" ".join(row[c] for c in range(9)))
    right = []
    for r in range(9):
        vals = grid or pz.givens
        right.append(" ".join(str(vals[r * 9 + c]) if vals[r * 9 + c] else "." for c in range(9)))
    out = [f"{'cages':<17}    {'solution' if grid else 'givens'}"]
    out += [f"{a}    {b}" for a, b in zip(left, right)]
    sums = " ".join(f"{n}={s}" for n, s in pz.sums.items())
    return "\n".join(out) + f"\ncage sums: {sums}"


def run(pz, max_nodes):
    n_given = sum(1 for g in pz.givens if g)
    print(f"=== {pz.name} ({pz.source}): {len(pz.cages)} cages, {n_given} givens ===")
    s = Solver(pz, max_nodes=max_nodes, max_solutions=2, **SOLVERS["mac"]).solve()
    if not s.solutions:
        print(show(pz))
        print(f"MAC + MRV: {s.status} after {s.nodes:,} nodes\n")
        return False
    print(show(pz, s.solutions[0]))
    unique = "unique solution" if len(s.solutions) == 1 and s.status == "ok" else "MORE than one solution"
    ok = check(pz, s.solutions[0])
    print(f"MAC + MRV: {s.nodes:,} nodes, {s.backtracks:,} backtracks, {s.seconds:.3f} s "
          f"(search for a 2nd solution included) | {unique} | check: {'valid' if ok else 'NOT VALID'}\n")
    return ok


def compare(puzzles, max_nodes):
    print(f"Comparison of the CSP techniques (first solution, node limit {max_nodes:,})\n")
    print(f"{'puzzle':<8} {'solver':<8} {'result':<8} {'nodes':>12} {'backtracks':>12} {'time':>10}")
    for pz in puzzles:
        for name, flags in SOLVERS.items():
            s = Solver(pz, max_nodes=max_nodes, **flags).solve()
            res = "solved" if s.solutions and check(pz, s.solutions[0]) else s.status
            print(f"{pz.name:<8} {name:<8} {res:<8} {s.nodes:>12,} {s.backtracks:>12,} {s.seconds:>9.2f}s")
        print()


def main():
    ap = argparse.ArgumentParser(description="Killer Sudoku as a CSP")
    ap.add_argument("puzzle", nargs="?", help="JSON file with cages / sums / givens; without it: built-in puzzles")
    ap.add_argument("--level", choices=[p["name"] for p in PUZZLES])
    ap.add_argument("--compare", action="store_true", help="compare bt, fc, fc+mrv and mac")
    ap.add_argument("--max-nodes", type=int, default=10_000_000)
    a = ap.parse_args()

    if a.puzzle:
        with open(a.puzzle) as f:
            puzzles = [Puzzle(json.load(f))]
    else:
        puzzles = [Puzzle(p) for p in PUZZLES if not a.level or p["name"] == a.level]
    if a.compare:
        compare(puzzles, a.max_nodes)
        return
    solved = sum(run(pz, a.max_nodes) for pz in puzzles)
    print(f"Result: {solved}/{len(puzzles)} puzzles solved and checked.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped by user.")
