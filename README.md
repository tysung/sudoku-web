# Sudoku (pygame, in the browser)

**Play: https://tysung.github.io/sudoku-web/**

The game is in `game/`: `sudoku.py` has the rules and puzzle generator, `main.py` the
pygame interface, `storage.py` the saved game. pygbag packs it to run in a web browser.

Run these from this folder:

```powershell
uv run python game/main.py                                              # play in a window
uv run pytest -q                                                        # run the tests
uv run python -m pygbag --title Sudoku --ume_block 0 --build game       # build the web version
uv run python -m http.server 8123 --bind 127.0.0.1 -d game/build/web    # then open http://127.0.0.1:8123
```

Open the local copy as `127.0.0.1`, not `localhost`: on `localhost` pygbag expects its own
development server and the page stays grey.

The public site is the `gh-pages` branch, which holds only the contents of `game/build/web`
(plus an empty `.nojekyll`). Pushing to `main` does not update it: rebuild, then push the new
build to `gh-pages`. Players need internet access, because the page loads Python and pygame
from pygbag's CDN.
