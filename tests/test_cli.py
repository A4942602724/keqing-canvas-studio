# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the documented commands without invoking Blender or opening private material."""

from contextlib import redirect_stderr
import importlib.util
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "canvas_cli", Path(__file__).resolve().parents[1] / "run.py"
)
cli = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cli)


def parse(*opts):
    with patch.object(sys, "argv", ["run.py", *opts]):
        return cli.parse()


class Commands(unittest.TestCase):
    def test_still_and_movie_defaults(self):
        a = parse("demo")
        self.assertEqual((a.profile, a.width, a.spp), ("demo", 1280, 6))
        self.assertEqual(len(a.frames.split(",")), 12)
        self.assertEqual(parse("clip").frames, "307-442")
        self.assertEqual(parse("light").frames, "695")
        m = parse("full", "--cloth")
        self.assertEqual((m.frames, m.width, m.spp, m.cloth), ("1-2670", 2560, 12, True))

    def test_contacts_choose_frames(self):
        c = parse("contacts", "--profile", "local", "--frames", "126-128,2580")
        self.assertEqual((c.frames, c.profile), ("126-128,2580", "local"))
        self.assertEqual(parse("contacts").frames, "1-2670")

    def test_unsupported_combinations_stop_before_loading(self):
        for bad in (
            "study --profile local",
            "standin --profile local",
            "demo --frames 0",
            "contacts --frames 2654-2671",
            "demo --frames 400-382",
            "clip --frames 318,402",
            "light --frames 10-20",
            "full --width 1280",
            "full --cloth --resume",
            "stage --resume",
            "demo --spp 0",
        ):
            with (
                self.subTest(bad=bad),
                redirect_stderr(StringIO()),
                self.assertRaises(SystemExit) as err,
            ):
                parse(*bad.split())
            self.assertEqual(err.exception.code, 2)

    def test_study_and_contacts_target_only_their_stage(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cli, "ROOT", Path(tmp)),
            patch.dict(cli.os.environ),
            patch.object(cli, "find_blender", return_value=Path("blender")),
            patch.object(cli.Pipeline, "deps"),
            patch.object(cli.Pipeline, "blender") as launch,
        ):
            for mode in ("demo", "local"):
                job = cli.Pipeline(parse("contacts", "--profile", mode, "--frames", "561,2580"))
                with self.assertRaises(FileNotFoundError):
                    job.run()
                job.stage.touch()
                job.run()
                render = Path(tmp) / "Build" / mode / "Render"
                launch.assert_called_with(
                    "Source/intersect.py",
                    render / "Contacts",
                    "--frames",
                    "561,2580",
                    scene=render / "Stage.blend",
                )
            job = cli.Pipeline(parse("study"))
            job.run()
            launch.assert_called_with(
                "tools/study.py",
                Path(tmp) / "Build/demo/Study/Canvas-Studio-Character.blend",
                scene=Path(tmp) / "Build/demo/Render/Stage.blend",
            )

    def test_resume_refuses_stale_data(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cli, "ROOT", Path(tmp)),
            patch.dict(cli.os.environ),
            patch.object(cli, "find_blender", return_value=Path("blender")),
            patch.object(cli.Pipeline, "blender") as launch,
        ):
            job = cli.Pipeline(parse("render"))
            job.stage.write_bytes(b"stage one")
            poses = job.out / "Blocking.json"
            poses.write_bytes(b"[]")
            job.frames(job.out)
            metadata = job.out / "RenderSettings.json"
            self.assertEqual(json.loads(metadata.read_text("utf8"))["spp"], 12)
            job.opt = parse("render", "--resume", "--frames", "402-403")
            job.frames(job.out)
            self.assertIn("--resume", launch.call_args.args)
            for changed in ("spp", "poses", "stage"):
                with self.subTest(changed=changed):
                    job.opt.spp = 13 if changed == "spp" else 12
                    poses.write_bytes(b"[1]" if changed == "poses" else b"[]")
                    job.stage.write_bytes(b"stage two" if changed == "stage" else b"stage one")
                    with self.assertRaisesRegex(ValueError, "Resume refused"):
                        job.frames(job.out)
            self.assertEqual(launch.call_count, 2)


if __name__ == "__main__":
    unittest.main()
