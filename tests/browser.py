"""Exercise the real editor with Edge. Requires the installed runtime."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "skills"
sys.path.insert(0, str(SOURCE / "video-director/scripts"))
os.environ["CINETIC_STUDIO"] = str(SOURCE / "cinetic-studio")

import editor
import runtime as rt
import engines


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=rt.BASE) as work:
        project = editor.demo(Path(work) / "Timeline 测试")
        with editor.create_server(project, True) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = "http://" + server.authority + server.prefix
                subprocess.run(
                    [rt.NODE, HERE / "timeline.cjs", url, str(args.screenshots or "")],
                    env=dict(os.environ, NODE_PATH=str(rt.WEB / "node_modules")),
                    check=True,
                    timeout=300,
                )
                data = rt.read(project / "project.json")
                assert [s["id"] for s in data["shots"]] == [
                    "dawn",
                    "valley",
                    "dusk",
                    "blue",
                    "night",
                ]
                assert data["shots"][3]["frames"] == 65
                assert data["shots"][2]["frames"] > 78
                assert data["shots"][3]["cues"][1]["text"] == "第二段字幕"
                assert len(list((project / "backups").glob("*.json"))) >= 2
                n = sum(s["frames"] for s in data["shots"])
                movies = list((project / "out").glob("*.mp4"))
                assert len(movies) == 2
                for movie in movies:
                    engines.validate(movie, n, *data["size"], data["fps"], False)
                print("Disk, subtitle and frame checks passed:", n, "frames")
            finally:
                server.shutdown()
                thread.join()
                with server.session.idle:
                    server.session.idle.wait_for(lambda: not server.session.pending, timeout=90)


if __name__ == "__main__":
    main()
