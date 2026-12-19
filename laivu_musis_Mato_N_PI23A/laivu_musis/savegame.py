"""Partijos išsaugojimas ir tęsimas (data/savegame.json).

Partija išsaugoma po kiekvieno šūvio, o baigus ištrinama. Įkeliant failas
patikrinamas: sugadintas ar neįmanomas išsaugojimas tiesiog ignoruojamas.
"""

import os
import time

import settings as S
from board import Board
from storage import DATA_DIR, load_json, save_json

SAVE_FILE = os.path.join(DATA_DIR, "savegame.json")
VERSION = 1


def board_to_dict(board):
    return {
        "ships": [
            {"cells": [list(c) for c in ship.cells], "hits": sorted(list(c) for c in ship.hits)}
            for ship in board.ships
        ],
        "shots": [[r, c, kind] for (r, c), kind in board.shots.items()],
    }


def board_from_dict(data):
    """Atkuria lentą. Jei duomenys neįmanomi (persidengimas, už ribų ir pan.), meta ValueError."""
    board = Board()
    for ship_data in data["ships"]:
        cells = [tuple(c) for c in ship_data["cells"]]
        if not board.place_ship(cells):
            raise ValueError("neteisingas laivo išdėstymas")
        for hit in ship_data["hits"]:
            hit = tuple(hit)
            if hit not in cells:
                raise ValueError("pataikymas ne laive")
            board.ships[-1].hits.add(hit)
    for r, c, kind in data["shots"]:
        if not board.in_bounds((r, c)) or kind not in ("hit", "miss") or (r, c) in board.shots:
            raise ValueError("neteisingas šūvis")
        board.shots[(r, c)] = kind
    # Pataikymai laivuose ir šūvių žemėlapis turi sutapti.
    for (r, c), kind in board.shots.items():
        ship = board.ship_at((r, c))
        if (kind == "hit") != (ship is not None and (r, c) in ship.hits):
            raise ValueError("šūviai nesutampa su pataikymais")
    return board


def save_game(path, state):
    """Išsaugo partiją. state raktai tokie patys kaip load_game rezultate."""
    data = {
        "version": VERSION,
        "saved_at": time.strftime("%Y-%m-%d %H:%M"),
        "difficulty": state["difficulty"],
        "turn": state["turn"],
        "message": state["message"],
        "player": board_to_dict(state["player"]),
        "enemy": board_to_dict(state["enemy"]),
        "player_shots": state["player_shots"],
        "player_hits": state["player_hits"],
        "computer_shots": state["computer_shots"],
        "elapsed": state["elapsed"],
        "fleet_manual": state["fleet_manual"],
    }
    return save_json(path, data)


def load_game(path, valid_difficulties):
    """Įkelia išsaugotą partiją arba grąžina None, jei failo nėra ar jis netinkamas."""
    data = load_json(path, None)
    if not isinstance(data, dict):
        return None
    try:
        if data["version"] != VERSION:
            return None
        if data["difficulty"] not in valid_difficulties or data["turn"] not in ("player", "computer"):
            return None
        player = board_from_dict(data["player"])
        enemy = board_from_dict(data["enemy"])
        expected = sorted(S.SHIP_LENGTHS)
        for board in (player, enemy):
            if sorted(s.length for s in board.ships) != expected:
                return None
        if player.all_sunk() or enemy.all_sunk():
            return None             # baigta partija neturi būti išsaugota
        return {
            "difficulty": data["difficulty"],
            "turn": data["turn"],
            "message": str(data["message"]),
            "player": player,
            "enemy": enemy,
            "player_shots": max(0, int(data["player_shots"])),
            "player_hits": max(0, int(data["player_hits"])),
            "computer_shots": max(0, int(data["computer_shots"])),
            "elapsed": max(0.0, float(data["elapsed"])),
            "fleet_manual": bool(data["fleet_manual"]),
            "saved_at": str(data["saved_at"]),
        }
    except (KeyError, TypeError, ValueError, IndexError):
        return None


def delete_save(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        print(f"Nepavyko ištrinti {path}: {e}")