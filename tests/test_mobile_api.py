import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.mobile.server import create_app
from lego_scanner.inference.predictor import crop_brick
from lego_scanner.preprocessing.boxes import Box, suggest_box_image


def _make_brick_image(width: int = 800, height: int = 600) -> Image.Image:
    img = Image.new("RGB", (width, height), (245, 245, 245))
    draw = ImageDraw.Draw(img)
    draw.rectangle([280, 210, 520, 390], fill=(200, 30, 30))
    return img


def _jpeg_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


class _DummyTensor:
    def __init__(self, values: list[float]):
        self._values = values

    def tolist(self) -> list[float]:
        return list(self._values)


class _DummyYOLO:
    def predict(self, image, imgsz: int = 224, verbose: bool = False):
        probs = SimpleNamespace(data=_DummyTensor([0.05, 0.87, 0.08]))
        names = {0: "3001", 1: "3003", 2: "3020"}
        return [SimpleNamespace(probs=probs, names=names)]


class MobileApiTests(unittest.TestCase):
    def test_suggest_box_image_does_not_mutate_input(self) -> None:
        img = _make_brick_image(800, 600)
        box = suggest_box_image(img)
        self.assertIsNotNone(box)
        self.assertEqual(img.size, (800, 600))
        assert box is not None
        self.assertLess(box.x_min, box.x_max)
        self.assertLess(box.y_min, box.y_max)
        self.assertGreaterEqual(box.x_min, 0.0)
        self.assertLessEqual(box.x_max, 1.0)

    def test_crop_brick_returns_224_rgb(self) -> None:
        img = _make_brick_image(800, 600)
        cropped = crop_brick(img, Box(0.35, 0.35, 0.65, 0.65), size=224)
        self.assertEqual(cropped.size, (224, 224))
        self.assertEqual(cropped.mode, "RGB")

    def test_static_and_meta_endpoints(self) -> None:
        with patch("app.mobile.server.discover_models", return_value=[]):
            client = TestClient(create_app())
            res_root = client.get("/")
            self.assertEqual(res_root.status_code, 200)
            self.assertIn("Lego-Scanner", res_root.text)

            res_manifest = client.get("/manifest.json")
            self.assertEqual(res_manifest.status_code, 200)
            self.assertEqual(res_manifest.json()["short_name"], "Lego-Scanner")

            res_health = client.get("/api/health")
            self.assertEqual(res_health.status_code, 200)
            self.assertEqual(res_health.json(), {"status": "ok", "models_found": 0})

            res_models = client.get("/api/models")
            self.assertEqual(res_models.status_code, 200)
            data = res_models.json()
            self.assertEqual(data["models"], [])
            self.assertIsNone(data["default"])
            self.assertTrue(data["hint"])

    def test_predict_no_model_and_invalid_image(self) -> None:
        img_bytes = _jpeg_bytes(_make_brick_image())
        with patch("app.mobile.server.discover_models", return_value=[]):
            client = TestClient(create_app())
            res = client.post(
                "/api/predict",
                files={"file": ("brick.jpg", img_bytes, "image/jpeg")},
            )
            self.assertEqual(res.status_code, 503)
            self.assertIn("Kein trainiertes Modell", res.json()["detail"])

        with tempfile.TemporaryDirectory() as tmpdir:
            dummy_pt = Path(tmpdir) / "last.pt"
            dummy_pt.write_bytes(b"dummy")
            with patch("app.mobile.server.discover_models", return_value=[dummy_pt]):
                client = TestClient(create_app(dummy_pt))
                res = client.post(
                    "/api/predict",
                    files={"file": ("not_an_image.txt", b"hello world", "text/plain")},
                )
                self.assertEqual(res.status_code, 400)

    def test_predict_with_mocked_yolo_model(self) -> None:
        img_bytes = _jpeg_bytes(_make_brick_image())
        with tempfile.TemporaryDirectory() as tmpdir:
            dummy_pt = Path(tmpdir) / "last.pt"
            dummy_pt.write_bytes(b"dummy")
            with (
                patch("app.mobile.server.discover_models", return_value=[dummy_pt]),
                patch("lego_scanner.inference.predictor.load_classifier", return_value=_DummyYOLO()),
                patch("lego_scanner.inference.predictor.lookup_part_names", return_value={"3003": "Brick 2 x 2"}),
            ):
                client = TestClient(create_app(dummy_pt))
                res = client.post(
                    "/api/predict",
                    files={"file": ("brick.jpg", img_bytes, "image/jpeg")},
                    data={"auto_crop": "true", "top_k": "5"},
                )
                self.assertEqual(res.status_code, 200)
                body = res.json()
                self.assertEqual(body["top1"]["part_num"], "3003")
                self.assertEqual(body["top1"]["part_name"], "Brick 2 x 2")
                self.assertAlmostEqual(body["top1"]["confidence"], 0.87, places=4)
                self.assertEqual(len(body["predictions"]), 3)
                self.assertTrue(body["cropped"])
                self.assertIsNotNone(body["box"])
                self.assertTrue(body["crop_preview"].startswith("data:image/jpeg;base64,"))
                self.assertGreaterEqual(body["inference_ms"], 0.0)


if __name__ == "__main__":
    unittest.main()
