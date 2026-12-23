# Artificial Intelligence 2026/27: Assignment 3 (Phase 3)

Solution for the [third semester assignment](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra3.md): **MiniMax** and **Alpha-Beta pruning** for chess.
Earlier phases: [`../faza1`](../faza1) (uninformed search), [`../faza2`](../faza2) (informed search, SAT, CSP, metaheuristics).

| Requirement | Where |
|---|---|
| Starting position, White and Black to move | [1](#1-the-position) |
| MiniMax | [3](#3-minimax) |
| Alpha-Beta pruning | [4](#4-alpha-beta-pruning) |
| Evaluation function | [5](#5-evaluation-function) |
| Best move, nodes, time, PV, score for both players | [6](#6-results) |
| Performance comparison, depths 1 to 4 | [7](#7-comparison-minimax-and-alpha-beta) |

Code: [`minimax_chess.py`](minimax_chess.py). Python 3.10+ and the library [`python-chess`](https://python-chess.readthedocs.io/), which is used **only for the rules** (reading the FEN, legal moves, make / unmake a move). The evaluation function, both algorithms and the move ordering are our own code.

### How to run

```bash
pip install -r requirements.txt

python3 minimax_chess.py                                  # both players, depths 1-4, all results
python3 minimax_chess.py --side black --depth 3           # one player, smaller depth
python3 minimax_chess.py --algorithm alphabeta --depth 6  # deeper, only Alpha-Beta
python3 minimax_chess.py --ordering                       # effect of the move ordering
python3 minimax_chess.py --check                          # self-checks
python3 minimax_chess.py --fen "<FEN>"                    # any other position
```

---

## 1. The position

```text
8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8 w - - 0 1

    a b c d e f g h
  8 . . . . . . . .
  7 . . . . . p k .
  6 . . . . . . p .
  5 . . . q . . . .
  4 . . . P . . . .
  3 . . . . . Q . .
  2 . . . . . P K .
  1 . . . . . . . .
```

Material is equal: queen and two pawns each. The two queens **attack each other** on the diagonal d5-f3, so it matters a lot who moves first. Black to move is the same FEN with `b` instead of `w`.

| | White to move | Black to move |
|---|---|---|
| Legal moves | **8** | **28** |
| Why | The queen is pinned: behind it, on the same diagonal, is the king on g2. It can only play Qe4 or Qxd5 | The black queen is not pinned and moves freely |
| Queen trade | The queen on d5 is **not protected**: Qxd5 wins it for free | The queen on f3 is **protected** by the king: Qxf3+ Kxf3 is only a trade |

## 2. The game as a search problem

| Element | In this assignment |
|---|---|
| State | Position of the pieces + side to move |
| Initial state | The FEN above |
| Actions | All legal moves |
| Players | White = **MAX**, Black = **MIN** |
| Terminal states | Checkmate, stalemate |
| Utility of a terminal state | Checkmate ±(100000 − moves from the root), stalemate 0 |
| Cut-off | At depth *d* the position is scored by the evaluation function |

One level of depth is one move of one player (a *ply*). The game tree of chess is far too large to reach the end of the game, so the search stops at depth *d* and the evaluation function **estimates** who is better.

There is only **one** score, always seen from White's side, in centipawns (100 = one pawn). White picks the largest score and Black the smallest.

The term "moves from the root" makes the program prefer a mate in 1 to a mate in 3. Draws by repetition and by the 50-move rule are not modelled, because they cannot occur within these depths.

## 3. MiniMax

Each player assumes that the opponent also plays the best move.

```text
MINIMAX(position, depth):
    if checkmate or stalemate:  return its utility
    if depth = 0:               return EVALUATE(position)
    if White to move:           return the MAXIMUM of MINIMAX(child, depth-1) over all moves
    if Black to move:           return the MINIMUM of MINIMAX(child, depth-1) over all moves
```

The search is depth-first. With branching factor *b* and depth *d*, time is O(b^d) and memory O(b·d). Besides the score, the function returns the **principal variation** (PV): the best move followed by the best line of the child it leads to.

## 4. Alpha-Beta pruning

The same algorithm, but it carries two numbers down the tree:

- **alpha**: the score White already has for sure,
- **beta**: the score Black already has for sure.

When **alpha ≥ beta**, the opponent has a better option higher in the tree and will never allow this position. The remaining moves cannot change the result, so they are skipped.

### Example from our own position (White to move, depth 2)

```text
White (MAX)
├── Qxd5  Black has 9 replies, ALL are examined, the minimum is +9.55 (Kh7)   -> alpha = +9.55
├── Qe4   first reply Qxe4+  = -9.53   ≤ alpha -> CUT, 27 replies skipped
├── Kh3   first reply Qxf3+  = -9.78   ≤ alpha -> CUT, 27 replies skipped
├── Kg3   first reply Qxf3+  = -9.74   ≤ alpha -> CUT, 27 replies skipped
├── Kh2   first reply Qxf3   = -9.86   ≤ alpha -> CUT, 27 replies skipped
├── Kh1   first reply Qxf3+  = -9.62   ≤ alpha -> CUT, 27 replies skipped
├── Kg1   first reply Qxf3   = -9.68   ≤ alpha -> CUT, 27 replies skipped
└── Kf1   first reply Qxf3   = -9.68   ≤ alpha -> CUT, 27 replies skipped
```

Take Qe4. After the reply Qxe4+ White has at most −9.53. Black may have something even better, but it does not matter: White already has +9.55 with Qxd5 and will not play Qe4.

Nodes: 1 root + 8 moves + 9 replies + 7 × 1 reply = **25**, instead of 1 + 8 + 9 + 7 × 28 = **214** with MiniMax. The result is identical.

### Move ordering

Pruning works best when the best move is examined **first**, because alpha and beta become tight early. With perfect ordering Alpha-Beta needs O(b^(d/2)); with the worst ordering nothing is cut and it stays O(b^d).

We order captures first: the most valuable captured piece, then the least valuable capturing piece (MVV-LVA), and promotions. Both algorithms use the **same order**, so the pruning is the only difference between them.

| Alpha-Beta nodes | depth 1 | depth 2 | depth 3 | depth 4 |
|---|---:|---:|---:|---:|
| White, no ordering | 9 | 25 | 292 | 756 |
| White, ordering | 9 | 25 | 140 | **450** |
| Black, no ordering | 29 | 173 | 2,652 | 21,361 |
| Black, ordering | 29 | 88 | 677 | **3,268** |

## 5. Evaluation function

Score = sum over the four terms of (White − Black). The weights are chosen by hand: material dominates and the other terms decide between positions with equal material.

| # | Term | What is counted |
|---|---|---|
| 1 | **Material** | Pawn 100, knight 320, bishop 330, rook 500, queen 900 |
| 2 | **Position of the pieces** | Pieces closer to the centre and pawns further forward get a bonus. The king gets it too, when the enemy has few pieces left |
| 3 | **King safety** | +10 for each own pawn next to the king, −8 for each square around the king that the enemy attacks |
| 4 | **Positional advantage** | +2 for each square a piece can reach (mobility), +10 to +120 for a passed pawn, −12 for an isolated pawn |

Terms 2 and 3 depend on the enemy's pieces. While the enemy has a queen, the king needs protection and king safety counts in full. Once only pawns are left, safety counts 0 and an active king in the centre is rewarded.

Evaluation of the starting position, before any search:

| Term | White | Black | Difference |
|---|---:|---:|---:|
| Material | 1100 | 1100 | 0 |
| Position of the pieces | 16 | 14 | +2 |
| King safety | 2 | 4 | −2 |
| Positional advantage | 35 | 40 | −5 |
| **Total** | | | **−5** |

The static evaluation says "equal" (−0.05 pawns). It does not see that the queens attack each other; only the search finds that.

## 6. Results

Depth 4; MiniMax and Alpha-Beta give the same move, score and PV.

| | White to move | Black to move |
|---|---|---|
| **Best move** | **Qxd5** | **Qxd4** |
| **Evaluation score** | +9.61 (White is winning) | −1.08 (Black is about a pawn better) |
| **Principal variation** | 1. Qxd5 f5 2. f4 Kh7 | 1... Qxd4 2. Kh3 Qd7+ 3. Qf5 |
| **Nodes**, MiniMax / Alpha-Beta | 109,986 / 450 | 289,748 / 3,268 |
| **Time**, MiniMax / Alpha-Beta | 4,022.1 ms / 13.1 ms | 10,807.5 ms / 111.3 ms |

**White:** Qxd5 wins the unprotected queen. Every other move loses White's own queen or leaves White clearly worse.

**Black:** the trade Qxf3+ Kxf3 keeps the material equal, while Qxd4 wins a pawn, keeps the queens and removes White's passed pawn.

Alpha-Beta alone also reaches depth 6 (11,009 nodes for White, 140,599 for Black) and both best moves stay the same.

### The horizon effect

Black's best move **changes** between depth 1 and depth 2:

| Depth | Best move | Score | What the program sees |
|---:|---|---:|---|
| 1 | Qxf3+ | −9.66 | "I win a queen". The search stops before the reply Kxf3 |
| 2 | Qxd4 | +0.03 | It sees Kxf3, so the trade wins nothing |
| 3 | Qxd4 | −2.45 | The line ends with the capture Qxf2+; White's recapture is beyond the horizon |
| 4 | Qxd4 | −1.08 | |

The search cannot see past its last move. For the same reason the **last** move of a PV is not reliable: the PV above ends with 3. Qf5, which simply loses the queen to 3... gxf5, one move beyond depth 4. The usual remedy is *quiescence search* (continue with captures until the position is quiet). It is not part of the assignment and would change the node counts per depth, so it is left out.

### Is "best move" really best?

The score is an estimate, not a proof. After 1... Qxd4 seven pieces are left, and such endgames are solved exactly in the [Syzygy tablebases](https://syzygy-tables.info/?fen=8/5pk1/6p1/8/3q4/5Q2/5PK1/8_w_-_-_0_2): the position is a **theoretical draw**, and so is the one after 1... Qxf3+ 2. Kxf3. So Qxd4 is the best move according to our evaluation (an extra pawn), but it is not a forced win.

## 7. Comparison: MiniMax and Alpha-Beta

Real results of `python3 minimax_chess.py` (Python 3.10). The number of nodes includes the root and is the same on every computer; the times are not.

### White to move

| Search Depth | Algorithm | Nodes Explored | Execution Time (ms) | Best Move | Score | Nodes saved |
|:---:|:---|---:|---:|:---:|---:|---:|
| **1** | MiniMax | 9 | 0.4 | Qxd5 | +9.53 | |
| **1** | Alpha-Beta | 9 | 0.3 | Qxd5 | +9.53 | 0.0% |
| **2** | MiniMax | 214 | 8.0 | Qxd5 | +9.55 | |
| **2** | Alpha-Beta | 25 | 0.9 | Qxd5 | +9.55 | 88.3% |
| **3** | MiniMax | 4,547 | 165.3 | Qxd5 | +9.68 | |
| **3** | Alpha-Beta | 140 | 4.8 | Qxd5 | +9.68 | 96.9% |
| **4** | MiniMax | 109,986 | 4,022.1 | Qxd5 | +9.61 | |
| **4** | Alpha-Beta | 450 | 13.1 | Qxd5 | +9.61 | **99.6%** |

### Black to move

| Search Depth | Algorithm | Nodes Explored | Execution Time (ms) | Best Move | Score | Nodes saved |
|:---:|:---|---:|---:|:---:|---:|---:|
| **1** | MiniMax | 29 | 1.1 | Qxf3+ | −9.66 | |
| **1** | Alpha-Beta | 29 | 1.1 | Qxf3+ | −9.66 | 0.0% |
| **2** | MiniMax | 508 | 19.0 | Qxd4 | +0.03 | |
| **2** | Alpha-Beta | 88 | 3.0 | Qxd4 | +0.03 | 82.7% |
| **3** | MiniMax | 12,720 | 472.3 | Qxd4 | −2.45 | |
| **3** | Alpha-Beta | 677 | 24.1 | Qxd4 | −2.45 | 94.7% |
| **4** | MiniMax | 289,748 | 10,807.5 | Qxd4 | −1.08 | |
| **4** | Alpha-Beta | 3,268 | 111.3 | Qxd4 | −1.08 | **98.9%** |

### Principal variations (identical for both algorithms)

| Depth | White to move | Black to move |
|:---:|---|---|
| 1 | 1. Qxd5 | 1... Qxf3+ |
| 2 | 1. Qxd5 Kh7 | 1... Qxd4 2. Qxf7+ |
| 3 | 1. Qxd5 f6 2. f4 | 1... Qxd4 2. Kh2 Qxf2+ |
| 4 | 1. Qxd5 f5 2. f4 Kh7 | 1... Qxd4 2. Kh3 Qd7+ 3. Qf5 |

### Chart: nodes explored

Logarithmic scale: five more blocks = 10 times more nodes.

```text
White to move
  1  MiniMax    █████                          9
  1  Alpha-Beta █████                          9
  2  MiniMax    ████████████                   214
  2  Alpha-Beta ███████                        25
  3  MiniMax    ██████████████████             4,547
  3  Alpha-Beta ███████████                    140
  4  MiniMax    █████████████████████████      109,986
  4  Alpha-Beta █████████████                  450

Black to move
  1  MiniMax    ███████                        29
  1  Alpha-Beta ███████                        29
  2  MiniMax    ██████████████                 508
  2  Alpha-Beta ██████████                     88
  3  MiniMax    █████████████████████          12,720
  3  Alpha-Beta ██████████████                 677
  4  MiniMax    ███████████████████████████    289,748
  4  Alpha-Beta ██████████████████             3,268
```

### What the numbers show

1. **Same result.** Score, best move and PV are equal in every row. Alpha-Beta only skips what cannot matter.
2. **Depth 1 saves nothing.** Every move of the root must be looked at once, so there is nothing to cut.
3. **The saving grows with depth.** At depth 4 Alpha-Beta visits 99.6% (White) and 98.9% (Black) fewer nodes and is about 306 and 97 times faster.
4. **Effect of depth.** From depth 3 to 4 the MiniMax tree grows 24.2 times (White) and 22.8 times (Black). Alpha-Beta grows only 3.2 and 4.8 times.
5. **White saves more than Black.** For White the best move, Qxd5, is a capture, is examined first and is far better than the rest, so the other moves are refuted at once. For Black the first capture examined is Qxf3+, which is not the best move, and the scores are closer together.

## 8. Checks

`python3 minimax_chess.py --check` tests the program on the two given positions and 58 random positions reached from them (134 searches, depths 1 to 3):

| Check | Result |
|---|---|
| MiniMax visits exactly the full game tree (counted separately, without evaluation) | 134/134 |
| Alpha-Beta returns the same score, best move and PV as MiniMax | 134/134 |
| The position at the end of the PV has exactly the score of the root | 134/134 |
| The evaluation is symmetric: with colours swapped, the sign changes | 60/60 |
| Mate in one is found, stalemate is 0 | ok |

## 9. Conclusion

The optimal moves at depth 4 are **Qxd5** for White and **Qxd4** for Black. The experiments confirm that Alpha-Beta pruning reduces the number of explored nodes, keeps the result of MiniMax, and is therefore far more efficient. The saved time can be used to search deeper: Alpha-Beta reaches depth 6 for Black with 140,599 nodes, fewer than MiniMax needs for depth 4.
