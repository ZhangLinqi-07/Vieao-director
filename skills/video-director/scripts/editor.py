"""A loopback-only, capability-scoped interface to one local project at a time."""

from datetime import datetime
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser

import engines
import models
import runtime as rt

STATIC = rt.SKILL / "editor"
ASSETS = {
    "": ("index.html", "text/html; charset=utf-8"),
    "app.js": ("app.js", "text/javascript; charset=utf-8"),
    "editor.css": ("editor.css", "text/css; charset=utf-8"),
}
MEDIA = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".srt": "application/x-subrip"}


def timestamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def demo(root):
    root.mkdir(parents=True, exist_ok=False)
    for d in ["scenes", "out", "cache", "assets", "sources", "review"]:
        (root / d).mkdir()
    shutil.copyfile(rt.SKILL / "assets/landscape.py", root / "scenes/landscape.py")
    shots = []
    for k, (name, title, frames, line) in enumerate(
        [
            ("dawn", "日出", 84, "第一束光，落在湖面上。"),
            ("blue", "远山", 60, "山脊渐渐清晰。"),
            ("valley", "山谷", 72, "风从山谷穿过。"),
            ("dusk", "日落", 78, "飞鸟追着夕阳。"),
            ("night", "星夜", 66, "夜色漫过松林。"),
        ]
    ):
        shots.append(
            dict(
                id=name,
                title=title,
                frames=frames,
                engine="cinetic",
                file="scenes/landscape.py",
                args={"view": k},
                caption=line,
            )
        )
    rt.write(
        root / "project.json",
        dict(
            title="山湖一日", fps=24, size=[1280, 720], style="cinematic", shots=shots, audio=None
        ),
    )
    rt.write(root / "brief.json", dict(goal="可编辑示例，五段原创 Skia 动画", example_only=True))
    rt.write(root / "sources/evidence.json", [])
    return root


def picker(kind):
    """Only native user selection can change the project or add media."""
    script = """
import json,sys,tkinter as tk
from tkinter import filedialog as fd
root=tk.Tk()
root.withdraw()
root.attributes('-topmost',True)
if sys.argv[1]=='open':
    value=fd.askopenfilename(parent=root,title='选择可信工程的 project.json',
                              filetypes=[('Video Director','project.json')])
elif sys.argv[1]=='new':
    value=fd.askdirectory(parent=root,title='为新工程选择一个空文件夹')
else:
    value=fd.askopenfilenames(parent=root,title='添加素材到工程',
         filetypes=[('视频、图片或模型','*.mp4 *.mov *.mkv *.webm *.png *.jpg *.jpeg *.webp *.sculta *.glb')])
print(json.dumps(value))
root.destroy()
"""
    return json.loads(rt.capture([sys.executable, "-I", "-c", script, kind]))


def local(root, folder):
    p = (root / folder).resolve()
    if not p.is_relative_to(root) or p == root:
        raise ValueError("工程子目录越界")
    p.mkdir(parents=True, exist_ok=True)
    return p


def version(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def project_state(root):
    path = root / "project.json"
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise ValueError("不支持链接的 project.json")
    raw = path.read_bytes()
    project = json.loads(raw.decode("utf-8-sig"))
    shots = project["shots"]
    if not isinstance(shots, list):
        raise ValueError("shots 需要为数组")
    for i, shot in enumerate(shots):
        shot.setdefault("id", str(i + 1))
    if shots:
        engines.subtitles(list(engines.checked_jobs(root, project)), project["fps"])
    return project, hashlib.sha256(raw).hexdigest()


class Session:
    def __init__(self, root, fresh=False):
        self.lock = threading.RLock()
        self.idle = threading.Condition(self.lock)
        self.slots = threading.BoundedSemaphore(2)
        self.heavy = threading.Lock()
        self.media = {}
        self.pending = 0
        self.rendering = False
        self.switch(root, fresh)

    def switch(self, path, fresh=False):
        with self.lock:
            if self.pending or self.rendering:
                raise ValueError("请等当前任务完成")
            root = Path(path).resolve()
            if root.is_file():
                if root.name != "project.json":
                    raise ValueError("请选择 project.json")
                root = root.parent
            project, sha = project_state(root)
            self.root, self.project, self.sha = root, project, sha
            self.session = secrets.token_hex(12)
            self.fresh = fresh
            self.media.clear()
            return self.view()

    def view(self):
        p = self.project
        fields = ("id", "title", "engine", "frames", "caption", "cues", "file")
        return dict(
            title=p.get("title", self.root.name),
            fps=p["fps"],
            size=p["size"],
            folder=str(self.root),
            audio=bool(p.get("audio")),
            fresh=self.fresh,
            version=self.session + self.sha,
            shots=[{k: s[k] for k in fields if k in s} for s in p["shots"]],
        )

    def check(self, body):
        if (
            body["version"] != self.session + self.sha
            or version(self.root / "project.json") != self.sha
        ):
            raise ValueError("工程已在别处修改。请先备份当前编辑，再刷新页面读取最新版本。")

    def changes(self, body):
        """Only allow a permutation, durations and subtitles. Paths stay server-side."""
        self.check(body)
        original = {s["id"]: s for s in self.project["shots"]}
        rows = body["shots"]
        if not isinstance(rows, list) or len(rows) != len(original):
            raise ValueError("镜头数量不一致")
        result = []
        for row in rows:
            s = original.pop(row["id"], None)
            if s is None:
                raise ValueError("未知或重复镜头")
            s = dict(s)
            n = row["frames"]
            if type(n) is not int or not 1 <= n <= max(s["frames"], self.project["fps"] * 86400):
                raise ValueError("时长必须为正整数帧，单镜头最多 24 小时")
            s["frames"] = n
            s.pop("caption", None)
            s.pop("cues", None)
            caption = row.get("caption", "")
            cues = row.get("cues", [])
            if not isinstance(caption, str) or not isinstance(cues, list) or (caption and cues):
                raise ValueError("请使用整段字幕或分段字幕")
            if caption.strip():
                s["caption"] = caption.strip()
            elif cues:
                s["cues"] = [dict(start=c["start"], end=c["end"], text=c["text"]) for c in cues]
            result.append(s)
        updated = dict(self.project, shots=result)
        if result:
            engines.subtitles(result, updated["fps"])
        return updated

    def commit(self, updated):
        if self.rendering:
            raise ValueError("正在导出，请稍后保存")
        path = self.root / "project.json"
        backup = local(self.root, "backups") / ("project-" + timestamp() + ".json")
        if updated["shots"]:
            engines.subtitles(list(engines.checked_jobs(self.root, updated)), updated["fps"])
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            staged = Path(temp) / "project.json"
            rt.write(staged, updated)
            if version(path) != self.sha:
                raise ValueError("工程文件已变化，请刷新后再保存")
            shutil.copyfile(path, backup)
            staged.replace(path)
        self.project = updated
        self.sha = version(path)
        return dict(**self.view(), backup=backup.name)

    def add(self, paths):
        shots = list(self.project["shots"])
        dest = local(self.root, "assets")
        for file in paths:
            source = Path(file)
            suffix = source.suffix.lower()
            if suffix in (".sculta", ".glb"):
                if suffix == ".glb":
                    models.check_glb(source)
                key = "m" + secrets.token_hex(6)
                path = dest / (key + suffix)
                shutil.copyfile(source, path)
                shots.append(
                    dict(
                        id=key,
                        title=source.stem,
                        engine=suffix[1:],
                        file=path.relative_to(self.root).as_posix(),
                        frames=self.project["fps"] * 4,
                        style=self.project["style"]
                        if self.project["style"] in ("apple", "product3d")
                        else "apple",
                    )
                )
                continue
            if suffix not in (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".mkv", ".webm"):
                raise ValueError("暂不支持的素材类型")
            probe = rt.probe(source)
            stream = rt.track(probe)
            if stream is None:
                raise ValueError(f"{source.name} 没有画面")
            still = suffix in (".png", ".jpg", ".jpeg", ".webp")
            duration = 3 if still else float(stream.get("duration") or probe["format"]["duration"])
            key = "m" + secrets.token_hex(6)
            path = dest / (key + suffix)
            shutil.copyfile(source, path)
            shots.append(
                dict(
                    id=key,
                    title=source.stem,
                    engine="still" if still else "clip",
                    file=path.relative_to(self.root).as_posix(),
                    frames=max(1, math.floor(duration * self.project["fps"] + 1e-6)),
                )
            )
        return self.commit(dict(self.project, shots=shots))

    def register(self, path):
        with self.lock:
            if not path.resolve().is_relative_to(self.root) or path.suffix not in MEDIA:
                raise ValueError("不支持的输出")
            token = secrets.token_urlsafe(18) + path.suffix
            self.media[token] = path
            return "media/" + token

    def preview(self, body):
        with self.lock:
            if self.rendering:
                raise ValueError("当前正在导出，请等待导出完成")
            p = self.changes(body)
            shot = next((s for s in p["shots"] if s["id"] == body["id"]), None)
            if not shot:
                raise ValueError("镜头不存在")
            w, h = p["size"]
            scale = min(1, 896 / max(w, h))
            size = [max(2, round(x * scale / 2) * 2) for x in (w, h)]
            job = next(engines.checked_jobs(self.root, dict(p, size=size, shots=[shot])))
            self.pending += 1
        try:
            with self.slots:
                cache = local(self.root, "cache/editor")
                guard = self.heavy if job["engine"] in ("blender", "manim") else threading.Lock()
                with guard:
                    result = engines.cached_shot(job, cache, only_cached=body.get("cached") is True)
                if result is None:
                    return None
                movie = cache / (result["cache"] + ".mp4")
                poster = movie.with_suffix(".jpg")
                if not poster.is_file():
                    with tempfile.TemporaryDirectory(dir=cache) as folder:
                        frame = Path(folder) / "poster.jpg"
                        rt.ff(
                            "-ss",
                            str((job["frames"] - 1) * 0.4 / job["fps"]),
                            "-i",
                            movie,
                            "-frames:v",
                            "1",
                            "-vf",
                            "scale=224:126:force_original_aspect_ratio=decrease,pad=224:126:(ow-iw)/2:(oh-ih)/2",
                            "-q:v",
                            "3",
                            frame,
                        )
                        frame.replace(poster)
                return dict(src=self.register(movie), thumb=self.register(poster))
        finally:
            with self.lock:
                self.pending -= 1
                self.idle.notify_all()

    def export(self, body):
        with self.lock:
            self.check(body)
            if self.rendering:
                raise ValueError("当前已有导出任务")
            self.rendering = True
            self.render_log = None
        try:
            # A previous page may have requested a proxy just before reloading.
            with self.idle:
                if not self.idle.wait_for(lambda: self.pending == 0, timeout=600):
                    raise ValueError("镜头预览尚未完成，请稍后导出")
                self.check(body)
            out = local(self.root, "out") / ("film-" + timestamp() + ".mp4")
            args = [sys.executable, rt.SCRIPTS / "director.py", "render", self.root, "--out", out]
            if body.get("cpu") is True:
                args.extend(["--device", "cpu"])
            log = out.with_suffix(".log")
            with log.open("wb") as output:
                self.render_log = log
                result = subprocess.run(
                    list(map(str, args)), stdout=output, stderr=subprocess.STDOUT
                )
            if result.returncode:
                raise ValueError(log.read_bytes()[-800:].decode("utf-8", "replace"))
            summary = rt.read(out.with_suffix(".json"))
            srt = out.with_suffix(".srt")
            if srt.exists() and body.get("burn") is True:
                import delivery

                captioned = out.with_name(out.stem + "-sub.mp4")
                delivery.export(out, captioned, burn=srt)
                out = captioned
            return dict(
                file=str(out),
                movie=self.register(out),
                hardware=summary["hardware"],
                subtitle=self.register(srt) if srt.exists() else None,
            )
        finally:
            with self.lock:
                self.rendering = False

    def handle(self, action, body):
        if action == "progress":
            with self.lock:
                self.check(body)
                if not self.rendering or not self.render_log:
                    return None
                with self.render_log.open("rb") as source:
                    source.seek(max(0, self.render_log.stat().st_size - 16384))
                    tail = source.read()
            matches = re.findall(rb"VD_PROGRESS (\d+)/(\d+) (\d+) (\w+)", tail)
            if matches:
                done, total, workers, codec = matches[-1]
                return dict(
                    done=int(done), total=int(total), workers=int(workers), codec=codec.decode()
                )
            return None
        if action == "preview":
            return self.preview(body)
        if action == "render":
            return self.export(body)
        with self.lock:
            if action == "project":
                data = self.view()
                self.fresh = False
                return data
            self.check(body)
            if action == "save":
                return self.commit(self.changes(body))
            if action in ("open", "new", "add"):
                if self.rendering or self.pending:
                    raise ValueError("请等当前任务结束")
                path = picker(action)
                if not path:
                    return None
                if action == "new":
                    rt.call([sys.executable, rt.SCRIPTS / "director.py", "init", path])
                if action == "add":
                    return self.add(path)
                return self.switch(path)
            raise ValueError("未知请求")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass  # Keep the capability URL out of access logs.

    def route(self):
        if self.headers.get("Host") != self.server.authority or not self.path.startswith(
            self.server.prefix
        ):
            return None
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + self.server.authority:
            return None
        self.server.activity = time.monotonic()
        return self.path[len(self.server.prefix) :]

    def headers_for(self, kind, count, status=200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(count))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        self.send_header("X-Frame-Options", "DENY")

    def send(self, kind, data, status=200):
        self.headers_for(kind, len(data), status)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_GET(self):
        key = self.route()
        if key in ASSETS:
            name, kind = ASSETS[key]
            self.send(kind, (STATIC / name).read_bytes())
            return
        if key and key.startswith("media/"):
            path = self.server.session.media.get(key[6:])
            if path and path.is_file() and path.resolve().is_relative_to(self.server.session.root):
                self.stream(path)
                return
        self.send_error(404)

    def stream(self, path):
        size = path.stat().st_size
        start, end = 0, size - 1
        header = self.headers.get("Range")
        if header:
            match = re.fullmatch(r"bytes=(\d{1,19})-(\d{0,19})", header)
            if not match:
                self.send_error(416)
                return
            start = int(match[1])
            end = min(end, int(match[2] or end))
            if start > end:
                self.send_error(416)
                return
        self.headers_for(MEDIA[path.suffix], end - start + 1, 206 if header else 200)
        self.send_header("Accept-Ranges", "bytes")
        if header:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with path.open("rb") as src:
                src.seek(start)
                remaining = end - start + 1
                while remaining:
                    block = src.read(min(remaining, 262144))
                    if not block:
                        break
                    self.wfile.write(block)
                    remaining -= len(block)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_POST(self):
        key = self.route()
        if (
            not key
            or not key.startswith("api/")
            or self.headers.get("Content-Type") != "application/json"
            or self.headers.get("X-Video-Director") != "1"
        ):
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 4_194_304:
                raise ValueError("请求过大或为空")
            body = json.loads(self.rfile.read(length))
            data = self.server.session.handle(key[4:], body)
            status = 200
        except Exception as exc:
            data, status = {"error": str(exc) or type(exc).__name__}, 400
        self.send("application/json", json.dumps(data).encode("utf-8"), status)


def create_server(project, fresh=False):
    session = Session(project, fresh)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.authority = "127.0.0.1:" + str(server.server_port)
    server.prefix = "/" + secrets.token_urlsafe(32) + "/"
    server.activity = time.monotonic()
    server.session = session
    server.timeout = 2
    return server


def serve(project, no_browser=False):
    fresh = False
    if not project:
        project = rt.BASE / "projects" / "Lake"
        if not project.exists():
            demo(project)
            fresh = True
    with create_server(project, fresh) as server:
        url = "http://" + server.authority + server.prefix
        print("Timeline:", url, flush=True)
        print("Local editor. Ctrl+C to exit. Use only trusted scenes.", flush=True)
        if not no_browser:
            webbrowser.open(url)
        try:
            while (
                time.monotonic() - server.activity < 8 * 3600
                or server.session.pending
                or server.session.rendering
            ):
                server.handle_request()
        except KeyboardInterrupt:
            pass
