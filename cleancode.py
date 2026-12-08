"""Connect 4: insan (X) kompüterə (O) qarşı.

Modul üç hissədən ibarətdir:
    1. Oyun vəziyyəti  - ``Board`` sinfi (taxta, gedişlər, qələbə yoxlaması).
    2. Kompüter oyunçusu - üç çətinlik səviyyəsi (təsadüfi, qaydalı, minimax).
    3. Konsol interfeysi - ``play()`` funksiyası.
"""

import math
import random
from typing import Dict, List, Optional, Set, Tuple

# ---------------------------------------------------------------------------
# Sabitlər
# ---------------------------------------------------------------------------
ROWS, COLS = 6, 7
EMPTY, P1, P2 = 0, 1, 2
SYMBOLS = {EMPTY: ".", P1: "X", P2: "O"}

# Sütunlar mərkəzdən kənara doğru sıralanıb: mərkəzdəki gedişlər adətən
# daha güclüdür və alpha-beta budamasını daha effektiv edir.
COLUMN_ORDER = [3, 2, 4, 1, 5, 0, 6]

# Qələbə axtarışı üçün 4 istiqamət (dr, dc).
DIRECTIONS = (
    (0, 1),   # üfüqi
    (1, 0),   # şaquli
    (1, 1),   # diaqonal ↘ (sol-yuxarıdan sağ-aşağıya)
    (-1, 1),  # diaqonal ↗ (sol-aşağıdan sağ-yuxarıya)
)

WIN_SCORE = 1_000_000

# Tip alias-ları
Move = Tuple[int, int, int]  # (sətir, sütun, oyunçu)


# ---------------------------------------------------------------------------
# 1. OYUN VƏZİYYƏTİ
# ---------------------------------------------------------------------------
class Board:
    """Connect 4 taxtası.

    ``grid[sətir][sütun]`` formatında saxlanılır. Sətir 0 ən yuxarı,
    sətir ``ROWS - 1`` ən aşağı sətirdir.

    Attributes:
        grid: Taxtanın xanaları (``EMPTY``, ``P1`` və ya ``P2``).
        heights: Hər sütunda neçə diskin olduğu.
        moves: Ümumi gediş sayı (heç-heçəni təyin etmək üçün).
    """

    def __init__(self) -> None:
        """Boş taxta yaradır."""
        self.grid: List[List[int]] = [[EMPTY] * COLS for _ in range(ROWS)]
        self.heights: List[int] = [0] * COLS
        self.moves: int = 0

    def valid_moves(self) -> List[int]:
        """Dolu olmayan sütunları qaytarır.

        Returns:
            Mərkəzdən başlayaraq sıralanmış sütun indekslərinin siyahısı.
        """
        return [c for c in COLUMN_ORDER if self.heights[c] < ROWS]

    def drop(self, col: int, player: int) -> int:
        """Diski verilən sütuna atır.

        Args:
            col: Sütun indeksi (0-dan başlayır).
            player: Gediş edən oyunçu (``P1`` və ya ``P2``).

        Returns:
            Diskin düşdüyü sətrin indeksi.

        Raises:
            ValueError: Sütun artıq doludursa.
        """
        if self.heights[col] >= ROWS:
            raise ValueError("Sütun doludur")
        row = ROWS - 1 - self.heights[col]  # ən aşağı boş xana
        self.grid[row][col] = player
        self.heights[col] += 1
        self.moves += 1
        return row

    def undo(self, col: int) -> None:
        """Sütunun ən üst diskini götürür (AI axtarışı üçün lazımdır).

        Args:
            col: Sütun indeksi (0-dan başlayır).
        """
        self.heights[col] -= 1
        row = ROWS - 1 - self.heights[col]
        self.grid[row][col] = EMPTY
        self.moves -= 1

    def _count(self, row: int, col: int, dr: int, dc: int, player: int) -> int:
        """Verilən istiqamətdə ardıcıl neçə eyni disk olduğunu sayır.

        Başlanğıc xana sayılmır; taxtanın sərhəddində dayanır.

        Args:
            row: Başlanğıc sətir.
            col: Başlanğıc sütun.
            dr: Sətir üzrə addım.
            dc: Sütun üzrə addım.
            player: Sayılan oyunçu.

        Returns:
            Ardıcıl disklərin sayı.
        """
        count = 0
        r, c = row + dr, col + dc
        # Sərhəd şərti grid-dən kənara çıxmağa mane olur
        while 0 <= r < ROWS and 0 <= c < COLS and self.grid[r][c] == player:
            count += 1
            r += dr
            c += dc
        return count

    def is_winning_move(self, row: int, col: int, player: int) -> bool:
        """(row, col) xanasındakı disk 4-lü sıra yaradırmı?

        Hər istiqamətdə həm irəli, həm geri sayılır və başlanğıc xana
        əlavə olunur.

        Args:
            row: Son atılan diskin sətri.
            col: Son atılan diskin sütunu.
            player: Diskin sahibi.

        Returns:
            Qələbə varsa ``True``, əks halda ``False``.
        """
        for dr, dc in DIRECTIONS:
            total = (
                1
                + self._count(row, col, dr, dc, player)
                + self._count(row, col, -dr, -dc, player)
            )
            if total >= 4:
                return True
        return False

    def is_draw(self) -> bool:
        """Taxta tam doludursa (heç-heçə) ``True`` qaytarır."""
        return self.moves == ROWS * COLS

    def __str__(self) -> str:
        """Taxtanı mətn şəklində qaytarır (altında sütun nömrələri ilə)."""
        lines = [" ".join(SYMBOLS[v] for v in row) for row in self.grid]
        lines.append(" ".join(str(c + 1) for c in range(COLS)))
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# 2. KOMPÜTER OYUNÇUSU
# ---------------------------------------------------------------------------
def other(player: int) -> int:
    """Rəqib oyunçunu qaytarır."""
    return P2 if player == P1 else P1


def _wins_by_playing(board: Board, col: int, player: int) -> bool:
    """Bu sütuna atmaqla ``player`` qalib gəlirmi?

    Disk müvəqqəti atılır, yoxlanılır və geri götürülür.

    Args:
        board: Cari taxta.
        col: Yoxlanılan sütun.
        player: Gediş edən oyunçu.

    Returns:
        Gediş qələbə gətirirsə ``True``.
    """
    row = board.drop(col, player)
    won = board.is_winning_move(row, col, player)
    board.undo(col)
    return won


def level1_move(board: Board, player: int) -> int:
    """Səviyyə 1: təsadüfi düzgün sütun seçir.

    Args:
        board: Cari taxta.
        player: Gediş edən oyunçu (bu səviyyədə istifadə olunmur).

    Returns:
        Seçilmiş sütun indeksi.
    """
    return random.choice(board.valid_moves())


def level2_move(board: Board, player: int) -> int:
    """Səviyyə 2: sadə qaydalarla gediş seçir.

    Prioritet sırası:
        1. Özüm qalib gələ bilirəmsə, qalib gəl.
        2. Rəqib növbəti gedişdə qalib gələ bilirsə, blokla.
        3. Mərkəzə ən yaxın sütunu seç.

    Args:
        board: Cari taxta.
        player: Gediş edən oyunçu.

    Returns:
        Seçilmiş sütun indeksi.
    """
    moves = board.valid_moves()
    for col in moves:  # 1) qələbə
        if _wins_by_playing(board, col, player):
            return col
    for col in moves:  # 2) bloklama
        if _wins_by_playing(board, col, other(player)):
            return col
    return moves[0]  # 3) moves mərkəzdən sıralanıb


# --- Səviyyə 3: minimax + alpha-beta + evristika ---------------------------
def score_window(window: List[int], ai: int) -> int:
    """4 xanalıq pəncərənin evristik qiymətini hesablayır.

    Çəkilər təcrübi seçimdir və dəyişdirilə bilər.

    Args:
        window: 4 xananın dəyərləri.
        ai: Qiymətləndirilən (maksimallaşdıran) oyunçu.

    Returns:
        Pəncərənin balı (``ai`` üçün müsbət yaxşıdır).
    """
    opp = other(ai)
    mine = window.count(ai)
    theirs = window.count(opp)
    empty = window.count(EMPTY)

    if mine == 3 and empty == 1:
        return 5
    if mine == 2 and empty == 2:
        return 2
    if theirs == 3 and empty == 1:
        return -4
    return 0


def evaluate(board: Board, ai: int) -> int:
    """Dərinlik limitində taxtanın evristik qiymətini hesablayır.

    Qiymət iki hissədən ibarətdir: mərkəz sütunundakı disklər üçün bonus
    və taxtadakı bütün 4 xanalıq pəncərələrin balı.

    Args:
        board: Qiymətləndirilən taxta.
        ai: Kompüter oyunçusu.

    Returns:
        ``ai`` üçün ümumi bal.
    """
    score = 0

    # Mərkəz sütundakı disklər üçün bonus
    center = COLS // 2
    score += 3 * sum(1 for r in range(ROWS) if board.grid[r][center] == ai)

    # Bütün 4 xanalıq pəncərələr
    for r in range(ROWS):
        for c in range(COLS):
            for dr, dc in DIRECTIONS:
                end_r, end_c = r + 3 * dr, c + 3 * dc
                if 0 <= end_r < ROWS and 0 <= end_c < COLS:  # taxtaya sığır
                    window = [board.grid[r + i * dr][c + i * dc] for i in range(4)]
                    score += score_window(window, ai)
    return score


def minimax(
    board: Board,
    depth: int,
    alpha: float,
    beta: float,
    maximizing: bool,
    ai: int,
    stats: Dict[str, int],
    last: Move,
    pruning: bool = True,
) -> float:
    """Alpha-beta budamalı minimax alqoritmi.

    Args:
        board: Cari taxta (axtarış zamanı dəyişir, sonda bərpa olunur).
        depth: Qalan axtarış dərinliyi.
        alpha: Maksimallaşdıran tərəfin ən yaxşı zəmanəti.
        beta: Minimallaşdıran tərəfin ən yaxşı zəmanəti.
        maximizing: ``True`` isə növbə kompüterdədir.
        ai: Kompüter oyunçusu.
        stats: Statistika lüğəti (``nodes`` və ``prunes`` açarları).
        last: Son gediş - ``(sətir, sütun, oyunçu)``.
        pruning: ``False`` verilsə alpha-beta budaması söndürülür.

    Returns:
        Vəziyyətin ``ai`` üçün qiyməti.
    """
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
            value = max(
                value,
                minimax(board, depth - 1, alpha, beta, False,
                        ai, stats, (r, c, player), pruning),
            )
            board.undo(c)
            alpha = max(alpha, value)
            if pruning and alpha >= beta:
                stats["prunes"] += 1
                break
        return value

    value = math.inf
    for c in board.valid_moves():
        r = board.drop(c, player)
        value = min(
            value,
            minimax(board, depth - 1, alpha, beta, True,
                    ai, stats, (r, c, player), pruning),
        )
        board.undo(c)
        beta = min(beta, value)
        if pruning and alpha >= beta:
            stats["prunes"] += 1
            break
    return value


def level3_move(
    board: Board,
    player: int,
    depth: int = 4,
    pruning: bool = True,
    return_info: bool = False,
):
    """Səviyyə 3: minimax ilə ən yaxşı gedişi seçir.

    Kökdə hər gedişi sınayır və ən yüksək bal verəni seçir. Bərabərlikdə
    mərkəzə yaxın sütun qalır (``>`` müqayisəsi sayəsində).

    Args:
        board: Cari taxta.
        player: Gediş edən kompüter oyunçusu.
        depth: Axtarış dərinliyi.
        pruning: Alpha-beta budaması aktivdirmi.
        return_info: ``True`` isə əlavə debug məlumatı da qaytarılır.

    Returns:
        ``return_info=False`` olduqda seçilmiş sütun indeksi; əks halda
        ``(sütun, info)`` cütü, burada ``info`` hər sütunun balını
        (``scores``, 1-7) və ``nodes`` / ``prunes`` statistikasını saxlayır.
    """
    stats = {"nodes": 0, "prunes": 0}
    best_col: Optional[int] = None
    best_score = -math.inf
    alpha, beta = -math.inf, math.inf
    scores: Dict[int, float] = {}

    for col in board.valid_moves():  # mərkəzdən başlayır
        row = board.drop(col, player)
        score = minimax(board, depth - 1, alpha, beta, False,
                        player, stats, (row, col, player), pruning)
        board.undo(col)
        scores[col + 1] = score  # debug üçün (1-7)
        if score > best_score:
            best_score, best_col = score, col
        alpha = max(alpha, best_score)

    if return_info:
        return best_col, {"scores": scores, **stats}
    return best_col


AI_LEVELS = {1: level1_move, 2: level2_move, 3: level3_move}


# ---------------------------------------------------------------------------
# 3. KONSOL İNTERFEYSİ
# ---------------------------------------------------------------------------
def ask_int(prompt: str, valid: Set[int]) -> int:
    """İstifadəçidən etibarlı tam ədəd alır.

    Yanlış giriş proqramı çökdürmür, yenidən soruşulur.

    Args:
        prompt: Ekrana çıxan sorğu mətni.
        valid: Qəbul edilən ədədlər çoxluğu.

    Returns:
        İstifadəçinin seçdiyi etibarlı ədəd.
    """
    while True:
        text = input(prompt).strip()
        if text.isdigit() and int(text) in valid:
            return int(text)
        print(f"Zəhmət olmasa {sorted(valid)} içindən seçin.")


def play() -> None:
    """Oyunu konsolda başladır: insan (X) kompüterə (O) qarşı.

    İnsan həmişə ``P1`` (X) olur və ilk gedişi edir. Hər gedişdən sonra
    əvvəl qələbə, sonra heç-heçə yoxlanılır.
    """
    print("=== CONNECT 4: Oyunçu (X) vs Kompüter (O) ===")
    level = ask_int("Çətinlik (1-Asan, 2-Orta, 3-Çətin): ", {1, 2, 3})

    board = Board()
    player = P1

    while True:
        print("\n" + str(board))

        if player == P2:  # kompüterin növbəsi
            col = AI_LEVELS[level](board, player)
            print(f"Kompüter ({SYMBOLS[player]}) sütun {col + 1} seçdi.")
        else:  # insanın növbəsi
            while True:
                col = ask_int(
                    f"Oyunçu {SYMBOLS[player]}, sütun (1-7): ",
                    set(range(1, COLS + 1)),
                ) - 1
                if col in board.valid_moves():
                    break
                print("Bu sütun doludur.")

        row = board.drop(col, player)

        if board.is_winning_move(row, col, player):  # əvvəl qələbə
            print("\n" + str(board))
            print(f"Oyunçu {SYMBOLS[player]} qalib gəldi!")
            return
        if board.is_draw():  # sonra heç-heçə
            print("\n" + str(board))
            print("Heç-heçə!")
            return

        player = other(player)


if __name__ == "__main__":
    play()
