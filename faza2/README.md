# Artificial Intelligence 2026/27: Assignment 2 (Phase 2)

Solutions for the [second semester assignment](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra2.md).
Phase 1 (Assignment 1, uninformed search) is in [`../faza1`](../faza1).

| # | Problem | Method | Code |
|---|---|---|---|
| 1 | Blocked N-Queens | A* with an admissible heuristic | [`blocked_nqueens.py`](problemi1_blocked_nqueens/blocked_nqueens.py) |
| 2 | Seating 100 guests | SAT formula + own DPLL solver | [`sat_seating.py`](problemi2_sat_seating/sat_seating.py) |
| 3 | Killer Sudoku | CSP: backtracking, forward checking, MRV, propagation | [`killer_sudoku.py`](problemi3_killer_sudoku/killer_sudoku.py) |
| 4 | Torso Decompositions | Metaheuristics: GRASP + simulated annealing | [`torso.py`](problemi4_torso/torso.py) |

Python 3.10+, no external libraries.

---

## Problem 1: Blocked N-Queens (A*)

> An N×N board, N queens, and some **blocked** squares that cannot hold a queen. Place the N queens on non-blocked squares so that no two queens share a row, a column or a diagonal.
> ([problem description](https://dtai.cs.kuleuven.be/events/ASP-competition/Benchmarks/BlockedQueens.shtml))

**Requirements:**
1. Apply A* to solve the problem.
2. Define at least three heuristics.
3. Propose an admissible heuristic based on the results of (2).

Input and output use the official format:

```
input:  num(1). num(2). num(3). num(4). block(1,1). block(2,2). block(4,3).
output: queen(1,3). queen(2,1). queen(3,4). queen(4,2).
```

---

### 1. Requirement 1: A*

#### 1.1 Why not "place the queens row by row"?

The first idea: the state is "queens in the first k rows", an action places the queen of the next row, and every queen costs 1. But then **every** solution costs exactly N. With the natural heuristic h = N − k (queens still to place):

$$f = g + h = k + (N - k) = N \quad \text{for every node}$$

All nodes have the same f, so A* cannot tell them apart and behaves like plain backtracking. A guiding heuristic, admissibility and optimality would all be meaningless. So we use a model where the cost really differs between paths.

#### 1.2 Model used: complete state + repair

We start with a full (wrong) board and **repair** it with as few moves as possible.

| Component | Definition |
|---|---|
| **State** | the column of the queen in every row (one queen per row, so two queens are never in the same row) |
| **Start state** | every row gets a queen on a random free (non-blocked) cell |
| **Action** | move the queen of one row to another free cell of the same row |
| **Cost** | 1 per move; g = number of moves made so far |
| **Goal test** | no two queens share a column or a diagonal |

A* now looks for the **shortest repair**: the smallest number of moves that turns the start board into a solution. This is a real optimisation problem where g, h and admissibility all matter.

**Search space.** Every row chooses one of its free cells, so there are at most N^N states (8^8 ≈ 17 million for N = 8). From one state there are about N·(N − 1) possible moves.

#### 1.3 The conflict graph

All heuristics look at the same picture of the current board: the **queens are nodes**, and every pair of queens that attack each other is an **edge** (an *attacking pair*). We write **E** for the number of attacking pairs and **Δ** for the largest number of conflicts of a single queen. The goal is a board with no edges.

#### 1.4 The A* algorithm

$$f(n) = g(n) + h(n)$$

- g(n): number of moves from the start to n (known exactly).
- h(n): estimate of the moves still needed from n to a solution.
- h\*(n): the **real** smallest number of moves from n (unknown).

Steps:
1. OPEN (a priority queue ordered by f) holds the start state.
2. Take the state with the **smallest f** out of OPEN (ties: smaller h first).
3. If it has no conflicts, stop: its g is the optimal number of moves.
4. Otherwise generate all moves. For each new state compute g, h, f and put it into OPEN, or update it if it was already reached with a larger g.
5. Go back to step 2. If OPEN becomes empty, there is no solution.

The goal test happens when a state is **taken out** of OPEN, not when it is generated, because a cheaper path to a goal can still be waiting in OPEN.

**Properties:** A* is **complete** (finite state space, positive costs) and **optimal if h is admissible**, i.e. h never overestimates: h(n) ≤ h\*(n) for every n. The weak point is **memory**: every generated state is kept.

---

### 2. Requirement 2: three heuristics

**Running example:** the start board of the official instance (seed 0).

```
X . Q .      columns of the queens: 3, 3, 1, 2
. X Q .      attacking pairs: queens 1-2 same column, 1-3 diagonal, 3-4 diagonal
Q . . .      E = 3 pairs, conflicts per queen: 2, 1, 2, 1, so Δ = 2
. Q X .      real optimum: h* = 2 moves (row 2: 3 → 1, row 3: 1 → 4)
```

#### h1: number of attacking pairs

**Idea:** every attacking pair is one problem to fix, so more pairs means further from the goal. h1 = E.

**Admissible? No.** One move can fix several pairs at once. If queen A attacks B and C, but B and C do not attack each other, then h1 = 2, yet **one** move of A fixes both, so h\* = 1.
In the running example: h1 = 3 > h\* = 2.

#### h2: number of attacked queens

**Idea:** count the queens that have at least one conflict.

**Admissible? No.** It counts **both** queens of a pair. If only A and B attack each other, h2 = 2, but moving one of them is enough, so h\* = 1.
In the running example: all 4 queens are attacked, so h2 = 4 > h\* = 2.

#### h3: pairs divided by the largest number of conflicts

$$h_3 = \left\lceil \frac{E}{\Delta} \right\rceil$$

**Idea:** one move changes one queen, and one queen is in at most Δ pairs, so one move removes at most Δ pairs.

**Admissible? Yes.** The proof uses a simple observation that we also need for requirement 3.

> **Observation (moved queens touch every conflict).** Look at the queens that are moved at least once on the way to a solution. If an attacking pair had **neither** of its queens moved, both would stay where they are and still attack each other at the end, which is impossible. So every attacking pair has at least one moved queen, and the number of moves is at least the number of moved queens.

**Proof for h3.** Every attacking pair contains a moved queen, and every queen is in at most Δ pairs. So the moved queens can "cover" at most (number of moved queens) × Δ pairs, and they must cover all E pairs. Hence at least E / Δ queens must move, and the real number of moves is at least ⌈E / Δ⌉ = h3.

In the running example: h3 = ⌈3 / 2⌉ = 2 ≤ h\* = 2.

**Baseline h0 = 0.** For comparison: with h = 0 we have f = g and A* becomes **Uniform Cost Search**, an uninformed method. It is admissible, but it gives no direction at all.

#### Summary

| Heuristic | What it counts | Admissible | Running example (h* = 2) |
|---|---|---|---|
| h0 | nothing (0) | yes (trivially) | 0 |
| h1 | attacking pairs | **no** | 3 (overestimates) |
| h2 | queens with a conflict | **no** | 4 (overestimates) |
| h3 | ⌈pairs / most conflicts of one queen⌉ | **yes** | 2 |

---

### 3. Requirement 3: the proposed admissible heuristic

#### 3.1 What the heuristics of (2) show

The analysis of section 2 gives a clear picture of the strong and weak points of each heuristic.

**h1 and h2 overestimate.** In the running example h1 = 3 and h2 = 4, while the real optimum is 2. An overestimating heuristic makes a good state look worse than it is, so A* can take a longer path out of OPEN first. A* with h1 or h2 therefore **loses its guarantee of the optimal number of moves**. The reason is the same in both cases: they count **more than the number of queens that really have to move**.
- h1 fails when one queen is a "hub": a queen that attacks many others is counted once per pair, but one move of it fixes all those pairs.
- h2 fails when conflicts come in pairs: it counts both queens of a pair, but moving one of them is enough.

**h3 never overestimates, but it can be weak.** One queen with many conflicts makes Δ large, and then h3 becomes small. Example: one queen attacks 4 others, and there are two more separate attacking pairs. Then E = 6, Δ = 4, h3 = ⌈6/4⌉ = 2, but at least **3** moves are needed (the hub, plus one queen from each separate pair). A weak heuristic gives A* little direction, so it expands more states.

**h0 never overestimates, but gives no information.** A* becomes Uniform Cost Search: it expands in all directions in the order of g, without any idea where the goal is.

**What we want:** a heuristic that, like h1 and h2, counts the conflicts that need **separate** moves, but, unlike them, **never counts one move twice**. The examples show exactly what to count: conflicts that **share no queen**, because each of them needs its own move.

#### 3.2 Deriving the new heuristic

A set of attacking pairs in which no queen appears twice is called a **matching**. The largest such set (the **maximum matching**) is exactly "the most conflicts that share no queen".

**The proposed heuristic:**

$$\boxed{\,h_4 = \max\big(\text{size of a maximum matching},\ h_3\big)\,}$$

#### 3.3 Proof that h4 is admissible

1. Every pair of the matching needs **at least one** of its two queens to be moved (observation above).
2. The pairs of a matching share no queen, so a single move can never fix two of them.
3. So the number of moves is at least the number of pairs in the matching.
4. h3 is admissible too (section 2), and the **maximum of admissible heuristics is admissible**. So h4 never overestimates. ∎

**Dominance.** h4 is at least as large as both of its parts in every state, and both are admissible, so h4 **dominates** them: A* with h4 never needs more expansions than with either part. Neither part is always the larger one: in a triangle of conflicts the matching has size 1 but h3 = ⌈3/2⌉ = 2; in the hub example of section 3.1 the matching has size 3 (one pair with the hub, plus the two separate pairs) but h3 = 2. That is why the maximum is taken.

**Relaxation view.** h4 is the cost of a relaxed (easier) problem: we ignore that moving a queen can create new conflicts and only count separate conflicts that surely need a move. An easier problem can never cost more than the real one.

**Running example:** the pairs 1-2 and 3-4 share no queen, so the matching has size 2 and h4 = max(2, 2) = 2, exactly the real optimum, while h1 = 3 and h2 = 4 overestimate.

---

### 4. Before the search: quick unsolvability checks

On an unsolvable instance A* has to go through the **whole** state space before OPEN becomes empty. So obvious cases are detected first:
- a row or a column is fully blocked;
- **rook relaxation:** ignoring the diagonals, every row still needs its own free column. If the rows cannot all get different free columns (a bipartite matching rows ↔ columns smaller than N), there is no solution.

These are only necessary conditions. Dead ends that come from the diagonals alone (e.g. rows 1 and 2 only have columns 3 and 4) are found by A* itself.

---

### 5. Implementation and results

[`blocked_nqueens.py`](problemi1_blocked_nqueens/blocked_nqueens.py) implements the model of section 1.2, A* of section 1.4 and the proposed heuristic h4. The maximum matching is computed exactly with a small memoised search over subsets of queens. Every solution is checked by an independent validator (no queen on a blocked cell, no attacking pair).

The random instances get a **planted solution** first, and only cells outside it are blocked, so they are always solvable.

| Instance | N | Blocked | Moves (optimal) | Expanded | Generated | Time |
|---|---|---|---|---|---|---|
| official example | 4 | 3 | 2 | 2 | 17 | < 0.01 s |
| random-6 | 6 | 7 | 4 | 40 | 570 | < 0.01 s |
| random-8 | 8 | 10 | 4 | 98 | 3,080 | 0.02 s |
| random-10 | 10 | 15 | 5 | 157 | 9,312 | 0.07 s |
| random-12 | 12 | 14 | 5 | 125 | 12,557 | 0.11 s |

**Limits.** A* keeps every generated state in memory, and the work grows exponentially with the number of moves needed. With h4, N = 14 still works: `--random 14 0.1 --seed 5` needs 8 moves, 4,186 expanded and 520,328 generated states, about 10 s. For much larger boards, local search (min-conflicts) is the practical tool. A* is used here because it guarantees the optimal repair.

### How to run

```bash
cd faza2/problemi1_blocked_nqueens
python3 blocked_nqueens.py
```

| Command | What it does |
|---|---|
| `python3 blocked_nqueens.py` | official example + built-in instances |
| `python3 blocked_nqueens.py instance.lp` | file in the official num/block format |
| `python3 blocked_nqueens.py "num(1). num(2). num(3). num(4). block(1,1)."` | instance given directly as text |
| `python3 blocked_nqueens.py --random 10 0.15 --seed 7` | random solvable instance (N = 10, 15 % blocked) |
| `python3 blocked_nqueens.py --seed 3` | another random start board |

---

## Problem 2: Seating 100 guests (SAT)

> 100 guests are invited to a party and sit at 10 tables with 10 chairs each. Given: a list of pairs that **cannot** sit at the same table, a list of pairs that **must** sit at the same table, and the gender of every guest. The gender difference may not be larger than ±3. Seat the guests so that all conditions hold.

**Requirement:** define the SAT formula that solves this problem.

### 1. What SAT is

A **SAT** problem asks: is there a way to give every Boolean variable the value true or false so that a formula becomes true? A solver either returns such an assignment (**SAT**) or proves that none exists (**UNSAT**).

Solvers expect the formula in **CNF** (conjunctive normal form):

| Term | Meaning | Example |
|---|---|---|
| **Literal** | a variable or its negation | $x$, $\neg x$ |
| **Clause** | literals joined with OR; true if **at least one** literal is true | $(\neg a \lor \neg b)$ = "not both" |
| **CNF** | clauses joined with AND; **every** clause must be true | $(a \lor b) \land (\neg a \lor \neg b)$ |

So the whole job is: translate every condition of the problem into clauses.

### 2. Data

| Symbol | Meaning |
|---|---|
| $G = \{1, \dots, 100\}$ | guests |
| $T = \{1, \dots, 10\}$ | tables, 10 chairs each |
| $A \subseteq G \times G$ | pairs that must **not** sit together |
| $B \subseteq G \times G$ | pairs that **must** sit together |
| $M, F \subseteq G$ | men and women (given data, **not** variables) |

### 3. Variables

The only question is "who sits at which table". The chair inside a table does not matter, so it needs no variable.

$$x_{i,t} = \text{true} \iff \text{guest } i \text{ sits at table } t \qquad i \in G,\ t \in T$$

That gives $100 \times 10 = 1000$ variables. In the code $x_{i,t}$ has number $(i-1) \cdot 10 + t$, so the variables are $1..1000$.

### 4. Constraints as clauses

**K1. Every guest sits at at least one table** (100 clauses):

$$\bigwedge_{i \in G} \Big( x_{i,1} \lor x_{i,2} \lor \dots \lor x_{i,10} \Big)$$

**K2. Every guest sits at at most one table** (100 · 45 = 4,500 clauses). "Not at table $t$ and table $u$ at the same time":

$$\bigwedge_{i \in G}\ \bigwedge_{t < u} \big( \neg x_{i,t} \lor \neg x_{i,u} \big)$$

K1 and K2 together: every guest sits at **exactly one** table.

**K3. Pairs that must not sit together** (10 clauses per pair):

$$\bigwedge_{(a,b) \in A}\ \bigwedge_{t \in T} \big( \neg x_{a,t} \lor \neg x_{b,t} \big)$$

**K4. Pairs that must sit together** (20 clauses per pair). $x_{a,t} \leftrightarrow x_{b,t}$ written as two implications, and $p \rightarrow q$ is the clause $(\neg p \lor q)$:

$$\bigwedge_{(a,b) \in B}\ \bigwedge_{t \in T} \big( \neg x_{a,t} \lor x_{b,t} \big) \land \big( x_{a,t} \lor \neg x_{b,t} \big)$$

**K5. At most 10 guests per table.**

$$\forall t \in T:\quad \sum_{i \in G} x_{i,t} \le 10$$

"At most" is enough, "exactly 10" follows by itself: every guest sits at exactly one table (K1, K2), so there are 100 seatings in total. With 10 tables of at most 10 each, the only way to fit 100 is **exactly 10** at every table.

**K6. Gender balance.** We read the ±3 rule **per table**: at every table the number of men and the number of women differ by at most 3. A table has exactly 10 guests, so the possible splits are 5–5, 6–4 and 4–6 (a 7–3 split would already differ by 4).

So "±3" means **4 to 6 men and 4 to 6 women** at every table. This is written with two "at most" constraints, because "at most 6 men" already forces "at least 4 women" and vice versa:

$$\forall t \in T:\quad \sum_{i \in M} x_{i,t} \le 6 \qquad \text{and} \qquad \sum_{i \in F} x_{i,t} \le 6$$

**K7. Symmetry breaking** (1 clause). The tables are identical, so every solution exists in $10! \approx 3.6$ million copies that only rename the tables. Fixing guest 1 at table 1 removes a factor of 10 of this freedom (only the $9!$ renamings of the other tables remain) without losing any solution:

$$( x_{1,1} )$$

**The formula:**

$$\boxed{\ F = K1 \land K2 \land K3 \land K4 \land K5 \land K6 \land K7\ }$$

### 5. "At most k" in CNF: the sequential counter

K5 and K6 are **counting** constraints, but a clause cannot count. The direct way is: "out of every 11 guests, at least one is not at table $t$". That needs $\binom{100}{11} \approx 1.4 \cdot 10^{14}$ clauses **per table**. Impossible.

**Sequential counter** (Sinz, 2005). For $\text{AtMost}_k(x_1, \dots, x_n)$ we add helper variables that count from left to right:

$$s_{i,j} = \text{true} \iff \text{among } x_1, \dots, x_i \text{ at least } j \text{ are true} \qquad (i = 1..n-1,\ j = 1..k)$$

The clauses say "the counter goes up when $x_i$ is true" and "the counter may not go above $k$":

| Clause | Meaning |
|---|---|
| $\neg x_1 \lor s_{1,1}$ | if $x_1$ is true, the count is at least 1 |
| $\neg s_{1,j}$ for $j > 1$ | after one variable the count cannot be 2 or more |
| $\neg x_i \lor s_{i,1}$ | if $x_i$ is true, the count is at least 1 |
| $\neg s_{i-1,j} \lor s_{i,j}$ | the count never goes down |
| $\neg x_i \lor \neg s_{i-1,j-1} \lor s_{i,j}$ | $x_i$ true and already $j-1$ before, so now $j$ |
| $\neg x_i \lor \neg s_{i-1,k}$ | **overflow**: already $k$ before, so $x_i$ may not be true |

**Size:** $(n-1) \cdot k$ helper variables and $2nk + n - 3k - 1$ clauses, instead of $\binom{n}{k+1}$.

**Small example:** $\text{AtMost}_2(x_1, x_2, x_3, x_4)$. Suppose $x_1 = x_2 = x_3 = \text{true}$:
1. $x_1$ true gives $s_{1,1}$ = true (count ≥ 1).
2. $x_2$ true and $s_{1,1}$ give $s_{2,2}$ = true (count ≥ 2).
3. $x_3$ true, but $s_{2,2}$ is true: the overflow clause $(\neg x_3 \lor \neg s_{2,2})$ is false. **Conflict**, so three true values are impossible, as wanted.

With only $x_1, x_3$ true the counter reaches 2 and stops; every clause can be satisfied.

### 6. Size of the formula

For the built-in instance party-1 (47 men, 53 women, 20 "together" pairs, 150 "not together" pairs):

| Part | Clauses |
|---|---|
| K1 at least one table | 100 |
| K2 at most one table | 4,500 |
| K3 not together (150 × 10) | 1,500 |
| K4 together (20 × 20) | 400 |
| K5 at most 10 per table: 10 × (2·100·10 + 100 − 30 − 1) | 20,690 |
| K6 at most 6 men / 6 women: 10 × (592 + 670) | 12,620 |
| K7 symmetry | 1 |
| **Total** | **39,811** |

Variables: 1,000 $x_{i,t}$ + 15,780 counter variables = **16,780**.

### 7. Checks before the formula

Some impossible instances can be recognised without a solver:
- **Gender in total:** every table needs 4 to 6 men, so the party needs **40 to 60 men**.
- **"Together" is transitive:** if $a$–$b$ and $b$–$c$ must sit together, then $a, b, c$ all sit together. The groups are built with *union-find*. A group with more than 10 guests, or more than 6 of one gender, is impossible. A pair inside one group that is also in the "not together" list is a contradiction.
- **Too few possible table-mates:** if a guest may not sit with more than 90 others, fewer than 10 people can share their table.

### 8. The solver: DPLL (own implementation)

**DPLL** is backtracking over the variables, made strong by **unit propagation**:

1. **Unit propagation:** if all literals of a clause are false except one unassigned literal, that literal **must** be true. Example: guest 5 must sit with guest 9, and guest 5 was seated at table 3. The clause $(\neg x_{5,3} \lor x_{9,3})$ then forces $x_{9,3}$ = true, which through K2 forces guest 9 away from all other tables, and so on.
2. **Decision:** if nothing is forced, choose a variable and a value.
3. **Conflict:** if a clause has all literals false, undo back to the last decision and try the other value. If no decision is left, the formula is **UNSAT**.

**Two watched literals:** every clause watches two of its literals that are not false. A clause is looked at only when one of its watched literals becomes false, so propagation does not scan all 40,000 clauses after every step.

**Decision heuristic:**
- **Which guest:** the one with the **fewest tables still possible** ("fail first", the same idea as MRV in CSP).
- **Which table:** the possible table with the **most free chairs for their gender**, so the tables stay balanced and the capacity and gender limits are hit as late as possible.

Counter variables are not decided: unit propagation sets them, and the few that stay free at the end are set to false.

**Why DPLL and not GSAT / WalkSAT:** DPLL is **complete**: it finds a solution if one exists and can prove UNSAT. GSAT and WalkSAT are local search methods: they can be fast at finding a solution, but they can never prove that none exists, and here they would also have to flip thousands of counter variables.

### 9. Results

Every plan is decoded from the model and **checked again directly against the original conditions** (10 guests per table, 4–6 of each gender, all pairs), independently of the formula.

| Instance | Men | Together | Not together | Result | Seating decisions | Unit propagations | Backtracks | Time |
|---|---|---|---|---|---|---|---|---|
| party-1 | 47 | 20 | 150 | SAT ✓ | 78 | 15,554 | 0 | 0.2 s |
| party-2 | 45 | 30 | 300 | SAT ✓ | 68 | 15,600 | 0 | 0.2 s |
| party-3 | 48 | 40 | 500 | SAT ✓ | 57 | 15,564 | 0 | 0.2 s |
| `--random 12 50 1200` | 52 | 50 | 1,200 | SAT ✓ | 30 | 22,525 | 11 | 0.3 s |
| `--random 16 20 3000` | 50 | 20 | 3,000 | SAT ✓ | 10 | 15,711 | 1 | 0.2 s |
| `--random 22 100 4000` | 47 | 100 | 4,000 | SAT ✓ | 8 | 15,626 | 0 | 0.2 s |
| unsat-1 | 47 | 22 | 151 | UNSAT (before solving: chain $3$–$4$–$5$ together, but $3$–$5$ apart) | | | | |
| unsat-2 | 47 | 20 | 91 | UNSAT (before solving: guest 7 may not sit with 91 others) | | | | |

The random instances get a **planted solution** first ("together" pairs are taken inside a planted table, "not together" pairs across planted tables), so they are always satisfiable.

**Observation:** the more "not together" pairs, the **fewer** decisions are needed (78 down to 8). Every extra clause gives unit propagation more to work with, and propagation seats most guests by itself.

**Limits.** DPLL is complete, but proving UNSAT can take exponential time. A typical hard case is a counting argument ("91 guests for 9 tables of 10"): resolution-based solvers need exponentially many steps for such pigeonhole-like formulas. That is why the cheap checks of section 7 run first.

### How to run

```bash
cd faza2/problemi2_sat_seating
python3 sat_seating.py
```

| Command | What it does |
|---|---|
| `python3 sat_seating.py` | 3 satisfiable + 2 unsatisfiable built-in instances |
| `python3 sat_seating.py --random 12 50 1200` | random satisfiable instance: seed, "together" pairs, "not together" pairs |
| `python3 sat_seating.py instance.txt` | own instance, one fact per line: `G 5 M` (gender), `T 3 8` (together), `N 1 5` (not together) |
| `python3 sat_seating.py --dimacs seating.cnf` | also write the formula in the standard DIMACS format |

---

## Problem 3: Killer Sudoku (CSP)

> Solve Killer Sudoku ([sudoku.com/killer](https://sudoku.com/killer)) with Constraint Programming (CSP).

### 1. The rules

Killer Sudoku is a normal Sudoku plus **cages**:
- Every row, column and 3×3 box contains the digits 1–9 exactly once.
- The board is split into **cages** (groups of cells, drawn with dotted lines). Every cage shows a **sum**.
- The digits of a cage add up to its sum, and **no digit repeats inside a cage**.
- Easy puzzles have some given digits; expert puzzles usually have **none**, so all information comes from the cages.

### 2. Killer Sudoku as a CSP

A CSP is a triple $(X, D, C)$: variables, their domains and the constraints between them. A solution gives every variable a value from its domain so that all constraints hold.

| Part | Killer Sudoku |
|---|---|
| **Variables $X$** | $x_{r,c}$ for $r, c \in \{1..9\}$: the 81 cells |
| **Domains $D$** | $D(x_{r,c}) = \{1, \dots, 9\}$, or $\{g\}$ for a given digit $g$ |
| **Constraints $C$** | see below |

| | Constraint | Count |
|---|---|---|
| **C1** | $\text{AllDifferent}(x_{r,1}, \dots, x_{r,9})$ for every row $r$ | 9 |
| **C2** | $\text{AllDifferent}(x_{1,c}, \dots, x_{9,c})$ for every column $c$ | 9 |
| **C3** | $\text{AllDifferent}$ of the 9 cells of every 3×3 box | 9 |
| **C4** | $\text{AllDifferent}$ of the cells of every cage $K$ | one per cage |
| **C5** | $\sum_{(r,c) \in K} x_{r,c} = s_K$ for every cage $K$ with sum $s_K$ | one per cage |

An AllDifferent constraint is the same as a binary constraint $x_a \neq x_b$ for every pair of its cells. Rows, columns and boxes alone give the classic **810** binary constraints of Sudoku (every cell has 20 *peers*). The cages add their own pairs. The Sum constraint is a **global** constraint: it involves all cells of the cage at once.

**Search space.** Without any reasoning there are $9^{81} \approx 2 \cdot 10^{77}$ ways to fill the board. Constraint reasoning brings this down very fast (section 3).

### 3. Cage combinations: the first reasoning step

For a cage of $k$ cells with sum $s$, only some sets of $k$ **different** digits add up to $s$. They can be listed once at the start, for example (all from the expert puzzle):

| Cage | Possible digit sets | Consequence |
|---|---|---|
| 2 cells, sum 3 | {1, 2} | both cells ∈ {1, 2} |
| 2 cells, sum 17 | {8, 9} | both cells ∈ {8, 9} |
| 3 cells, sum 6 | {1, 2, 3} | all cells ∈ {1, 2, 3} |
| 2 cells, sum 5 | {1, 4}, {2, 3} | cells ∈ {1, 2, 3, 4} |
| 5 cells, sum 33 | {3,6,7,8,9}, {4,5,7,8,9} | 7, 8, 9 are surely in this cage |

During the search the list is filtered further: a combination stays possible only if it contains every digit already fixed in the cage and every cell of the cage can still take one of its digits. **Every cell may only keep the digits of the combinations that are still possible.**

### 4. The CSP techniques

All solvers are backtracking search. Each one adds one technique from the course to the previous one:

| Solver | Technique | What it does |
|---|---|---|
| **bt** | Backtracking | Fill the cells in a fixed order (row by row) with 1..9. A value is accepted if it does not break a constraint **with cells that are already filled** (no equal peer, partial cage sum still below the total, full cage sum equal to the total). On a dead end go back. |
| **fc** | + Forward checking | After each assignment, remove the value from the domains of all **unassigned peers** and filter the cage by its combinations. If some domain becomes **empty**, go back **immediately**, without first walking into that dead end. |
| **fc+mrv** | + MRV (dynamic ordering) | Choose the cell with the **fewest values left** ("fail first"). Ties: the cell with more peers. |
| **mac** | + Constraint propagation | After each assignment propagate **to a fixpoint** (AC-3 style): a cell with one value left removes it from all peers, which may leave another cell with one value, and so on; every changed cage is filtered by its combinations again. |

**Why forward checking is better than plain backtracking.** Backtracking notices a mistake only when it reaches the cell that has no valid value left, which can be many levels deeper. Everything in between is searched in vain. Forward checking sees the empty domain at the moment the mistake is made, and cuts the whole subtree at once.

**Why MRV helps.** A cell with only one or two values left is where a mistake shows up first. Deciding it early keeps the tree narrow; a cell with one value is not even a real choice.

**Why propagation helps.** One assignment starts a chain reaction (this cell → its peers → their cages → …). Often the chain fills most of the board without any guess.

### 5. Puzzles

One puzzle per level was taken from sudoku.com/killer (November 2026):

| Puzzle | sudoku.com id | Cages | Given digits |
|---|---|---|---|
| easy | #834 | 34 | 31 |
| medium | #1419 | 34 | 26 |
| hard | #1484 | 34 | 10 |
| expert | #564 | 34 | 0 |

**How they were copied.** sudoku.com draws the board on a canvas and offers no export. The **cage borders** were detected automatically from the pixels of that canvas (a dotted line between two neighbouring cells means "different cages"). The **sums and given digits** were read from the board by eye. Three checks guard against copying mistakes:
1. the cage sums must add up to **405** (= 9 rows × 45);
2. every cage must have at least one possible digit combination;
3. the solver must find **exactly one** solution, and that solution must pass an independent check of all rules. A single wrong sum or digit makes the puzzle unsolvable or ambiguous. (This check found one misplaced given digit in the medium puzzle while copying.)

### 6. Results

`python3 killer_sudoku.py` solves every puzzle with **mac** and then keeps searching for a **second** solution, to prove the solution is unique.

| Puzzle | Result | Nodes (incl. search for a 2nd solution) |
|---|---|---|
| easy | unique solution, valid | 0 (propagation alone) |
| medium | unique solution, valid | 0 (propagation alone) |
| hard | unique solution, valid | 0 (propagation alone) |
| expert | unique solution, valid | 8 |

**Comparison of the techniques** (`python3 killer_sudoku.py --compare`, first solution). A *node* is one value tried for one cell.

| Puzzle | bt | fc | fc+mrv | mac |
|---|---|---|---|---|
| easy | 444 | 53 | 50 | **0** |
| medium | 313 | 57 | 55 | **0** |
| hard | 2,697 | 130 | 71 | **0** |
| expert | 5,694,561 (≈ 4.8 s) | 46,570 | 282 | **5** |

**Reading the table:**
- On the expert puzzle (no givens), **forward checking** alone cuts the search by a factor of about **120** compared to plain backtracking.
- **MRV** cuts it by another factor of about **165**: choosing the right cell matters as much as checking ahead.
- With **propagation** the three easier puzzles are solved without a single guess, and the expert puzzle needs **5** nodes instead of 5.7 million.
- Every step is the same idea used more strongly: **detect dead ends as early as possible**.

### 7. Limits

Propagation here works on single values and on cage combinations. Stronger rules exist (for example "hidden singles" in a row, or the *rule of 45*: the cells of a row, column or box add up to 45, which humans use to find "innies" and "outies" of cages). They were not needed: with the techniques above even the expert puzzle needs only 5 nodes.

### How to run

```bash
cd faza2/problemi3_killer_sudoku
python3 killer_sudoku.py
```

| Command | What it does |
|---|---|
| `python3 killer_sudoku.py` | solve all 4 puzzles with mac and prove the solutions are unique |
| `python3 killer_sudoku.py --level expert` | only one puzzle (easy, medium, hard, expert) |
| `python3 killer_sudoku.py --compare` | compare bt, fc, fc+mrv and mac (~5 s) |
| `python3 killer_sudoku.py puzzle.json` | own puzzle: JSON with `cages` (9 strings of cage letters), `sums` (letter → sum) and optional `givens` (9 strings, `.` = empty) |

---

## Problem 4: Torso Decompositions (metaheuristics)

> Solve the problem [Torso Decompositions](https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About) (ESA Space Optimisation Competition SpOC 3, GECCO 2024) with metaheuristic algorithms.

### 1. The problem

**Input:** an undirected, connected graph $G$ with vertices $0, \dots, n-1$, given as a list of edges.

**Solution:** a vector $x = [p_1, \dots, p_n, t]$, a **permutation** of all vertices plus a **threshold** $t \in \{0, \dots, n-1\}$.

What the permutation does:
1. **Orientation:** every edge $\{u, v\}$ points from the vertex that comes first in the permutation to the other one.
2. **Fill-in:** scan the permutation from left to right. Whenever a vertex $u$ has two out-neighbours $v, w$ that are not connected, add the edge $\{v, w\}$ (oriented by the permutation). The new edges count for the later steps too.
3. **Torso:** the last $n - t$ vertices of the permutation. **Width** = the largest out-degree (including the new edges) of a vertex in the torso.

**Small example.** Graph with edges 0–1, 0–2, 1–3, 2–3, 3–4 and permutation $[0, 1, 2, 3, 4]$:

```
0 — 1            orientation: 0→1, 0→2, 1→3, 2→3, 3→4
|   |            vertex 0: out-neighbours {1, 2} are not connected → add 1→2
2 — 3 — 4        vertex 1: out-neighbours {2, 3} are connected; 2, 3, 4: nothing to do
```

| Vertex | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| Out-degree | 2 | 2 | 1 | 1 | 0 |

| t | Torso | Size $n - t$ | Width |
|---|---|---|---|
| 0 | 0 1 2 3 4 | 5 | 2 |
| 1 | 1 2 3 4 | 4 | 2 |
| 2 | 2 3 4 | 3 | 1 |
| 4 | 4 | 1 | 0 |

### 2. Two objectives, Pareto front and hypervolume

- **Maximise** the torso size $n - t$ (i.e. minimise $t$).
- **Minimise** the width.

The two objectives conflict: a larger torso usually has a larger width. So there is no single best solution, only **trade-offs**. A solution **dominates** another one if it is at least as good in both objectives and better in one. The non-dominated solutions form the **Pareto front**. In the example (4, 2) is dominated by (5, 2); the front is (5, 2), (3, 1), (1, 0).

ESA asks for **at most 20** solutions and measures them with the **hypervolume** (HV): picture every solution as a point (threshold t, width) and take the **area these points cover** up to a fixed reference point. The more of this area the front covers (big torsos with small widths), the better.

- **Our HV** (printed by the program, used during the search): reference point t = n, width = 501, divided by the whole box, so it is a number between 0 and 1 (larger is better).
- **ESA's score** (the leaderboard): the same idea with the reference point (width n, t = n), not normalised and with a minus sign, e.g. −4,800,000 (more negative is better). Important ESA rule: if **any** vertex of the whole permutation (also before t) has an out-degree above 500, that solution counts as width 501. The program prints this score too, and `--submit` writes the 20 solutions in ESA's JSON format for an official evaluation on their website.

### 3. Two key observations

**One permutation gives every $t$ at once.** The out-neighbours of a torso vertex come later in the permutation, so they are in the torso as well. So the width for threshold $t$ is just the largest out-degree from position $t$ to the end:

$$W(t) = \max_{p \ge t} \text{outdeg}(p)$$

The search therefore only has to look for good **permutations**; the best thresholds are read off afterwards.

**The fill-in can be computed fast.** Adding every missing pair is slow (up to ~500² pairs per vertex on the hard graph). The same result comes from the *elimination tree* trick of sparse matrix factorisation: when vertex $u$ is processed, its out-neighbours $H$ are handed only to the **first** of them, $q$ (smallest position): $H \setminus \{q\}$ becomes part of $q$'s out-neighbours. When $q$ is processed it hands its set on in the same way, so every pair of $H$ ends up connected. The sets are stored as **bitsets** (Python integers, bit $p$ = position $p$). One evaluation takes a few milliseconds (easy, medium) or about 0.06 s (hard).

This process is the classic *elimination game*: $W(0)$ is the width of an elimination ordering of the whole graph, an upper bound for the graph's **treewidth**.

### 4. Why metaheuristics

There are $n!$ permutations: about $10^{3664}$ for the easy graph and $10^{7160}$ for the hard one. Exact search is impossible, so we use **local search** with the elements from the course:

| Element | Here |
|---|---|
| **Representation** | a permutation of the vertices |
| **Initial solution** | greedy **min-degree** ordering, randomised (GRASP) |
| **Evaluation function** | fill-in → out-degrees → $W(t)$ for every $t$ → score (below) |
| **Neighbourhood** | move one vertex to another position (insert) |
| **Algorithm** | GRASP (restarts of the randomised greedy) + **simulated annealing** |

### 5. The algorithm

**Greedy min-degree.** Repeatedly take the vertex with the **smallest current degree**, put it next in the permutation and connect its remaining neighbours (fill-in). Its degree at that moment is exactly its out-degree, so the greedy keeps out-degrees small. Ties are broken at random, so every run gives a different ordering.

**GRASP (first half of the time).** Repeat the randomised min-degree construction many times; every ordering goes into the archive, the best one becomes the start of simulated annealing.

**Evaluation function of one permutation (minimised):**

score = (sum of the widths W(t) over all thresholds t) + (a small penalty for large out-degrees)

- **First part:** the smaller the widths for all torso sizes, the larger the hypervolume. Minimising this sum is the same as maximising the HV of all points of the permutation.
- **Second part** (sum of the squared out-degrees, scaled to be small): needed because of the **landscape**. W(t) is a maximum, and most moves do not change any maximum, so most neighbours have the **same** score (large flat plateaus). The small penalty still sees when a move lowers large out-degrees, so the search can tell which plateau moves go in the right direction.

**Simulated annealing (second half of the time).**
- **Move:** take a vertex and insert it at another position. In 70 % of the moves the vertex is one of the 20 positions with the **largest out-degree** (they define the width), otherwise any vertex. The new position is nearby (±30) or anywhere, 50/50.
- **Acceptance:** a better neighbour always; a worse one with probability $e^{-\Delta / T}$.
- **Temperature:** $T_0$ is set so that a typical small worsening (lower quartile of 30 sampled moves) is accepted with probability 0.2; then $T$ cools geometrically to 1 % of $T_0$.

**Archive.** For every $t$ the best width ever seen, from any evaluated permutation, is kept together with a permutation that reaches it. At the end the non-dominated points are taken, and **dynamic programming** chooses the at most 20 points with the largest hypervolume. Every chosen solution is checked again with the literal (slow) definition of the fill-in where the graph is small enough, and with the fast version on the hard graph.

### 6. Instances

| Instance | Vertices | Edges | Average degree | Max degree |
|---|---|---|---|---|
| easy | 1,357 | 2,280 | 3.4 | 7 |
| medium | 1,399 | 13,799 | 19.7 | 92 |
| hard | 2,426 | 253,895 | 209 | 538 |

The hard graph has two very different parts: half of the vertices have degree 14 or less, the other half 400 or more (a dense core). Min-degree eliminates the sparse part first, so the dense core ends up at the end of the permutation, inside every large torso.

### 7. Results

`python3 torso.py` (seed 1, 30 / 60 / 120 s per graph). Every column adds one step to the previous one; HV with reference point (n, 501), normalised:

| Instance | Random permutation | Greedy min-degree | + GRASP (first half) | + Simulated annealing |
|---|---|---|---|---|
| easy | 0.7830 (width 116) | 0.9565 (width 22) | 0.9604 (width 20, 339 runs) | **0.9606** |
| medium | 0.1715 (width 915) | 0.4801 (width 289) | 0.5125 (width 269, 450 runs) | **0.5133** |
| hard | 0.0988 (width 1353) | 0.1017 (width 499) | 0.1017 (width 499, 221 runs) | **0.1550** |

("width" = width of the whole graph, i.e. $t = 0$.) The time budget is given in seconds, so a faster or slower computer makes a few more or fewer moves and the last digits can differ slightly.

**Final Pareto fronts** (torso size, width), the 20 points chosen by hypervolume; all 60 solutions passed the independent check:

| Instance | Front |
|---|---|
| easy | (1357, 20), (162, 19), (22, 18), (20, 17), (17, 16), (16, 15), …, (3, 2), (2, 1) |
| medium | (1399, 269), (276, 259), (255, 246), (242, 233), (229, 221), (217, 211), (202, 198), …, (30, 29), (15, 14) |
| hard | (2407, 480), (2022, 475), (1828, 469), (1610, 465), (1380, 460), (960, 455), (682, 448), (429, 424), …, (66, 65), (33, 32) |

**Reading the results:**
- **The greedy start is essential.** A random permutation creates a huge fill-in (width 116 / 915 / 1353). Min-degree alone brings the width down to 22 / 289 / 499.
- **GRASP** (many randomised greedy runs) is the strongest step on the sparse graphs: it lowers the width of the whole graph to 20 (easy) and 269 (medium). On the hard graph every run ends at 499: the dense core always ends up at the end of the permutation.
- **Simulated annealing** brings little on easy and medium, but on the hard graph it raises the HV from 0.1017 to **0.1550** (+52 %). Moving the vertices with the largest out-degrees creates **intermediate torsos** that the greedy cannot produce, e.g. 2,022 vertices with width 475 or 960 vertices with width 455. Before, the only points were the whole graph (width 499) and the trivial small torsos (a torso of $s$ vertices always has width at most $s - 1$).
- On easy and medium most of the front is made of such trivial small torsos ($(s, s-1)$). Large torsos with a clearly smaller width than the whole graph are hard to find there: the dense part of the graph always has to be somewhere in the permutation.

**Limits.** Every move re-evaluates the whole permutation (0.06 s on the hard graph, so only ~2,700 moves in 60 s). An incremental evaluation (recompute only from the changed position on) and a faster language would allow many more moves. Other ideas: tabu search on the same neighbourhood, or a multi-objective method such as NSGA-II.

### How to run

```bash
cd faza2/problemi4_torso
python3 torso.py
```

The graphs are downloaded automatically into `data/` on the first run.

| Command | What it does |
|---|---|
| `python3 torso.py` | all three graphs (30 / 60 / 120 s) |
| `python3 torso.py easy --time 10` | one graph with another time budget |
| `python3 torso.py hard --submit hard.json` | also write the submission file in ESA's JSON format |
| `python3 torso.py --seed 7` | another random seed |
