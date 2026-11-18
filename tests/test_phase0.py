"""Tests for hardware selection, missing GPU utilities, and configuration."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

import main as app
from core.hardware import GIB, GPU, Hardware, detect_nvidia_gpus, recommend_model
from main import configured_model


class HardwareTests(unittest.TestCase):
    def test_recommends_for_target_and_low_memory(self):
        target = Hardware("Windows", "Ryzen", 16 * GIB, (GPU("RTX 3050", 6144),), "")
        self.assertEqual(recommend_model(target), "qwen2.5:3b")
        no_gpu = Hardware("Windows", "CPU", 16 * GIB, (), "")
        self.assertEqual(recommend_model(no_gpu), "qwen2.5:1.5b")
        low_ram = Hardware("Windows", "CPU", 4 * GIB, (GPU("GPU", 6144),), "")
        self.assertEqual(recommend_model(low_ram), "qwen2.5:0.5b")

    @patch("core.hardware.subprocess.run", side_effect=FileNotFoundError)
    def test_missing_gpu_utility_is_graceful(self, _run):
        gpus, status = detect_nvidia_gpus()
        self.assertEqual(gpus, ())
        self.assertIn("unavailable", status)

    @patch("core.hardware.subprocess.run")
    def test_partial_gpu_detection_keeps_usable_rows(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, 'GPU A, 6144\nGPU B, N/A\n', '')
        gpus, status = detect_nvidia_gpus()
        self.assertEqual(gpus, (GPU("GPU A", 6144),))
        self.assertIn("Partial", status)
        self.assertEqual(recommend_model(Hardware("Windows", "CPU", 16 * GIB, gpus, status)),
                         "qwen2.5:3b")

    @patch("core.hardware.subprocess.run")
    def test_multiple_gpus_are_not_pooled(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, 'GPU A, 2048\nGPU B, 2048\n', '')
        gpus, _ = detect_nvidia_gpus()
        hardware = Hardware("Windows", "CPU", 16 * GIB, gpus, "")
        self.assertEqual(len(gpus), 2)
        self.assertEqual(recommend_model(hardware), "qwen2.5:1.5b")

    @patch("core.hardware.subprocess.run")
    def test_bad_gpu_output_is_graceful(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, 'GPU, unknown\n', '')
        gpus, status = detect_nvidia_gpus()
        self.assertEqual(gpus, ())
        self.assertIn("unavailable", status)


class ConfigTests(unittest.TestCase):
    def test_duplicate_keys_are_rejected_at_each_level(self):
        documents = (
            "model:\n  name: qwen2.5:3b\n  name: qwen2.5:1.5b\n",
            "model:\n  name: qwen2.5:3b\nmodel:\n  name: qwen2.5:1.5b\n",
            'model: {<<: {name: "qwen2.5:3b"}, <<: {other: true}}',
            'model: {<<: {<<: {name: "qwen2.5:3b"}, <<: {other: true}}}',
        )
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.yaml"
            for document in documents:
                with self.subTest(document=document):
                    config.write_text(document, encoding="utf-8")
                    with self.assertRaisesRegex(yaml.YAMLError, "duplicate mapping key"):
                        configured_model(config)

    def test_malformed_scalar_is_reported_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.yaml"
            for scalar in ('!!int ""', '!!bool maybe', '!!timestamp invalid'):
                with self.subTest(scalar=scalar):
                    config.write_text('model: {name: ' + scalar + '}', encoding="utf-8")
                    with patch("main.configured_model", side_effect=lambda: configured_model(config)):
                        with patch("sys.argv", ["main.py", "--check"]):
                            with self.assertLogs("main", level="ERROR") as logs:
                                self.assertEqual(app.main(), 1)
                    self.assertIn("invalid YAML scalar", logs.output[0])

    def test_unsafe_yaml_tags_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.yaml"
            config.write_text("model: !!python/tuple [unsafe]\n", encoding="utf-8")
            with self.assertRaises(yaml.YAMLError):
                configured_model(config)

    def test_config_reads_name_and_rejects_empty_name(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.yaml"
            config.write_text("model:\n  name: qwen2.5:3b\n", encoding="utf-8")
            self.assertEqual(configured_model(config), "qwen2.5:3b")
            config.write_text("model:\n  name: ''\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                configured_model(config)
