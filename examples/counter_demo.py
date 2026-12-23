"""Live comparison of a rolling and a stopping mechanical counter."""
from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.slider import Slider
from kivy.uix.togglebutton import ToggleButton

from kivy_garden.gauges import CounterGauge


class CounterDemo(App):
    title = 'Mechanical counter gauges'

    def build(self):
        root = BoxLayout(orientation='vertical', spacing=6, padding=16)
        counters = []
        for title, roll_over in (('Roll over', True), ('Stop at 99.99', False)):
            root.add_widget(Label(text=title, size_hint_y=None, height=28))
            gauge = CounterGauge(digits=4, decimals=2, roll_over=roll_over)
            counters.append(gauge)
            root.add_widget(gauge)

        slider = Slider(min=99.95, max=100.05, value=99.95)
        value_label = Label(size_hint_y=None, height=28)

        def update(_slider, value):
            value_label.text = f'Input: {value:.4f}'
            for gauge in counters:
                gauge.value = value

        slider.bind(value=update)
        update(slider, slider.value)
        controls = BoxLayout(size_hint_y=None, height=44, spacing=8)
        controls.add_widget(slider)
        play = ToggleButton(text='Sweep', size_hint_x=0.25)
        controls.add_widget(play)
        root.add_widget(value_label)
        root.add_widget(controls)

        def advance(dt):
            slider.value = slider.min + (
                slider.value - slider.min + dt * 0.025
            ) % (slider.max - slider.min)

        def toggle(_button, state):
            if state == 'down':
                Clock.schedule_interval(advance, 1 / 60)
            else:
                Clock.unschedule(advance)

        play.bind(state=toggle)
        return root


if __name__ == '__main__':
    CounterDemo().run()
