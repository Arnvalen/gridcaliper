# For AI agents

- **To measure something for a user**, follow [skills/gridcaliper/SKILL.md](skills/gridcaliper/SKILL.md).
- **To change the code**, read [docs/how-it-works.md](docs/how-it-works.md) first.

## Working on the code

```bash
pip install -e ".[dev]"
pytest -n auto --dist loadfile                # less than one minute; the tests draw their own photos
ruff check . && ruff format --check .
```

- `src/gridcaliper/grid.py` finds the grid and fits the camera. `photo.py` reads the photo in mm. `caliper.py` and `round.py` measure. `export.py`, `freecad.py` and `report.py` write files. `cli.py` is the command line.
- All lengths are in millimetres, on the paper, with x to the right and y down.
- A change in the measuring code needs a test with a synthetic object of known size (`tests/synthetic.py`).
- Do not write an accuracy figure that has not been measured. State in `docs/accuracy.md` what was checked and how.
- Keep the copyright lines at the top of the source files and the content of `NOTICE`.
- Never commit a photo with a location in its metadata.
