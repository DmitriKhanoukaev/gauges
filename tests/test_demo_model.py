"""The model of the gauge demo (examples/gauge_demo/demo_model.py): the shipped file, the controls'
schema and the checks."""

import importlib.util
import os

import pytest

DEMO = os.path.join(os.path.dirname(__file__), "..", "examples", "gauge_demo")
IMAGES = os.path.join(DEMO, "images")


def _model():
    spec = importlib.util.spec_from_file_location(
        "demo_model", os.path.join(DEMO, "demo_model.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


model = _model()


def _shipped():
    return model.load(os.path.join(DEMO, "gauges.json"))


def _item(data, gauge_id):
    return next(i for row in data["rows"] for i in row["items"] if i["id"] == gauge_id)


def test_the_shipped_file_has_every_kind_of_gauge_and_every_picture_it_names():
    data = _shipped()
    assert {model.kind_of(entry) for entry in data["gauges"].values()} == set(model.KINDS)
    orientations = {
        e.get("orientation", "round")
        for e in data["gauges"].values()
        if model.kind_of(e) == model.NEEDLE
    }
    assert {"top", "left", "right", "round"} <= orientations
    for gauge_id, entry in data["gauges"].items():
        assert model.validate(_item(data, gauge_id), entry, IMAGES) == [], gauge_id
        for name in model.image_names(entry):
            assert os.path.isfile(os.path.join(IMAGES, name)), name


def test_a_broken_file_is_described():
    problems = model.check_file(
        {
            "rows": [{"height": 0, "items": [{"id": "a", "width_weight": 1, "height": 1}]}],
            "gauges": {},
        }
    )
    assert problems and "height" in problems[0]
    problems = model.check_file(
        {
            "rows": [{"height": 1, "items": [{"id": "a", "width_weight": 1, "height": 1}]}],
            "gauges": {"b": {}},
        }
    )
    assert any("no gauge 'a'" in p for p in problems)
    assert any("'b' is not in any row" in p for p in problems)
    assert model.check_file([]) and model.check_file({"rows": 1, "gauges": {}})


def test_paths_set_and_unset_keys_and_prune_empty_objects():
    entry = {"a": {"b": 1}}
    assert model.get_path(entry, ("a", "b")) == 1
    assert model.get_path(entry, ("a", "nothing")) is model.MISSING
    model.set_path(entry, ("x", "y", "z"), 1)
    assert entry["x"]["y"]["z"] == 1
    model.unset_path(entry, ("x", "y", "z"))
    assert "x" not in entry
    model.unset_path(entry, ("not", "there"))  # nothing to do, no error


def test_every_control_is_well_formed_and_changes_a_shipped_gauge_validly():
    data = _shipped()
    for gauge_id, entry in data["gauges"].items():
        item = _item(data, gauge_id)
        for field in model.fields_for_entry(entry):
            assert field["widget"] in ("number", "pair", "choice", "bool", "rgba"), field["key"]
            if field["widget"] in ("number", "pair"):
                assert field["lo"] < field["hi"] and field["step"] > 0, field["key"]
            if field["widget"] == "choice":
                assert field["choices"], field["key"]
            if field["optional"]:
                assert field["default"] is not None, field["key"]
                # Switching an optional key on with its default value gives a valid gauge
                changed = model.copy_entry(entry)
                model.apply_value(changed, field, model.default_for(field, entry))
                assert model.validate(item, changed, IMAGES) == [], (gauge_id, field["key"])
                # and off again gives back the entry
                model.apply_value(changed, field, None)
                if model.get_path(entry, field["key"]) is model.MISSING:
                    assert changed == entry, (gauge_id, field["key"])


def test_colours_are_read_as_hex_or_numbers_and_written_back():
    assert model.text_to_rgba("#ff0000") == [1.0, 0.0, 0.0, 1.0]
    assert model.text_to_rgba("#00000080")[3] == pytest.approx(0.502, abs=0.001)
    assert model.text_to_rgba("0.5, 0.5, 0.5, 1") == [0.5, 0.5, 0.5, 1.0]
    assert model.text_to_rgba("red") is None and model.text_to_rgba("1, 2, 3, 4") is None
    assert model.rgba_to_text([1, 0, 0, 1]) == "#ff0000ff"
    assert model.text_to_rgba(model.rgba_to_text([0.2, 0.4, 0.6, 1])) == pytest.approx(
        [0.2, 0.4, 0.6, 1], abs=0.003
    )


def test_an_edit_that_cannot_work_is_described():
    data = _shipped()
    item = {"id": "g", "width_weight": 1, "height": 1}
    dial = data["gauges"]["oil_pressure"]
    assert model.validate(item, dict(dial, orientation="sideways"), IMAGES)
    assert model.validate(item, dict(dial, dial_source="nothing.png"), IMAGES)
    assert model.validate(item, dict(dial, colour=[1, 1, 1, 1]), IMAGES)  # not a property
    assert model.validate(item, dict(dial, needle_ranges=[[0, 1]]), IMAGES)
    assert model.validate(dict(item, width_weight=0), dial, IMAGES)
    assert model.validate(item, dict(dial, type="gauge"), IMAGES)
    tape = data["gauges"]["coolant_tape"]
    assert model.validate(item, {k: v for k, v in tape.items() if k != "source"}, IMAGES)
    assert model.validate(item, dict(tape, scale_value_range=[5, 5]), IMAGES)
    drawn = data["gauges"]["fuel_drawn"]
    assert model.validate(item, drawn, IMAGES) == []
    assert model.validate(item, dict(drawn, tick_side="left"), IMAGES)  # horizontal: top/bottom
    assert model.validate(item, dict(drawn, major_tick=0), IMAGES)
    assert model.validate(item, dict(drawn, min_value=100, max_value=0), IMAGES)


def test_widget_arguments_have_paths_tuples_and_number_keys():
    entry = {
        "type": "drawn_tape",
        "min_value": 0,
        "max_value": 360,
        "background_image": "b.png",
        "pointer_ranges": [[None, 10, [1, 0, 0, 1]], [90, None, "p.png"]],
        "bands": [[0, 10, [0, 1, 0, 1]]],
        "tick_labels": {"0": "N"},
    }
    kwargs = model.widget_kwargs(entry, "imgs")
    assert "type" not in kwargs
    assert kwargs["background_image"] == os.path.join("imgs", "b.png")
    assert kwargs["pointer_ranges"] == [
        (None, 10, (1, 0, 0, 1)),
        (90, None, os.path.join("imgs", "p.png")),
    ]
    assert kwargs["bands"] == [(0, 10, (0, 1, 0, 1))] and kwargs["tick_labels"] == {0.0: "N"}


def test_the_editor_text_round_trips_and_a_bad_text_gives_a_message():
    item, entry = {"id": "g", "width_weight": 1.2, "height": 0.8}, {"orientation": "top"}
    text = model.editor_text(item, entry)
    assert model.parse_editor_text(text) == ({"width_weight": 1.2, "height": 0.8}, entry)
    assert model.parse_editor_text('{"gauge": {"a": 1}}') == ({}, {"a": 1})
    for bad, word in (
        ("{ nope", "JSON"),
        ("[]", "gauge"),
        ('{"gauge": {}, "extra": 1}', "unknown"),
        ('{"gauge": {}, "item": {"colour": 1}}', "item"),
    ):
        with pytest.raises(ValueError, match=word):
            model.parse_editor_text(bad)


def test_a_sweep_stays_in_the_range_and_a_roll_over_scale_turns_round():
    entry = {"min_value": 10, "max_value": 20}
    assert all(10 <= model.sweep_value(entry, t / 3) <= 20 for t in range(100))
    heading = {"min_value": 0, "max_value": 360, "roll_over": True}
    values = [model.sweep_value(heading, t) for t in range(0, 40, 4)]
    assert all(0 <= v < 360 for v in values) and values != sorted(values)


def test_counter_demo_row_replaces_the_first_led_row():
    data = _shipped()
    counter_row, led_row = data["rows"][-2:]
    counters = [data["gauges"][item["id"]] for item in counter_row["items"]]
    assert [entry["type"] for entry in counters] == ["counter", "counter", "counter"]
    assert not model.image_names(counters[0])
    assert len(model.image_names(counters[1])) == 3
    matrix = model.widget_kwargs(counters[2], IMAGES)
    assert matrix["background_image"] == os.path.join(IMAGES, "matrix_counter_panel.png")
    assert matrix["digit_source"] == os.path.join(IMAGES, "matrix_counter_tape.png")
    assert matrix["decimal_source"] == os.path.join(IMAGES, "matrix_counter_point.png")
    assert [item["id"] for item in led_row["items"]] == [
        "led_rpm_pictures", "led_l_kit", "led_speed",
    ]
    assert {item["id"] for row in data["rows"][:-2] for item in row["items"]}.isdisjoint(
        name for name, entry in data["gauges"].items() if entry["type"] == "led"
    )


def test_counter_controls_use_the_derived_range_and_sweep_across_rollover():
    data = _shipped()
    counter = data["gauges"]["counter_image"]
    stop = data["gauges"]["counter_font"]
    assert model.value_range(counter) == (0, 10000)
    assert model.value_range(stop) == (0, 9999.99)
    assert model.sweep_value(counter, 1.75) == pytest.approx(9999.995)
    assert model.sweep_value(counter, 2.25) == pytest.approx(0.005)
    assert model.validate(_item(data, "counter_image"), dict(counter, decimals=6), IMAGES)
