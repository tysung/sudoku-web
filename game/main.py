"""Sudoku in pygame. Runs on the desktop, and in the browser through pygbag."""

import asyncio
import random
import time

import pygame

import storage
from sudoku import CELLS, LEVELS, PEERS, SIZE, generate_steps

WIDTH, HEIGHT = 940, 660
CELL = 64
BOARD = pygame.Rect(42, 42, CELL * SIZE, CELL * SIZE)
PANEL_X, PANEL_W = 660, 240
SAVE_EVERY = 5.0  # seconds, so the timer survives closing the tab

BACKGROUND = (238, 241, 245)
WHITE = (255, 255, 255)
INK = (31, 41, 55)
MUTED = (91, 101, 117)
GRID_LINE = (190, 198, 209)
BLUE = (29, 78, 216)
RED = (190, 24, 24)
GREEN = (21, 118, 60)
PEER_FILL = (233, 239, 250)
SAME_FILL = (200, 216, 247)
SELECTED_FILL = (253, 224, 130)
WRONG_FILL = (252, 218, 218)
BUTTON_FILL = (255, 255, 255)
HOVER_FILL = (222, 231, 248)

DIGIT_KEYS = {getattr(pygame, f"K_{d}"): d for d in range(10)}
DIGIT_KEYS.update({getattr(pygame, f"K_KP{d}"): d for d in range(10)})
DIGIT_KEYS.update({pygame.K_BACKSPACE: 0, pygame.K_DELETE: 0})
ARROW_KEYS = {
    pygame.K_UP: (-1, 0), pygame.K_DOWN: (1, 0),
    pygame.K_LEFT: (0, -1), pygame.K_RIGHT: (0, 1),
}


class Button:
    def __init__(self, rect, label, action):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.action = action


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Sudoku")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.fonts = {size: pygame.font.Font(None, size) for size in (20, 24, 28, 44, 52)}
        self.running = True
        self.selected = 40
        self.notes_mode = False
        self.marked_wrong = set()
        self.message = ("", MUTED)
        self.confirm_reveal = False
        self.generating = None
        self.unsaved_time = 0.0

        self.game = storage.load()
        if self.game is not None and self.game.over:
            self.game = None
        self.menu_open = self.game is None
        if self.game:
            self.say("Welcome back!")

        self.pad = [
            Button((PANEL_X + (d - 1) % 3 * 82, 146 + (d - 1) // 3 * 64, 76, 58),
                   str(d), lambda d=d: self.enter(d))
            for d in range(1, 10)
        ]
        half = (PANEL_W - 8) // 2
        self.notes_button = Button((PANEL_X, 346, half, 44), "Notes: off", self.toggle_notes)
        self.reveal_button = Button((PANEL_X + half + 8, 450, half, 44), "Solution", self.reveal)
        self.tools = [
            self.notes_button,
            Button((PANEL_X + half + 8, 346, half, 44), "Erase", lambda: self.enter(0)),
            Button((PANEL_X, 398, half, 44), "Undo", self.undo),
            Button((PANEL_X + half + 8, 398, half, 44), "Hint", self.hint),
            Button((PANEL_X, 450, half, 44), "Check", self.check),
            self.reveal_button,
            Button((PANEL_X, 502, PANEL_W, 44), "New game", self.open_menu),
        ]
        self.menu_box = pygame.Rect(0, 0, 340, 346)
        self.menu_box.center = (WIDTH // 2, HEIGHT // 2)
        x, y = self.menu_box.x + 40, self.menu_box.y + 84
        self.menu = [
            Button((x, y + i * 60, 260, 50), level, lambda level=level: self.start(level))
            for i, level in enumerate(LEVELS)
        ]
        self.cancel = Button((x, y + 190, 260, 44), "Close", self.close_menu)

    # ----- actions -----

    def say(self, text, color=MUTED):
        self.message = (text, color)

    def open_menu(self):
        self.menu_open = True

    def close_menu(self):
        self.menu_open = False

    def start(self, level):
        self.generating = generate_steps(level)

    def continue_generating(self):
        """Work for a few milliseconds, then give the screen a turn."""
        deadline = time.perf_counter() + 0.012
        while time.perf_counter() < deadline:
            game = next(self.generating)
            if game is not None:
                self.game = game
                self.generating = None
                self.menu_open = False
                self.notes_mode = False
                self.marked_wrong.clear()
                self.selected = game.grid.index(0)
                self.say("Pick a cell, then a number.")
                storage.save(game)
                return

    def changed(self):
        self.marked_wrong.clear()
        if self.game.won:
            self.say("Solved!", GREEN)
            self.menu_open = True
        self.save()

    def save(self):
        self.unsaved_time = 0.0
        if not storage.save(self.game):
            self.say("Progress could not be saved.", RED)

    def enter(self, digit):
        game, cell = self.game, self.selected
        if game.over:
            return
        if game.is_given(cell):
            self.say("You can't change this number.")
            return
        if self.notes_mode and digit:
            if not game.toggle_note(cell, digit):
                self.say("Erase the number to add notes.")
                return
            self.say("")
        else:
            if not game.place(cell, digit):
                return
            self.say("")
            if game.has_conflict(cell):
                self.say(f"Another {digit} is in the way.", RED)
        self.changed()

    def toggle_notes(self):
        self.notes_mode = not self.notes_mode

    def undo(self):
        if self.game.undo():
            self.say("")
            self.changed()
        elif not self.game.over:
            self.say("Nothing to undo.")

    def hint(self):
        cell = self.game.hint(self.selected)
        if cell is not None:
            self.selected = cell
            self.say(f"This one is {self.game.grid[cell]}.")
            self.changed()

    def check(self):
        if self.game.over:
            return
        wrong = self.game.mistakes()
        self.marked_wrong = set(wrong)
        if not wrong:
            self.say("No mistakes so far.", GREEN)
        elif len(wrong) == 1:
            self.say("1 number is wrong.", RED)
        else:
            self.say(f"{len(wrong)} numbers are wrong.", RED)

    def reveal(self):
        if self.game.over:
            return
        if not self.confirm_reveal:
            self.confirm_reveal = True
            self.say("This ends the game. Sure?", RED)
            return
        self.confirm_reveal = False
        self.game.reveal()
        self.marked_wrong.clear()
        self.say("Here is the solution.")
        self.save()

    # ----- input -----

    def active_buttons(self):
        if self.generating:
            return []
        if self.menu_open:
            return self.menu + ([self.cancel] if self.game else [])
        return self.pad + self.tools

    def click(self, pos):
        pressed = next((b for b in self.active_buttons() if b.rect.collidepoint(pos)), None)
        if pressed is not self.reveal_button:
            self.cancel_reveal()
        if pressed:
            pressed.action()
        elif not self.menu_open and not self.generating and BOARD.collidepoint(pos):
            col, row = (pos[0] - BOARD.x) // CELL, (pos[1] - BOARD.y) // CELL
            self.selected = row * SIZE + col

    def cancel_reveal(self):
        if self.confirm_reveal:
            self.confirm_reveal = False
            self.say("")

    def key(self, event):
        if self.generating:
            return
        if self.menu_open:
            if event.key == pygame.K_ESCAPE and self.game:
                self.close_menu()
            return
        self.cancel_reveal()
        if event.key in DIGIT_KEYS:
            self.enter(DIGIT_KEYS[event.key])
        elif event.key in ARROW_KEYS:
            down, right = ARROW_KEYS[event.key]
            row, col = divmod(self.selected, SIZE)
            self.selected = (row + down) % SIZE * SIZE + (col + right) % SIZE
        elif event.key == pygame.K_n:
            self.toggle_notes()
        elif event.key == pygame.K_h:
            self.hint()
        elif event.key == pygame.K_c:
            self.check()
        elif event.key in (pygame.K_u, pygame.K_z):
            self.undo()

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.click(event.pos)
        elif event.type == pygame.KEYDOWN:
            self.key(event)

    def update(self, seconds):
        if self.generating:
            self.continue_generating()
        elif self.game and not self.menu_open and not self.game.over:
            # The cap pauses the clock while the browser tab is hidden.
            seconds = min(seconds, 0.25)
            self.game.seconds += seconds
            self.unsaved_time += seconds
            if self.unsaved_time >= SAVE_EVERY:
                self.save()

    # ----- drawing -----

    def text(self, text, size, color, **anchor):
        image = self.fonts[size].render(text, True, color)
        self.screen.blit(image, image.get_rect(**anchor))

    def draw_button(self, button, active=False, note=""):
        hover = button.rect.collidepoint(pygame.mouse.get_pos())
        fill = BLUE if active else HOVER_FILL if hover else BUTTON_FILL
        ink = WHITE if active else INK
        pygame.draw.rect(self.screen, fill, button.rect, border_radius=8)
        pygame.draw.rect(self.screen, BLUE if active else GRID_LINE, button.rect, 1, border_radius=8)
        if note:
            self.text(button.label, 44, ink, center=(button.rect.centerx, button.rect.y + 24))
            self.text(note, 20, MUTED, center=(button.rect.centerx, button.rect.bottom - 10))
        else:
            self.text(button.label, 28, ink, center=button.rect.center)

    def draw_board(self):
        game = self.game
        pygame.draw.rect(self.screen, WHITE, BOARD)
        digit = game.grid[self.selected] if game else 0
        for cell in range(CELLS if game else 0):
            row, col = divmod(cell, SIZE)
            rect = pygame.Rect(BOARD.x + col * CELL, BOARD.y + row * CELL, CELL, CELL)
            value = game.grid[cell]
            fill = None
            if cell == self.selected:
                fill = SELECTED_FILL
            elif cell in self.marked_wrong:
                fill = WRONG_FILL
            elif digit and value == digit:
                fill = SAME_FILL
            elif cell in PEERS[self.selected]:
                fill = PEER_FILL
            if fill:
                pygame.draw.rect(self.screen, fill, rect)

            if value:
                bad = game.has_conflict(cell) or cell in self.marked_wrong
                color = RED if bad else INK if game.is_given(cell) else BLUE
                self.text(str(value), 52, color, center=(rect.centerx, rect.centery + 2))
                if bad:  # not by colour alone
                    pygame.draw.line(self.screen, RED, (rect.x + 14, rect.bottom - 8),
                                     (rect.right - 14, rect.bottom - 8), 3)
            elif game.notes[cell]:
                for d in range(1, 10):
                    if game.notes[cell] >> d & 1:
                        self.text(str(d), 24, MUTED, center=(
                            rect.x + 13 + (d - 1) % 3 * 19, rect.y + 14 + (d - 1) // 3 * 19))

        # Thin lines first, so the thick ones are never cut.
        for i in sorted(range(SIZE + 1), key=lambda i: i % 3 == 0):
            color, width = (INK, 3) if i % 3 == 0 else (GRID_LINE, 1)
            x, y = BOARD.x + i * CELL, BOARD.y + i * CELL
            pygame.draw.line(self.screen, color, (BOARD.x, y), (BOARD.right, y), width)
            pygame.draw.line(self.screen, color, (x, BOARD.y), (x, BOARD.bottom), width)

    def draw_panel(self):
        game = self.game
        self.text("Sudoku", 52, INK, topleft=(PANEL_X, 40))
        if game:
            minutes, seconds = divmod(int(game.seconds), 60)
            self.text(f"{game.level}   {minutes:02d}:{seconds:02d}", 28, INK, topleft=(PANEL_X, 88))
            self.text(f"Hints used: {game.hints}", 24, MUTED, topleft=(PANEL_X, 114))
        for d, button in enumerate(self.pad, 1):
            left = game.remaining(d) if game else 9
            self.draw_button(button, note=f"{left} left" if left else "done")
        self.notes_button.label = "Notes: on" if self.notes_mode else "Notes: off"
        self.reveal_button.label = "Sure?" if self.confirm_reveal else "Solution"
        for button in self.tools:
            self.draw_button(button, active=button is self.notes_button and self.notes_mode)
        text, color = self.message
        self.text(text, 24, color, topleft=(PANEL_X, 566))
        self.text("Keys: arrows, 1-9, N notes, U undo", 20, MUTED, topleft=(PANEL_X, 602))

    def draw_menu(self):
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((31, 41, 55, 140))
        self.screen.blit(shade, (0, 0))
        box = self.menu_box.copy()
        if not self.game:  # no Close button
            box.height -= 56
        pygame.draw.rect(self.screen, WHITE, box, border_radius=14)
        if self.generating:
            self.text("Making a puzzle...", 44, INK, center=box.center)
            return
        title, color = "New game", INK
        if self.game and self.game.won:
            minutes, seconds = divmod(int(self.game.seconds), 60)
            title, color = f"Solved in {minutes:02d}:{seconds:02d}", GREEN
        self.text(title, 44, color, center=(box.centerx, box.y + 46))
        for button in self.active_buttons():
            self.draw_button(button)

    def draw(self):
        self.screen.fill(BACKGROUND)
        self.draw_board()
        self.draw_panel()
        if self.menu_open:
            self.draw_menu()
        pygame.display.flip()


async def main():
    if storage.IN_BROWSER:
        # Python in the browser starts from the same random state on every page load.
        random.seed(time.time_ns())
        storage.window.document.body.style.background = "#eef1f5"  # same as BACKGROUND
    app = App()
    clock = pygame.time.Clock()
    while app.running:
        seconds = clock.tick(60) / 1000
        for event in pygame.event.get():
            app.handle(event)
        app.update(seconds)
        app.draw()
        await asyncio.sleep(0)  # hands control back to the browser
    if app.game:
        storage.save(app.game)
    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())
