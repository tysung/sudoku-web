"""Keeps one saved game: localStorage in the browser, a JSON file on the desktop."""

import json
import sys
from pathlib import Path

from sudoku import Game

KEY = "sudoku-save"
FILE = Path(__file__).resolve().parent.parent / "sudoku-save.json"
IN_BROWSER = sys.platform == "emscripten"

if IN_BROWSER:
    from platform import window


def save(game):
    """Returns False if the save could not be written."""
    text = json.dumps(game.to_dict())
    try:
        if IN_BROWSER:
            window.localStorage.setItem(KEY, text)
        else:
            FILE.write_text(text, encoding="utf-8")
    except Exception:  # private browsing or a full disk must not stop the game
        return False
    return True


def load():
    """Returns the saved Game, or None if there is none or it is damaged."""
    try:
        if IN_BROWSER:
            text = window.localStorage.getItem(KEY)
        else:
            text = FILE.read_text(encoding="utf-8")
        return Game.from_dict(json.loads(str(text))) if text else None
    except Exception:
        return None
