# SPDX-License-Identifier: GPL-3.0-or-later
"""One-command rebuild. Shell-free subprocesses, local-only assets, disposable per-profile outputs."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
END = 2670
DEFAULTS = "1,164,228,318,402,561,731,1160,1399,2319,2580,2654"
TASKS = {
    "doctor": "检查依赖和本地输入",
    "prepare": "生成界面、笔画、遮罩、示例角色或检查自备角色",
    "standin": "只生成一个可拆看的原创角色 actor.blend",
    "check": "检查自备或示例角色接口",
    "demo": "生成 12 个关键画面的透明人物层和合成图",
    "clip": "生成有声短片，默认 307–442 帧",
    "light": "固定机位看基础色、港口夜色、桌面光与描边",
    "review": "为生成的 Canvas.mp4 制作离线审片网页",
    "cloth": "烘焙完整的低模布料，供 --cloth 使用",
    "stage": "生成可编辑的 2670 帧角色表演 Stage.blend",
    "study": "从原版示例 Stage.blend 生成可直接按 F12 的独立角色教学工程",
    "contacts": "在已保存的三维场景中检查手、裙摆等局部网格相交",
    "render": "重渲已保存的 Stage.blend，可选择帧范围",
    "audio": "从现有的 Blocking.json 生成声音分轨",
    "finish": "从完整人物序列制作音画、分轨与剪辑工程",
    "full": "重建完整的 89 秒短片和工程",
    "verify": "检查完整输出和 Blender 分轨链接",
}


def parse():
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="\n".join(f"  {k:10} {v}" for k, v in TASKS.items()),
    )
    p.add_argument("task", choices=TASKS)
    p.add_argument(
        "--profile", choices=["demo", "local"], default="demo", help="local reads Local/actor.blend"
    )
    p.add_argument("--blender", help="Blender executable; otherwise BLENDER or PATH")
    p.add_argument(
        "--device", choices=["AUTO", "CPU", "OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"], default="AUTO"
    )
    p.add_argument("--spp", type=int, help="Cycles samples per pixel, default 6 (quick) / 12 (full)")
    p.add_argument(
        "--width",
        type=int,
        choices=(640, 960, 1280, 1920, 2560),
        help="demo, light or clip; full is always 2560",
    )
    p.add_argument(
        "--frames", help="inclusive integers e.g. 318,382-402,2580 or a single range for clip"
    )
    p.add_argument("--cloth", action="store_true", help="load cached cloth from a completed cloth run")
    p.add_argument(
        "--resume", action="store_true", help="skip complete PNG frames from the same saved stage"
    )
    p.add_argument(
        "--speed",
        choices=["veryfast", "fast", "medium", "slow"],
        default="medium",
        help="libx264 preset",
    )
    p.add_argument("--crf", type=int, default=12)
    opt = p.parse_args()
    short = opt.task in ("demo", "clip", "light")
    if opt.width and not short:
        p.error("--width is for demo, light or clip")
    if opt.frames and opt.task not in ("demo", "clip", "light", "render", "contacts"):
        p.error("--frames is for demo, clip, light, render or contacts")
    if opt.cloth and opt.task not in ("demo", "clip", "light", "stage", "full"):
        p.error("--cloth is for demo, clip, light, stage or full")
    if opt.resume and opt.task not in ("full", "render"):
        p.error("--resume is for full or render")
    if opt.resume and opt.cloth:
        p.error("resume already uses the cloth state stored in Render/Stage.blend")
    if opt.task in ("standin", "study") and opt.profile != "demo":
        p.error("standin and study always use the demo profile")
    if opt.spp is not None and not 1 <= opt.spp <= 4096:
        p.error("expected 1 <= spp <= 4096")
    if not 0 <= opt.crf <= 51:
        p.error("expected 0 <= crf <= 51")
    opt.spp = opt.spp or (6 if short else 12)
    opt.width = opt.width or (1280 if short and opt.task != "light" else 2560)
    opt.frames = opt.frames or (
        "307-442"
        if opt.task == "clip"
        else DEFAULTS
        if opt.task == "demo"
        else "695"
        if opt.task == "light"
        else "1-2670"
    )
    if not re.fullmatch(
        r"[1-9]\d{0,3}(?:-[1-9]\d{0,3})?(?:,[1-9]\d{0,3}(?:-[1-9]\d{0,3})?)*", opt.frames
    ):
        p.error("invalid --frames; e.g. 318,382-402,2580")
    if opt.task == "clip" and "," in opt.frames:
        p.error("clip needs one contiguous range")
    if opt.task == "light" and not opt.frames.isdigit():
        p.error("light needs one frame")
    for item in opt.frames.split(","):
        ends = list(map(int, item.split("-")))
        if not 1 <= ends[0] <= ends[-1] <= END:
            p.error("frames must be increasing within 1..2670")
    return opt


def find_blender(hint):
    preferred = hint or os.environ.get("BLENDER", "")
    if preferred:
        path = shutil.which(preferred) or preferred
        if Path(path).is_file():
            return Path(path).resolve()
        raise FileNotFoundError("The configured Blender executable does not exist")
    found = shutil.which("blender")
    if found:
        return Path(found).resolve()
    if sys.platform == "win32":
        default = (
            Path(os.environ.get("ProgramFiles", ""))
            / "Blender Foundation"
            / "Blender 5.2"
            / "blender.exe"
        )
    else:
        default = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    if default.is_file():
        return default
    raise FileNotFoundError("Blender 5.2 LTS was not found. Set BLENDER or give --blender <path>.")


def call(*args):
    command = list(map(str, args))
    print(
        ">",
        Path(command[0]).name,
        *[Path(x).name if os.path.isabs(x) else x for x in command[1:]],
        flush=True,
    )
    subprocess.run(command, cwd=ROOT, check=True)


def py(file, *args):
    call(sys.executable, "-B", ROOT / file, *args)


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


class Pipeline:
    def __init__(self, opt):
        self.opt = opt
        self.base = ROOT / "Build" / opt.profile
        self.out = self.base / "Render"
        self.quick = self.base / ("Clip" if opt.task == "clip" else "Demo")
        self.stage = self.out / "Stage.blend"
        self.actor = (ROOT / "Local" if opt.profile == "local" else self.base) / "actor.blend"
        os.environ.update(CANVAS_BUILD=str(self.base), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
        self.out.mkdir(parents=True, exist_ok=True)
        self.executable = find_blender(opt.blender) if opt.task not in ("audio", "review") else None

    def blender(self, script, *args, scene=None):
        cmd = [self.executable, "-b", "--factory-startup", "--disable-autoexec"]
        if scene:
            cmd.append(scene.resolve(strict=True))
        call(*cmd, "--python-exit-code", "1", "-P", ROOT / script, "--", *args)

    def deps(self):
        import numpy, scipy, cv2, PIL

        print(
            "Python",
            platform.python_version(),
            "NumPy",
            numpy.__version__,
            "SciPy",
            scipy.__version__,
            "OpenCV",
            cv2.__version__,
            "Pillow",
            PIL.__version__,
        )
        if self.executable:
            version = subprocess.check_output(
                [self.executable, "--version"], text=True, errors="replace"
            ).splitlines()[0]
            print(version)
            if not version.startswith("Blender 5.2."):
                print("Recommended Blender version is 5.2 LTS")
        if self.opt.task in ("doctor", "clip", "full", "finish", "verify", "review"):
            for name in ("ffmpeg", "ffprobe"):
                if not shutil.which(name):
                    if self.opt.task == "doctor":
                        print(name, "missing; stills and stage are available")
                        continue
                    raise FileNotFoundError(f"Install {name} and add it to PATH")
                print(
                    subprocess.check_output([name, "-version"], text=True, errors="replace")
                    .splitlines()[0]
                    .split(" Copyright")[0]
                )
            if shutil.which("ffmpeg") and b"libx264 " not in subprocess.check_output(
                ["ffmpeg", "-hide_banner", "-encoders"]
            ):
                raise RuntimeError("Use an FFmpeg build with the libx264 encoder")

    def check(self):
        if not self.actor.is_file():
            if self.opt.profile == "demo":
                self.blender("sample/make_actor.py")
            else:
                raise FileNotFoundError(
                    "Put a compatible actor.blend in Local/. See docs/character.md."
                )
        self.blender("Source/compat.py", scene=self.actor)

    def prepare(self):
        if self.opt.profile == "local":
            self.check()
        py("sample/prepare.py", *(["--local"] if self.opt.profile == "local" else []))
        if self.opt.profile == "demo":
            self.blender("sample/make_actor.py")

    def solve(self, out, cloth_run=False):
        out.mkdir(exist_ok=True, parents=True)
        cmd = [
            "lookdev",
            "script",
            "scene",
            "mode",
            "H",
            "device",
            self.opt.device,
            "width",
            self.opt.width,
            "spp",
            self.opt.spp,
            "solve",
            "1-2670",
        ]
        if cloth_run:
            cmd += ["fabricdata", "trajTrial", "nobake"]
        else:
            if self.opt.cloth:
                if not (self.base / "Cloth" / "Trial" / "filtered.npz").is_file():
                    raise FileNotFoundError("Run cloth with the same --profile first")
                cmd += ["fabric", "Trial/filtered"]
            cmd += [
                "full",
                "audit",
                "auditname",
                out.relative_to(self.base).as_posix() + "/Blocking",
                "save",
                "saveas",
                out / "Stage.blend",
                "build",
            ]
        self.blender("Source/studio.py", *cmd, scene=self.actor)

    def cloth(self):
        self.solve(self.out, True)
        py("Cloth/cut.py", "trajTrial", "Trial")
        self.blender("Cloth/drift.py", "Trial")
        py("Cloth/finish.py", "Trial")

    def frames(self, out):
        opt = self.opt
        stage = out / "Stage.blend"
        config = out / "RenderSettings.json"
        facts = {
            "stage": file_sha(stage),
            "width": opt.width,
            "spp": opt.spp,
            "poses": file_sha(out / "Blocking.json"),
        }
        if opt.resume and (
            not config.is_file() or json.loads(config.read_text(encoding="utf8")) != facts
        ):
            raise ValueError(
                "Resume refused. Stage, Blocking.json or sample settings changed. Run render without --resume."
            )
        if opt.frames == "1-2670" and not opt.resume:
            config.write_text(json.dumps(facts, indent=2), encoding="utf8")
        elif not opt.resume and config.is_file():
            # A manual patch cannot silently invalidate a later resume.
            config.unlink()
        self.blender(
            "Source/render_saved.py",
            "--folder",
            out / "Actor",
            "--frames",
            opt.frames,
            "--width",
            opt.width,
            "--spp",
            opt.spp,
            "--device",
            opt.device,
            *(["--resume"] if opt.resume else []),
            scene=stage,
        )

    def audio(self, out):
        py("Source/foley.py", out / "Audio", out / "Blocking.json")
        py("Source/master.py", out / "Audio")

    def short(self):
        q = self.quick
        self.solve(q)
        self.frames(q)
        clip = self.opt.task == "clip"
        dst = q / ("Picture.mp4" if clip else "Composite")
        py(
            "Source/composite.py",
            "--poses",
            q / "Blocking.json",
            "--folder",
            q / "Actor",
            "--width",
            self.opt.width,
            "--frames",
            self.opt.frames,
            "--out",
            dst,
            "--speed",
            self.opt.speed,
            "--crf",
            self.opt.crf,
        )
        if clip:
            self.audio(q)
            seq = list(map(int, self.opt.frames.split("-")))
            lo, hi = seq[0], seq[-1]
            path = q / "Preview.mp4"
            call(
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-nostdin",
                "-i",
                dst,
                "-i",
                q / "Audio" / "PreviewMix.wav",
                "-af",
                f"atrim=start_sample={(lo - 1) * 1600}:end_sample={hi * 1600},asetpts=PTS-STARTPTS",
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-map_metadata",
                "-1",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                path,
            )
            print("CLIP", path.relative_to(ROOT))
        else:
            print("STILLS", dst.relative_to(ROOT))

    def finish(self):
        q = self.out
        self.audio(q)
        py(
            "Source/edit_layers.py",
            "--master",
            q / "Picture.mp4",
            "--crf",
            self.opt.crf,
            "--speed",
            self.opt.speed,
        )
        py("Source/package_film.py", q / "Picture.mp4", "Canvas.mp4")
        self.blender("Source/assemble.py", q, "Canvas.blend", scene=self.stage)
        py("tools/review.py", q)
        self.verify()

    def verify(self):
        py("tools/verify.py", self.out)
        self.blender("tools/check_blend.py", scene=self.out / "Canvas.blend")

    def run(self):
        task = self.opt.task
        self.deps()
        if task == "doctor":
            if self.opt.profile == "local":
                self.check()
            return
        if task == "standin":
            return self.blender("sample/make_actor.py")
        if task == "check":
            return self.check()
        if task == "contacts":
            if not self.stage.is_file():
                raise FileNotFoundError("Run stage or full with the same profile before contacts")
            return self.blender(
                "Source/intersect.py",
                self.out / "Contacts",
                "--frames",
                self.opt.frames,
                scene=self.stage,
            )
        if task == "study":
            if not self.stage.is_file():
                raise FileNotFoundError("Run stage or full with the demo profile before study")
            out = self.base / "Study" / "Canvas-Studio-Character.blend"
            return self.blender("tools/study.py", out, scene=self.stage)
        if (
            task in ("prepare", "demo", "clip", "light", "stage", "cloth", "full")
            and not self.opt.resume
        ):
            self.prepare()
        if task == "prepare":
            return
        if task in ("demo", "clip"):
            return self.short()
        if task == "review":
            return py("tools/review.py", self.out)
        if task == "light":
            q = self.base / "Lighting"
            self.solve(q)
            self.blender(
                "tools/passes.py", q, self.opt.frames, self.opt.device, scene=q / "Stage.blend"
            )
            return py("tools/comparison.py", q, self.opt.frames)
        if task == "cloth":
            return self.cloth()
        if task in ("stage", "full") and not self.opt.resume:
            self.solve(self.out)
        if task in ("render", "full"):
            self.frames(self.out)
        if task == "audio":
            return self.audio(self.out)
        if task in ("finish", "full"):
            return self.finish()
        if task == "verify":
            return self.verify()


if __name__ == "__main__":
    t = time.perf_counter()
    try:
        Pipeline(parse()).run()
        print("OK", round(time.perf_counter() - t, 2), "s", flush=True)
    except (
        FileNotFoundError,
        ValueError,
        ImportError,
        RuntimeError,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        sys.exit(1)
