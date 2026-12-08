

import random
import math
ROWS, COLS = 6, 7
EMPTY, P1, P2 = 0, 1, 2
SYMBOLS = {EMPTY: ".", P1: "X", P2: "O"}


COLUMN_ORDER = [3, 2, 4, 1, 5, 0, 6]


# ---------------------------------------------------------------------------
# 1. OYUN VƏZİYYƏTİ
# ---------------------------------------------------------------------------
class Board:
    """Taxta: grid[sətir][sütun]. Sətir 0 = ən yuxarı, sətir 5 = ən aşağı."""

    def __init__(self):
        self.grid = [[EMPTY] * COLS for _ in range(ROWS)]
        self.heights = [0] * COLS  # hər sütunda neçə disk var
        self.moves = 0             # ümumi gediş sayı (heç-heçə üçün)

    def valid_moves(self):
        """Dolu olmayan sütunlar, mərkəzdən başlayaraq."""
        return [c for c in COLUMN_ORDER if self.heights[c] < ROWS]

    def drop(self, col, player):
        """Diski sütuna at, düşdüyü sətri qaytar."""
        if self.heights[col] >= ROWS:
            raise ValueError("Sütun doludur")
        row = ROWS - 1 - self.heights[col]  # ən aşağı boş xana
        self.grid[row][col] = player
        self.heights[col] += 1
        self.moves += 1
        return row

    def undo(self, col):
        """Sütunun ən üst diskini götür (AI axtarışı üçün lazımdır)."""
        self.heights[col] -= 1
        row = ROWS - 1 - self.heights[col]
        self.grid[row][col] = EMPTY
        self.moves -= 1

    def _count(self, row, col, dr, dc, player):
        """(row,col)-dan başlayaraq (dr,dc) istiqamətində ardıcıl neçə disk var.
        Başlanğıc xana sayılmır. Sərhəddə dayanır."""
        count = 0
        r, c = row + dr, col + dc
        # 0 <= r < ROWS və 0 <= c < COLS şərti grid-dən kənara çıxmağa mane olur
        while 0 <= r < ROWS and 0 <= c < COLS and self.grid[r][c] == player:
            count += 1
            r += dr
            c += dc
        return count

    def is_winning_move(self, row, col, player):

        directions = [
            (0, 1),   # üfüqi
            (1, 0),   # şaquli
            (1, 1),   # diaqonal ↘ (sol-yuxarıdan sağ-aşağıya)
            (-1, 1),  # diaqonal ↗ (sol-aşağıdan sağ-yuxarıya)
        ]
        for dr, dc in directions:
            total = 1 + self._count(row, col, dr, dc, player) \
                      + self._count(row, col, -dr, -dc, player)
            if total >= 4:
                return True
        return False

    def is_draw(self):
       
        return self.moves == ROWS * COLS

    def __str__(self):
        lines = [" ".join(SYMBOLS[v] for v in row) for row in self.grid]
        lines.append(" ".join(str(c + 1) for c in range(COLS)))
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# 2. KOMPÜTER OYUNÇUSU
# ---------------------------------------------------------------------------
def other(player):
    return P2 if player == P1 else P1


def _wins_by_playing(board, col, player):
    """Bu sütuna atmaqla player qalib gəlirmi? (atıb geri götürürük)"""
    row = board.drop(col, player)
    won = board.is_winning_move(row, col, player)
    board.undo(col)
    return won


def level1_move(board, player):
    """Səviyyə 1: təsadüfi düzgün sütun."""
    return random.choice(board.valid_moves())


def level2_move(board, player):
    """Səviyyə 2: 1) qələbə  2) bloklama  3) mərkəz."""
    moves = board.valid_moves()
    for col in moves:                       # 1) özüm qalib gələ bilərəmmi?
        if _wins_by_playing(board, col, player):
            return col
    for col in moves:                       # 2) rəqib qalib gələ bilərmi? blokla
        if _wins_by_playing(board, col, other(player)):
            return col
    return moves[0]                         # 3) moves mərkəzdən sıralanıb


# --- Səviyyə 3: minimax + alpha-beta + evristika ---------------------------
WIN_SCORE = 1_000_000


def score_window(window, ai):
    """4 xanalıq pəncərənin qiyməti (çəkilər sənin seçiminə bağlıdır)."""
    opp = other(ai)
    mine, theirs, empty = window.count(ai), window.count(opp), window.count(EMPTY)
    if mine == 3 and empty == 1:
        return 5
    if mine == 2 and empty == 2:
        return 2
    if theirs == 3 and empty == 1:
        return -4
    return 0


def evaluate(board, ai):
    """Dərinlik limitində taxtanın evristik qiyməti (ai üçün)."""
    score = 0
    # Mərkəz sütundakı disklər üçün bonus
    center = COLS // 2
    score += 3 * sum(1 for r in range(ROWS) if board.grid[r][center] == ai)
    # Bütün 4 xanalıq pəncərələr
    for r in range(ROWS):
        for c in range(COLS):
            for dr, dc in ((0, 1), (1, 0), (1, 1), (-1, 1)):
                er, ec = r + 3 * dr, c + 3 * dc
                if 0 <= er < ROWS and 0 <= ec < COLS:  # pəncərə taxtaya sığır
                    window = [board.grid[r + i * dr][c + i * dc] for i in range(4)]
                    score += score_window(window, ai)
    return score


def minimax(board, depth, alpha, beta, maximizing, ai, stats, last, pruning=True):

    stats["nodes"] += 1
    row, col, who = last

    # Terminal vəziyyətlər
    if board.is_winning_move(row, col, who):
        # "+ depth": qalan dərinlik çoxdursa qələbə TEZ qazanılıb -> daha yüksək bal
        value = WIN_SCORE + depth
        return value if who == ai else -value
    if board.is_draw():
        return 0
    if depth == 0:
        return evaluate(board, ai)

    player = ai if maximizing else other(ai)
    if maximizing:
        value = -math.inf
        for c in board.valid_moves():
            r = board.drop(c, player)
            value = max(value, minimax(board, depth - 1, alpha, beta, False,
                                       ai, stats, (r, c, player), pruning))
            board.undo(c)
            alpha = max(alpha, value)
            if pruning and alpha >= beta:
                stats["prunes"] += 1
                break
        return value
    else:
        value = math.inf
        for c in board.valid_moves():
            r = board.drop(c, player)
            value = min(value, minimax(board, depth - 1, alpha, beta, True,
                                       ai, stats, (r, c, player), pruning))
            board.undo(c)
            beta = min(beta, value)
            if pruning and alpha >= beta:
                stats["prunes"] += 1
                break
        return value


def level3_move(board, player, depth=4, pruning=True, return_info=False):
    """Səviyyə 3: kökdə hər gedişi sınayır, ən yüksək bal verəni seçir."""
    stats = {"nodes": 0, "prunes": 0}
    best_col, best_score = None, -math.inf
    alpha, beta = -math.inf, math.inf
    scores = {}
    for col in board.valid_moves():          # mərkəzdən başlayır
        row = board.drop(col, player)
        score = minimax(board, depth - 1, alpha, beta, False,
                        player, stats, (row, col, player), pruning)
        board.undo(col)
        scores[col + 1] = score              # debug üçün (1-7)
        if score > best_score:               # ">" -> bərabərlikdə mərkəzə yaxın qalır
            best_score, best_col = score, col
        alpha = max(alpha, best_score)
    if return_info:
        return best_col, {"scores": scores, **stats}
    return best_col


AI_LEVELS = {1: level1_move, 2: level2_move, 3: level3_move}


# ---------------------------------------------------------------------------
# 3. KONSOL İNTERFEYSİ
# ---------------------------------------------------------------------------
def ask_int(prompt, valid):
    """Yanlış giriş proqramı çökdürmür, yenidən soruşur."""
    while True:
        text = input(prompt).strip()
        if text.isdigit() and int(text) in valid:
            return int(text)
        print(f"Zəhmət olmasa {sorted(valid)} içindən seçin.")


def play():
    print("=== CONNECT 4: Oyunçu (X) vs Kompüter (O) ===")
    level = ask_int("Çətinlik (1-Asan, 2-Orta, 3-Çətin): ", {1, 2, 3})

    board = Board()
    player = P1  # insan həmişə P1 (X), ilk gedişi o edir; kompüter P2 (O)
    while True:
        print("\n" + str(board))
        is_computer = player == P2
        if is_computer:
            col = AI_LEVELS[level](board, player)
            print(f"Kompüter ({SYMBOLS[player]}) sütun {col + 1} seçdi.")
        else:
            while True:
                col = ask_int(f"Oyunçu {SYMBOLS[player]}, sütun (1-7): ",
                              set(range(1, COLS + 1))) - 1
                if col in board.valid_moves():
                    break
                print("Bu sütun doludur.")
        row = board.drop(col, player)
        if board.is_winning_move(row, col, player):   # əvvəl qələbə
            print("\n" + str(board))
            print(f"Oyunçu {SYMBOLS[player]} qalib gəldi!")
            return
        if board.is_draw():                           # sonra heç-heçə
            print("\n" + str(board))
            print("Heç-heçə!")
            return
        player = other(player)


if __name__ == "__main__":
    play()
