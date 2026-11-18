"""TARA Phase 0 hardware check."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

import yaml

from core.hardware import GIB, detect_hardware, recommend_model

LOGGER = logging.getLogger(__name__)
CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


class UniqueKeyLoader(yaml.SafeLoader):
    """Load safe YAML values while rejecting ambiguous mapping keys."""

    def flatten_mapping(self, node: yaml.MappingNode) -> None:
        """Check merge keys before PyYAML removes them, including nested merges."""
        if sum(key.tag == "tag:yaml.org,2002:merge" for key, _ in node.value) > 1:
            raise yaml.constructor.ConstructorError(
                "while reading configuration", node.start_mark,
                "duplicate mapping key: <<", node.start_mark,
            )
        super().flatten_mapping(node)

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        """Reject duplicate keys in every mapping, including nested settings."""
        self.flatten_mapping(node)
        keys = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            try:
                if key in keys:
                    raise yaml.constructor.ConstructorError(
                        "while reading configuration", node.start_mark,
                        f"duplicate mapping key: {key!r}", key_node.start_mark,
                    )
                keys.add(key)
            except TypeError as exc:
                raise yaml.constructor.ConstructorError(
                    "while reading configuration", node.start_mark,
                    "mapping key must be hashable", key_node.start_mark,
                ) from exc
        return super().construct_mapping(node, deep=deep)


def configured_model(path: Path = CONFIG_PATH) -> str:
    """Read and validate the configured Ollama model name."""
    with path.open(encoding="utf-8") as config_file:
        try:
            config = yaml.load(config_file, Loader=UniqueKeyLoader)
        except (IndexError, ValueError, TypeError, OverflowError, KeyError, AttributeError) as exc:
            raise ValueError("invalid YAML scalar in configuration") from exc
    if not isinstance(config, dict) or not isinstance(config.get("model"), dict):
        raise ValueError("config.yaml must contain a model mapping with a name")
    model = config["model"].get("name")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model.name in config.yaml must be a nonempty string")
    return model.strip()


def main() -> int:
    """Print detected hardware and the configured and suggested models."""
    parser = argparse.ArgumentParser(description="TARA setup and hardware check")
    parser.add_argument("--check", action="store_true", help="print hardware and model information")
    args = parser.parse_args()
    if not args.check:
        parser.print_help()
        return 0
    try:
        model = configured_model()
        hardware = detect_hardware()
    except (OSError, ValueError, yaml.YAMLError) as exc:
        LOGGER.error("Hardware check failed: %s", exc)
        return 1

    print(f"System: {hardware.system}")
    print(f"CPU: {hardware.cpu}")
    print(f"RAM: {hardware.ram_bytes / GIB:.1f} GiB total")
    if hardware.gpus:
        print(f"GPU status: {hardware.gpu_status}")
        for gpu in hardware.gpus:
            print(f"NVIDIA GPU: {gpu.name} ({gpu.memory_mib / 1024:.1f} GiB total VRAM)")
    else:
        print(f"GPU: {hardware.gpu_status}")
    print(f"Recommended starting model: {recommend_model(hardware)}")
    print(f"Configured model: {model}")
    print("Recommendation is an estimate; available memory and context size affect fit.")
    print("See README.md for the Ollama download and test prompt.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
