"""Генератор воспроизводимого синтетического ЭКГ-сигнала."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DEFAULT_FS  # noqa: E402

SEED = 42
DURATION_S = 30.0
HEART_RATE_BPM = 70.0
PR_TRUE_MS = 160.0  # расстояние от вершины P до вершины R

# (смещение относительно R, с; амплитуда, мВ; sigma, с)
WAVES = {
    "P": (-PR_TRUE_MS / 1000.0, 0.15, 0.022),
    "Q": (-0.025, -0.12, 0.010),
    "R": (0.0, 1.20, 0.011),
    "S": (0.027, -0.25, 0.012),
    "T": (0.250, 0.30, 0.045),
}


def generate(fs: float = DEFAULT_FS, seed: int = SEED, duration: float = DURATION_S):
    """Возвращает (сигнал, истинные индексы R, истинные индексы P)."""
    rng = np.random.default_rng(seed)
    n = int(duration * fs)
    t = np.arange(n) / fs
    signal = np.zeros(n)

    mean_rr = 60.0 / HEART_RATE_BPM
    r_times = []
    current = 0.6
    while current < duration - 0.6:
        r_times.append(current)
        current += mean_rr + rng.normal(0.0, 0.02)

    for rt in r_times:
        for offset, amp, sigma in WAVES.values():
            signal += amp * np.exp(-((t - (rt + offset)) ** 2) / (2 * sigma ** 2))

    # характерные шумы: дрейф изолинии, сетевая наводка 50 Гц, белый шум
    baseline = 0.4 * np.sin(2 * np.pi * 0.2 * t) + 0.15 * np.sin(2 * np.pi * 0.05 * t + 1.0)
    powerline = 0.02 * np.sin(2 * np.pi * 50.0 * t)
    white = rng.normal(0.0, 0.01, n)
    signal = signal + baseline + powerline + white

    r_idx = [int(round(rt * fs)) for rt in r_times]
    p_idx = [int(round((rt - PR_TRUE_MS / 1000.0) * fs)) for rt in r_times]
    return signal, r_idx, p_idx


def main():
    signal, _, _ = generate()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw_signal.txt")
    with open(out, "w", encoding="utf-8") as f:
        for v in signal:
            f.write(f"{v:.6f}\n")
    print(f"Сохранено {signal.size} отсчётов в {out}")


if __name__ == "__main__":
    main()
