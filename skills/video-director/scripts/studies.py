"""Silent studies. Frame coordinates use a 1280×720 artboard. Examples are illustrative."""

from math import sin, cos, pi, tau, exp, sqrt
from pathlib import Path
from functools import lru_cache
import random
import cv2 as cv
import numpy as np
import skia as sk
import runtime as rt
import stage, engines


def clamp(x):
    return max(0, min(1, x))


def ease(x):
    k = clamp(x)
    return k * k * (3 - 2 * k)


def mix(x, y, k):
    return x + (y - x) * k


def color(c, a=1):
    return (round(255 * clamp(a)) << 24) | int(c.lstrip("#"), 16)


def tint(a, b, t):
    return "".join(
        f"{round(mix(int(a[i : i + 2], 16), int(b[i : i + 2], 16), clamp(t))):02x}"
        for i in (0, 2, 4)
    )


@lru_cache(32)
def face(k):
    mapping = dict(
        sans="spacegrotesk/SpaceGrotesk.ttf",
        mono="ibmplexmono/PlexMono.ttf",
        book="fraunces/Fraunces.ttf",
        narrow="barlowcondensed/Barlow.ttf",
        zh="notosanssc/sc450.ttf",
        bold="notosanssc/sc720.ttf",
    )
    p = rt.BASE / "fonts" / mapping[k]
    fallback = {
        "book": "georgia.ttf",
        "mono": "consola.ttf",
        "narrow": "ARIALNB.TTF",
        "sans": "seguisb.ttf",
        "zh": "msyh.ttc",
        "bold": "msyhbd.ttc",
    }
    typ = sk.Typeface.MakeFromFile(str(p)) if p.is_file() else None
    return typ or sk.Typeface.MakeFromFile("C:/Windows/Fonts/" + fallback[k])


def paint(col, a=1, stroke=0):
    p = sk.Paint(AntiAlias=True, Color=color(col, a))
    if stroke:
        p.setStrokeWidth(stroke)
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeJoin(sk.Paint.kRound_Join)
        p.setStrokeCap(sk.Paint.kRound_Cap)
    return p


@lru_cache(200)
def font(k, size):
    f = sk.Font(face(k), size)
    f.setSubpixel(True)
    f.setHinting(sk.FontHinting.kNone)
    return f


class Art:
    def __init__(self, c, look, u):
        self.c = c
        self.look = look
        self.u = u
        self.bg, self.ink, self.ac, self.alt = [
            look["palette"][k][1:] for k in ("ground", "ink", "accent", "secondary")
        ]

    def text(self, x, y, txt, size, col=None, k="sans", align=0, a=1):
        f = font(k, size)
        advance = f.measureText(txt)
        self.c.drawString(txt, x - advance * align, y, f, paint(col or self.ink, a))
        return advance

    def line(self, x, y, x1, y1, col, sw=2, a=1):
        self.c.drawLine(x, y, x1, y1, paint(col, a, sw))

    def box(self, x, y, w, h, col, r=0, a=1, sw=0):
        self.c.drawRoundRect(sk.Rect.MakeXYWH(x, y, w, h), r, r, paint(col, a, sw))

    def dot(self, x, y, r, col, a=1, sw=0):
        self.c.drawCircle(x, y, r, paint(col, a, sw))

    def path(self, pts, col, sw=0, a=1):
        if not len(pts):
            return
        p = sk.Path()
        p.moveTo(*pts[0])
        for pt in pts[1:]:
            p.lineTo(*pt)
        if not sw:
            p.close()
        self.c.drawPath(p, paint(col, a, sw))

    def arc(self, x, y, r, start, sweep, col, w):
        self.c.drawArc(
            sk.Rect.MakeXYWH(x - r, y - r, 2 * r, 2 * r), start, sweep, False, paint(col, 1, w)
        )

    def label(self):
        c = self.c
        c.save()
        if self.look["id"] in [
            "futuristic",
            "product3d",
            "cinematic",
            "spectrum",
            "explainer",
            "swiss",
        ]:
            g = sk.GradientShader.MakeLinear(
                [(0, 588), (0, 715)], [color(self.bg, 0), color(self.bg, 0.96)]
            )
            c.drawRect(sk.Rect.MakeXYWH(0, 588, 1280, 132), sk.Paint(Shader=g))
        self.text(55, 671, f"{self.look['index']:02}", 24, self.ink, "mono")
        self.line(108, 650, 108, 675, self.ink, 1.5, 0.6)
        self.text(128, 672, self.look["name"], 28, self.ink, "bold")
        self.text(1222, 670, self.look["id"], 25, self.ink, "mono", 1)
        c.restore()

    def minimal(self):
        # A slit opens between two ceramic shells, exposing a blue optical axis.
        b, i, g = self.bg, self.ink, self.ac
        d = 158 * ease(self.u * 1.72 - 0.05)
        self.c.save()
        self.c.translate(640, 302)
        self.dot(0, 0, 115, g)
        for n in range(4):
            self.dot(0, 0, 90 - 18 * n, "93B2FF", 0.45, 1.5)
        self.dot(0, 0, 12, b)
        for side in (-1, 1):
            self.c.save()
            self.c.scale(side, 1)
            self.c.translate(d, 0)
            self.c.clipRect(sk.Rect.MakeXYWH(-1, -260, 290, 520))
            self.dot(0, 0, 203, "DDDFE2")
            self.dot(0, 0, 202, "FFFFFF")
            for j in range(25):
                radius = 197 - j * 4
                start = -65 + j * 0.52
                self.arc(0, 0, radius, start, 130 - j * 1.04, tint("CFD4DA", "1B2632", j / 27), 2)
            self.line(0, -160, 0, 160, "D8DBE0", 2)
            self.c.restore()
        self.c.restore()
        self.text(640, 578, "Focus", 46, i, "sans", 0.5)

    def interface(self):
        i, g = self.ink, self.ac
        self.text(242, 136, "把片段对齐", 52, i, "bold")
        self.text(1042, 131, "00:04:12", 27, g, "mono", 1)
        self.line(242, 180, 1040, 180, i, 1, 0.24)
        for j in range(57):
            x = 245 + j * 14
            self.line(x, 199, x, 212 if j % 7 == 0 else 206, i, 1.8, 0.48)
        colors = ["60689B", "627FAA", "7B6495"]
        for n in range(3):
            y = 240 + n * 93
            x = mix([282, 385, 460][n], 343, ease((self.u - 0.12 - 0.07 * n) * 3.4))
            w = [496, 632, 418][n]
            self.box(x, y, w, 78, colors[n], 6)
            if n == 0:
                for q in range(32):
                    a = q * 0.33
                    ht = 7 + 20 * abs(sin(a) * cos(a * 2.7))
                    self.line(
                        x + 18 + q * 14.7, y + 39 - ht, x + 18 + q * 14.7, y + 39 + ht, i, 4, 0.8
                    )
            elif n == 1:
                for q in range(8):
                    self.box(x + 7 + q * 78, y + 7, 71, 64, tint("243358", "96B0ED", q / 10), 2)
                    self.arc(x + 40 + q * 78, y + 39, 20, 24 * q, 222, "DAF2FC", 3.6)
            else:
                self.text(x + 20, y + 52, "片头字幕", 29, "FFFFFF", "zh")
        self.line(343, 218, 343, 534, g, 3)
        self.path([(334, 216), (352, 216), (343, 229)], g)
        self.box(341, 238, 636, 267, g, 8, ease((self.u - 0.55) * 7), 2)
        self.text(343, 581, "已对齐", 24, g, "zh", 0, ease((self.u - 0.51) * 6))

    def spectrum(self):
        t = self.u
        for k in range(59):
            p = (k - 29) / 29
            x0 = 330 + 275 * ease(t)
            path = sk.Path()
            path.moveTo(-20, 170 + k * 6.6)
            path.cubicTo(x0 - 180, 80 + k * 8.6, x0 - 155, 345 + p * 28, x0, 346 + p * 31)
            path.cubicTo(
                x0 + 240,
                350 + 68 * p,
                920,
                275 + p * 300 + 65 * sin(t * pi * 1.8 + p * 1.5),
                1310,
                288 + p * 294,
            )
            col = (
                tint("6D3CF4", "FC548C", k / 23)
                if k < 24
                else tint("FC548C", "5BF7FF", (k - 24) / 34)
            )
            self.c.drawPath(path, paint(col, 0.92, 2.6 if k % 4 else 4.3))
        self.text(640, 410, "Flow", 209, "120A31", "sans", 0.5, 0.6)
        self.text(640, 403, "Flow", 209, "FFFFFF", "sans", 0.5)

    def academic(self):
        i, g, a = self.ink, self.ac, self.alt
        self.text(101, 135, "同一样本，两个视野", 46, i, "bold")
        self.text(1177, 130, "显微结构示意", 22, g, "zh", 1)
        self.line(102, 165, 1178, 165, g, 1.5)
        for k, (x, zoom) in enumerate([(374, 1), (906, 1.4 + 1.05 * ease(self.u * 1.55))]):
            y = 376
            self.dot(x, y, 171, "DEEBDF")
            self.c.save()
            self.c.clipPath(sk.Path().addCircle(x, y, 171), doAntiAlias=True)
            self.c.translate(x, y)
            self.c.scale(zoom, zoom)
            rng = random.Random(503)
            for r in range(-3, 4):
                for s in range(-3, 4):
                    xx = (s + (r % 2) * 0.5) * 69
                    yy = r * 62
                    focal = r == s == 0
                    shade = a if focal else g
                    phase = rng.random() * 6
                    pts = []
                    for n in range(65):
                        an = n * tau / 64
                        rr = (
                            31
                            + 2.4 * sin(an * 3 + phase + self.u * 1.7)
                            + 1.25 * cos(5 * an + phase)
                        )
                        pts.append((xx + rr * cos(an), yy + 0.91 * rr * sin(an)))
                    self.path(pts, shade, a=0.26 if not focal else 0.64)
                    self.path(pts, shade, 1.2, 0.85)
                    self.dot(xx + 6, yy - 4, 8, "A1432F" if focal else g, 0.87)
                    for _ in range(8):
                        ang = rng.random() * tau
                        self.dot(
                            xx + 19 * cos(ang), yy + 19 * sin(ang), rng.uniform(0.8, 1.75), i, 0.42
                        )
            self.c.restore()
            self.dot(x, y, 171, i, 0.95, 2)
            self.text(x, 589, "局部放大" if k else "观察区域", 23, i, "zh", 0.5)
        self.line(570, 376, 709, 376, i, 1.6)
        self.path([(698, 369), (710, 376), (698, 383)], i, 2)

    def math(self):
        i, g, a = self.ink, self.ac, self.alt
        x, y, r = 343, 331, 203
        phase = 0.18 + 1.82 * pi * ease(self.u * 0.97 + 0.04)
        self.line(98, y, 1187, y, i, 1.4, 0.45)
        self.line(x, 82, x, 577, i, 1.4, 0.45)
        self.dot(x, y, r, g, 1, 3)
        xx = x + r * cos(phase)
        yy = y - r * sin(phase)
        self.line(x, y, xx, yy, i, 4)
        self.line(xx, y, xx, yy, a, 4)
        self.arc(x, y, 40, 0, -phase * 180 / pi, g, 3)
        pts = [(608 + 552 * n / 160, y - r * sin(tau * n / 160)) for n in range(161)]
        self.path(pts, i, 1.8, 0.25)
        end = int(160 * phase / tau)
        self.path(pts[: end + 1], a, 5)
        px = 608 + 552 * phase / tau
        self.line(xx, yy, px, yy, g, 1.6, 0.66)
        self.dot(xx, yy, 10, a)
        self.dot(px, yy, 9, a)
        self.text(631, 101, "y = sin(x)", 45, i)
        self.text(1118, 373, "2π", 23, i, "zh")

    def explainer(self):
        # Hand-built topographic survey, no external map tiles.
        i, g, a = self.ink, self.ac, self.alt
        for x, y in [(251, 197), (965, 440), (1100, -80), (220, 855)]:
            for j in range(2, 21):
                r = j * 16
                points = []
                for n in range(91):
                    ang = n * tau / 90
                    z = r * (
                        1 + 0.15 * sin(3 * ang + 0.2) + 0.12 * cos(ang * 4 + 1.8)
                    ) + 0.14 * j * sin(ang * 6)
                    points.append((x + z * cos(ang), y + 0.89 * z * sin(ang)))
                self.path(points, "977D4F", 1.4, 0.39)
        self.text(96, 490, "两地之间", 80, i, "bold")
        self.text(100, 542, "地形与路线示意", 26, i, "zh")
        pts = [
            (
                129 + 1000 * t / 200,
                219 + 130 * sin(t * 0.024 - 0.4) + t * 0.72 + 19 * sin(t * 0.085),
            )
            for t in range(201)
        ]
        self.path(pts, "FFF5DD", 18)
        self.path(pts, i, 2)
        k = round(200 * ease(self.u * 1.48))
        self.path(pts[: k + 1], g, 9)
        for idx in (0, k):
            x, y = pts[idx]
            self.dot(x, y, 17, i)
            self.dot(x, y, 9, a)
        self.text(111, 136, "A", 42, g, "narrow")
        self.text(1118, 168, "B", 42, g, "narrow")

    def finance(self):
        i, g, b = self.ink, self.ac, self.alt
        self.text(95, 134, "同一时期的两条曲线", 50, i, "bold")
        self.text(1180, 126, "模拟指数   基期 = 100", 23, i, "zh", 1)
        for j, n in enumerate([120, 110, 100, 90]):
            y = 226 + j * 97
            self.text(157, y + 7, str(n), 22, i, "mono", 1)
            self.line(185, y, 1178, y, i, 1.5, 0.54 if n == 100 else 0.22)
        p = ease(self.u * 1.42)
        for k, col in enumerate([b, g]):
            vals = (
                [100, 103, 104, 101, 102, 108, 107, 101, 100, 94, 93, 98, 102]
                if k == 0
                else [100, 101, 103, 106, 105, 112, 113, 109, 114, 115, 119, 117, 120]
            )
            pts = [(186 + n * 81.8, 420 - (y - 100) * 9.7) for n, y in enumerate(vals)]
            self.c.save()
            self.c.clipRect(sk.Rect.MakeXYWH(176, 190, 1010 * p + 10, 360))
            self.path(pts, col, 5)
            for x, y in pts:
                self.dot(x, y, 5.3, col)
            self.c.restore()
        for j, s in enumerate(["一季度", "二季度", "三季度", "四季度"]):
            self.text(188 + 246 * j, 574, s, 23, i, "zh")
        self.text(191, 190, "示例 A", 20, g, "bold")
        self.text(308, 190, "示例 B", 20, "456A87", "bold")

    def flat(self):
        i, g, a, b = self.ink, self.ac, self.alt, self.bg
        u = self.u
        self.text(105, 302, "一朵花", 77, i, "bold")
        self.text(107, 385, "怎样展开？", 58, g, "bold")
        for n in range(11):
            k = n / 11
            self.c.save()
            self.c.translate(849, 319)
            self.c.rotate(k * 360 + u * 38)
            t = ease((u - 0.02 - 0.21 * k) * 2.6)
            self.c.translate(0, -15 - 56 * t)
            self.c.scale(0.62 + 0.35 * t, 0.42 + 0.58 * t)
            c = tint(g, "BC83DA", k)
            path = sk.Path()
            path.moveTo(0, 0)
            path.cubicTo(-90, -68, -66, -183, 0, -209)
            path.cubicTo(80, -176, 85, -72, 0, 0)
            self.c.drawPath(path, paint(c))
            self.c.drawPath(path, paint(i, 1, 3))
            self.line(0, -11, 0, -152, b, 2.3, 0.86)
            self.c.restore()
        self.dot(849, 319, 87, i)
        self.dot(849, 319, 82, a)
        for j in range(146):
            r = sqrt(j) * 5.9
            theta = j * 2.399963 + u * 1.5
            self.dot(849 + r * cos(theta), 319 + r * sin(theta), 3.5, i)

    def cinematic(self):
        # Eclipse and relief built in screen coordinates. Reflection tracks the crescent.
        y = 244
        g = sk.GradientShader.MakeLinear(
            [(0, 0), (0, 604)],
            [color(s) for s in ["111B2C", "735455", "FFB467", "0D1B27"]],
            [0, 0.46, 0.7, 1],
        )
        self.c.drawRect(sk.Rect.MakeWH(1280, 620), sk.Paint(Shader=g))
        self.dot(693, y, 133, "FFF1BB")
        dx = 175 - 291 * ease(self.u * 0.85)
        self.dot(693 + dx, y - 26, 128, "1B2230")
        rng = random.Random(11)
        for k in range(3):
            pts = []
            for x in range(-5, 1290, 3):
                v = x + 100 * k + self.u * 18 * k
                yy = (
                    307
                    + 49 * k
                    + 97 * sin(v / 310 - 0.5 * k)
                    + 22 * cos(v / 63)
                    + 10 * sin(v / 28)
                    + 4 * sin(v / 11)
                    + rng.random() * 3
                )
                pts.append((x, yy))
            self.path(pts + [(1290, 610), (-5, 610)], ["704344", "402E39", "1E202B"][k])
        self.box(0, 435, 1280, 202, "15202C")
        for j in range(682):
            a = rng.random()
            x = (
                690
                + (-1 if dx >= 0 else 1) * 67 * (1 - clamp(abs(dx) / 180))
                + rng.gauss(0, 115 + 135 * a)
            )
            w = 5 + rng.random() * 89
            y0 = 436 + a * 188
            brightness = exp(-(((x - 682) / (118 + 130 * a)) ** 2))
            self.line(
                x + 12 * sin(j + 7 * self.u),
                y0,
                x + w,
                y0,
                "FED098",
                0.5 + 1.9 * a,
                0.07
                + brightness
                * (1 - a)
                * (0.14 + 0.15 * abs(sin(j + self.u * 8)))
                * clamp(abs(dx) / 63),
            )
        self.path(
            [
                (0, 515),
                (190, 527),
                (353, 589),
                (550, 604),
                (856, 636),
                (1148, 549),
                (1280, 570),
                (1280, 720),
                (0, 720),
            ],
            self.bg,
        )
        self.text(111, 206, "ECLIPSE", 77, "FCE9CC", "narrow")

    def swiss(self):
        i, g, a = self.ink, self.ac, self.alt
        t = ease(self.u * 1.45)
        self.c.save()
        self.c.translate(991, 278)
        self.c.scale(0.85, 0.85)
        self.c.rotate(-80 + 125 * t)
        for j in range(9):
            y = -241 + 55 * j
            dx = sqrt(265**2 - y**2)
            self.box(-dx, y, 2 * dx, 37, g)
        self.c.restore()
        self.text(92, 287, "FORM", 265, i, "narrow")
        self.text(91, 498, "IN PLAY", 213, i, "narrow")
        self.box(100, 537, 588 * t + 50, 24, a)
        self.text(1115, 570, "形与序", 31, i, "bold", 1)

    def editorial(self):
        i, g, a = self.ink, self.ac, self.alt
        k = ease(self.u * 1.55)
        self.line(95, 96, 1184, 96, i, 2)
        self.text(91, 288, "Between", 151, i, "book")
        self.text(91, 456, "the lines.", 148, i, "book")
        self.box(95, 493, 571 * k + 18, 6, g)
        self.text(98, 559, "从一句话，读到字里行间。", 29, g, "zh")
        self.c.save()
        self.c.clipRect(sk.Rect.MakeXYWH(815, 128, 367, 443))
        for n in range(8):
            x = 841 + 43 * n
            self.path(
                [(x - 21, 127), (x + 22, 127), (x + 12, 574), (x - 31, 574)], tint(a, g, n / 8)
            )
            self.c.save()
            self.c.clipRect(sk.Rect.MakeXYWH(x - 21, 128, 43, 449))
            self.text(810, 760 - (1 - k) * 35 * n, "“", 722, "FFF0D1", "book")
            self.c.restore()
        self.c.restore()

    def data(self):
        i, g, a = self.ink, self.ac, self.alt
        self.text(100, 129, "样本如何分布？", 48, i, "bold")
        self.text(1178, 126, "模拟样本", 23, g, "zh", 1)
        self.line(100, 164, 1178, 164, i, 1.5)
        rnd = random.Random(45)
        levels = [2, 5, 8, 13, 18, 21, 19, 14, 11, 7, 4, 2]
        for n, total in enumerate(levels):
            for j in range(total):
                x0 = 132 + rnd.random() * 1008
                y0 = 202 + rnd.random() * 312
                u = ease((self.u - 0.18 * rnd.random() - 0.11 * n / 12) * 2.05)
                x = mix(x0, 164 + n * 86 + j % 2 * 30, u)
                y = mix(y0, 516 - (j // 2) * 29, u)
                self.dot(x, y, 12.4, a if n in [5, 6] else g, 0.94)
        self.line(104, 542, 1176, 542, i, 2)
        for n in range(1, 13):
            self.text(180 + 86 * (n - 1), 580, str(n), 21, i, "mono", 0.5)

    def linework(self):
        i, g, a = self.ink, self.ac, self.alt
        self.text(89, 182, "一笔成形", 52, i, "bold")
        self.text(92, 237, "内摆线的轨迹", 27, g, "zh")
        x, y, r = 799, 326, 252
        self.dot(x, y, r, i, 0.4, 1.7)
        ratio = 3 / 7

        def point(t):
            q = r * (1 - ratio)
            s = (1 - ratio) / ratio
            return (
                x + q * cos(t) + r * ratio * cos(s * t),
                y + q * sin(t) - r * ratio * sin(s * t),
            )

        limit = tau * 3 * (0.07 + 0.93 * ease(self.u * 1.1))
        pts = [point(k * limit / 520) for k in range(521)]
        self.path(pts, g, 4.2)
        cx = x + r * (1 - ratio) * cos(limit)
        cy = y + r * (1 - ratio) * sin(limit)
        self.dot(cx, cy, r * ratio, a, 0.82, 2.4)
        self.line(cx, cy, *pts[-1], i, 2)
        self.dot(cx, cy, 5, i)
        self.dot(*pts[-1], 9, a)
        self.text(93, 467, "r / R = 3 / 7", 37, i, "mono")
        for n in range(7):
            self.box(94 + n * 39, 501, 34, 19, g if n < 3 else "CCCEB5", 2)

    def render(self, plate=None):
        self.c.clear(color(self.bg))
        if plate is None:
            getattr(self, self.look["id"])()
        else:
            self.c.drawImageRect(
                sk.Image.fromarray(plate, colorType=sk.kRGBA_8888_ColorType),
                sk.Rect.MakeWH(1280, 720),
            )
        self.label()


def frame(s, u, w=1280, plate=None):
    surface = sk.Surface(w, w * 9 // 16)
    c = surface.getCanvas()
    c.scale(w / 1280, w / 1280)
    Art(c, s, u).render(plate)
    return np.ascontiguousarray(
        surface.makeImageSnapshot().toarray(colorType=sk.kRGBA_8888_ColorType)[:, :, :3]
    )


def preview(a):
    from plates import plate

    w = a.width
    n = round(a.seconds * a.fps)
    if not (320 <= w <= 3840 and w % 32 == 0 and 1 <= a.fps <= 120 and n >= 2):
        raise ValueError(
            "Width must be a multiple of 32, 320..3840. Use 1..120 fps and at least two frames."
        )
    looks = rt.STYLES if a.style == "all" else [rt.style(a.style)]
    target = Path(a.movie).resolve()
    if target.exists() or target.suffix.lower() != ".mp4":
        raise ValueError("Choose a new MP4 file.")
    if a.sheet and (Path(a.sheet).exists() or Path(a.sheet).suffix.lower() != ".png"):
        raise ValueError("Choose a new PNG file.")
    readers = {}
    for s in looks:
        if s["id"] in ("product3d", "futuristic", "apple"):
            path = plate(s["id"], w, w * 9 // 16, n, a.fps)
            readers[s["id"]] = cv.VideoCapture(str(path))

    def sample(t, k):
        index, j = divmod(k, n)
        s = looks[index]
        if j == 0:
            print(s["id"], flush=True)
        pixels = None
        u = j / (n - 1)
        if s["id"] in readers:
            reader = readers[s["id"]]
            if a.reduced:
                reader.set(cv.CAP_PROP_POS_FRAMES, round((n - 1) * 0.5))
            ok, bgr = reader.read()
            if not ok:
                raise RuntimeError("3D sample ended early")
            pixels = cv.cvtColor(bgr, cv.COLOR_BGR2RGBA)
        if a.reduced:
            u = 0.69
        return frame(s, u, w, pixels)

    try:
        stage.render(
            sample,
            target,
            n * len(looks) / a.fps,
            width=w,
            height=w * 9 // 16,
            fps=a.fps,
            threads=4,
            crf=14,
        )
    finally:
        for reader in readers.values():
            reader.release()
    engines.validate(target, n * len(looks), w, w * 9 // 16, a.fps, False)
    if a.sheet:
        dst = Path(a.sheet).resolve()
        dst.parent.mkdir(exist_ok=True, parents=True)
        cols = 4 if len(looks) == 16 else (3 if len(looks) > 1 else 1)
        rows = (len(looks) + cols - 1) // cols
        size = "640:360" if cols > 1 else f"{w}:{w * 9 // 16}"
        vf = f"select='eq(mod(n,{n}),{round((n - 1) * 0.62)})',scale={size}:flags=lanczos,tile={cols}x{rows}:padding=8:margin=8:color=0x242629"
        rt.ff("-i", target, "-vf", vf, "-frames:v", "1", dst)
    print(target)
