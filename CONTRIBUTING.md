# Contributing to NeuroBooster

Thanks for wanting to help! Every contribution counts: code, docs, testing on real hardware,
design, or simply reporting a bug.

## Ways to contribute

- 🐛 **Report bugs** with the bug template
- 💡 **Suggest features** in [Discussions → Ideas](https://github.com/Thegradlew-official/neurobooster/discussions)
- 🧑‍💻 **Pick an issue**: start with [`good first issue`](https://github.com/Thegradlew-official/neurobooster/labels/good%20first%20issue)
  or [`help wanted`](https://github.com/Thegradlew-official/neurobooster/labels/help%20wanted)
- 🔌 **Test hardware**: tell us which boards and amplifiers you tried
- 📖 **Improve docs**: typos, tutorials, translations (Hindi welcome!)

Comment on an issue to claim it, so nobody duplicates work. If you go quiet for 14 days we may free it up.

## Development setup

### App and firmware

- Edit the student app in `app/halo_app.html`. Open it in a browser and use **Demo mode** to test.
- Copy it into the firmware with `python tools/embed_app.py` (CI checks this).
- Firmware: Arduino IDE 2 + esp32 core 3.x, board **ESP32S3 Dev Module**. See [firmware/README.md](firmware/README.md).
- Hardware: edit `hardware/cad/build_v3.py` and rebuild with Blender 4.x.

### Python toolkit

```bash
git clone https://github.com/<your-username>/neurobooster
cd neurobooster/core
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

## Code style

- App: plain HTML/CSS/JS, no build step and no external libraries (it must work offline)
- Python ≥ 3.10, type hints, docstrings on public functions
- Ruff for lint and format (line length 110)
- C++ firmware: keep it readable, comment the wiring and timing

## Code of Conduct

By taking part you agree to our [Code of Conduct](CODE_OF_CONDUCT.md).
