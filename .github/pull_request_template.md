## What and why

## Checks

- [ ] `uv run pytest -q` (branch coverage at least 90 %; no test reaches a real engine)
- [ ] `uv run ruff check .` and `uv run ruff format --check .`
- [ ] Pictures regenerated (`scripts/screenshots.py`) if the drawing changed; icons re-exported from `design/final` if they changed
- [ ] `CHANGELOG.md` updated for user-visible changes
- [ ] Every request to the engine is in `specs/*/contracts/engine.md` (`tests/test_requests.py`); no new kind of change to a container
- [ ] Reads only while a control is visible
- [ ] `uv run python scripts/scan_public.py --commits origin/main..HEAD` finds nothing personal
- [ ] The Spec Kit documents (`specs/`) still match the code
