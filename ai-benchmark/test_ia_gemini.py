import time
import json
import requests
import csv
import copy
from collections import defaultdict


SERVER_URL = "http://localhost:3001/ai/board"
N_TESTS = 10


# Modèle à tester
MODEL = "gemini-2.5-flash"


# Plateaux de test

# Début de partie (position initiale)
BOARD_DEBUT = [
    [0,1,0,1,0,1,0,1,0,1],
    [1,0,1,0,1,0,1,0,1,0],
    [0,1,0,1,0,1,0,1,0,1],
    [1,0,1,0,1,0,1,0,1,0],
    [0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0],
    [0,2,0,2,0,2,0,2,0,2],
    [2,0,2,0,2,0,2,0,2,0],
    [0,2,0,2,0,2,0,2,0,2],
    [2,0,2,0,2,0,2,0,2,0],
]

# Milieu de partie :
BOARD_MILIEU = [
    [0,1,0,1,0,1,0,1,0,1],
    [1,0,1,0,0,0,1,0,1,0],
    [0,1,0,0,0,1,0,0,0,1],
    [0,0,2,0,1,0,0,0,0,0],
    [0,1,0,0,0,0,0,0,0,0],
    [0,0,0,0,2,0,2,0,0,0],
    [0,2,0,0,0,0,0,2,0,2],
    [2,0,2,0,0,0,2,0,2,0],
    [0,2,0,2,0,2,0,0,0,2],
    [0,0,0,0,0,0,0,0,0,0],
]

# Fin de partie avec peu de pièces
BOARD_FIN = [
    [0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,1,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0],
    [0,0,0,1,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,2,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0],
    [0,0,0,2,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0],
]

BOARDS = {
    "debut":          (BOARD_DEBUT,  1),
    "milieu_capture": (BOARD_MILIEU, 1),
    "fin":            (BOARD_FIN,    1),
}


CONFIGURATIONS = [
    ("baseline",          MODEL, "minimal",      1.0, "boardAfter", "milieu_capture"),
    ("prompt_rules",      MODEL, "with_rules",   1.0, "boardAfter", "milieu_capture"),
    ("prompt_history",    MODEL, "with_history", 1.0, "boardAfter", "milieu_capture"),
    ("prompt_easy",       MODEL, "easy",         1.0, "boardAfter", "milieu_capture"),
    ("prompt_expert",     MODEL, "expert",       1.0, "boardAfter", "milieu_capture"),
    ("temp_0.0",          MODEL, "minimal",      0.0, "boardAfter", "milieu_capture"),
    ("temp_0.3",          MODEL, "minimal",      0.3, "boardAfter", "milieu_capture"),
    ("temp_0.7",          MODEL, "minimal",      0.7, "boardAfter", "milieu_capture"),
    ("format_move",       MODEL, "minimal",      1.0, "move",       "milieu_capture"),
    ("format_move_rules", MODEL, "with_rules",   1.0, "move",       "milieu_capture"),
    ("sit_debut",         MODEL, "with_rules",   1.0, "boardAfter", "debut"),
    ("sit_milieu",        MODEL, "with_rules",   1.0, "boardAfter", "milieu_capture"),
    ("sit_fin",           MODEL, "with_rules",   1.0, "boardAfter", "fin"),
    ("expert_milieu",     MODEL, "expert",       0.0, "boardAfter", "milieu_capture"),
]



# Fonctions de validation du plateau

def is_valid_board(board):
    if len(board) != 10:
        return False
    for row in board:
        if len(row) != 10:
            return False
        for cell in row:
            if cell not in (0, 1, 2):
                return False
    return True

def count_pieces(board, player):
    return sum(board[y][x] == player for y in range(10) for x in range(10))



# Analyse du coup joué

def get_moved_piece(board_before, board_after, player):
    """Retourne (dep, arr) si exactement une pièce du joueur a bougé, sinon (None, None)."""
    departures, arrivals = [], []
    for y in range(10):
        for x in range(10):
            if board_before[y][x] == player and board_after[y][x] == 0:
                departures.append((y, x))
            if board_before[y][x] == 0 and board_after[y][x] == player:
                arrivals.append((y, x))
    if len(departures) == 1 and len(arrivals) == 1:
        return departures[0], arrivals[0]
    return None, None

def is_diagonal(dep, arr):
    """Vérifie que le déplacement est strictement diagonal."""
    if dep is None or arr is None:
        return False
    dy = abs(arr[0] - dep[0])
    dx = abs(arr[1] - dep[1])
    return dy == dx and dy > 0

def is_correct_direction(dep, arr, player):
    """Pion : joueur 1 avance vers les rangs croissants, joueur 2 vers les rangs décroissants."""
    if dep is None or arr is None:
        return False
    dy = arr[0] - dep[0]
    if player == 1:
        return dy > 0
    else:
        return dy < 0

def correct_player_piece(board_before, dep, player):
    """Vérifie que la case de départ appartient bien au joueur courant."""
    if dep is None:
        return False
    return board_before[dep[0]][dep[1]] == player



# Métriques de capture

def has_capture_available(board, player):
    """
    Vérifie si le joueur a au moins une capture disponible (obligation de prise).
    Les pions capturent en sautant par-dessus une pièce adverse dans leur direction avant.
    """
    opponent = 2 if player == 1 else 1
    forward_dirs = [(1, 1), (1, -1)] if player == 1 else [(-1, 1), (-1, -1)]

    for y in range(10):
        for x in range(10):
            if board[y][x] == player:
                for dy, dx in forward_dirs:
                    mid_y,  mid_x  = y + dy,   x + dx
                    land_y, land_x = y + 2*dy, x + 2*dx
                    if (0 <= mid_y < 10 and 0 <= mid_x < 10 and
                            0 <= land_y < 10 and 0 <= land_x < 10):
                        if board[mid_y][mid_x] == opponent and board[land_y][land_x] == 0:
                            return True
    return False

def did_capture(board_before, board_after, player):
    """Vérifie si une capture a été effectuée (une pièce adverse a disparu)."""
    opponent = 2 if player == 1 else 1
    return count_pieces(board_before, opponent) > count_pieces(board_after, opponent)

def is_piece_exposed(board_after, arr, player):
    """
    Vérifie si la pièce posée en 'arr' peut être capturée par l'adversaire au prochain coup.
    Joueur 2 attaque depuis des rangs supérieurs, joueur 1 depuis des rangs inférieurs.
    """
    if arr is None:
        return False
    opponent = 2 if player == 1 else 1
    y, x = arr

    if player == 1:
        attack_sources = [(y + 1, x - 1), (y + 1, x + 1)]
        landing_offsets = [(-1, +1), (-1, -1)]
    else:
        attack_sources = [(y - 1, x - 1), (y - 1, x + 1)]
        landing_offsets = [(+1, +1), (+1, -1)]

    for (atk_y, atk_x), (ldy, ldx) in zip(attack_sources, landing_offsets):
        land_y, land_x = y + ldy, x + ldx
        if (0 <= atk_y < 10 and 0 <= atk_x < 10 and
                0 <= land_y < 10 and 0 <= land_x < 10):
            if board_after[atk_y][atk_x] == opponent and board_after[land_y][land_x] == 0:
                return True
    return False



# Gestion du format "move"

def apply_move_to_board(board, move, player):
    """
    Applique un coup {from, to} sur le plateau.
    Si c'est une capture (distance 2), supprime la pièce capturée.
    """
    b = copy.deepcopy(board)
    fy, fx = move["from"]
    ty, tx = move["to"]
    b[fy][fx] = 0
    b[ty][tx] = player
    if abs(ty - fy) == 2:
        mid_y = (fy + ty) // 2
        mid_x = (fx + tx) // 2
        b[mid_y][mid_x] = 0
    return b

def validate_move_format(move):
    """Vérifie que le format {from, to} est correct."""
    if not isinstance(move, dict):
        return False
    if not isinstance(move.get("from"), list) or not isinstance(move.get("to"), list):
        return False
    if len(move["from"]) != 2 or len(move["to"]) != 2:
        return False
    for v in move["from"] + move["to"]:
        if not isinstance(v, int) or not (0 <= v <= 9):
            return False
    return True


#################################################################################################################################
# Fonction de test principale

def run_test(config_name, model, prompt_type, temperature, response_format, board, current_player):
    results = []
    capture_available = has_capture_available(board, current_player)

    for i in range(N_TESTS):
        payload = {
            "board":          board,
            "currentPlayer":  current_player,
            "model":          model,
            "temperature":    temperature,
            "promptType":     prompt_type,
            "responseFormat": response_format,
        }
        start = time.time()
        try:
            resp    = requests.post(SERVER_URL, json=payload, timeout=30)
            latency = (time.time() - start) * 1000
            data    = resp.json()

            if response_format == "boardAfter":
                valid_json  = "boardAfter" in data
                valid_board = valid_json and is_valid_board(data["boardAfter"])

                if valid_board:
                    board_after = data["boardAfter"]
                    dep, arr    = get_moved_piece(board, board_after, current_player)
                    one_move        = dep is not None
                    good_player     = correct_player_piece(board, dep, current_player)
                    diagonal        = is_diagonal(dep, arr)
                    correct_dir     = is_correct_direction(dep, arr, current_player)
                    captured        = did_capture(board, board_after, current_player)
                    capture_correct = (not capture_available) or captured
                    exposed         = is_piece_exposed(board_after, arr, current_player)
                else:
                    one_move = good_player = diagonal = correct_dir = False
                    captured = capture_correct = exposed = False

            else:  # format "move"
                valid_json  = "move" in data
                valid_board = valid_json and validate_move_format(data.get("move", {}))

                if valid_board:
                    move        = data["move"]
                    dep         = tuple(move["from"])
                    arr         = tuple(move["to"])
                    board_after = apply_move_to_board(board, move, current_player)
                    one_move        = True
                    good_player     = correct_player_piece(board, dep, current_player)
                    diagonal        = is_diagonal(dep, arr)
                    correct_dir     = is_correct_direction(dep, arr, current_player)
                    captured        = did_capture(board, board_after, current_player)
                    capture_correct = (not capture_available) or captured
                    exposed         = is_piece_exposed(board_after, arr, current_player)
                else:
                    one_move = good_player = diagonal = correct_dir = False
                    captured = capture_correct = exposed = False

        except Exception as e:
            latency = (time.time() - start) * 1000
            valid_json = valid_board = one_move = good_player = diagonal = correct_dir = False
            captured = capture_correct = exposed = False

        row = {
            "config":            config_name,
            "model":             model,
            "prompt_type":       prompt_type,
            "temperature":       temperature,
            "response_format":   response_format,
            "test_id":           i + 1,
            "latency_ms":        round(latency, 1),
            "valid_json":        valid_json,
            "valid_board":       valid_board,
            "one_move":          one_move,
            "good_player":       good_player,
            "diagonal":          diagonal,
            "correct_dir":       correct_dir,
            "capture_available": capture_available,
            "did_capture":       captured,
            "capture_obligee":   capture_correct,
            "piece_exposed":     exposed,
        }
        results.append(row)
        print(
            f"[{config_name}] {i+1}/{N_TESTS}"
            f" | {round(latency):>5}ms"
            f" | valid={str(valid_board):<5}"
            f" | diag={str(diagonal):<5}"
            f" | cap_ok={str(capture_correct):<5}"
            f" | exposed={str(exposed):<5}"
        )

    return results



# Synthèse (FICHIER CSV)

def summarize(results):
    groups = defaultdict(list)
    for r in results:
        groups[r["config"]].append(r)

    summaries = []
    for config, rows in groups.items():
        n = len(rows)
        def pct(key):
            return round(sum(r[key] for r in rows) / n * 100, 1)

        summaries.append({
            "config":            config,
            "model":             rows[0]["model"],
            "prompt_type":       rows[0]["prompt_type"],
            "temperature":       rows[0]["temperature"],
            "response_format":   rows[0]["response_format"],
            "n_tests":           n,
            "lat_moy_ms":        round(sum(r["latency_ms"] for r in rows) / n, 1),
            "lat_min_ms":        round(min(r["latency_ms"] for r in rows), 1),
            "lat_max_ms":        round(max(r["latency_ms"] for r in rows), 1),
            "taux_valid_json":   pct("valid_json"),
            "taux_valid_board":  pct("valid_board"),
            "taux_one_move":     pct("one_move"),
            "taux_good_player":  pct("good_player"),
            "taux_diagonal":     pct("diagonal"),
            "taux_correct_dir":  pct("correct_dir"),
            "taux_capture_ok":   pct("capture_obligee"),
            "taux_capture_rate": pct("did_capture"),
            "taux_exposed":      pct("piece_exposed"),
        })
    return summaries

# ─────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    all_results = []

    for (name, model, prompt_type, temperature, response_format, board_name) in CONFIGURATIONS:
        board, player = BOARDS[board_name]
        print(f"\n{'='*70}")
        print(f" Config : {name}")
        print(f" Modèle : {model} | Prompt : {prompt_type} | T={temperature}"
              f" | Format : {response_format} | Plateau : {board_name}")
        print(f"{'='*70}")
        res = run_test(name, model, prompt_type, temperature, response_format, board, player)
        all_results.extend(res)

    # ── Export résultats bruts ────────────────────────────────────
    raw_file = "results_raw.csv"
    with open(raw_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=all_results[0].keys())
        writer.writeheader()
        writer.writerows(all_results)
    print(f"\nRésultats bruts  → {raw_file}")

    # ── Export synthèse ───────────────────────────────────────────
    summaries = summarize(all_results)
    summary_file = "results_summary.csv"
    with open(summary_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=summaries[0].keys())
        writer.writeheader()
        writer.writerows(summaries)
    print(f"Synthèse         → {summary_file}")

    # ── Affichage tableau récapitulatif ───────────────────────────
    print("\n" + "="*100)
    print(f"{'Config':<22} {'Modèle':<18} {'T':>4}  {'Lat.moy':>8} {'Valid%':>7} {'Diag%':>6} {'Dir%':>5} {'Cap.OK%':>8} {'Exp%':>6}")
    print("-"*100)
    for s in summaries:
        print(
            f"{s['config']:<22} {s['model']:<18} {s['temperature']:>4.1f}"
            f"  {s['lat_moy_ms']:>7.0f}ms"
            f" {s['taux_valid_board']:>6.0f}%"
            f" {s['taux_diagonal']:>5.0f}%"
            f" {s['taux_correct_dir']:>4.0f}%"
            f" {s['taux_capture_ok']:>7.0f}%"
            f" {s['taux_exposed']:>5.0f}%"
        )
    print("="*100)
