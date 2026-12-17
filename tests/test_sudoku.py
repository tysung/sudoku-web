import random

import pytest

import storage
from sudoku import LEVELS, Game, generate, solve


def make(level="Medium", seed=1):
    return generate(level, random.Random(seed))


def blanks(game):
    return [c for c in range(81) if game.grid[c] == 0]


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("seed", range(5))
def test_puzzles_have_one_solution(level, seed):
    game = make(level, seed)
    assert solve(game.puzzle, limit=2) == [game.solution]
    assert sum(1 for d in game.puzzle if d) == LEVELS[level]
    for i in range(9):
        assert set(game.solution[i * 9:i * 9 + 9]) == set(range(1, 10))
        assert set(game.solution[i::9]) == set(range(1, 10))


def test_solver_rejects_broken_grid_and_counts_to_limit():
    assert solve([5, 5] + [0] * 79) == []
    assert len(solve([0] * 81, limit=3)) == 3


def test_filling_every_blank_wins():
    game = make()
    for cell in blanks(game):
        assert not game.won
        assert game.place(cell, game.solution[cell])
    assert game.won and game.over


def test_givens_cannot_change():
    game = make()
    given = next(c for c in range(81) if game.is_given(c))
    assert not game.place(given, 1)
    assert not game.toggle_note(given, 1)
    assert game.grid == game.puzzle


def test_mistakes_and_undo():
    game = make()
    cell = blanks(game)[0]
    wrong = game.solution[cell] % 9 + 1
    game.place(cell, wrong)
    assert game.mistakes() == [cell]
    assert game.undo() and game.grid == game.puzzle
    assert not game.undo()


def test_placing_clears_peer_notes_and_undo_restores_them():
    game = make()
    cells = blanks(game)
    a, b = next((a, b) for a in cells for b in cells if a < b and a // 9 == b // 9)
    digit = game.solution[a]
    game.toggle_note(b, digit)
    game.place(a, digit)
    assert game.notes[b] == 0
    game.undo()
    assert game.notes[b] == 1 << digit and game.grid[a] == 0


def test_hint_uses_selected_cell():
    game = make()
    cell = blanks(game)[3]
    assert game.hint(cell) == cell
    assert game.grid[cell] == game.solution[cell] and game.hints == 1


def test_reveal_is_not_a_win():
    game = make()
    game.reveal()
    assert game.over and not game.won


def test_save_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "FILE", tmp_path / "save.json")
    assert storage.load() is None
    game = make()
    game.hint()
    game.toggle_note(blanks(game)[0], 4)
    game.seconds = 75.5
    assert storage.save(game)
    loaded = storage.load()
    assert loaded.to_dict() == game.to_dict() and loaded.solution == game.solution


def test_damaged_saves_are_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "FILE", tmp_path / "save.json")
    for text in ("", "{", "null", "[]", '{"version": 1}'):
        storage.FILE.write_text(text)
        assert storage.load() is None
    good = make().to_dict()
    for key, bad in [("puzzle", [0] * 81), ("grid", [0] * 81), ("notes", [1]),
                     ("level", []), ("hints", -1), ("seconds", "x")]:
        with pytest.raises(ValueError):
            Game.from_dict({**good, key: bad})
