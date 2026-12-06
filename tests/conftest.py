import os

# Kivy must not parse pytest's arguments or write log files
os.environ.setdefault("KIVY_NO_ARGS", "1")
os.environ.setdefault("KIVY_NO_CONSOLELOG", "1")
os.environ.setdefault("KIVY_NO_FILELOG", "1")

import pytest  # noqa: E402
from kivy.config import Config  # noqa: E402

Config.set("graphics", "window_state", "hidden")


@pytest.fixture(scope="session")
def window():
    """A (hidden) window: textures and text need its GL context. On a headless Linux run the
    tests under Xvfb (xvfb-run)."""
    from kivy.core.window import Window
    if Window is None:
        # e.g. the macOS machines of GitHub Actions: no GPU, so no OpenGL context
        pytest.skip("no OpenGL window can be created on this machine")
    return Window


class Touch:
    """Just enough of a MotionEvent for on_touch_down."""

    def __init__(self, pos):
        self.pos = pos


@pytest.fixture
def touch():
    return Touch
