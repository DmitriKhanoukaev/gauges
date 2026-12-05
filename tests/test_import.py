def test_the_widgets_are_exported_with_a_version():
    import kivy_garden.gauges as gauges
    from kivy_garden.gauges import (DrawnTapeGauge, Gauge, ImageTapeGauge, NeedleGauge,
                                    TapeGauge)

    assert gauges.__version__
    for cls in (NeedleGauge, TapeGauge, ImageTapeGauge, DrawnTapeGauge):
        assert issubclass(cls, Gauge)
    assert set(gauges.__all__) >= {"Gauge", "NeedleGauge", "ImageTapeGauge", "DrawnTapeGauge"}
