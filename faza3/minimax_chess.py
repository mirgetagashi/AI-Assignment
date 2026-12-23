"""
MiniMax and Alpha-Beta pruning for chess (Assignment 3).

Position (the endgame given in the assignment, analysed with White AND with Black to move):
  8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8

Game tree (see README.md):
  state    = chess position (board + side to move)
  action   = legal move
  players  = White is MAX, Black is MIN
  terminal = checkmate or stalemate
  cut-off  = at the chosen depth the position gets a number from the evaluation function

The score is always seen from White's side, in centipawns (100 = one pawn):
positive = good for White, negative = good for Black.

The library python-chess is used ONLY for the rules (FEN, legal moves, make / unmake a move).
The evaluation function, MiniMax, Alpha-Beta and the move ordering are our own code.
"""
import argparse
import math
import random
import sys
import time

try:
    import chess
except ImportError:
    sys.exit("The library python-chess is missing. Install it with:  pip install chess")

ASSIGNMENT_FEN = "8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8 w - - 0 1"
INF = math.inf
MATE = 100_000          # much larger than any evaluation


# ----------------------------------------------------------------------------- evaluation

VALUE = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
         chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}

# how much a piece gains per step towards the centre
CENTRE = {chess.KNIGHT: 10, chess.BISHOP: 5, chess.ROOK: 2, chess.QUEEN: 3}
KING_CENTRE = 10

# bonus by rank, seen from the pawn's own side (index 0 = first rank)
PAWN_ADVANCE = [0, 0, 5, 10, 20, 35, 60, 0]
PASSED_PAWN = [0, 10, 15, 25, 45, 75, 120, 0]

PAWN_SHIELD = 10        # own pawn next to the king
KING_ZONE_ATTACK = 8    # square around the king attacked by the enemy
MOBILITY = 2            # square a piece can reach
ISOLATED_PAWN = 12      # no own pawn on the neighbouring files


def centrality(square):
    """0 on the edge of the board, 3 on the four central squares."""
    f, r = chess.square_file(square), chess.square_rank(square)
    return min(f, 7 - f, r, 7 - r)


def rank_from_own_side(square, color):
    r = chess.square_rank(square)
    return r if color == chess.WHITE else 7 - r


def threat_level(board, color):
    """How dangerous the enemy pieces are for the king of `color`: 0 (only pawns) .. 1 (queen or more)."""
    enemy = sum(VALUE[t] * len(board.pieces(t, not color))
                for t in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN))
    return min(1.0, enemy / VALUE[chess.QUEEN])


def material(board, color):
    """1. Material: the sum of the piece values."""
    return sum(v * len(board.pieces(t, color)) for t, v in VALUE.items())


def placement(board, color):
    """2. Position of the pieces: pieces and king towards the centre, pawns forward."""
    score = sum(bonus * centrality(sq) for t, bonus in CENTRE.items() for sq in board.pieces(t, color))
    score += sum(PAWN_ADVANCE[rank_from_own_side(sq, color)] for sq in board.pieces(chess.PAWN, color))
    # an active king is good only when the enemy has little left to attack it with
    score += (1 - threat_level(board, color)) * KING_CENTRE * centrality(board.king(color))
    return score


def king_safety(board, color):
    """3. King safety: own pawns next to the king, minus the attacked squares around it."""
    zone = board.attacks(board.king(color))                     # the (up to) 8 squares around the king
    shield = len(zone & board.pieces(chess.PAWN, color))
    attacked = sum(1 for sq in zone if board.is_attacked_by(not color, sq))
    return threat_level(board, color) * (PAWN_SHIELD * shield - KING_ZONE_ATTACK * attacked)


def positional(board, color):
    """4. Positional advantage: mobility, passed pawns, isolated pawns."""
    own = board.occupied_co[color]
    score = 0
    for t in CENTRE:
        for sq in board.pieces(t, color):
            score += MOBILITY * len(board.attacks(sq) - chess.SquareSet(own))
    own_files = [chess.square_file(sq) for sq in board.pieces(chess.PAWN, color)]
    enemy_pawns = [(chess.square_file(sq), rank_from_own_side(sq, color))
                   for sq in board.pieces(chess.PAWN, not color)]
    for sq in board.pieces(chess.PAWN, color):
        f, r = chess.square_file(sq), rank_from_own_side(sq, color)
        if not any(abs(ef - f) <= 1 and er > r for ef, er in enemy_pawns):
            score += PASSED_PAWN[r]                             # no enemy pawn can stop it
        if f - 1 not in own_files and f + 1 not in own_files:
            score -= ISOLATED_PAWN
    return score


TERMS = [("material", material), ("placement", placement),
         ("king safety", king_safety), ("positional", positional)]


def evaluate(board):
    """Sum of the four terms, White minus Black."""
    if board.is_insufficient_material():
        return 0
    return round(sum(term(board, chess.WHITE) - term(board, chess.BLACK) for _, term in TERMS))


def terminal_score(board, ply):
    """Checkmate or stalemate. A mate that is closer to the root is worth more."""
    if not board.is_check():
        return 0
    return -(MATE - ply) if board.turn == chess.WHITE else MATE - ply


# ----------------------------------------------------------------------------- move ordering

def ordered_moves(board):
    """Captures and promotions first: most valuable victim, then least valuable attacker."""
    def key(move):
        gain = 0
        if board.is_capture(move):
            victim = board.piece_type_at(move.to_square) or chess.PAWN      # empty square: en passant
            gain = 10 * VALUE[victim] - VALUE[board.piece_type_at(move.from_square)] + 1000
        if move.promotion:
            gain += 10 * VALUE[move.promotion]
        return -gain
    return sorted(board.legal_moves, key=key)                   # stable: equal moves keep their order


def unordered_moves(board):
    return list(board.legal_moves)


# ----------------------------------------------------------------------------- search

class Search:
    """Both algorithms return (score, principal variation) and count every visited node, the root included."""

    def __init__(self, moves=ordered_moves):
        self.moves = moves
        self.nodes = 0

    def leaf(self, board, depth, ply):
        """Score of the node if the search stops here, otherwise None."""
        if not any(board.generate_legal_moves()):
            return terminal_score(board, ply)
        if depth == 0:
            return evaluate(board)
        return None

    def minimax(self, board, depth, ply=0):
        self.nodes += 1
        score = self.leaf(board, depth, ply)
        if score is not None:
            return score, []

        maximizing = board.turn == chess.WHITE
        best, line = (-INF if maximizing else INF), []
        for move in self.moves(board):
            board.push(move)
            score, reply = self.minimax(board, depth - 1, ply + 1)
            board.pop()
            if (score > best) if maximizing else (score < best):
                best, line = score, [move] + reply
        return best, line

    def alphabeta(self, board, depth, alpha=-INF, beta=INF, ply=0):
        """alpha = what White already has for sure, beta = what Black already has for sure."""
        self.nodes += 1
        score = self.leaf(board, depth, ply)
        if score is not None:
            return score, []

        maximizing = board.turn == chess.WHITE
        best, line = (-INF if maximizing else INF), []
        for move in self.moves(board):
            board.push(move)
            score, reply = self.alphabeta(board, depth - 1, alpha, beta, ply + 1)
            board.pop()
            if (score > best) if maximizing else (score < best):
                best, line = score, [move] + reply
            if maximizing:
                alpha = max(alpha, best)
            else:
                beta = min(beta, best)
            if alpha >= beta:                                   # the opponent will never allow this node
                break
        return best, line


# ----------------------------------------------------------------------------- measuring

class Result:
    def __init__(self, board, depth, algorithm, moves=ordered_moves):
        self.depth, self.algorithm = depth, algorithm
        self.ms = INF
        for _ in range(3):                                      # best of 3 for the very short runs
            search = Search(moves)
            run = search.minimax if algorithm == "MiniMax" else search.alphabeta
            t0 = time.perf_counter()
            self.score, self.line = run(board, depth)
            self.ms = min(self.ms, (time.perf_counter() - t0) * 1000)
            if self.ms > 500:
                break
        self.nodes = search.nodes
        self.best = board.san(self.line[0]) if self.line else "-"
        self.pv = board.variation_san(self.line) if self.line else "-"


def show_score(score):
    if abs(score) > MATE - 1000:
        return f"{'White' if score > 0 else 'Black'} mates in {(MATE - abs(score) + 1) // 2}"
    return f"{score / 100:+.2f}"


def side_name(board):
    return "White" if board.turn == chess.WHITE else "Black"


# ----------------------------------------------------------------------------- printing

def print_position(board):
    print(board.unicode(borders=False, empty_square=".") if sys.stdout.encoding.lower().startswith("utf")
          else board)
    print(f"\nFEN: {board.fen()}")
    print(f"legal moves: {board.legal_moves.count()}")
    print("\nevaluation of the position, before any search (+ = White is better):")
    for name, term in TERMS:
        w, b = term(board, chess.WHITE), term(board, chess.BLACK)
        print(f"  {name:<12} White {round(w):>7}   Black {round(b):>7}   difference {round(w - b):>+6}")
    print(f"  {'total':<12} {'':<31} difference {evaluate(board):>+6}\n")


def print_table(results):
    print(f"{'depth':>5}  {'algorithm':<10} {'nodes':>10} {'time (ms)':>11} {'best move':>10} {'score':>8}   PV")
    for r in results:
        print(f"{r.depth:>5}  {r.algorithm:<10} {r.nodes:>10,} {r.ms:>11,.1f} {r.best:>10} "
              f"{show_score(r.score):>8}   {r.pv}")
    print()


def print_comparison(results):
    """Savings per depth and a bar chart of the nodes (logarithmic scale)."""
    by = {(r.depth, r.algorithm): r for r in results}
    pairs = [(d, by[d, "MiniMax"], by[d, "Alpha-Beta"]) for d in sorted({r.depth for r in results})
             if (d, "MiniMax") in by and (d, "Alpha-Beta") in by]
    if not pairs:
        return
    print(f"{'depth':>5} {'nodes saved':>12} {'speed-up':>9} {'same score':>11} {'same move':>10}")
    for d, m, a in pairs:
        print(f"{d:>5} {100 * (1 - a.nodes / m.nodes):>11.1f}% {m.ms / a.ms:>8.1f}x "
              f"{'yes' if m.score == a.score else 'NO':>11} {'yes' if m.best == a.best else 'NO':>10}")
    print("\nnodes explored (each block = x10^0.2, logarithmic scale)")
    for d, m, a in pairs:
        for r in (m, a):
            print(f"  {d}  {r.algorithm:<10} {'█' * max(1, round(5 * math.log10(r.nodes))):<30} {r.nodes:,}")
    print()


def analyse(board, depth, algorithms):
    print(f"{'=' * 20} {side_name(board)} to move {'=' * 20}\n")
    print_position(board)
    if not any(board.legal_moves):
        print("The game is already over.\n")
        return
    results = [Result(board, d, name) for d in range(1, depth + 1) for name in algorithms]
    print_table(results)
    print_comparison(results)
    last = results[-1]
    print(f"RESULT for {side_name(board)} (depth {last.depth}): best move {last.best}, "
          f"score {show_score(last.score)}, PV {last.pv}\n")


def compare_ordering(board, depth):
    print(f"{side_name(board)} to move: Alpha-Beta with and without move ordering")
    print(f"{'depth':>5} {'no ordering':>12} {'ordering':>10}")
    for d in range(1, depth + 1):
        plain, ordered = Result(board, d, "Alpha-Beta", unordered_moves), Result(board, d, "Alpha-Beta")
        assert plain.score == ordered.score
        print(f"{d:>5} {plain.nodes:>12,} {ordered.nodes:>10,}")
    print()


# ----------------------------------------------------------------------------- self-check

def count_tree(board, depth):
    """Size of the full game tree, counted without any evaluation or search."""
    if depth == 0:
        return 1
    total = 1
    for move in list(board.legal_moves):
        board.push(move)
        total += count_tree(board, depth - 1)
        board.pop()
    return total


def self_check():
    """Independent checks of the implementation."""
    rng = random.Random(1)
    start = chess.Board(ASSIGNMENT_FEN)
    black = start.copy()
    black.turn = chess.BLACK
    boards = [start, black]
    while len(boards) < 60:                                     # random positions reached from the endgame
        b = rng.choice((start, black)).copy()
        for _ in range(rng.randint(1, 10)):
            if b.is_game_over():
                break
            b.push(rng.choice(list(b.legal_moves)))
        boards.append(b)

    tests = nodes_ok = same = pv_ok = 0
    for b in boards:
        for d in (1, 2, 3) if b.legal_moves.count() <= 12 else (1, 2):
            full, pruned, plain = Search(), Search(), Search(unordered_moves)
            m, a, p = full.minimax(b, d), pruned.alphabeta(b, d), plain.alphabeta(b, d)
            tests += 1
            nodes_ok += full.nodes == count_tree(b, d)
            same += m == a and m[0] == p[0] and pruned.nodes <= full.nodes
            end = b.copy()
            for move in m[1]:
                end.push(move)
            over = not any(end.legal_moves)
            pv_ok += m[0] == (terminal_score(end, len(m[1])) if over else evaluate(end))
    mirror = sum(evaluate(b) == -evaluate(b.mirror()) for b in boards)

    mate = chess.Board("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1")                 # 1. Rd8#
    score, line = Search().alphabeta(mate, 3)
    mate_ok = score == MATE - 1 and mate.san(line[0]) == "Rd8#"
    stale_ok = Search().minimax(chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"), 2) == (0, [])

    checks = [
        (f"MiniMax visits exactly the full game tree           {nodes_ok}/{tests}", nodes_ok == tests),
        (f"Alpha-Beta gives the same score, move and PV        {same}/{tests}", same == tests),
        (f"the end of the PV has the score of the root         {pv_ok}/{tests}", pv_ok == tests),
        (f"evaluation is symmetric (colours swapped = -score)  {mirror}/{len(boards)}", mirror == len(boards)),
        ("finds mate in one and prefers the shortest mate", mate_ok),
        ("stalemate = 0", stale_ok),
    ]
    for text, ok in checks:
        print(f"[{'ok' if ok else 'FAILED'}] {text}")
    return all(ok for _, ok in checks)


# ----------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="MiniMax and Alpha-Beta pruning for chess")
    ap.add_argument("--fen", default=ASSIGNMENT_FEN, help="another position (default: the assignment's)")
    ap.add_argument("--side", choices=["white", "black", "both"], default="both", help="side to move")
    ap.add_argument("--depth", type=int, default=4, help="largest search depth (default 4)")
    ap.add_argument("--algorithm", choices=["both", "minimax", "alphabeta"], default="both")
    ap.add_argument("--ordering", action="store_true", help="show the effect of the move ordering")
    ap.add_argument("--check", action="store_true", help="run the self-checks")
    a = ap.parse_args()
    if a.check:
        sys.exit(0 if self_check() else 1)
    if a.depth < 1:
        ap.error("--depth must be at least 1")

    algorithms = {"both": ["MiniMax", "Alpha-Beta"], "minimax": ["MiniMax"], "alphabeta": ["Alpha-Beta"]}
    for color in (chess.WHITE, chess.BLACK):
        if a.side not in ("both", chess.COLOR_NAMES[color]):
            continue
        try:
            board = chess.Board(a.fen)
        except ValueError as e:
            ap.error(f"bad FEN: {e}")
        if board.turn != color:
            board.turn = color
            board.ep_square = None
        if not board.is_valid():
            print(f"{side_name(board)} to move: this position is not legal, skipped.\n")
            continue
        if a.ordering:
            compare_ordering(board, a.depth)
        else:
            analyse(board, a.depth, algorithms[a.algorithm])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped by user.")
