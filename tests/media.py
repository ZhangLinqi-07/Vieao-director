"""Real clip/still ingest, cache reuse, collision and derivative tests."""

from pathlib import Path
import os
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / "skills"
sys.path.insert(0, str(SOURCE / "video-director/scripts"))
os.environ["CINETIC_STUDIO"] = str(SOURCE / "cinetic-studio")
import editor
import runtime as rt
import engines
import delivery


def main():
    with tempfile.TemporaryDirectory(dir=rt.BASE) as td:
        project = Path(td) / "导入 测试"
        rt.call(
            [
                sys.executable,
                rt.SCRIPTS / "director.py",
                "init",
                project,
                "--size",
                "320x180",
                "--fps",
                24,
            ]
        )
        pic = Path(td) / "画面.png"
        video = Path(td) / "video.mp4"
        rt.ff("-f", "lavfi", "-i", "color=c=tomato:size=360x640", "-frames:v", 1, pic)
        rt.ff(
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=480x270:rate=24",
            "-frames:v",
            24,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            video,
        )
        session = editor.Session(project)
        data = session.add([str(pic), str(video)])
        first, last = data["shots"]
        assert first["engine"] == "still" and last["engine"] == "clip"
        assert first["frames"] == 72 and last["frames"] == 24
        first.update(frames=12, caption="静止画面")
        last.update(cues=[dict(start=0, end=16, text="动态图像")])
        data = session.handle("save", data)
        film = engines.render(project, workers=2, device="cpu")
        assert engines.validate(film, 36, 320, 180, 24, False)
        srt = film.with_suffix(".srt")
        assert "00:00:00,500 --> 00:00:01,167" in srt.read_text(encoding="utf-8-sig")
        previous = film.read_bytes()
        try:
            engines.render(project, device="cpu")
            raise AssertionError("overwrote an existing output")
        except FileExistsError:
            assert film.read_bytes() == previous
        cached = engines.render(project, project / "out/cached.mp4", device="cpu")
        assert all(c["cached"] for c in rt.read(cached.with_suffix(".json"))["cuts"])
        for suffix in ["webm", "gif"]:
            target = film.with_suffix("." + suffix)
            delivery.export(film, target, size=(256, 144), fps=12)
            result = engines.validate(target)
            assert result["frames"] > 0 and result["width"] == 256 and result["height"] == 144
        data["shots"][1]["frames"] = 100
        session.handle("save", data)
        try:
            engines.render(project, project / "out/rejected.mp4", device="cpu")
            raise AssertionError("accepted short clip")
        except (RuntimeError, ValueError):
            assert not (project / "out/rejected.mp4").exists()
    print("PASS local media / captions / cache / collision / WebM / GIF / short input")


if __name__ == "__main__":
    main()
