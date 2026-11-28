"""Duomenų saugojimas JSON failuose (aplankas data/): žaidimų istorija ir rekordai."""

import json
import os

import settings as S
from i18n import DEFAULT_LANGUAGE, LANGUAGES

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")

DEFAULT_SETTINGS = {
    "extra_turn": S.EXTRA_TURN_ON_HIT,
    "delay_index": 1,
    "sound": True,
    "animations": True,
    "language": DEFAULT_LANGUAGE,
    "fullscreen": False,
}


def load_json(path, default):
    """Nuskaito JSON failą. Jei failo nėra arba jis sugadintas, grąžina default."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data):
    """Išsaugo JSON failą (pirma į laikinąjį, kad nesugadintų seno). Grąžina True/False."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except OSError as e:
        print(f"Nepavyko išsaugoti {path}: {e}")
        return False


def load_settings(path=SETTINGS_FILE):
    """Nuskaito nustatymus. Trūkstamos ar blogos reikšmės pakeičiamos numatytosiomis."""
    data = load_json(path, {})
    settings = dict(DEFAULT_SETTINGS)
    if isinstance(data, dict):
        for key, default in DEFAULT_SETTINGS.items():
            value = data.get(key)
            if type(value) is type(default):        # bool lieka bool, int lieka int
                settings[key] = value
        if settings["language"] not in LANGUAGES:
            settings["language"] = DEFAULT_SETTINGS["language"]
    if not 0 <= settings["delay_index"] < len(S.AI_DELAY_OPTIONS):
        settings["delay_index"] = DEFAULT_SETTINGS["delay_index"]
    return settings


def save_settings(settings, path=SETTINGS_FILE):
    return save_json(path, settings)


class History:
    """Sužaistų partijų sąrašas: kiekviena partija yra žodynas (dict)."""

    def __init__(self, path=HISTORY_FILE):
        self.path = path
        data = load_json(path, [])
        self.games = [g for g in data if isinstance(g, dict)] if isinstance(data, list) else []

    def add(self, record):
        self.games.append(record)
        del self.games[:-S.HISTORY_LIMIT]       # paliekame tik paskutines HISTORY_LIMIT
        save_json(self.path, self.games)

    def clear(self):
        self.games = []
        save_json(self.path, self.games)

    def recent(self, n):
        """Paskutinės n partijų, naujausios pirmos."""
        return list(reversed(self.games[-n:]))

    def records(self, keys):
        """Statistika kiekvienam sunkumui: partijos, pergalės, geriausi rezultatai.

        Rekordas = mažiausias šūvių skaičius pergalėje (pergalėje visada pataikoma
        17 kartų, todėl mažiau šūvių = didesnis taiklumas).
        """
        out = {}
        for key in keys:
            games = [g for g in self.games if g.get("difficulty") == key]
            wins = [g for g in games if g.get("result") == "won"]
            shots = [g["shots"] for g in wins if isinstance(g.get("shots"), int)]
            times = [g["duration"] for g in wins if isinstance(g.get("duration"), (int, float))]
            out[key] = {
                "games": len(games),
                "wins": len(wins),
                "best_shots": min(shots, default=None),
                "best_time": min(times, default=None),
            }
        return out