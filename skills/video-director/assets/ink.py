"""Cinetic Skia scene. Paint in project coordinates and keep time in seconds."""

import math
import skia as sk


def draw(c, t, i, j):
    colors = j["look"]["palette"]
    w, h = j["width"], j["height"]
    r = min(w, h) * 0.32
    u = i / max(1, j["frames"] - 1)
    c.translate(w / 2, h / 2)
    for k in range(20):
        a = (k / 20 + u * 0.73) * math.tau
        p = sk.Paint(
            AntiAlias=True, Color=0xFF000000 | int(colors["accent" if k % 3 else "ink"][1:], 16)
        )
        p.setStrokeWidth(0.027 * r)
        p.setStrokeCap(sk.Paint.kRound_Cap)
        offset = 0.32 + 0.28 * math.sin(2 * a + u * math.tau)
        c.drawLine(
            r * offset * math.cos(a), r * offset * math.sin(a), r * math.cos(a), r * math.sin(a), p
        )
