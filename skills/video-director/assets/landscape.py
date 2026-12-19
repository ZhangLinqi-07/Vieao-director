"""Original, self-contained Skia animation used in the timeline tutorial."""

from math import cos, sin
from random import Random
import skia as sk

# Sky, horizon, sun, four mountain planes, lake, shadow.
PALETTES = [
    "622F57 E97F63 FFC881 FFE3AA C96355 A44444 692E43 391F37 552640 211932",
    "182840 4F8BA8 FFC8A2 FFF3DB 7099A9 527289 254E66 1A3646 436C82 102433",
    "1B625E 8EBC94 FDEAB6 FFF2C7 76A58C 528675 2D635D 174849 659A84 123333",
    "903455 E96C5D FFB767 FFF4D2 BD5350 8F3643 592D47 311D3B 932F44 1C1832",
    "090F2C 293663 89759C FEF1D0 555482 393D69 222744 131B34 292E55 090F24",
]


def draw(c, t, i, job):
    k = job["args"]["view"]
    u = i / max(1, job["frames"] - 1)
    w, h = job["width"], job["height"]
    c.scale(w / 1280, h / 720)
    colors = [int("ff" + x, 16) for x in PALETTES[k].split()]

    def paint(color, alpha=1):
        p = sk.Paint(Color=color, AntiAlias=True)
        p.setAlphaf(alpha)
        return p

    def gradient(y1, y2, stops):
        p = sk.Paint()
        p.setShader(sk.GradientShader.MakeLinear([(0, y1), (0, y2)], stops))
        c.drawRect(sk.Rect.MakeLTRB(0, y1, 1280, y2), p)

    def polygon(points, tint):
        p = sk.Path()
        p.moveTo(*points[0])
        for point in points[1:]:
            p.lineTo(*point)
        p.close()
        c.drawPath(p, tint)

    horizon = (464, 542, 475, 500, 446)[k]
    gradient(0, horizon, colors[:3])
    dx = (u - 0.5) * 55
    x = [762, 380, 926, 610, 790][k] + dx
    y = [260, 210, 245, 308, 184][k] + (u - 0.5) * [-60, -28, 12, 76, 22][k]
    radius = [107, 64, 88, 169, 60][k]
    rng = Random(803 + k)
    if k == 4:
        for _ in range(150):
            sx, sy = rng.random() * 1280, rng.random() * 303
            c.drawCircle(
                sx, sy, rng.uniform(0.5, 1.7), paint(colors[3], 0.55 + 0.38 * sin(sx + t * 3))
            )
    for d in range(10, 0, -1):
        c.drawCircle(x, y, radius * (1 + 0.052 * d), paint(colors[3], 0.022))
    c.drawCircle(x, y, radius, paint(colors[3]))
    for q in range(20):
        px = rng.uniform(-200, 1320) + (u - 0.5) * rng.uniform(24, 100)
        py = rng.uniform(70, 355)
        width = rng.uniform(65, 400)
        c.drawOval(sk.Rect.MakeXYWH(px, py, width, rng.uniform(1, 6)), paint(colors[3], 0.21))
    for layer in range(4):
        points = [(-30, horizon)]
        for j in range(-5, 261):
            a = j * 5
            p = a + dx * (layer + 1) + k * 370 + layer * 296
            y0 = horizon - 124 + layer * 42
            high = (abs(a - x) / 830) ** 1.5 * (140 + layer * 9)
            z = sum(41 / (2**d) * sin(p / (112 / 2.55**d) + d * 63 + k) for d in range(7))
            points.append((a, min(horizon, y0 - high + z)))
        points.append((1310, horizon))
        polygon(points, paint(colors[layer + 4]))
    gradient(horizon, 720, [colors[2], colors[8], colors[9]])
    for i2 in range(315):
        z = rng.random()
        py = horizon + z * (720 - horizon)
        px = x + rng.gauss(0, 50 + z * 90) + 10 * sin(t * 4 + i2)
        if i2 % 3 == 0:
            px = rng.random() * 1280
        width = rng.uniform(7, 86) * (0.7 + 0.3 * sin(t * 7 + i2))
        c.drawRect(
            sk.Rect.MakeXYWH(px, py, width, 1 + z * 2), paint(colors[3], 0.09 + 0.42 * rng.random())
        )
    for j in range(8):
        bx = 126 + 134 * k + j * 32 + u * 170
        by = 180 + j * 8 - abs(j - 4) * 13 + 19 * cos(j * 13 + t * 0.7)
        s = 0.7 + 0.45 * cos(j * 2)
        dy = (4 + sin(j + t * 5.4) * 8) * s
        polygon(
            [
                (bx - 17 * s, by - dy),
                (bx - 5 * s, by - 4 * s),
                (bx, by),
                (bx + 6 * s, by - 4 * s),
                (bx + 17 * s, by - dy),
                (bx, by + 3 * s),
            ],
            paint(colors[9]),
        )
    for side in (0, 1):
        c.save()
        if side:
            c.translate(1280, 0)
            c.scale(-1, 1)
        length = 285 + 105 * cos(k * 23 + side * 5) + dx * (side * 2 - 1)
        level = 488 + side * 83 + 23 * sin(k * 13)
        polygon(
            [(0, level - 81), (length * 0.47, level - 40), (length, level + 29), (0, level + 59)],
            paint(colors[9]),
        )
        for _ in range(88):
            px = rng.uniform(-4, length * 0.89)
            base = level - 49 + (px / length) * 93
            size = rng.uniform(35, 178) * (1 - px / length)
            for h2 in (0.5, 0.72, 0.91):
                b = base - size * (1 - h2)
                polygon(
                    [(px - size * 0.18 * h2, b), (px, b - size * 0.62), (px + size * 0.18 * h2, b)],
                    paint(colors[9]),
                )
        c.restore()
