"""Manim scene. Text uses Pango, MathTex uses the local TeX Live distribution."""

import json, os
from manim import *


class Projection(Scene):
    def construct(self):
        j = json.loads(os.environ["VD_JOB"])
        self.camera.background_color = "#0A2030"
        ring = Circle(radius=2.1, color="#5DE0C6").shift(RIGHT * 1.6)
        alpha = ValueTracker(0.24)
        dot = always_redraw(
            lambda: Dot(ring.point_at_angle(alpha.get_value()), color="#FBA660", radius=0.11)
        )
        radius = always_redraw(lambda: Line(ring.get_center(), dot.get_center(), color="#F0F6F7"))
        ordinate = always_redraw(
            lambda: Line(dot.get_center(), dot.get_center() * RIGHT, color="#FBA660")
        )
        axis = Line(LEFT * 1.2, RIGHT * 4.4, color="#5DE0C6", stroke_width=2)
        with register_font(os.path.join(os.environ["VD_HOME"], "fonts", "notosanssc", "sc450.ttf")):
            label = Text("单位圆", font="Noto Sans SC", font_size=34, color="#F0F6F7")
        formula = MathTex(r"y=\sin\theta", color="#FBA660")
        notes = VGroup(label, formula).arrange(DOWN, aligned_edge=LEFT, buff=0.33).shift(LEFT * 3.9)
        group = VGroup(ring, axis, notes)
        if config.frame_width < 10:
            notes.move_to([0, 2.9, 0])
            ring.move_to([0, 0, 0])
            axis.move_to(ORIGIN)
            group.scale(min(1, config.frame_width * 0.88 / group.width), about_point=ORIGIN)
        self.add(group, radius, ordinate, dot)
        self.play(alpha.animate.set_value(2.66), rate_func=smooth, run_time=j["frames"] / j["fps"])
