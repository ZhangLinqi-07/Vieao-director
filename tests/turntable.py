"""Run real Sculta and GLB imports through the editor, proxy and CPU master."""

from pathlib import Path
import os
import shutil
import sys
import tempfile
import cv2
import numpy as np

SOURCE = Path(__file__).resolve().parents[1] / "skills"
sys.path.insert(0, str(SOURCE / "video-director/scripts"))
os.environ["CINETIC_STUDIO"] = str(SOURCE / "cinetic-studio")
import editor
import engines
import models
import runtime as rt


def main():
    with tempfile.TemporaryDirectory(dir=rt.BASE) as td:
        root = Path(td)
        project = root / "模型 预览"
        model = root / "模型.sculta"
        mesh = root / "装配.glb"
        shutil.copyfile(rt.SKILL / "assets/dial.sculta", model)
        rt.capture([rt.SCULTA, "eval", "--no-fs", "--strict", "--scene", "--out", mesh, model])
        data = models.check_glb(mesh)
        assert len(data["meshes"]) == 8
        for node in data["nodes"]:
            details = node["extras"]["sculta"]
            assert details["watertight"] and details["non_manifold_edges"] == 0
        cli = [sys.executable, rt.SCRIPTS / "director.py", "init"]
        rt.call(
            [
                *cli,
                project,
                "--kind",
                "product",
                "--brief",
                "苹果发布会风格",
                "--fps",
                8,
                "--size",
                "448x252",
            ]
        )
        plan = rt.read(project / "design.json")
        assert plan["style"] == "apple" and "shadcn" in plan["skills"]
        session = editor.Session(project)
        state = session.add([str(model), str(mesh)])
        first, second = state["shots"]
        assert (first["engine"], second["engine"]) == ("sculta", "glb")
        first.update(frames=10, caption="旋钮")
        second.update(frames=12, caption="侧面")
        state["shots"].reverse()
        state = session.commit(session.changes(state))
        for shot in state["shots"]:
            preview = session.preview(dict(state, id=shot["id"]))
            assert preview["thumb"].endswith(".jpg")
            clip = session.media[preview["src"].split("/")[-1]]
            engines.validate(clip, shot["frames"], 448, 252, 8, False)
        export = session.export(dict(state, cpu=True))
        movie = Path(export["file"])
        engines.validate(movie, 22, 448, 252, 8, False)
        assert "旋钮" in movie.with_suffix(".srt").read_text(encoding="utf-8-sig")
        report = rt.read(movie.with_suffix(".json"))
        assert [c["engine"] for c in report["cuts"]] == ["glb", "sculta"]
        assert report["hardware"]["encoder"] == "cpu"
        stream = cv2.VideoCapture(str(movie))
        try:
            frames = []
            for _ in range(22):
                ok, picture = stream.read()
                assert ok and np.std(picture) > 10
                frames.append(picture)
            assert np.mean(cv2.absdiff(frames[0], frames[9])) > 1
            assert np.mean(cv2.absdiff(frames[12], frames[-1])) > 1
        finally:
            stream.release()
        rt.call(
            [
                *cli,
                root / "单镜头",
                "--turntable",
                "--source",
                mesh,
                "--size",
                "384x216",
                "--fps",
                10,
            ]
        )
        assert rt.read(root / "单镜头/project.json")["shots"][0]["engine"] == "glb"
        print(
            "PASS 8 watertight parts / Sculta + GLB import / proxies / reorder / captions / CPU export / 22 frames"
        )


if __name__ == "__main__":
    main()
