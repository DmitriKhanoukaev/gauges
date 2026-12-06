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

Releases go to PyPI by trusted publishing: the workflow `.github/workflows/publish.yml` uploads, and PyPI
trusts it (set up once in the PyPI account under Publishing). No API token is needed.

1. Set the version in `kivy_garden/gauges/_version.py` (e.g. `0.1.0`) and move "Unreleased" in
   `CHANGELOG.md` to that version. Commit, push, and wait until CI is green.
2. On GitHub: Releases -> Draft a new release -> create the tag `0.1.0` (exactly the version) on `main`,
   title `0.1.0`, the changelog section as the notes -> Publish release.
3. The "Publish to PyPI" workflow checks that the tag is the version, builds the wheel and the sdist, uploads
   them to PyPI and attaches them to the release.
4. Set the next version with `.dev0` (e.g. `0.1.1.dev0`) and commit.
