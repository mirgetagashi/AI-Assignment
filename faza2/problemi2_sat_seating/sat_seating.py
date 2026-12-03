"""
Guest seating as SAT (Assignment 2, Problem 2). No external libraries.

100 guests, 10 tables with 10 chairs each. Given:
  - pairs that must NOT sit at the same table,
  - pairs that MUST sit at the same table,
  - the gender of every guest; at every table |men - women| <= 3.

Pipeline (see ../README.md):
  1. encode   -> CNF formula over x(i,t) = "guest i sits at table t" (+ counter variables)
  2. solve    -> own DPLL solver (unit propagation with two watched literals + backtracking)
  3. decode   -> table plan, checked again directly against the original conditions
"""
import argparse
import os
import random
import time

GUESTS, TABLES, SEATS = 100, 10, 10
MAX_SAME_GENDER = 6        # |M - F| <= 3 and M + F = 10  ->  4 <= M <= 6  ->  at most 6 of each gender

# (name, seed, number of "together" pairs, number of "not together" pairs)
BUILT_IN = [
    ("party-1", 1, 20, 150),
    ("party-2", 2, 30, 300),
    ("party-3", 3, 40, 500),
]


# ----------------------------------------------------------------------------- instances

class Instance:
    def __init__(self, name, gender, together, apart):
        self.name = name
        self.gender = gender            # gender[i] in {"M", "F"}, guests are 1..100 (index 0 unused)
        self.together = together        # list of (a, b): must sit at the same table
        self.apart = apart              # list of (a, b): must NOT sit at the same table


def generate(name, seed, n_together, n_apart):
    """Random instance with a planted solution, so it is surely satisfiable."""
    rng = random.Random(seed)
    men = rng.randint(45, 55)
    genders = ["M"] * men + ["F"] * (GUESTS - men)
    rng.shuffle(genders)
    gender = [None] + genders

    # men per table between 4 and 6, summing to `men`
    per_table = [4] * TABLES
    while sum(per_table) < men:
        t = rng.randrange(TABLES)
        if per_table[t] < MAX_SAME_GENDER:
            per_table[t] += 1
    male_ids = [g for g in range(1, GUESTS + 1) if gender[g] == "M"]
    female_ids = [g for g in range(1, GUESTS + 1) if gender[g] == "F"]
    rng.shuffle(male_ids)
    rng.shuffle(female_ids)
    plan = []
    for t in range(TABLES):
        k = per_table[t]
        plan.append(male_ids[:k] + female_ids[:SEATS - k])
        male_ids, female_ids = male_ids[k:], female_ids[SEATS - k:]
    table_of = {g: t for t, people in enumerate(plan) for g in people}

    together, apart, used = [], [], set()
    while len(together) < n_together:
        a, b = rng.sample(plan[rng.randrange(TABLES)], 2)
        if (min(a, b), max(a, b)) not in used:
            used.add((min(a, b), max(a, b)))
            together.append((a, b))
    while len(apart) < n_apart:
        a, b = rng.sample(range(1, GUESTS + 1), 2)
        if table_of[a] != table_of[b] and (min(a, b), max(a, b)) not in used:
            used.add((min(a, b), max(a, b)))
            apart.append((a, b))
    return Instance(name, gender, together, apart)


def unsat_examples():
    """Small changes to a satisfiable instance that make it impossible (caught by quick_unsat)."""
    base = generate("unsat", 1, 20, 150)
    a, b, c = 3, 4, 5
    conflict = Instance("unsat-1: together chain vs. not together", base.gender,
                        base.together + [(a, b), (b, c)], base.apart + [(a, c)])
    lonely = Instance("unsat-2: guest 7 may not sit with 91 others", base.gender, base.together,
                      [(7, g) for g in range(1, GUESTS + 1) if g != 7][:91])
    return [conflict, lonely]


def parse_file(path):
    """Text format, one fact per line:  G <guest> <M|F>  |  T <a> <b> (together)  |  N <a> <b> (not together)."""
    gender = [None] * (GUESTS + 1)
    together, apart = [], []
    with open(path) as f:
        for line_no, line in enumerate(f, 1):
            parts = line.split("#")[0].split()
            if not parts:
                continue
            kind = parts[0].upper()
            if kind == "G" and len(parts) == 3 and parts[2].upper() in ("M", "F"):
                gender[int(parts[1])] = parts[2].upper()
            elif kind in ("T", "N") and len(parts) == 3:
                pair = (int(parts[1]), int(parts[2]))
                (together if kind == "T" else apart).append(pair)
            else:
                raise ValueError(f"line {line_no}: cannot read '{line.strip()}'")
    missing = [g for g in range(1, GUESTS + 1) if gender[g] is None]
    if missing:
        raise ValueError(f"gender missing for guests {missing[:10]}")
    return Instance(os.path.basename(path), gender, together, apart)


def quick_unsat(inst):
    """Cheap checks before building the formula. Returns a reason if the instance surely has no solution."""
    men = sum(1 for g in range(1, GUESTS + 1) if inst.gender[g] == "M")
    if not (TABLES * (SEATS - MAX_SAME_GENDER) <= men <= TABLES * MAX_SAME_GENDER):
        return f"{men} men: every table needs 4 to 6 men, so 40 to 60 men in total"
    parent = list(range(GUESTS + 1))                       # union-find: "together" is transitive

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    apart_of = [set() for _ in range(GUESTS + 1)]
    for a, b in inst.apart:
        apart_of[a].add(b)
        apart_of[b].add(a)
    for g in range(1, GUESTS + 1):
        if GUESTS - len(apart_of[g]) < SEATS:
            return (f"guest {g} may not sit with {len(apart_of[g])} guests, so at most "
                    f"{GUESTS - len(apart_of[g])} people can share their table, but a table has {SEATS} chairs")
    for a, b in inst.together:
        parent[find(a)] = find(b)
    for a, b in inst.apart:
        if find(a) == find(b):
            return f"guests {a} and {b} must sit apart, but the 'together' list puts them at one table"
    groups = {}
    for g in range(1, GUESTS + 1):
        groups.setdefault(find(g), []).append(g)
    for members in groups.values():
        m = sum(1 for g in members if inst.gender[g] == "M")
        if len(members) > SEATS:
            return f"a 'together' group has {len(members)} guests, but a table has {SEATS} chairs"
        if m > MAX_SAME_GENDER or len(members) - m > MAX_SAME_GENDER:
            return f"a 'together' group has {m} men and {len(members) - m} women (max {MAX_SAME_GENDER} of each)"
    return None


# ----------------------------------------------------------------------------- encoding (CNF)

def x(i, t):
    """Variable number of x(i,t): guest i (1..100) at table t (1..10) -> 1..1000."""
    return (i - 1) * TABLES + t


class Encoder:
    def __init__(self):
        self.clauses = []
        self.top = GUESTS * TABLES                         # last used variable number
        self.groups = {}                                   # constraint name -> number of clauses

    def add(self, group, clause):
        self.clauses.append(clause)
        self.groups[group] = self.groups.get(group, 0) + 1

    def at_most(self, group, lits, k):
        """Sequential counter (Sinz 2005): at most k of `lits` are true.
        s[i][j] (new variable) = "among lits[0..i] at least j+1 are true"."""
        n = len(lits)
        if k >= n:
            return
        if k == 0:
            for l in lits:
                self.add(group, [-l])
            return
        s = []
        for _ in range(n - 1):
            s.append(list(range(self.top + 1, self.top + k + 1)))
            self.top += k
        self.add(group, [-lits[0], s[0][0]])                          # x1 -> s(1,1)
        for j in range(1, k):
            self.add(group, [-s[0][j]])                               # s(1,j) false for j > 1
        for i in range(1, n - 1):
            self.add(group, [-lits[i], s[i][0]])                      # xi -> s(i,1)
            self.add(group, [-s[i - 1][0], s[i][0]])                  # s(i-1,1) -> s(i,1)
            for j in range(1, k):
                self.add(group, [-lits[i], -s[i - 1][j - 1], s[i][j]])  # xi and s(i-1,j-1) -> s(i,j)
                self.add(group, [-s[i - 1][j], s[i][j]])                # s(i-1,j) -> s(i,j)
            self.add(group, [-lits[i], -s[i - 1][k - 1]])             # xi and s(i-1,k) -> overflow
        self.add(group, [-lits[n - 1], -s[n - 2][k - 1]])


def encode(inst):
    e = Encoder()
    for i in range(1, GUESTS + 1):
        e.add("K1 at least one table", [x(i, t) for t in range(1, TABLES + 1)])
        for t in range(1, TABLES + 1):
            for u in range(t + 1, TABLES + 1):
                e.add("K2 at most one table", [-x(i, t), -x(i, u)])
    for a, b in inst.apart:
        for t in range(1, TABLES + 1):
            e.add("K3 not together", [-x(a, t), -x(b, t)])
    for a, b in inst.together:
        for t in range(1, TABLES + 1):
            e.add("K4 together", [-x(a, t), x(b, t)])
            e.add("K4 together", [x(a, t), -x(b, t)])
    men = [i for i in range(1, GUESTS + 1) if inst.gender[i] == "M"]
    women = [i for i in range(1, GUESTS + 1) if inst.gender[i] == "F"]
    for t in range(1, TABLES + 1):
        e.at_most("K5 at most 10 per table", [x(i, t) for i in range(1, GUESTS + 1)], SEATS)
        e.at_most("K6 at most 6 men / 6 women", [x(i, t) for i in men], MAX_SAME_GENDER)
        e.at_most("K6 at most 6 men / 6 women", [x(i, t) for i in women], MAX_SAME_GENDER)
    e.add("K7 symmetry: guest 1 at table 1", [x(1, 1)])
    return e


def write_dimacs(enc, path):
    with open(path, "w") as f:
        f.write(f"p cnf {enc.top} {len(enc.clauses)}\n")
        for c in enc.clauses:
            f.write(" ".join(map(str, c)) + " 0\n")


# ----------------------------------------------------------------------------- DPLL solver

class DPLL:
    """DPLL = backtracking over variable assignments + unit propagation.

    Unit propagation uses two watched literals: every clause watches two of its literals that
    are not false. Only when a watched literal becomes false is the clause looked at again.
    """

    def __init__(self, n_vars, clauses, decide_order):
        self.n = n_vars
        self.clauses = [list(c) for c in clauses]
        self.value = [0] * (n_vars + 1)                     # 0 unassigned, 1 true, -1 false
        self.trail = []                                     # assigned literals in order
        self.watches = {}                                   # literal -> clauses watching it
        self.order = decide_order                           # function(solver) -> literal to try, or None
        self.stats = {"decisions": 0, "free counters": 0, "propagations": 0, "backtracks": 0}
        self.units = []
        for ci, c in enumerate(self.clauses):
            if len(c) == 1:
                self.units.append(c[0])
            else:
                self.watches.setdefault(c[0], []).append(ci)
                self.watches.setdefault(c[1], []).append(ci)

    def lit_value(self, lit):
        v = self.value[abs(lit)]
        return v if lit > 0 else -v

    def assign(self, lit):
        self.value[abs(lit)] = 1 if lit > 0 else -1
        self.trail.append(lit)

    def propagate(self, start):
        """Unit propagation from trail[start:]. Returns False on a conflict."""
        i = start
        while i < len(self.trail):
            false_lit = -self.trail[i]
            i += 1
            watching = self.watches.get(false_lit, [])
            keep = []
            k = 0
            while k < len(watching):
                ci = watching[k]
                k += 1
                c = self.clauses[ci]
                if c[0] == false_lit:                       # keep the false watch at position 1
                    c[0], c[1] = c[1], c[0]
                if self.lit_value(c[0]) == 1:               # clause already satisfied
                    keep.append(ci)
                    continue
                for j in range(2, len(c)):                  # look for a new literal to watch
                    if self.lit_value(c[j]) != -1:
                        c[1], c[j] = c[j], c[1]
                        self.watches.setdefault(c[1], []).append(ci)
                        break
                else:
                    keep.append(ci)
                    if self.lit_value(c[0]) == -1:          # all literals false -> conflict
                        keep.extend(watching[k:])
                        self.watches[false_lit] = keep
                        return False
                    self.assign(c[0])                       # unit clause -> forced value
                    self.stats["propagations"] += 1
            self.watches[false_lit] = keep
        return True

    def undo(self, size):
        while len(self.trail) > size:
            self.value[abs(self.trail.pop())] = 0

    def solve(self, time_limit):
        t0 = time.perf_counter()
        for lit in self.units:
            if self.lit_value(lit) == -1:
                return False
            if self.lit_value(lit) == 0:
                self.assign(lit)
        if not self.propagate(0):
            return False
        stack = []                                          # (trail size before, literal, already flipped?)
        while True:
            lit = self.order(self)
            if lit is None:
                return True                                 # every variable assigned, no conflict
            self.stats["decisions" if abs(lit) <= GUESTS * TABLES else "free counters"] += 1
            stack.append((len(self.trail), lit, False))
            self.assign(lit)
            ok = self.propagate(len(self.trail) - 1)
            while not ok:                                   # conflict -> backtrack
                self.stats["backtracks"] += 1
                if time.perf_counter() - t0 > time_limit:
                    raise TimeoutError
                while stack and stack[-1][2]:               # both values already tried here
                    self.undo(stack.pop()[0])
                if not stack:
                    return False                            # nothing left to try -> UNSAT
                size, lit, _ = stack.pop()
                self.undo(size)
                stack.append((size, -lit, True))            # try the other value
                self.assign(-lit)
                ok = self.propagate(size)

    def model(self):
        return [v == 1 for v in self.value]


def make_seating_order(inst):
    """Decision heuristic of DPLL (which variable, which value first):
      - variable: the guest with the fewest tables still possible ("fail first", like MRV);
        ties: the guest with more constraints;
      - value: seat them at the possible table with the most free chairs for their gender
        (keeps the tables balanced, so capacity and gender limits are hit as late as possible).
    Counter variables are set by unit propagation; any that stay free at the end are set to false."""
    degree = [0] * (GUESTS + 1)
    for a, b in inst.together + inst.apart:
        degree[a] += 1
        degree[b] += 1

    def order(solver):
        seated = [0] * (TABLES + 1)
        same = {"M": [0] * (TABLES + 1), "F": [0] * (TABLES + 1)}
        options = []
        for i in range(1, GUESTS + 1):
            free, at = [], None
            for t in range(1, TABLES + 1):
                v = solver.value[x(i, t)]
                if v == 1:
                    at = t
                    break
                if v == 0:
                    free.append(t)
            if at:
                seated[at] += 1
                same[inst.gender[i]][at] += 1
            elif free:
                options.append((len(free), -degree[i], i, free))
        if options:
            _, _, i, free = min(options)
            g = same[inst.gender[i]]
            t = max(free, key=lambda t: (MAX_SAME_GENDER - g[t], SEATS - seated[t], -t))
            return x(i, t)
        for v in range(GUESTS * TABLES + 1, solver.n + 1):
            if solver.value[v] == 0:
                return -v
        return None

    return order


# ----------------------------------------------------------------------------- decode + check

def decode(model):
    tables = [[] for _ in range(TABLES)]
    for i in range(1, GUESTS + 1):
        for t in range(1, TABLES + 1):
            if model[x(i, t)]:
                tables[t - 1].append(i)
    return tables


def check(inst, tables):
    """Checks the plan directly against the ORIGINAL conditions (not against the formula)."""
    problems = []
    where = {}
    for t, people in enumerate(tables):
        for g in people:
            if g in where:
                problems.append(f"guest {g} at two tables")
            where[g] = t
        if len(people) != SEATS:
            problems.append(f"table {t + 1} has {len(people)} guests")
        m = sum(1 for g in people if inst.gender[g] == "M")
        if abs(m - (len(people) - m)) > 3:
            problems.append(f"table {t + 1}: {m} men, {len(people) - m} women")
    if len(where) != GUESTS:
        problems.append(f"{GUESTS - len(where)} guests without a table")
    for a, b in inst.apart:
        if where.get(a) == where.get(b):
            problems.append(f"{a} and {b} sit together")
    for a, b in inst.together:
        if where.get(a) != where.get(b):
            problems.append(f"{a} and {b} sit apart")
    return problems


# ----------------------------------------------------------------------------- main

def run(inst, time_limit, dimacs=None):
    men = sum(1 for g in range(1, GUESTS + 1) if inst.gender[g] == "M")
    print(f"=== {inst.name}: {men} men, {GUESTS - men} women, "
          f"{len(inst.together)} 'together' pairs, {len(inst.apart)} 'not together' pairs ===")
    reason = quick_unsat(inst)
    if reason:
        print(f"UNSAT before building the formula: {reason}\n")
        return False

    t0 = time.perf_counter()
    enc = encode(inst)
    t_enc = time.perf_counter() - t0
    print(f"Formula: {enc.top:,} variables ({GUESTS * TABLES} x(i,t) + {enc.top - GUESTS * TABLES:,} counter), "
          f"{len(enc.clauses):,} clauses, built in {t_enc:.2f} s")
    for group, count in enc.groups.items():
        print(f"  {group:<34}{count:>8,} clauses")
    if dimacs:
        write_dimacs(enc, dimacs)
        print(f"  DIMACS written to {dimacs}")

    solver = DPLL(enc.top, enc.clauses, make_seating_order(inst))
    t0 = time.perf_counter()
    try:
        sat = solver.solve(time_limit)
    except TimeoutError:
        print(f"DPLL: stopped after {time_limit} s\n")
        return False
    st = solver.stats
    print(f"DPLL: {'SAT' if sat else 'UNSAT'} in {time.perf_counter() - t0:.2f} s | {st['decisions']:,} seating decisions | "
          f"{st['propagations']:,} unit propagations | {st['backtracks']:,} backtracks")
    if not sat:
        print()
        return False

    tables = decode(solver.model())
    for t, people in enumerate(tables, 1):
        m = sum(1 for g in people if inst.gender[g] == "M")
        names = " ".join(f"{g}{inst.gender[g]}" for g in sorted(people))
        print(f"  T{t:<2} {m}M {len(people) - m}F | {names}")
    problems = check(inst, tables)
    print(f"Check against the original conditions: {'valid' if not problems else 'NOT VALID: ' + '; '.join(problems[:5])}\n")
    return not problems


def main():
    ap = argparse.ArgumentParser(description="Guest seating as SAT, solved with an own DPLL solver")
    ap.add_argument("instance", nargs="?", help="text file (G/T/N lines); without it: built-in instances")
    ap.add_argument("--random", nargs=3, type=int, metavar=("SEED", "TOGETHER", "APART"),
                    help="random satisfiable instance, e.g. --random 7 30 200")
    ap.add_argument("--dimacs", help="also write the CNF formula in DIMACS format to this file")
    ap.add_argument("--time-limit", type=float, default=120)
    a = ap.parse_args()

    if a.instance:
        run(parse_file(a.instance), a.time_limit, a.dimacs)
        return
    if a.random:
        seed, n_t, n_a = a.random
        run(generate(f"random seed={seed}", seed, n_t, n_a), a.time_limit, a.dimacs)
        return
    solved = 0
    for name, seed, n_t, n_a in BUILT_IN:
        solved += run(generate(name, seed, n_t, n_a), a.time_limit, a.dimacs)
    print(f"Result: {solved}/{len(BUILT_IN)} satisfiable instances solved and checked.\n")
    for inst in unsat_examples():
        run(inst, a.time_limit, None)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped by user.")
