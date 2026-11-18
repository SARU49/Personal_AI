"""Detect local hardware and suggest a modest Ollama model.

GPU detection uses NVIDIA's cross-platform command line utility. No model is
loaded and the recommendation is only a starting point, not a fit guarantee.
"""

from __future__ import annotations

import csv
import logging
import platform
import subprocess
from dataclasses import dataclass

import psutil

LOGGER = logging.getLogger(__name__)
GIB = 1024 ** 3


@dataclass(frozen=True)
class GPU:
    """An NVIDIA GPU and its total memory in MiB."""

    name: str
    memory_mib: int


@dataclass(frozen=True)
class Hardware:
    """Hardware information available without elevated privileges."""

    system: str
    cpu: str
    ram_bytes: int
    gpus: tuple[GPU, ...]
    gpu_status: str


def detect_nvidia_gpus() -> tuple[tuple[GPU, ...], str]:
    """Query NVIDIA GPUs, reporting unavailable drivers or tools gracefully."""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        gpus = []
        unavailable = False
        for row in csv.reader(result.stdout.splitlines(), skipinitialspace=True):
            try:
                if len(row) != 2:
                    raise ValueError("unexpected GPU information")
                memory_mib = int(row[1].strip())
                if not row[0].strip() or memory_mib <= 0:
                    raise ValueError("invalid GPU information")
            except ValueError:
                unavailable = True
                continue
            gpus.append(GPU(row[0].strip(), memory_mib))
        if unavailable:
            return tuple(gpus), "Partial NVIDIA detection; some GPU information is unavailable."
        if not gpus:
            return (), "No NVIDIA GPUs reported by nvidia-smi."
        return tuple(gpus), "NVIDIA GPU information detected."
    except FileNotFoundError:
        return (), "nvidia-smi unavailable; NVIDIA GPU information could not be detected."
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        LOGGER.debug("NVIDIA GPU detection failed: %s", exc)
        return (), "NVIDIA GPU information unavailable; check your driver and nvidia-smi."


def detect_hardware() -> Hardware:
    """Collect CPU, RAM and optional NVIDIA GPU information."""
    gpus, gpu_status = detect_nvidia_gpus()
    return Hardware(
        system=platform.platform(),
        cpu=platform.processor() or platform.machine() or "Unknown",
        ram_bytes=psutil.virtual_memory().total,
        gpus=gpus,
        gpu_status=gpu_status,
    )


def recommend_model(hardware: Hardware) -> str:
    """Choose a conservative starting model based on total RAM and VRAM.

    VRAM is not pooled across GPUs; leave headroom for other GPU workloads.
    CPU inference can be slow, and available memory varies with running apps.
    """
    max_vram = max((gpu.memory_mib for gpu in hardware.gpus), default=0)
    if hardware.ram_bytes >= 8 * GIB and max_vram >= 4 * 1024:
        return "qwen2.5:3b"
    if hardware.ram_bytes >= 8 * GIB:
        return "qwen2.5:1.5b"
    return "qwen2.5:0.5b"
