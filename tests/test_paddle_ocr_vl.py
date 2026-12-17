import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "paddle_ocr_vl.py"
spec = importlib.util.spec_from_file_location("paddle_ocr_vl", SCRIPT)
assert spec is not None and spec.loader is not None
paddle_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(paddle_script)


class PaddleScriptTests(unittest.TestCase):
    def test_find_images_filters_ground_truth_and_rejects_duplicate_stems(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            images = root / "images"
            truth = root / "groundtruth"
            images.mkdir()
            truth.mkdir()
            (images / "a.jpg").touch()
            (images / "b.png").touch()
            (truth / "a.txt").touch()
            self.assertEqual(paddle_script.find_images(images, truth), [images / "a.jpg"])
            (images / "a.png").touch()
            with self.assertRaisesRegex(ValueError, "same output name"):
                paddle_script.find_images(images, truth)

    def test_models_write_expected_output_and_skip_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            images = root / "images"
            images.mkdir()
            (images / "page.jpg").touch()
            (images / "page2.png").touch()
            calls = []

            class FakeV5:
                def __init__(self, **kwargs):
                    calls.append(("v5", kwargs))

                def predict(self, image):
                    calls.append(("predict", image))
                    return [{"rec_texts": ["first", "second"]}]

            class FakeVL:
                def __init__(self, **kwargs):
                    calls.append(("vl", kwargs))

                def predict(self, image):
                    calls.append(("predict", image))
                    return [types.SimpleNamespace(markdown={"markdown_texts": "# title\n"})]

            fake_paddleocr = types.SimpleNamespace(PaddleOCR=FakeV5, PaddleOCRVL=FakeVL)
            with patch.dict(sys.modules, {"paddleocr": fake_paddleocr}):
                for model, directory, extension, expected in (
                    ("v5", "PaddleOCRv5", "txt", "first\nsecond\n"),
                    ("vl-1.6", "PaddleOCR-VL-1.6", "md", "# title\n"),
                ):
                    argv = [
                        str(SCRIPT), "--model", model, "--images", str(images),
                        "--output-dir", str(root / "output"),
                    ]
                    with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                        paddle_script.main()
                        self.assertEqual(
                            (root / "output" / directory / f"page.{extension}").read_text(),
                            expected,
                        )
                        self.assertEqual(
                            (root / "output" / directory / f"page2.{extension}").read_text(),
                            expected,
                        )
                        call_count = len(calls)
                        paddle_script.main()
                        self.assertEqual(len(calls), call_count)
                        with patch.object(sys, "argv", argv + ["--overwrite"]):
                            paddle_script.main()
                        self.assertEqual(len(calls), call_count + 3)

            vl_options = next(options for name, options in calls if name == "vl")
            self.assertEqual(vl_options["pipeline_version"], "v1.6")


if __name__ == "__main__":
    unittest.main()
