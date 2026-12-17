import os

os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame
import pytest

import main
import storage


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "FILE", tmp_path / "save.json")
    app = main.App()
    said = []
    say = app.say
    monkeypatch.setattr(app, "say", lambda text, *color: (said.append(text), say(text, *color)))
    yield app
    app.draw()
    for text in said:
        assert app.fonts[24].size(text)[0] <= main.PANEL_W + 20, f"too wide: {text}"


def click(app, pos):
    app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))


def press(app, key):
    app.handle(pygame.event.Event(pygame.KEYDOWN, key=key))


def button(app, label):
    return next(b for b in app.active_buttons() if b.label == label).rect.center


def select(app, cell):
    row, col = divmod(cell, 9)
    click(app, (main.BOARD.x + col * main.CELL + 20, main.BOARD.y + row * main.CELL + 20))
    assert app.selected == cell


def start(app, level="Easy"):
    app.draw()
    click(app, button(app, level))
    while app.generating:
        app.update(0.01)
        app.draw()
    assert app.game.level == level and not app.menu_open


def test_play_to_a_win_with_mouse_and_keys(app):
    start(app)
    for i, cell in enumerate([c for c in range(81) if app.game.grid[c] == 0]):
        assert not app.game.won
        select(app, cell)
        digit = app.game.solution[cell]
        if i % 2:
            press(app, getattr(pygame, f"K_{digit}"))
        else:
            click(app, button(app, str(digit)))
    assert app.game.won and app.menu_open
    app.draw()
    start(app, "Hard")


def test_notes_hint_check_and_undo(app):
    start(app)
    cell = app.game.grid.index(0)
    select(app, cell)
    click(app, button(app, "Notes: off"))
    press(app, pygame.K_5)
    assert app.game.notes[cell] == 1 << 5
    app.draw()
    press(app, pygame.K_n)
    for wrong in range(1, 10):
        if wrong != app.game.solution[cell]:
            press(app, getattr(pygame, f"K_{wrong}"))
            click(app, button(app, "Check"))
            assert app.marked_wrong == {cell}
            app.draw()
            click(app, button(app, "Undo"))
    assert app.game.notes[cell] == 1 << 5
    click(app, button(app, "Hint"))
    assert app.game.grid[cell] == app.game.solution[cell]
    click(app, button(app, "Check"))
    for _ in range(3):
        click(app, button(app, "Undo"))
    select(app, next(c for c in range(81) if app.game.is_given(c)))
    press(app, pygame.K_1)
    assert [g for g in app.game.puzzle if g] == [g for g in app.game.grid if g]


def test_solution_needs_two_clicks(app):
    start(app)
    click(app, button(app, "Solution"))
    app.draw()
    select(app, 0)  # anything else cancels
    click(app, app.reveal_button.rect.center)
    assert not app.game.over
    click(app, app.reveal_button.rect.center)
    assert app.game.over and not app.game.won and not app.menu_open


def test_game_is_restored(app):
    start(app)
    click(app, button(app, "Hint"))
    app.update(0.2)
    assert main.App().game.grid == app.game.grid


def test_close_keeps_the_game(app):
    start(app)
    grid = list(app.game.grid)
    click(app, button(app, "New game"))
    app.draw()
    click(app, button(app, "Close"))
    assert app.game.grid == grid and not app.menu_open
