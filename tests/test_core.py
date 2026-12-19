"""Standard-library regression tests. Run with cinetic-python tests/test_core.py."""

from http.client import HTTPConnection
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "skills/video-director/scripts"))
os.environ["CINETIC_STUDIO"] = str(REPO / "skills/cinetic-studio")
import director
import editor
import engines
import runtime as rt
import scheduler


class Scheduling(unittest.TestCase):
    def test_auto_workers(self):
        machine = dict(cpu_threads=32, available_mb=16 * 1024)
        self.assertEqual(scheduler.worker_count(9, (1920, 1080), 0, machine), 4)
        self.assertEqual(scheduler.worker_count(9, (3840, 2160), 0, machine), 2)
        self.assertEqual(scheduler.worker_count(9, (640, 360), 1, machine), 1)
        self.assertEqual(scheduler.worker_count(1, (640, 360), 8, machine), 1)
        self.assertRaises(ValueError, scheduler.worker_count, 1, (1280, 720), 33, machine)

    def test_parallel_timeline_order(self):
        barrier = threading.Barrier(2, timeout=5)
        finish = []

        def work(job):
            barrier.wait()
            if job["id"] == 1:
                time.sleep(0.1)
            finish.append(job["id"])
            return job["id"]

        jobs = [dict(id=x, engine="cinetic") for x in [1, 2]]
        self.assertEqual(scheduler.schedule(jobs, 2, work), [1, 2])
        self.assertEqual(finish, [2, 1])

    def test_resource_limits(self):
        lock = threading.Lock()
        active = peak = 0

        def step(_):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.03)
            with lock:
                active -= 1

        scheduler.schedule([{"engine": "blender"}] * 5, 4, step)
        self.assertEqual(peak, 1)
        scheduler.schedule(
            [{"engine": name} for name in ("web", "remotion", "glb", "sculta")] * 2, 4, step
        )
        self.assertEqual(peak, 2)
        with self.assertRaisesRegex(ValueError, "test"):
            scheduler.schedule([{"engine": "clip"}], 1, lambda _: int("test"))

    def test_probe_and_fallback(self):
        with (
            patch.object(scheduler, "adapters", return_value=["AMD Radeon"]),
            patch.object(rt, "capture", return_value="h264_amf h264_nvenc h264_qsv"),
            patch.object(scheduler, "probe", side_effect=RuntimeError("bad driver")) as probe,
        ):
            result = scheduler.hardware()
            self.assertEqual(result["encoder"], "cpu")
            self.assertEqual(probe.call_args_list[0].args[0], "amf")
            self.assertEqual(probe.call_count, 3)
            scheduler.hardware("cpu")
            self.assertEqual(probe.call_count, 3)
            self.assertRaises(ValueError, scheduler.hardware, "cpu", "nvenc")

    def test_retry_partial_output(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "out.mp4"

            def fake(*args):
                if "h264_amf" in args:
                    dest.write_bytes(b"damaged")
                    raise subprocess.CalledProcessError(1, "ffmpeg")
                if "libx264" in args:
                    self.assertFalse(dest.exists())
                    dest.write_bytes(b"valid")

            plan = dict(encoder="amf")
            with (
                patch.object(rt, "ff", side_effect=fake),
                patch.object(engines, "validate", return_value={}),
            ):
                engines.encode_master([], dest, 24, 640, 360, 24, None, plan)
            self.assertEqual(plan["encoder"], "cpu")
            self.assertEqual(dest.read_bytes(), b"valid")


class Timeline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = editor.demo(Path(temp.name) / "中文 编辑")
        self.path = self.root / "project.json"
        p = rt.read(self.path)
        p["extra"] = {"custom": True}
        p["shots"][0]["props"] = {"unknown": "keep"}
        rt.write(self.path, p)
        self.session = editor.Session(self.root)
        self.data = self.session.view()

    def test_reorder_backup_and_subtitles(self):
        before = self.path.read_bytes()
        rows = self.data["shots"]
        rows[0].update(
            file="../../inject.py",
            engine="web",
            frames=65,
            caption="",
            cues=[dict(start=0, end=32, text="测试"), dict(start=32, end=65, text="字幕二")],
        )
        rows.reverse()
        self.session.handle("save", self.data)
        p = rt.read(self.path)
        self.assertTrue(p["extra"]["custom"])
        self.assertTrue(p["shots"][-1]["props"]["unknown"] == "keep")
        self.assertEqual(p["shots"][-1]["file"], "scenes/landscape.py")
        self.assertEqual(p["shots"][-1]["engine"], "cinetic")
        self.assertEqual(p["shots"][-1]["frames"], 65)
        self.assertIn("字幕二", engines.subtitles(p["shots"], 24))
        self.assertEqual(next((self.root / "backups").glob("*.json")).read_bytes(), before)
        self.assertRaises(ValueError, self.session.handle, "save", self.data)

    def test_invalid_edits(self):
        for value in [0, -3, False, 1.5, "3"]:
            data = self.session.view()
            data["shots"][0]["frames"] = value
            self.assertRaises(ValueError, self.session.handle, "save", data)
        data = self.session.view()
        data["shots"][0]["id"] = data["shots"][1]["id"]
        self.assertRaises(ValueError, self.session.handle, "save", data)
        data = self.session.view()
        data["shots"][0].update(
            caption="", cues=[dict(start=4, end=15, text="abc"), dict(start=9, end=12, text="x")]
        )
        self.assertRaises(ValueError, self.session.handle, "save", data)
        self.assertFalse((self.root / "backups").exists())
        self.path.write_bytes(self.path.read_bytes() + b"\n")
        self.assertRaises(ValueError, self.session.handle, "save", self.data)

    def test_cache_only_never_executes(self):
        with patch.object(engines, "generate", side_effect=AssertionError("code executed")):
            reply = self.session.handle("preview", dict(self.data, id="dawn", cached=True))
            self.assertIsNone(reply)

    def test_preview_and_export_coordination(self):
        self.session.pending = 1
        release = threading.Event()

        def finish():
            with self.session.idle:
                self.session.pending = 0
                self.session.idle.notify_all()
                release.set()

        timer = threading.Timer(0.05, finish)
        timer.start()
        with patch.object(subprocess, "run", side_effect=ValueError("start export")):
            with self.assertRaisesRegex(ValueError, "start export"):
                self.session.handle("render", self.data)
        self.assertTrue(release.is_set())
        self.assertFalse(self.session.rendering)
        timer.join()

    def test_loopback_and_ranges(self):
        with editor.create_server(self.root) as server:
            self.assertEqual(server.server_address[0], "127.0.0.1")
            base = server.prefix
            sample = self.root / "cache/probe.mp4"
            sample.write_bytes(b"0123456789")
            token = server.session.register(sample)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def send(path, method="GET", headers=None, data=None):
                con = HTTPConnection(server.authority, timeout=5)
                try:
                    con.request(method, path, body=data, headers=headers or {})
                    response = con.getresponse()
                    return response.status, response.read()
                finally:
                    con.close()

            try:
                self.assertEqual(send("/")[0], 404)
                self.assertEqual(send(base + "../project.json")[0], 404)
                self.assertEqual(send(base, headers={"Host": "example.org"})[0], 404)
                self.assertEqual(send(base + "api/save", "POST")[0], 403)
                headers = {"Content-Type": "application/json", "X-Video-Director": "1"}
                self.assertEqual(send(base + "api/project", "POST", headers, b"{}")[0], 200)
                headers["Origin"] = "http://example.org"
                self.assertEqual(send(base + "api/project", "POST", headers, b"{}")[0], 403)
                self.assertEqual(send(base + token, headers={"Range": "bytes=2-5"}), (206, b"2345"))
                self.assertEqual(send(base + token, headers={"Range": "bytes=20-"})[0], 416)
            finally:
                server.shutdown()
                thread.join()

    def test_asset_bounds_and_cache(self):
        job = next(engines.checked_jobs(self.root, self.session.project))
        first = engines.signature(job)
        Path(job["file"]).write_text("# changed")
        self.assertNotEqual(first, engines.signature(job))
        self.assertRaises(ValueError, engines.relative, self.root, "../outside")


class Metadata(unittest.TestCase):
    def test_routing_styles(self):
        self.assertEqual(len(rt.STYLES), 16)
        for kind, (look, _, _) in director.ROUTES.items():
            self.assertEqual(rt.style(look)["id"], look, kind)
        for src, goal in [
            ("https://github.com/org/name", "github"),
            ("demo.csv", "data"),
            ("paper.pdf", "report"),
            ("a.pptx", "slides"),
            ("demo.glb", "model"),
        ]:
            self.assertEqual(director.kind(src), goal)
        self.assertEqual(engines.timecode(180000, 50), "01:00:00,000")

    def test_pinned_downloads(self):
        for spec in rt.read(REPO / "install/downloads.json").values():
            self.assertTrue(all(u.startswith("https://") for u in spec["urls"]))
            self.assertRegex(spec["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(Path(spec["file"]).name, spec["file"])
        for req in (REPO / "install").glob("*requirements.txt"):
            for line in req.read_text().splitlines():
                self.assertRegex(line, r"^\S+==\S+ --hash=sha256:[0-9a-f]{64}$")
        for path, pkg in rt.read(REPO / "install/package-lock.json")["packages"].items():
            if path:
                self.assertTrue(pkg.get("integrity", "").startswith("sha512-"), path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
