"""Accelerator catalogue for the Chapter 5C calculators.

Memory and bandwidth figures are copied from Google Cloud documentation and
dated. They are vendor specifications, not measurements. Usable memory is lower
than physical memory (runtime reservations, CUDA context, framework buffers);
the calculators apply an explicit utilisation fraction rather than pretending to
know the exact overhead.

Sources (read 1 December 2026):
  GPUs: https://docs.cloud.google.com/compute/docs/gpus  (GPU memory and bandwidth table)
  TPU v6e: https://docs.cloud.google.com/tpu/docs/v6e  (32 GB HBM, 31.25 GiB usable, 1638 GBps)
  TPU7x: https://docs.cloud.google.com/tpu/docs/tpu7x  (192 GiB HBM, about 7.37 TB/s)
  London availability: https://docs.cloud.google.com/compute/docs/gpus/gpu-regions-zones
  and https://docs.cloud.google.com/tpu/docs/regions-zones
"""
from __future__ import annotations

from dataclasses import dataclass

GB = 1e9
GIB = 2**30


@dataclass(frozen=True)
class Accelerator:
    key: str
    label: str
    memory_bytes: float
    bandwidth_bytes_per_s: float
    london_zones: tuple[str, ...]  # europe-west2 zones listed in the dated docs
    note: str = ""


CATALOGUE: dict[str, Accelerator] = {
    a.key: a
    for a in [
        Accelerator("l4", "G2 (NVIDIA L4)", 24 * GB, 300 * GB, ("europe-west2-a", "europe-west2-b")),
        Accelerator("rtx-pro-6000", "G4 (NVIDIA RTX PRO 6000)", 96 * GB, 1597 * GB, ("europe-west2-b", "europe-west2-c")),
        Accelerator("h100", "A3 (NVIDIA H100 80GB)", 80 * GB, 3350 * GB, ()),
        Accelerator("h200", "A3 Ultra (NVIDIA H200)", 141 * GB, 4800 * GB, ()),
        Accelerator("b200", "A4 (NVIDIA B200)", 180 * GB, 8000 * GB, ()),
        Accelerator("tpu-v6e", "TPU v6e (Trillium), per chip", 32 * GB, 1638 * GB, (),
                    "Docs: 31.25 GiB usable of 32 GiB physical."),
        Accelerator("tpu7x", "TPU7x (Ironwood), per chip", 192 * GIB, 7370 * GB, (),
                    "Docs: bandwidth 'approximately 7.37 TB/s'. Pricing page lists London; regions page does not."),
    ]
}
