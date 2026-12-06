"""Runs the gauge demo with every gauge sweeping and reports the frame rate (dev tool).

    python tools/benchmark.py [--seconds 10] [--screenshot screenshot.png]

Kivy's Monitor module is switched on, so the FPS bar shows in the window too. The reported numbers
are those of `Clock.get_fps()` (what the Monitor draws), sampled once a second (how often Kivy
updates it) after a warm-up.
"""
import argparse
import os
import sys

from kivy.config import Config

Config.set("modules", "monitor", "")
Config.set("graphics", "maxfps", "0")  # do not cap: see what the gauges cost

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "examples", "gauge_demo"))
sys.path.insert(0, ROOT)

import main as demo  # noqa: E402
from kivy.clock import Clock  # noqa: E402

WARM_UP = 2.0


class BenchmarkApp(demo.GaugeDemoApp):
    def __init__(self, seconds, screenshot, **kwargs):
        super().__init__(**kwargs)
        self.seconds = seconds
        self.screenshot = screenshot
        self.samples = []

    def on_start(self):
        self.sweep.state = "down"
        Clock.schedule_once(self._start_sampling, WARM_UP)

    def _start_sampling(self, dt):
        self._sampler = Clock.schedule_interval(self._sample, 1.0)
        Clock.schedule_once(self._finish, self.seconds)

    def _sample(self, dt):
        self.samples.append(Clock.get_fps())

    def _finish(self, dt):
        self._sampler.cancel()
        if self.screenshot:
            self.board.export_to_png(self.screenshot)
        gauges = len(self.data["gauges"])
        print(f"{gauges} gauges sweeping at 20 updates/s, {len(self.samples)} samples: "
              f"min {min(self.samples):.0f} FPS, mean "
              f"{sum(self.samples) / len(self.samples):.0f} FPS, max {max(self.samples):.0f} FPS")
        self.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument("--screenshot")
    args = parser.parse_args()
    BenchmarkApp(args.seconds, args.screenshot).run()
