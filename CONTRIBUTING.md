# Contributing to Ekagra

Thanks for wanting to help! Every contribution counts: code, docs, testing on real hardware,
design, or simply reporting a bug.

## Ways to contribute

- 🐛 **Report bugs** with the bug template
- 💡 **Suggest features** in [Discussions → Ideas](https://github.com/Thegradlew-official/ekagra/discussions)
- 🧑‍💻 **Pick an issue**: start with [`good first issue`](https://github.com/Thegradlew-official/ekagra/labels/good%20first%20issue)
  or [`help wanted`](https://github.com/Thegradlew-official/ekagra/labels/help%20wanted)
- 🔌 **Test hardware**: tell us which boards and amplifiers you tried
- 📖 **Improve docs**: typos, tutorials, translations (Hindi welcome!)

Comment on an issue to claim it, so nobody duplicates work. If you go quiet for 14 days we may free it up.

## Development setup

### App and firmware

- Edit the student app in `app/ekagra_app.html`. Open it in a browser and use **Demo mode** to test.
- Copy it into the firmware with `python tools/embed_app.py` (CI checks this).
- Firmware: Arduino IDE 2 + esp32 core 3.x, board **ESP32S3 Dev Module**. See [firmware/README.md](firmware/README.md).
- Hardware: edit `hardware/cad/build_v3.py` and rebuild with Blender 4.x.

### Python toolkit

```bash
git clone https://github.com/<your-username>/ekagra
cd ekagra/core
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format .
```

## Pull request flow

1. Fork and create a branch: `git checkout -b feat/blink-detection`
2. Keep PRs small and focused, one change per PR
3. Add or update tests for code changes
4. Make sure `pytest` and `ruff check .` pass
5. Open the PR and fill in the template, linking the issue (`Closes #12`)

A maintainer reviews within a few days. CI must be green before merge.

## Commit messages

We use [Conventional Commits](https://www.conventionalcommits.org/):

```
feat(core): add eye-blink artifact rejection
fix(firmware): correct sample timing drift
docs: add Hindi setup guide
```

## Releasing the Python toolkit

Maintainers publish `ekagra` to PyPI from a git tag. The
[Release workflow](.github/workflows/release.yml) runs the tests, builds the sdist and wheel,
checks them with `twine`, and uploads them with PyPI trusted publishing (no API token).

**One-time setup** (repo owner):

1. On PyPI, add a trusted publisher for project `ekagra` (a "pending publisher" if it does not
   exist yet): owner `Thegradlew-official`, repository `neurobooster`, workflow `release.yml`,
   environment `pypi`.
2. On GitHub, create an environment named `pypi` (Settings → Environments). Adding yourself as a
   required reviewer means every upload waits for your OK.

**Each release:**

1. Bump the version in both `core/pyproject.toml` and `core/src/ekagra/__init__.py`
   (a test fails if they differ), e.g. `0.2.0`.
2. Commit: `chore(core): release 0.2.0`, and check that CI is green.
3. Tag and push: `git tag v0.2.0 && git push origin v0.2.0`.
4. The workflow stops if the tag does not match the version. When it finishes,
   `pip install ekagra==0.2.0` works.

To try the build locally first: `cd core && python -m build && twine check dist/*`.

## Code style

- App: plain HTML/CSS/JS, no build step and no external libraries (it must work offline)
- Python ≥ 3.10, type hints, docstrings on public functions
- Ruff for lint and format (line length 110)
- C++ firmware: keep it readable, comment the wiring and timing

## Code of Conduct

By taking part you agree to our [Code of Conduct](CODE_OF_CONDUCT.md).
