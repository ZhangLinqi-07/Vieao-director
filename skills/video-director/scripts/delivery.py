"""Optional local speech, sidecar and derivatives. All output paths are new."""

from pathlib import Path
import subprocess as sp
import tempfile, os, shutil, sys
from fractions import Fraction
import runtime as rt
from engines import validate, CODECS


def review(src, folder):
    src = Path(src).resolve()
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    summary = validate(src)
    rt.write(folder / "probe.json", summary)
    rate = summary["fps"]
    opts = ["--fps", rate] if "/" not in rate else []
    silent = [] if summary["audio"] else ["--silent"]
    web = ["--web"] if summary["codec"] == "h264" else []
    args = [
        sys.executable,
        rt.CIN / "scripts/review.py",
        src,
        "--out",
        folder,
        *silent,
        *web,
        *opts,
    ]
    status = sp.run(
        list(map(str, args)), capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    (folder / "review.log").write_text(status.stdout + status.stderr, encoding="utf-8")
    if summary["seconds"] > 1.5:
        rt.call(
            [
                sys.executable,
                rt.CIN / "scripts/tempo.py",
                src,
                "--out",
                folder / "tempo.json",
                "--tail",
                "0",
                "--window",
                "1",
            ]
        )
    if status.returncode:
        raise ValueError(
            "Cinetic review flagged the file. See "
            + str(folder / "review.log")
            + "\n"
            + (status.stdout + status.stderr)[-620:]
        )
    print("Cinetic review:", folder)


def export(src, target, size=None, burn=None, fps=None):
    src = Path(src).resolve()
    dst = Path(target).resolve()
    if dst.exists():
        raise FileExistsError(dst)
    dst.parent.mkdir(exist_ok=True, parents=True)
    ext = dst.suffix.lower()
    if ext not in [".mp4", ".webm", ".gif"]:
        raise ValueError("Choose MP4, WebM or a silent GIF.")
    before = validate(src)
    w, h = size or (before["width"], before["height"])
    if any(x <= 0 or x % 2 for x in [w, h]):
        raise ValueError("Choose even dimensions")
    if fps is not None and not 1 <= fps <= 240:
        raise ValueError("Invalid fps")
    if fps and fps > float(Fraction(before["fps"])) + 0.001:
        raise ValueError("Render the scene natively at the higher fps.")
    with tempfile.TemporaryDirectory(dir=dst.parent) as folder:
        tmp = Path(folder)
        out = tmp / ("export" + ext)
        filters = [
            f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos",
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
            "setsar=1",
        ]
        if fps:
            filters.insert(0, f"fps={fps}")
        if burn:
            shutil.copyfile(burn, tmp / "captions.srt")
            font = rt.BASE / "fonts/notosanssc/sc450.ttf"
            if font.is_file():
                (tmp / "fonts").mkdir()
                shutil.copyfile(font, tmp / "fonts/sc450.ttf")
                filters.append(
                    "subtitles=captions.srt:fontsdir=fonts:force_style='Fontname=Noto Sans SC,Fontsize=17,Outline=1,MarginV=22'"
                )
            else:
                filters.append(
                    "subtitles=captions.srt:force_style='Fontname=Microsoft YaHei,Fontsize=17,Outline=1,MarginV=22'"
                )
        vf = ",".join(filters)
        if ext == ".gif":
            vf += ",split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=sierra2_4a"
            options = ["-an", "-loop", "0"]
        elif ext == ".webm":
            options = [
                "-c:v",
                "libvpx-vp9",
                "-threads",
                "4",
                "-row-mt",
                "1",
                "-crf",
                "27",
                "-b:v",
                "0",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "libopus",
            ]
        else:
            options = [*CODECS, "-c:a", "aac", "-b:a", "192k"]
        rt.ff("-i", src, "-vf", vf, *options, out, cwd=tmp)
        v = validate(out)
        if (v["width"], v["height"]) != (w, h) or v["frames"] < 1:
            raise ValueError("Invalid derivative")
        if ext != ".gif" and bool(v["audio"]) != bool(before["audio"]):
            raise ValueError("Audio mismatch")
        out.rename(dst)
    print(dst)


def speech(src, target, language, rate):
    dst = Path(target).resolve()
    if dst.exists() or dst.suffix.lower() != ".wav":
        raise ValueError("Choose a fresh WAV path")
    if not -10 <= rate <= 10:
        raise ValueError("Rate must be in [-10,10]")
    text = Path(src).read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError("Empty narration file")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as td:
        tmp = Path(td)
        (tmp / "voice.txt").write_text(text, encoding="utf-8-sig")
        script = r"""
$ErrorActionPreference='Stop'
$voice=New-Object -ComObject SAPI.SpVoice
$stream=New-Object -ComObject SAPI.SpFileStream
$matchesFound=$voice.GetVoices("Language="+$env:VD_LANGUAGE)
if($matchesFound.Count -eq 0){throw 'No matching local SAPI voice'}
$voice.Voice=$matchesFound.Item(0)
Write-Output $voice.Voice.GetDescription()
$voice.Rate=[int]$env:VD_RATE
$stream.Format.Type=22
$stream.Open((Join-Path $PWD 'voice.wav'),3,$false)
try{
  $voice.AudioOutputStream=$stream
  $null=$voice.Speak([IO.File]::ReadAllText((Join-Path $PWD 'voice.txt')),16)
}finally{$stream.Close()}
"""
        rt.call(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            cwd=tmp,
            env=dict(
                os.environ, VD_LANGUAGE={"zh": "804", "en": "409"}[language], VD_RATE=str(rate)
            ),
        )
        rt.ff(
            "-i",
            tmp / "voice.wav",
            "-ar",
            "48000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            tmp / "speech.wav",
        )
        info = rt.probe(tmp / "speech.wav")
        print("Seconds:", info["format"]["duration"])
        (tmp / "speech.wav").rename(dst)
