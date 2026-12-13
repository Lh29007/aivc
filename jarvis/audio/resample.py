"""Rééchantillonnage linéaire (Piper sort à 22 050 Hz, Whisper attend 16 000 Hz)."""

from __future__ import annotations

import numpy as np


def resample(samples: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    if src_rate == dst_rate or samples.size == 0:
        return samples.astype(np.float32)
    duration = samples.size / src_rate
    target_len = int(round(duration * dst_rate))
    src_times = np.linspace(0.0, duration, num=samples.size, endpoint=False)
    dst_times = np.linspace(0.0, duration, num=target_len, endpoint=False)
    return np.interp(dst_times, src_times, samples).astype(np.float32)
