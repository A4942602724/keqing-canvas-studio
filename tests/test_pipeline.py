# SPDX-License-Identifier: GPL-3.0-or-later
"""Does not use a real desktop, a GPU, a model file or any private inputs."""

from pathlib import Path
from collections import Counter
import importlib
import json
import os
import sys
import tempfile
import unittest
import math
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "sample"), str(ROOT / "Source")]


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.previous = os.environ.get("CANVAS_BUILD")
        os.environ["CANVAS_BUILD"] = cls.dir.name
        import prepare

        cls.prep = prepare
        cls.prep.prepare("demo")
        cls.d = importlib.import_module("director")
        cls.c = importlib.import_module("composite")
        cls.a = Path(cls.dir.name) / "Assets"
        cls.data = json.loads((ROOT / "sample" / "strokes.json").read_text(encoding="utf8"))

    @classmethod
    def tearDownClass(cls):
        if cls.previous is None:
            os.environ.pop("CANVAS_BUILD", None)
        else:
            os.environ["CANVAS_BUILD"] = cls.previous
        cls.dir.cleanup()

    def test_time_mapping(self):
        d = self.d
        self.assertEqual(d.END, 2670)
        self.assertEqual(
            (d.frame_at(351), d.frame_at(428), d.frame_at(952), d.frame_at(2520)), (382, 488, 1012, 2580)
        )
        prev = 0
        for i in range(1, 2671):
            b = d.beat_at(i)
            self.assertGreater(b, prev)
            self.assertAlmostEqual(d.frame_at(b), i, places=8)
            prev = b

    def test_non_overshooting_controls(self):
        d = self.d
        t = d.Track([(0, 0), (5, 1), (8, 1), (18, -1), (30, 0)])
        for x0, x1 in ((0, 5), (5, 8), (8, 18), (18, 30)):
            a, b = sorted((t.v(x0), t.v(x1)))
            for x in np.linspace(x0, x1, 51):
                self.assertTrue(a - 1e-9 <= t.v(x) <= b + 1e-9)
        self.assertEqual(t.v(0), t.v(-5))
        self.assertEqual(t.v(50), t.v(30))

    def test_stroke_allowlist_and_layout(self):
        d = self.d
        self.assertEqual(
            Counter(k[0] for k, _, _ in self.data), {"V": 22, "B": 12, "Y": 2, "G": 1, "R": 4}
        )
        self.assertEqual(len(d.points), 804)
        self.assertEqual(len(d.timing), 41)
        self.assertEqual(d.timing["V1"][0], 952)
        self.assertEqual(d.timing["R4"][1], 2278)
        for name, beat, xy in self.data:
            self.assertRegex(name, r"^[VBYGR][1-9][0-9]?$")
            self.assertIs(type(beat), int)
            for i, point in enumerate(xy):
                self.assertEqual(len(point), 2)
                self.assertTrue(all(type(v) in (int, float) and math.isfinite(v) for v in point))
                b = beat + i
                self.assertEqual(d.colorat(b), name[0])
                self.assertEqual(d.points[b][0], name)
                x, y = d.art(b)
                self.assertTrue(370 <= x < 2009 and 162 <= y < 1237, (b, x, y))
                if name[0] != "V":
                    px, py, kind, _, down = d.cursor(b, {})
                    self.assertEqual((x, y, "pen", 1), (px, py, kind, down))

    def test_malformed_strokes_rejected(self):
        path = Path(self.dir.name) / "bad.json"
        for bad in [
            [["V1", 2, [[300, 100]] * 4]],
            [["V1", 1, [[500, 150]] * 3], ["V1", 9, [[510, 170]] * 4]],
            [["notes", 1, [[500, 150]] * 3]],
            [["V1", 12, [[500, 150]] * 4], ["B1", 13, [[500, 150]] * 3]],
        ]:
            path.write_text(json.dumps(bad), encoding="utf8")
            with self.assertRaises(ValueError):
                self.prep.strokes(path, Path(self.dir.name))

    def test_target_alignment(self):
        d = self.d
        self.assertEqual(d.window(164), (0, 0, 2560, 1440, 48))
        self.assertEqual(d.window(185), (44, 483, 1488, 837, 48))
        x, y, w, _, h = d.window(d.beat_at(382))
        self.assertEqual((x + w - 168, y + h / 2), d.buttons["min"])
        self.assertLess(math.dist(d.pointer_track(351), d.buttons["min"]), 1)
        self.assertLess(math.dist(d.hue("V"), d.buttons["wheel"]), 0.5)
        self.assertEqual(d.barline, 1368)
        hand = {"arms": {"-1": {"P": [1333, 693]}}}
        self.assertEqual(d.cursor(2520, hand)[:3], (1333, 693, "hand"))
        for f in range(1, 2671):
            x, y, kind, scale, _ = d.cursor(d.beat_at(f), hand)
            self.assertTrue(0 <= x < 2560 and 0 <= y < 1440 and scale >= 0 and scale < 2)

    def test_stroke_reveal(self):
        c = self.c
        self.assertEqual(c.plate("StrokeTimes").dtype, np.uint16)
        self.assertEqual(c.plate("Canvas").shape, (883, 1248, 3))
        self.assertFalse(c.paper(951)[-1])
        self.assertGreater(c.paper(952)[-1], 0)
        self.assertTrue(np.all(c.mark(0) == 255))
        self.assertTrue(np.array_equal(c.mark(c.paper(2278)[-1]), c.plate("Canvas")))
        self.assertTrue(np.array_equal(c.mark(c.paper(2278)[-1]), c.mark(c.paper(2600)[-1])))
        self.assertGreater(len(c.overlap["first"]), 0)

    def test_background_and_foreground(self):
        c = self.c
        for f in (
            1,
            54,
            68,
            164,
            190,
            228,
            318,
            382,
            387,
            393,
            399,
            488,
            528,
            561,
            610,
            616,
            730,
            844,
            885,
            1012,
            1399,
            2319,
            2580,
            2654,
        ):
            raw = c.background(c.beat_at(f))
            self.assertEqual(raw.shape, (1440, 2560, 3))
            self.assertEqual(raw.dtype, np.uint8)
        item = np.full((720, 1280, 4), 255, np.uint8)
        mask = c.body(318, {}, item.copy(), 0.5)
        self.assertTrue((mask[:684, :, 3] == 255).all())
        self.assertTrue((mask[684:, :, 3] == 0).all())
        place = {"arms": {"-1": {"P": (810, 1337)}}}
        mask = c.body(635, place, item, 0.5)
        self.assertEqual(mask[700, 405, 3], 255)
        self.assertEqual(mask[700, 600, 3], 0)
        with Image.open(self.a / "Hand.png") as im:
            self.assertEqual(im.mode, "RGBA")

    def test_asset_schema(self):
        import inputs

        self.assertEqual({p.name for p in self.a.iterdir()}, inputs.ASSETS)
        for n in sorted(inputs.ASSETS):
            inputs.verify(self.a / n, self.a / n)
        for n in sorted(inputs.FIELDS):
            f = self.a.parent / "Fields" / n
            inputs.verify(f, f)

    def test_private_overrides_are_isolated(self):
        import inputs

        scratch = Path(self.dir.name) / "example"
        local = scratch / "Local"
        (local / "Assets").mkdir(parents=True)
        work = scratch / "Build" / "local"
        with self.assertRaises(ValueError):
            inputs.apply(local, scratch / "Build" / "demo")
        (local / "Assets" / "Ink.json").write_text("{}", encoding="utf8")
        with self.assertRaises(ValueError):
            inputs.apply(local, work)
        with self.assertRaises(ValueError):
            inputs.verify(self.a / "Hand.png", self.a / "Arrow.png")

    def test_no_external_assets(self):
        self.assertFalse((self.a / "Reaction05.wav").exists())
        self.assertFalse((self.a / "actor.blend").exists())
        for name in ("FaceDir", "HairBrush", "EyeCrystal", "Makeup"):
            with Image.open(self.a.parent / "Fields" / (name + ".png")) as im:
                self.assertEqual((im.size, im.mode), ((768, 768), "RGB"))
        for file in self.a.glob("*.png"):
            with Image.open(file) as im:
                self.assertFalse(im.getexif(), file.name)
                self.assertNotIn("File", im.info)


if __name__ == "__main__":
    unittest.main()
