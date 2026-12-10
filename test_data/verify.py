"""Юнит-тесты: python test_data/verify.py (или python -m unittest test_data.verify)."""

import io
import os
import sys
import threading
import time
import unittest

import numpy as np
import requests
import uvicorn

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from app import app  # noqa: E402
from config import DEFAULT_FS, HIGH_CUTOFF_HZ  # noqa: E402
from generate_signal import PR_TRUE_MS, generate  # noqa: E402
from signal_processor import (  # noqa: E402
    _validate,
    detect_events,
    extract_features,
    filter_signal,
    process_biosignal,
)

TOLERANCE_SAMPLES = int(round(0.02 * DEFAULT_FS))  # 20 мс


class TestProcessing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signal, cls.true_r, cls.true_p = generate()
        cls.filtered = filter_signal(cls.signal, DEFAULT_FS)
        cls.events = detect_events(cls.filtered, DEFAULT_FS)

    def test_nyquist(self):
        self.assertGreater(DEFAULT_FS, 2 * HIGH_CUTOFF_HZ)

    def test_filter_removes_baseline(self):
        self.assertEqual(self.filtered.shape, self.signal.shape)
        self.assertLess(abs(np.mean(self.filtered)), abs(np.mean(self.signal)) + 0.05)
        self.assertLess(np.std(self.filtered[:200]), 0.5)

    def test_r_detection_accuracy(self):
        found = np.array([e["r_index"] for e in self.events])
        self.assertEqual(len(found), len(self.true_r))
        for tr in self.true_r:
            self.assertLessEqual(np.min(np.abs(found - tr)), TOLERANCE_SAMPLES)

    def test_p_detection_accuracy(self):
        found = np.array([e["p_index"] for e in self.events if e["p_index"] is not None])
        self.assertEqual(len(found), len(self.true_p))
        for tp in self.true_p:
            self.assertLessEqual(np.min(np.abs(found - tp)), TOLERANCE_SAMPLES)

    def test_features(self):
        f = extract_features(self.filtered, self.events, DEFAULT_FS)
        self.assertAlmostEqual(f["mean_pr_interval_ms"], PR_TRUE_MS, delta=20.0)
        self.assertAlmostEqual(f["pr_amplitude_ratio"], 0.15 / 1.2, delta=0.06)
        for key in ("mean_amplitude", "std_amplitude", "mean_pr_interval_ms", "pr_amplitude_ratio"):
            self.assertIs(type(f[key]), float)
        self.assertIs(type(f["r_peaks_count"]), int)

    def test_process_biosignal_types(self):
        res = process_biosignal(self.signal.tolist())
        self.assertEqual(
            set(res), {"raw_signal", "filtered_signal", "detected_events", "calculated_features"}
        )
        self.assertIsInstance(res["raw_signal"], list)
        self.assertIs(type(res["detected_events"][0]["r_index"]), int)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            _validate(np.zeros((10, 2)), DEFAULT_FS)
        with self.assertRaises(ValueError):
            _validate([], DEFAULT_FS)
        bad = np.zeros(500)
        bad[10] = np.nan
        with self.assertRaises(ValueError):
            _validate(bad, DEFAULT_FS)
        bad[10] = np.inf
        with self.assertRaises(ValueError):
            _validate(bad, DEFAULT_FS)
        with self.assertRaises(ValueError):
            _validate(np.full(500, 1e7), DEFAULT_FS)
        with self.assertRaises(ValueError):
            _validate(np.zeros(500), 250.0)  # fs <= 2 * 150
        with self.assertRaises(ValueError):
            _validate(np.zeros(500), -1.0)


class TestHttp(unittest.TestCase):
    PORT = 8765

    @classmethod
    def setUpClass(cls):
        config = uvicorn.Config(app, host="127.0.0.1", port=cls.PORT, log_level="error")
        cls.server = uvicorn.Server(config)
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.PORT}/analyze"
        for _ in range(100):
            if cls.server.started:
                break
            time.sleep(0.1)
        signal, _, _ = generate()
        cls.body = "\n".join(f"{v:.6f}" for v in signal).encode("utf-8-sig")

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=5)

    def post(self, content, name="signal.txt", **params):
        return requests.post(
            self.url, params=params, files={"file": (name, io.BytesIO(content))}, timeout=60
        )

    def test_success(self):
        r = self.post(self.body, fs=DEFAULT_FS)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["fs"], DEFAULT_FS)
        self.assertIn("mean_pr_interval_ms", data["calculated_features"])

    def test_wrong_extension(self):
        self.assertEqual(self.post(self.body, name="signal.exe").status_code, 400)

    def test_empty_file(self):
        self.assertEqual(self.post(b"").status_code, 400)

    def test_nan_and_inf(self):
        self.assertEqual(self.post(b"1\nnan\n2\n").status_code, 400)
        self.assertEqual(self.post(b"1\ninf\n2\n").status_code, 400)

    def test_nyquist_violation(self):
        self.assertEqual(self.post(self.body, fs=250).status_code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
