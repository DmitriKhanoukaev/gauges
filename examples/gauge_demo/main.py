"""Gauge demo: every kind of gauge of kivy_garden.gauges on one screen, with controls and a JSON
editor.

    python examples/gauge_demo/main.py

Left:   rows of gauges (needle dials, image tapes, drawn tapes, LED gauges). Tap a gauge to
        select it, tap it twice to see its `on_double_tap` event.
Middle: controls for the properties of the selected gauge (anchor, offsets, scale, pointer,
        colours, size in the row). Every change is applied at once and its neighbours reflow.
Right:  the JSON of the selected gauge. Edit it and press Apply. Save writes `my_gauges.json` next
        to this file, which is loaded at the next start; Reset loads the shipped `gauges.json`
        again.

A gauge definition is the widget's `type` and its properties by name (see demo_model.py), so what
you see is what the same keyword arguments (or kv properties) give in your own app.
"""

import os
import sys
import time

from kivy.config import Config

Config.set("graphics", "width", "1700")
Config.set("graphics", "height", "900")
Config.set("input", "mouse", "mouse,disable_multitouch")  # no red dot on a right click

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import kivy_garden.gauges  # noqa: F401
except ImportError:  # run from a checkout without installing the package
    sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))

from kivy.app import App  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.graphics import Color, Line, Rectangle  # noqa: E402
from kivy.properties import BooleanProperty  # noqa: E402
from kivy.uix.boxlayout import BoxLayout  # noqa: E402
from kivy.uix.button import Button  # noqa: E402
from kivy.uix.checkbox import CheckBox  # noqa: E402
from kivy.uix.floatlayout import FloatLayout  # noqa: E402
from kivy.uix.gridlayout import GridLayout  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.scrollview import ScrollView  # noqa: E402
from kivy.uix.slider import Slider  # noqa: E402
from kivy.uix.spinner import Spinner  # noqa: E402
from kivy.uix.textinput import TextInput  # noqa: E402
from kivy.uix.togglebutton import ToggleButton  # noqa: E402
from kivy.uix.widget import Widget  # noqa: E402

import demo_model as model  # noqa: E402
from kivy_garden.gauges import DrawnTapeGauge, ImageTapeGauge, LedGauge, NeedleGauge  # noqa: E402

IMAGES_DIR = os.path.join(HERE, "images")
SHIPPED = os.path.join(HERE, "gauges.json")
SAVED = os.path.join(HERE, "my_gauges.json")
MONO = "RobotoMono-Regular"
CYAN = (0, 0.8, 1, 1)
CLASSES = {
    model.NEEDLE: NeedleGauge,
    model.IMAGE_TAPE: ImageTapeGauge,
    model.DRAWN_TAPE: DrawnTapeGauge,
    model.LED: LedGauge,
}


def value_range(entry):
    """(low, high) of the value slider: the range of the gauge."""
    return entry.get("min_value", 0), entry.get("max_value", 100)


def build_widget(entry, name, on_double_tap):
    """The gauge widget of an entry: its class by `type`, its properties as keyword arguments."""
    gauge = CLASSES[model.kind_of(entry)](
        name=name,
        size_hint=(1, 1),
        pos_hint={"center_x": 0.5, "center_y": 0.5},
        **model.widget_kwargs(entry, IMAGES_DIR),
    )
    gauge.bind(on_double_tap=on_double_tap)
    return gauge


class Cell(FloatLayout):
    """The room a gauge gets in its row, with an outline. A tap selects the gauge; the touch is
    passed on to the gauge, so it sees double-taps."""

    selected = BooleanProperty(False)

    def __init__(self, gauge_id, on_select, **kwargs):
        super().__init__(**kwargs)
        self.gauge_id = gauge_id
        self.on_select = on_select
        self.gauge = None
        with self.canvas.after:
            Color(1, 1, 1, 0.18)
            self._box = Line(rectangle=(0, 0, 0, 0), width=1)
            self._mark = Color(*CYAN[:3], 0)
            self._frame = Line(rectangle=(0, 0, 0, 0), width=2.5)
        self.bind(pos=self._layout, size=self._layout, selected=self._on_selected)

    def _layout(self, *args):
        rect = (self.x + 0.5, self.y + 0.5, self.width - 1, self.height - 1)
        self._box.rectangle = rect
        self._frame.rectangle = (self.x + 2, self.y + 2, self.width - 4, self.height - 4)

    def _on_selected(self, *args):
        self._mark.a = 1 if self.selected else 0

    def set_gauge(self, widget):
        if self.gauge is not None:
            self.remove_widget(self.gauge)
        self.gauge = widget
        self.add_widget(widget)

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        self.on_select(self.gauge_id)
        if self.gauge is not None:
            self.gauge.on_touch_down(touch)
        return True


class Board(BoxLayout):
    """The left part: the rows of cells."""

    def __init__(self, on_select, on_double_tap, **kwargs):
        super().__init__(orientation="vertical", spacing=4, padding=4, **kwargs)
        self.on_select = on_select
        self.on_double_tap = on_double_tap
        self.cells = {}
        with self.canvas.before:
            Color(0.04, 0.045, 0.05, 1)
            self._background = Rectangle()
        self.bind(pos=self._fit_background, size=self._fit_background)

    def _fit_background(self, *args):
        self._background.pos, self._background.size = self.pos, self.size

    def fill(self, data, items, values):
        self.clear_widgets()
        self.cells = {}
        for row in data["rows"]:
            row_layout = BoxLayout(orientation="horizontal", size_hint_y=row["height"], spacing=4)
            for item in row["items"]:
                cell = Cell(
                    item["id"], self.on_select, size_hint=(item["width_weight"], item["height"])
                )
                self.cells[item["id"]] = cell
                row_layout.add_widget(cell)
                self.build_cell(item["id"], data["gauges"][item["id"]], values)
            self.add_widget(row_layout)

    def build_cell(self, gauge_id, entry, values):
        """Builds the gauge of a cell; raises if it cannot be built (the old gauge stays then)."""
        widget = build_widget(entry, gauge_id, self.on_double_tap)
        widget.value = values[gauge_id]
        self.cells[gauge_id].set_gauge(widget)

    def select(self, gauge_id):
        for cell_id, cell in self.cells.items():
            cell.selected = cell_id == gauge_id


# --- the controls --------------------------------------------------------------------------------

ROW_HEIGHT = 30


def _decimals(step):
    text = f"{step:.6f}".rstrip("0")
    return len(text.split(".")[1]) if "." in text else 0


class FieldRow(BoxLayout):
    """A title, an optional switch that puts the key in or takes it out, and the control of the
    value."""

    def __init__(self, field, emit, **kwargs):
        super().__init__(
            orientation="horizontal", size_hint_y=None, height=ROW_HEIGHT, spacing=4, **kwargs
        )
        self.field = field
        self.emit = emit
        self._loading = False
        self.use = None
        if field["optional"]:
            self.use = CheckBox(size_hint_x=None, width=26, active=False)
            self.use.bind(active=self._on_use)
        else:
            self.add_widget(Widget(size_hint_x=None, width=26))
        if self.use:
            self.add_widget(self.use)
        self.add_widget(
            Label(
                text=field["title"],
                size_hint_x=0.44,
                halign="left",
                valign="middle",
                font_size=12,
                shorten=True,
                shorten_from="right",
            )
        )
        self.title_label = self.children[0]
        self.title_label.bind(size=lambda label, size: setattr(label, "text_size", size))
        self.body = BoxLayout(orientation="horizontal", spacing=3)
        self.add_widget(self.body)
        self.build_body()

    # to be made by a subclass
    def build_body(self):
        raise NotImplementedError

    def get_value(self):
        raise NotImplementedError

    def set_value(self, value):
        raise NotImplementedError

    def _on_use(self, box, active):
        for widget in self.body.walk(restrict=True):
            widget.disabled = not active
        if not self._loading:
            self.send()

    def send(self):
        if self._loading:
            return
        value = self.get_value()
        if self.use is not None and not self.use.active:
            value = None
        self.emit(self.field, value)

    def load(self, value, default=None):
        """Shows `value` (MISSING when the entry has no such key) without sending anything;
        `default` is what a key that is absent shows, and sets when it is switched on."""
        self._loading = True
        try:
            if value is model.MISSING:
                if self.use is not None:
                    self.use.active = False
                self.set_value(default if default is not None else self.default_value())
            else:
                if self.use is not None:
                    self.use.active = True
                self.set_value(value)
            if self.use is not None:
                for widget in self.body.walk(restrict=True):
                    widget.disabled = not self.use.active
        finally:
            self._loading = False

    def default_value(self):
        return 0


class NumberBox(BoxLayout):
    """A slider and a text box for one number."""

    def __init__(self, lo, hi, step, on_value, **kwargs):
        super().__init__(orientation="horizontal", spacing=3, **kwargs)
        self.lo, self.hi, self.step, self.on_value = lo, hi, step, on_value
        self.decimals = _decimals(step)
        self._quiet = False
        self.slider = Slider(min=lo, max=hi, step=step, value=lo)
        self.slider.bind(value=self._slider)
        self.text = TextInput(
            multiline=False, size_hint_x=None, width=62, font_size=12, padding=(4, 6)
        )
        self.text.bind(
            on_text_validate=self._typed,
            focus=lambda box, focus: None if focus else self._typed(box),
        )
        self.add_widget(self.slider)
        self.add_widget(self.text)

    @property
    def value(self):
        try:
            return float(self.text.text)
        except ValueError:
            return self.slider.value

    def set(self, value):
        self._quiet = True
        self.slider.value = min(max(value, self.lo), self.hi)
        self.text.text = f"{value:.{self.decimals}f}"
        self._quiet = False

    def _slider(self, slider, value):
        if self._quiet:
            return
        self.text.text = f"{value:.{self.decimals}f}"
        self.on_value()

    def _typed(self, box):
        if self._quiet:
            return
        try:
            value = float(self.text.text)
        except ValueError:
            return
        self._quiet = True
        self.slider.value = min(max(value, self.lo), self.hi)
        self._quiet = False
        self.on_value()


def _plain(value):
    """A number as the JSON would have it: an integer when it is one."""
    return int(value) if float(value).is_integer() else round(float(value), 6)


class NumberRow(FieldRow):
    def build_body(self):
        f = self.field
        self.box = NumberBox(f["lo"], f["hi"], f["step"], self.send)
        self.body.add_widget(self.box)

    def default_value(self):
        return self.field["lo"]

    def get_value(self):
        return _plain(self.box.value)

    def set_value(self, value):
        self.box.set(float(value))


class PairRow(FieldRow):
    def build_body(self):
        f = self.field
        self.boxes = [NumberBox(f["lo"], f["hi"], f["step"], self.send) for _ in range(2)]
        for box in self.boxes:
            self.body.add_widget(box)

    def default_value(self):
        return [self.field["lo"], self.field["lo"]]

    def get_value(self):
        return [_plain(box.value) for box in self.boxes]

    def set_value(self, value):
        for box, number in zip(self.boxes, value):
            box.set(float(number))


class ChoiceRow(FieldRow):
    def build_body(self):
        self.spinner = Spinner(
            text=self.field["choices"][0], values=self.field["choices"], font_size=13
        )
        self.spinner.bind(text=lambda spinner, text: self.send())
        self.body.add_widget(self.spinner)

    def default_value(self):
        return self.field["choices"][0]

    def get_value(self):
        return self.spinner.text

    def set_value(self, value):
        self.spinner.text = str(value)


class BoolRow(FieldRow):
    def build_body(self):
        self.box = CheckBox(active=False, size_hint_x=None, width=30)
        self.box.bind(active=lambda box, active: self.send())
        self.body.add_widget(self.box)
        self.body.add_widget(Widget())

    def default_value(self):
        return False

    def get_value(self):
        return bool(self.box.active)

    def set_value(self, value):
        self.box.active = bool(value)


class RgbaRow(FieldRow):
    """A colour as `#rrggbbaa` or `r, g, b, a`, with a swatch."""

    def build_body(self):
        self.swatch = Widget(size_hint_x=None, width=26)
        with self.swatch.canvas:
            self._color = Color(0, 0, 0, 1)
            self._rect = Rectangle()
        self.swatch.bind(pos=self._place, size=self._place)
        self.text = TextInput(multiline=False, font_size=12, padding=(4, 6))
        self.text.bind(
            on_text_validate=lambda box: self._typed(),
            focus=lambda box, focus: None if focus else self._typed(),
        )
        self.body.add_widget(self.swatch)
        self.body.add_widget(self.text)

    def _place(self, *args):
        self._rect.pos, self._rect.size = self.swatch.pos, self.swatch.size

    def _typed(self):
        rgba = model.text_to_rgba(self.text.text)
        if rgba is None:
            self.text.foreground_color = (1, 0.4, 0.4, 1)
            return
        self.text.foreground_color = (0, 0, 0, 1)
        self._color.rgba = rgba
        self.send()

    def default_value(self):
        return [0, 0, 0, 1]

    def get_value(self):
        return model.text_to_rgba(self.text.text) or [0, 0, 0, 1]

    def set_value(self, value):
        self.text.text = model.rgba_to_text(value)
        self.text.foreground_color = (0, 0, 0, 1)
        self._color.rgba = list(value)


WIDGETS = {
    "number": NumberRow,
    "pair": PairRow,
    "choice": ChoiceRow,
    "bool": BoolRow,
    "rgba": RgbaRow,
}
ITEM_FIELDS = [
    model.F(
        "item.width_weight", "cell width (weight)", "number", ("item",), lo=0.1, hi=3, step=0.05
    ),
    model.F(
        "item.height", "cell height (of the row)", "number", ("item",), lo=0.1, hi=1.5, step=0.05
    ),
]


class Controls(BoxLayout):
    """The middle part: the controls of the selected gauge."""

    def __init__(self, on_field, on_item, **kwargs):
        super().__init__(orientation="vertical", spacing=2, padding=4, **kwargs)
        self.on_field, self.on_item = on_field, on_item
        self.title = Label(
            text="", size_hint_y=None, height=28, markup=True, halign="left", valign="middle"
        )
        self.title.bind(size=lambda label, size: setattr(label, "text_size", size))
        self.add_widget(self.title)
        self.scroll = ScrollView(do_scroll_x=False)
        self.grid = GridLayout(cols=1, size_hint_y=None, spacing=2)
        self.grid.bind(minimum_height=self.grid.setter("height"))
        self.scroll.add_widget(self.grid)
        self.add_widget(self.scroll)
        self.rows = []
        self.keys = None

    def show(self, gauge_id, entry, item):
        kind = model.kind_of(entry)
        fields = model.fields_for_entry(entry)
        if [f["key"] for f in fields] != self.keys:
            self.keys = [f["key"] for f in fields]
            self.grid.clear_widgets()
            self.rows = []
            header = Label(
                text="in the row",
                size_hint_y=None,
                height=22,
                font_size=12,
                color=(0.6, 0.8, 1, 1),
            )
            self.grid.add_widget(header)
            for field in ITEM_FIELDS:
                row = NumberRow(field, self._item_changed)
                self.rows.append(row)
                self.grid.add_widget(row)
            header = Label(
                text=f"the gauge ({kind})",
                size_hint_y=None,
                height=22,
                font_size=12,
                color=(0.6, 0.8, 1, 1),
            )
            self.grid.add_widget(header)
            for field in fields:
                row = WIDGETS[field["widget"]](field, self.on_field)
                self.rows.append(row)
                self.grid.add_widget(row)
        self.title.text = f"[b]{gauge_id}[/b]  [color=888888]{kind}[/color]"
        self.refresh(entry, item)

    def refresh(self, entry, item):
        for row in self.rows:
            if row.field["kinds"] == ("item",):
                row.load(item[row.field["key"][1]])
            else:
                row.load(
                    model.get_path(entry, row.field["key"]), model.default_for(row.field, entry)
                )

    def _item_changed(self, field, value):
        self.on_item(field["key"][1], value)


# --- the app ------------------------------------------------------------------------------------


class GaugeDemoApp(App):
    title = "kivy_garden.gauges demo"

    def build(self):
        self.sweep_event = None
        self.t0 = time.time()
        self.selected = None
        self.board = Board(self.select, self.on_double_tap, size_hint_x=0.46)
        self.controls = Controls(self.on_field, self.on_item)
        right = BoxLayout(orientation="vertical", size_hint_x=0.30, spacing=3, padding=4)
        self.editor = TextInput(
            font_name=MONO,
            font_size=13,
            multiline=True,
            background_color=(0.08, 0.09, 0.1, 1),
            foreground_color=(0.85, 0.95, 0.85, 1),
            cursor_color=(1, 1, 1, 1),
        )
        self.status = Label(
            text="", size_hint_y=None, height=64, markup=True, halign="left", valign="top"
        )
        self.status.bind(size=lambda label, size: setattr(label, "text_size", size))
        buttons = GridLayout(cols=3, size_hint_y=None, height=34, spacing=3)
        for text, handler in (
            ("Apply", self.apply_editor),
            ("Revert", self.revert_editor),
            ("Save", self.save),
            ("Reload", self.reload_saved),
            ("Reset", self.reset),
            ("", None),
        ):
            if handler is None:
                buttons.add_widget(Widget())
                continue
            button = Button(text=text)
            button.bind(on_release=lambda b, h=handler: h())
            buttons.add_widget(button)
        self.title_label = Label(
            text="JSON of the selected gauge", size_hint_y=None, height=24, font_size=13
        )
        right.add_widget(self.title_label)
        right.add_widget(self.editor)
        right.add_widget(buttons)
        right.add_widget(self.status)

        self.value_slider = Slider(min=0, max=1, value=0.6, size_hint_x=0.5)
        self.value_slider.bind(value=self.on_value_slider)
        self.sweep = ToggleButton(text="Sweep all", size_hint_x=0.25)
        self.sweep.bind(state=self.on_sweep)
        bar = BoxLayout(orientation="horizontal", size_hint_y=None, height=36, spacing=4)
        bar.add_widget(Label(text="value", size_hint_x=0.2, font_size=13))
        bar.add_widget(self.value_slider)
        bar.add_widget(self.sweep)
        middle = BoxLayout(orientation="vertical", size_hint_x=0.24)
        middle.add_widget(self.controls)
        middle.add_widget(bar)

        root = BoxLayout(orientation="horizontal")
        root.add_widget(self.board)
        root.add_widget(middle)
        root.add_widget(right)
        self.load_data(SAVED if os.path.isfile(SAVED) else SHIPPED)
        return root

    # -- data --
    def load_data(self, path):
        try:
            data = model.load(path)
        except (OSError, ValueError) as e:
            self.show_status(f"[color=ff6060]{e}[/color]")
            return False
        self.data = data
        self.items = {item["id"]: item for row in data["rows"] for item in row["items"]}
        self.values = {gid: self._start_value(entry) for gid, entry in data["gauges"].items()}
        self.board.fill(data, self.items, self.values)
        first = next(iter(self.items))
        self.select(self.selected if self.selected in self.items else first)
        self.show_status(f"[color=80d080]loaded {os.path.basename(path)}[/color]")
        return True

    @staticmethod
    def _start_value(entry):
        low, high = value_range(entry)
        return low + 0.6 * (high - low)

    def show_status(self, markup):
        self.status.text = markup

    def on_double_tap(self, gauge):
        self.show_status(f"[color=80d0ff]on_double_tap: {gauge.name}[/color]")

    # -- selection --
    def select(self, gauge_id):
        self.selected = gauge_id
        self.board.select(gauge_id)
        entry, item = self.data["gauges"][gauge_id], self.items[gauge_id]
        self.controls.show(gauge_id, entry, item)
        self.title_label.text = f"JSON of '{gauge_id}'"
        self.editor.text = model.editor_text(item, entry)
        self.value_slider.unbind(value=self.on_value_slider)
        low, high = value_range(entry)
        self.value_slider.value = (self.values[gauge_id] - low) / (high - low)
        self.value_slider.bind(value=self.on_value_slider)

    # -- changes: controls and editor both end here --
    def commit(self, gauge_id, item_values, entry):
        """Checks the new definition, builds its gauge and swaps it in. Returns whether it was
        taken."""
        item = dict(self.items[gauge_id], **item_values)
        problems = model.validate(item, entry, IMAGES_DIR)
        if problems:
            self.show_status("[color=ff6060]" + "\n".join(problems[:4]) + "[/color]")
            return False
        old_entry, old_item = self.data["gauges"][gauge_id], dict(self.items[gauge_id])
        self.data["gauges"][gauge_id] = entry
        self.items[gauge_id].update(item_values)
        try:
            self.board.build_cell(gauge_id, entry, self.values)
        except Exception as e:  # a gauge that cannot be built must not leave the demo half done
            self.data["gauges"][gauge_id] = old_entry
            self.items[gauge_id].clear()
            self.items[gauge_id].update(old_item)
            self.show_status(f"[color=ff6060]cannot build the gauge: {e}[/color]")
            return False
        cell = self.board.cells[gauge_id]
        cell.size_hint = (self.items[gauge_id]["width_weight"], self.items[gauge_id]["height"])
        self.show_status("[color=80d080]ok[/color]")
        return True

    def on_field(self, field, value):
        gauge_id = self.selected
        entry = model.copy_entry(self.data["gauges"][gauge_id])
        model.apply_value(entry, field, value)
        if self.commit(gauge_id, {}, entry):
            self.editor.text = model.editor_text(self.items[gauge_id], entry)

    def on_item(self, key, value):
        gauge_id = self.selected
        if self.commit(gauge_id, {key: value}, model.copy_entry(self.data["gauges"][gauge_id])):
            self.editor.text = model.editor_text(
                self.items[gauge_id], self.data["gauges"][gauge_id]
            )

    def apply_editor(self):
        gauge_id = self.selected
        try:
            item_values, entry = model.parse_editor_text(self.editor.text)
        except ValueError as e:
            self.show_status(f"[color=ff6060]{e}[/color]")
            return
        if self.commit(gauge_id, item_values, entry):
            self.controls.kind = None  # the type may have changed: build the controls again
            self.controls.show(gauge_id, self.data["gauges"][gauge_id], self.items[gauge_id])
            self.editor.text = model.editor_text(
                self.items[gauge_id], self.data["gauges"][gauge_id]
            )

    def revert_editor(self):
        self.editor.text = model.editor_text(
            self.items[self.selected], self.data["gauges"][self.selected]
        )
        self.show_status("")

    # -- files --
    def save(self):
        model.save(SAVED, self.data)
        self.show_status(f"[color=80d080]saved {os.path.basename(SAVED)}[/color]")

    def reload_saved(self):
        self.load_data(SAVED if os.path.isfile(SAVED) else SHIPPED)

    def reset(self):
        self.load_data(SHIPPED)

    # -- values --
    def on_value_slider(self, slider, fraction):
        gauge_id = self.selected
        low, high = value_range(self.data["gauges"][gauge_id])
        self.values[gauge_id] = low + fraction * (high - low)
        self.board.cells[gauge_id].gauge.value = self.values[gauge_id]

    def on_sweep(self, button, state):
        if self.sweep_event:
            self.sweep_event.cancel()
            self.sweep_event = None
        if state == "down":
            self.sweep_event = Clock.schedule_interval(self._sweep, 1 / 20)

    def _sweep(self, dt):
        t = time.time() - self.t0
        for number, (gauge_id, entry) in enumerate(self.data["gauges"].items()):
            value = model.sweep_value(entry, t, number * 0.13)
            self.values[gauge_id] = value
            self.board.cells[gauge_id].gauge.value = value


if __name__ == "__main__":
    GaugeDemoApp().run()
