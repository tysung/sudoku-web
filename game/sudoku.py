"""Sudoku rules, puzzle generation and game state. No pygame in here."""

import random

SIZE = 9
CELLS = 81
ALL_DIGITS = 0b1111111110  # bits 1..9
LEVELS = {"Easy": 42, "Medium": 34, "Hard": 27}  # name -> number of givens
MAX_ATTEMPTS = 20


def _units(cell):
    row, col = divmod(cell, SIZE)
    return row, col, row // 3 * 3 + col // 3


UNITS = [_units(cell) for cell in range(CELLS)]
PEERS = [
    [other for other in range(CELLS)
     if other != cell and any(a == b for a, b in zip(UNITS[cell], UNITS[other]))]
    for cell in range(CELLS)
]


def solve(grid, limit=1, rng=random):
    """Return up to `limit` solutions of `grid` (a list of 81 digits, 0 = blank).

    Digits are tried in random order, so solving an empty grid gives a random
    complete one. A grid that already breaks the rules has no solutions.
    """
    rows, cols, boxes = [0] * SIZE, [0] * SIZE, [0] * SIZE
    grid = list(grid)
    blanks = []
    for cell, digit in enumerate(grid):
        if digit == 0:
            blanks.append(cell)
            continue
        row, col, box = UNITS[cell]
        bit = 1 << digit
        if (rows[row] | cols[col] | boxes[box]) & bit:
            return []
        rows[row] |= bit
        cols[col] |= bit
        boxes[box] |= bit

    solutions = []

    def search():
        if not blanks:
            solutions.append(list(grid))
            return
        # Branch on the blank with the fewest candidates.
        best_index, best_mask, best_count = 0, 0, 10
        for index, cell in enumerate(blanks):
            row, col, box = UNITS[cell]
            mask = ALL_DIGITS & ~(rows[row] | cols[col] | boxes[box])
            count = bin(mask).count("1")
            if count < best_count:
                best_index, best_mask, best_count = index, mask, count
                if count <= 1:
                    break
        if best_count == 0:
            return

        cell = blanks[best_index]
        blanks[best_index] = blanks[-1]
        blanks.pop()
        row, col, box = UNITS[cell]
        digits = [d for d in range(1, 10) if best_mask >> d & 1]
        rng.shuffle(digits)
        for digit in digits:
            bit = 1 << digit
            grid[cell] = digit
            rows[row] |= bit
            cols[col] |= bit
            boxes[box] |= bit
            search()
            rows[row] ^= bit
            cols[col] ^= bit
            boxes[box] ^= bit
            if len(solutions) >= limit:
                break
        grid[cell] = 0
        blanks.append(cell)
        blanks[best_index], blanks[-1] = blanks[-1], blanks[best_index]

    search()
    return solutions


def generate_steps(level, rng=random):
    """Make a puzzle with exactly one solution, in small steps.

    A generator, so the browser can keep drawing while it works: it yields None
    until it finally yields a finished Game.
    """
    target = LEVELS[level]
    best = None
    for _ in range(MAX_ATTEMPTS):
        solution = solve([0] * CELLS, rng=rng)[0]
        puzzle = list(solution)
        givens = CELLS
        for cell in rng.sample(range(CELLS), CELLS):
            if givens == target:
                break
            puzzle[cell] = 0
            if len(solve(puzzle, limit=2, rng=rng)) == 1:
                givens -= 1
            else:
                puzzle[cell] = solution[cell]
            yield None
        if best is None or givens < best[0]:
            best = (givens, puzzle, solution)
        if givens == target:
            break
    yield Game(level, best[1], best[2])


def generate(level, rng=random):
    for result in generate_steps(level, rng):
        if result is not None:
            return result


class Game:
    """One puzzle in progress."""

    def __init__(self, level, puzzle, solution):
        self.level = level
        self.puzzle = list(puzzle)
        self.solution = list(solution)
        self.grid = list(puzzle)
        self.notes = [0] * CELLS  # bit mask of pencilled digits per cell
        self.hints = 0
        self.seconds = 0.0
        self.revealed = False
        self._undo = []  # each entry: [(cell, old digit, old notes), ...]

    @property
    def won(self):
        return self.grid == self.solution and not self.revealed

    @property
    def over(self):
        return self.grid == self.solution

    def is_given(self, cell):
        return self.puzzle[cell] != 0

    def has_conflict(self, cell):
        digit = self.grid[cell]
        return digit != 0 and any(self.grid[p] == digit for p in PEERS[cell])

    def mistakes(self):
        return [c for c in range(CELLS) if self.grid[c] not in (0, self.solution[c])]

    def remaining(self, digit):
        return max(0, SIZE - self.grid.count(digit))

    def place(self, cell, digit):
        """Put a digit in a cell (0 clears it). Returns True if anything changed."""
        if self.over or self.is_given(cell):
            return False
        if self.grid[cell] == digit and not self.notes[cell]:
            return False
        changed = [cell]
        if digit:
            changed += [p for p in PEERS[cell] if self.notes[p] >> digit & 1]
        self._remember(changed)
        self.grid[cell] = digit
        self.notes[cell] = 0
        for peer in changed[1:]:
            self.notes[peer] &= ~(1 << digit)
        return True

    def toggle_note(self, cell, digit):
        if self.over or self.grid[cell] != 0:
            return False
        self._remember([cell])
        self.notes[cell] ^= 1 << digit
        return True

    def undo(self):
        if self.over or not self._undo:
            return False
        for cell, digit, notes in self._undo.pop():
            self.grid[cell] = digit
            self.notes[cell] = notes
        return True

    def hint(self, preferred=None, rng=random):
        """Fill in one correct digit, in `preferred` if it needs one. Returns the cell."""
        unsolved = [c for c in range(CELLS) if self.grid[c] != self.solution[c]]
        if not unsolved:
            return None
        cell = preferred if preferred in unsolved else rng.choice(unsolved)
        self.place(cell, self.solution[cell])
        self.hints += 1
        return cell

    def reveal(self):
        self.revealed = True
        self.grid = list(self.solution)
        self.notes = [0] * CELLS

    def _remember(self, cells):
        self._undo.append([(c, self.grid[c], self.notes[c]) for c in cells])

    def to_dict(self):
        return {
            "version": 1,
            "level": self.level,
            "puzzle": self.puzzle,
            "grid": self.grid,
            "notes": self.notes,
            "hints": self.hints,
            "seconds": int(self.seconds),
        }

    @classmethod
    def from_dict(cls, data):
        """Rebuild a saved game. Raises ValueError if the data is not valid."""
        def int_list(key, top):
            values = data.get(key)
            if (not isinstance(values, list) or len(values) != CELLS
                    or not all(type(v) is int and 0 <= v <= top for v in values)):
                raise ValueError(f"bad {key}")
            return values

        if not isinstance(data, dict) or data.get("version") != 1:
            raise ValueError("not a saved game")
        if data.get("level") not in list(LEVELS):
            raise ValueError("bad level")
        puzzle, grid, notes = int_list("puzzle", 9), int_list("grid", 9), int_list("notes", 1022)
        hints, seconds = data.get("hints"), data.get("seconds")
        if not all(type(v) is int and v >= 0 for v in (hints, seconds)):
            raise ValueError("bad counters")
        if any(p and p != g for p, g in zip(puzzle, grid)):
            raise ValueError("givens were changed")
        # 17 givens is the proven minimum for a single solution.
        if sum(1 for p in puzzle if p) < 17:
            raise ValueError("too few givens")
        solutions = solve(puzzle, limit=2)
        if len(solutions) != 1:
            raise ValueError("puzzle does not have exactly one solution")
        game = cls(data["level"], puzzle, solutions[0])
        game.grid = list(grid)
        game.notes = list(notes)
        game.hints = hints
        game.seconds = float(seconds)
        return game
