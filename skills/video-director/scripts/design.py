"""Bind style presets to local design evidence without running third-party code."""

import csv
import re
import runtime as rt
import skill_inventory

# IDs in UI/UX Pro Max data/styles.csv. A named profile is guidance, not a theme installer.
PROFILES = {
    "minimal": "minimalism-and-swiss-style",
    "interface": "micro-interactions",
    "spectrum": "motion-driven",
    "academic": "accessible-and-ethical",
    "math": "minimalism-and-swiss-style",
    "explainer": "flat-design",
    "finance": "data-dense-dashboard",
    "flat": "flat-design",
    "cinematic": "vintage-analog-retro-film",
    "futuristic": "hud-sci-fi-fui",
    "swiss": "minimalism-and-swiss-style",
    "editorial": "editorial-grid-magazine",
    "data": "data-dense-dashboard",
    "product3d": "3d-product-preview",
    "linework": "e-ink-paper",
    "apple": "apple-native-experience",
}
DESIGN_KINDS = {
    "website",
    "app",
    "software",
    "design",
    "brand",
    "product",
    "model",
    "slides",
    "pitch",
}


def select(key, default, brief):
    if key not in ("auto", "16"):
        return rt.style(key)
    hint = r"(?:苹果|apple)\s*(?:发布会|风格|风|式|设计风格|keynote\b|style\b|native\b)"
    if re.search(hint, brief, re.I) and not re.search(
        r"(?:不想|避免|不要|拒绝|不用|非|别|avoid\b|without\b|no\b|not\b).{0,12}" + hint,
        brief,
        re.I,
    ):
        return rt.style("apple")
    return rt.style(default)


def reference(directory, name):
    if not directory:
        return False
    try:
        with (directory / name).open("r", encoding="utf-8-sig") as f:
            return bool(f.read(256).strip())
    except (OSError, UnicodeError):
        return False


def profile(folder, look):
    key = PROFILES[look["id"]]
    result = {"id": key, "matched": False}
    if not folder:
        return result
    try:
        with (folder / "data/styles.csv").open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if (
                    row.get("Style ID") == key
                    and row.get("Status") == "active"
                    and row.get("Style Category")
                ):
                    result.update(
                        matched=True,
                        category=row["Style Category"],
                        source="ui-ux-pro-max/data/styles.csv",
                    )
                    break
    except (OSError, csv.Error, UnicodeError):
        pass
    return result


def luminance(hexcolor):
    rgb = [int(hexcolor[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    return sum(c * x for c, x in zip((0.2126, 0.7152, 0.0722), linear))


def contrast(a, b):
    lo, hi = sorted((luminance(a), luminance(b)))
    return round((hi + 0.05) / (lo + 0.05), 2)


def semantic_colors(p):
    fg, bg, primary = p["ink"], p["ground"], p["accent"]
    on_primary = max(("#000000", "#ffffff"), key=lambda c: contrast(primary, c))
    return {
        "background": bg,
        "foreground": fg,
        "primary": primary,
        "primary-foreground": on_primary,
        "ring": primary,
        "muted-foreground": p["secondary"] if contrast(p["secondary"], bg) >= 4.5 else fg,
    }


def plan(look, kind, reduced=False, known=None):
    if known is None:
        _, known = skill_inventory.current(rt.BASE)
    key = look["id"]
    visual = kind in DESIGN_KINDS or key in {"apple", "minimal", "product3d", "interface", "swiss"}
    ui = kind in {"app", "software", "website", "design"} or key in {"apple", "interface"}
    rules = {"ui-ux-pro-max": ("data/styles.csv", "references/quick-reference.md")}
    if visual:
        rules["design-taste-frontend"] = ("references/layout-v4.md", "references/sections.md")
    if ui:
        rules["shadcn"] = ("rules/styling.md", "rules/composition.md")
    if visual:
        rules["impeccable"] = ("SKILL.md",)
    skills = {
        name: {
            "available": name in known,
            "references": [ref for ref in refs if reference(known.get(name), ref)],
        }
        for name, refs in rules.items()
    }
    tokens = semantic_colors(look["palette"])
    bg, fg, primary, on_primary = (
        tokens[k] for k in ("background", "foreground", "primary", "primary-foreground")
    )
    result = {
        "style": key,
        "intent": look["mode"],
        "skills": skills,
        "profile": profile(known.get("ui-ux-pro-max"), look),
        "tokens": tokens,
        "contrast": {"text": contrast(fg, bg), "on_primary": contrast(on_primary, primary)},
        "type": {"latin": look["type"], "zh": "Noto Sans SC"},
        "layout": look["layout"],
        "motion": look["reduced"] if reduced else look["motion"],
        "duration_ms": 0 if reduced else look["ms"],
        "cut": look["join"],
        "avoid": look["avoid"],
    }
    if visual:
        result["composition"] = [
            "每镜一个视觉主角，左右边距一致。",
            "产品全貌、使用动作和局部证据各用不同视角。",
            "用真实素材，标明重建或概念示意。",
        ]
    if ui:
        result["interface"] = {
            "grid_px": 8,
            "minimum_target_px": 44,
            "components": {
                "action": "Button",
                "choice": "ToggleGroup",
                "segment": "Tabs",
                "form": "FieldGroup + Field",
                "confirm": "Dialog + DialogTitle",
            },
            "usage": "已有 shadcn 项目先读项目配置，复用已有组件、变体与语义颜色。以实录为准，保持原有状态和顺序。",
        }
    if key == "apple":
        result["storyboard"] = ["全貌与轮廓", "用一个操作说明变化", "在结果画面停留，交代用途"]
    return result
