"""
Gauges
======

Gauge widgets for Kivy dashboards and instrument panels:

:class:`NeedleGauge`
    A needle turning over a dial image (a round dial or half of one).
:class:`ImageTapeGauge`
    A moving tape: a strip image slides under a fixed pointer.
:class:`DrawnTapeGauge`
    A moving tape whose ticks, numbers and colour bands are drawn.
:class:`CounterGauge`
    A mechanical counter with rolling digit tapes.
:class:`LedGauge`
    Fixed LED segments (an arc today) that light up by the value, and the
    value in drawn seven-segment digits.

They share the base :class:`Gauge`: ``value``, ``min_value``, ``max_value``,
``roll_over``, the readout label, the background, an optional glide to a new
value and the ``on_double_tap`` event, so one can replace another.
"""
from ._version import __version__
from .base import Gauge
from .counter import CounterGauge
from .led import LedGauge
from .needle import NeedleGauge
from .tape import DrawnTapeGauge, ImageTapeGauge, TapeGauge

__all__ = ('Gauge', 'NeedleGauge', 'TapeGauge', 'ImageTapeGauge',
           'DrawnTapeGauge', 'CounterGauge', 'LedGauge', '__version__')
