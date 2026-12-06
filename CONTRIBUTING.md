# Contributing

Thank you for helping! Bug reports, ideas and pull requests are welcome.

## Set up

```
git clone https://github.com/DmitriKhanoukaev/gauges.git
cd gauges
python -m pip install -e .[dev]
```

## Before a pull request

- `python -m pytest` passes. Add a test for what you change: pure helpers in `tests/test_helpers.py`, widget
  behaviour in `tests/test_needle.py` or `tests/test_tape.py`.
- `python -m flake8` reports nothing.
- Try it in the demo: `python examples/gauge_demo/main.py`.
- For drawing changes, check the frame rate with `python tools/benchmark.py`.
- Add a line to `CHANGELOG.md` under "Unreleased".

## Design rules

- Every option is a Kivy property, and changing it at run time updates the gauge.
- A new value only changes canvas instructions; nothing is rebuilt.
- The package has no images apart from the default dial and needle. Artwork for examples goes into
  `examples/`.

## Releasing (maintainers)

1. Set the version in `kivy_garden/gauges/_version.py` (e.g. `0.1.0`) and move "Unreleased" in
   `CHANGELOG.md` to that version.
2. Commit, then `git tag -a 0.1.0 -m "0.1.0"` and push the tag. CI builds the wheel and the sdist.
3. `python -m build`, `python -m twine check dist/*`, `python -m twine upload dist/*`.
4. Set the next version with `.dev0` (e.g. `0.1.1.dev0`).
