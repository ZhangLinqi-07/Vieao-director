"""No downloads, no profile writes. Run with the bundled cinetic-python."""

from pathlib import Path
from contextlib import redirect_stdout
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "install"))
import companions as cp
import skill_inventory as inventory
import design, runtime as rt, models, director


class Installer(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.gettempdir())
        temp = tempfile.TemporaryDirectory(dir=cp.extended(base))
        self.addCleanup(temp.cleanup)
        self.root = base / Path(temp.name).name
        self.dest = self.root / "Codex" / "skills"
        self.agent = self.root / ".agents/skills"
        self.system = self.dest / ".system"
        self.dirs = [self.dest, self.system, self.agent]
        for d in self.dirs:
            d.mkdir(parents=True, exist_ok=True)
        self.z = self.root / "test.zip"
        with ZipFile(self.z, "w") as z:
            z.writestr("abc/sub/SKILL.md", "---\nname: new-skill\n---\nDemo")
            z.writestr("abc/sub/data/a.txt", "ok")
            z.writestr("abc/other/unused.txt", "not selected")
            z.writestr("abc/LICENSE", "Notice")
        self.spec = {"path": "sub", "notices": ["LICENSE"]}
        with ZipFile(self.z) as z:
            self.spec["sha256"] = cp.fingerprint(z, cp.entries(z, self.spec))
        self.sources = [{"skills": {"new-skill": self.spec}}]
        self.fetches = 0

    def fake(self, cache, source, requested):
        self.fetches += 1
        return self.z

    def perform(self):
        with redirect_stdout(io.StringIO()):
            return cp.install(
                self.root, self.dest, locations=self.dirs, sources=self.sources, fetch=self.fake
            )

    def existing(self, base, name, alias=None):
        folder = base / (alias or name)
        folder.mkdir()
        f = folder / "SKILL.md"
        f.write_text('---\nname: "' + name + '"\n---\nCustom edit.', encoding="utf-8")
        return f

    def test_fresh_then_rerun_is_read_only(self):
        self.assertEqual(self.perform(), [])
        self.assertEqual(self.fetches, 1)
        self.assertEqual((self.dest / "new-skill/_upstream/LICENSE").read_text(), "Notice")
        self.assertEqual((self.dest / "new-skill/data/a.txt").read_text(), "ok")
        self.assertFalse((self.dest / "other").exists())
        (self.dest / "video-director/SKILL.md").write_text("# custom\n")

        def snapshot():
            return {
                f: (f.read_bytes(), f.stat().st_mtime_ns)
                for f in self.dest.rglob("*")
                if f.is_file()
            }

        before = snapshot()
        self.assertEqual(self.perform(), [])
        self.assertEqual(self.fetches, 1)
        self.assertEqual(before, snapshot())
        report = json.loads((self.root / "skill-report.json").read_bytes())
        self.assertEqual({v["action"] for v in report["skills"].values()}, {"skipped"})

    def test_deeply_nested_skill_files(self):
        # Some skills include test fixtures with more than 160 relative characters.
        inner = "examples/" + "a" * 100 + "/" + "b" * 100 + "/example.txt"
        with ZipFile(self.z, "a") as archive:
            archive.writestr("abc/sub/" + inner, "long path")
            self.spec["sha256"] = cp.fingerprint(archive, cp.entries(archive, self.spec))
        self.assertEqual(self.perform(), [])
        file = Path(cp.extended(self.dest / "new-skill")) / inner
        self.assertEqual(file.read_text(), "long path")
        self.assertEqual(self.perform(), [])
        self.assertEqual(self.fetches, 1)

    def test_skip_alias_agent_and_builtins(self):
        self.existing(self.agent, "new-skill", "alias")
        self.existing(self.system, "imagegen")
        self.existing(self.dest, "video-director")
        self.sources[0]["skills"]["imagegen"] = {}
        self.assertEqual(self.perform(), [])
        self.assertEqual(self.fetches, 0)
        self.assertFalse((self.dest / "new-skill").exists())
        self.assertFalse((self.dest / "imagegen").exists())
        self.assertTrue((self.dest / "cinetic-studio").is_dir())

    def test_preserve_unrecognized_directory(self):
        (self.dest / "new-skill").mkdir()
        marker = self.dest / "new-skill/private.txt"
        marker.write_text("retain")
        self.assertEqual(self.perform(), ["new-skill"])
        self.assertEqual(marker.read_text(), "retain")
        self.assertEqual(self.fetches, 0)

    def test_bad_hash_cannot_publish(self):
        self.spec["sha256"] = "0" * 64
        self.assertEqual(self.perform(), ["new-skill"])
        self.assertFalse((self.dest / "new-skill").exists())

    def test_bad_name_cannot_publish(self):
        self.sources[0]["skills"] = {"mismatch": self.spec}
        self.assertEqual(self.perform(), ["mismatch"])
        self.assertFalse((self.dest / "mismatch").exists())

    def test_malformed_archives(self):
        for member in (
            "../overwrite",
            "C:/test",
            "a/../../escape",
            r"..\escape",
            "con",
            "x:alternate",
            "NUL.txt",
            "link",
        ):
            with self.subTest(member=member):
                with ZipFile(self.z, "w") as z:
                    z.writestr("root/sub/SKILL.md", "ok")
                    inf = ZipInfo("root/sub/" + member)
                    if member == "link":
                        inf.external_attr = (stat.S_IFLNK | 0o777) << 16
                    z.writestr(inf, "data")
                with ZipFile(self.z) as z:
                    with self.assertRaises(ValueError):
                        cp.entries(z, self.spec)

    def test_download_error_report_and_recovery(self):
        self.sources.append({"skills": {"unavailable": self.spec}})
        normal = self.fake

        def fetch(cache, source, requested):
            if "unavailable" in requested:
                raise OSError("simulated offline")
            return normal(cache, source, requested)

        self.fake = fetch
        self.assertEqual(self.perform(), ["unavailable"])
        self.assertTrue((self.dest / "new-skill").is_dir())
        self.assertFalse((self.dest / "unavailable").exists())
        self.assertEqual(
            json.loads((self.root / "skill-report.json").read_bytes())["skills"]["unavailable"][
                "action"
            ],
            "failed",
        )

    def test_concurrent_creation_before_commit(self):
        path = self.dest / "new-skill"
        with self.assertRaises(FileExistsError):
            with cp.staging(path) as staging:
                staging.mkdir()
                (staging / "SKILL.md").write_text("---\nname: new-skill\n---")
                self.existing(self.dest, "new-skill")
        self.assertIn("Custom edit.", (path / "SKILL.md").read_text())

    def test_roots(self):
        with (
            patch.object(Path, "home", return_value=self.root),
            patch.dict(os.environ, {"CODEX_HOME": str(self.root / "Codex")}),
        ):
            dirs = inventory.roots()
            for root in self.dirs:
                self.assertIn(root, dirs)

    def test_sources_are_pinned_and_complete(self):
        names = set(inventory.CORE)
        for source in json.loads((REPO / "install/skills.lock.json").read_bytes())["sources"]:
            self.assertRegex(source["repo"], r"^[\w.-]+/[\w.-]+$")
            self.assertRegex(source["commit"], r"^[a-f0-9]{40}$")
            for n, s in source["skills"].items():
                self.assertNotIn(n, names)
                self.assertRegex(n, r"^[a-z0-9-]+$")
                names.add(n)
                self.assertRegex(s["sha256"], r"^[a-f0-9]{64}$")
        expected = {
            "imagegen",
            "impeccable",
            "diagram-design",
            "frontend-slides",
            "ui-ux-pro-max",
            "shadcn",
            "design-taste-frontend",
            "sculta",
            "motion-web",
            "onetake",
            "speech",
            "transcribe",
        }
        self.assertTrue(expected <= names)
        self.assertEqual(len(names), 19)
        for _, _, tools in director.ROUTES.values():
            self.assertFalse(set(tools.split(",")) - names - set(inventory.HOST) - {""})


class Styles(unittest.TestCase):
    def test_selector_and_explicit_choice(self):
        for name in ("apple", "Apple Keynote", "苹果风", "苹果风格", "苹果发布会", "17"):
            self.assertEqual(rt.style(name)["id"], "apple")
        for text in ("像苹果发布会一样", "Apple 风格", "Apple keynote demo"):
            self.assertEqual(design.select("auto", "minimal", text)["id"], "apple")
        for text in ("不要苹果风格", "苹果种植记录", "苹果手机的使用说明"):
            self.assertEqual(design.select("16", "minimal", text)["id"], "minimal")
        self.assertEqual(design.select("swiss", "minimal", "苹果风格")["id"], "swiss")
        self.assertEqual(director.kind("我的模型.sculta"), "model")

    def test_apple_fallback_and_local_profile(self):
        look = rt.style("apple")
        plan = design.plan(look, "product", known={})
        self.assertFalse(plan["profile"]["matched"])
        self.assertGreaterEqual(plan["contrast"]["text"], 4.5)
        self.assertGreaterEqual(plan["contrast"]["on_primary"], 4.5)
        self.assertGreaterEqual(
            set(plan["skills"]), {"ui-ux-pro-max", "shadcn", "design-taste-frontend"}
        )
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "data").mkdir()
            (d / "data/styles.csv").write_text(
                "Style ID,Style Category,Status\napple-native-experience,Apple Native Experience,active\n"
            )
            plan = design.plan(look, "app", True, {"ui-ux-pro-max": d})
            self.assertTrue(plan["profile"]["matched"])
            self.assertEqual(plan["duration_ms"], 0)

    def test_all_styles_have_semantic_roles(self):
        self.assertEqual(set(design.PROFILES), {x["id"] for x in rt.STYLES})
        for look in rt.STYLES:
            plan = design.plan(look, "website", known={})
            self.assertEqual(plan["tokens"]["primary"], look["palette"]["accent"])
            self.assertGreaterEqual(plan["contrast"]["on_primary"], 4.5)

    def test_odd_fps_dial(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            argv = ["director", "init", tmp, "--turntable", "--fps", "25"]
            with (
                patch.object(sys, "argv", argv),
                patch.object(inventory, "current", return_value=({}, {})),
            ):
                director.main()
            project = json.loads((Path(tmp) / "project.json").read_bytes())
            self.assertEqual(sum(shot["frames"] for shot in project["shots"]), 200)
            self.assertEqual(project["style"], "apple")
            self.assertEqual(len(project["shots"]), 3)
            self.assertTrue((Path(tmp) / "design.json").exists())

    def test_model_parameters(self):
        models.check_args({"turn": -260, "lift": {"top": 0.7}, "liftMotion": "cycle"})
        for args in (
            {"turn": float("inf")},
            {"zoom": 0},
            {"start": False},
            {"lift": {"bad": 8}},
            {"elevation": 90},
            {"liftMotion": "bad"},
            {"run": "anything"},
        ):
            self.assertRaises(ValueError, models.check_args, args)

    def test_glb_rejects_external_resources(self):
        import struct

        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "bad.glb"
            f.write_bytes(b"not a GLB")
            self.assertRaises(ValueError, models.check_glb, f)
            data = json.dumps(dict(meshes=[{}], images=[dict(uri="file:///example.png")])).encode()
            f.write_bytes(
                struct.pack("<4sIII4s", b"glTF", 2, 20 + len(data), len(data), b"JSON") + data
            )
            self.assertRaisesRegex(ValueError, "External", models.check_glb, f)


if __name__ == "__main__":
    unittest.main(verbosity=2)
