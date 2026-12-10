"""Клиент: отправляет raw_signal.txt на сервер и строит график."""

import argparse
import json
import os
import sys

import matplotlib
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from config import DEFAULT_FS  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Тестовый клиент /analyze")
    parser.add_argument("--url", default="http://127.0.0.1:8000/analyze")
    parser.add_argument("--fs", type=float, default=DEFAULT_FS)
    parser.add_argument("--file", default=os.path.join(HERE, "raw_signal.txt"))
    parser.add_argument("--no-show", action="store_true", help="не открывать окно графика")
    args = parser.parse_args()

    if args.no_show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    with open(args.file, "rb") as f:
        response = requests.post(
            args.url,
            params={"fs": args.fs},
            files={"file": (os.path.basename(args.file), f, "text/plain")},
            timeout=60,
        )
    if response.status_code != 200:
        print(f"Ошибка {response.status_code}: {response.text}")
        sys.exit(1)

    result = response.json()
    print(json.dumps(result["calculated_features"], ensure_ascii=False, indent=2))

    raw = np.array(result["raw_signal"])
    filt = np.array(result["filtered_signal"])
    t = np.arange(raw.size) / result["fs"]
    events = result["detected_events"]
    r_idx = [e["r_index"] for e in events]
    p_idx = [e["p_index"] for e in events if e["p_index"] is not None]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
    ax1.plot(t, raw, color="gray", linewidth=0.8, label="Исходный сигнал")
    ax1.set_title("Исходный сигнал ЭКГ")
    ax1.set_ylabel("Амплитуда, мВ")
    ax1.legend(loc="upper right")
    ax1.grid(alpha=0.3)

    ax2.plot(t, filt, color="tab:blue", linewidth=0.8, label="Фильтр Баттерворта 0.5–150 Гц")
    ax2.plot(t[r_idx], filt[r_idx], "rv", label=f"R-пики ({len(r_idx)})")
    ax2.plot(t[p_idx], filt[p_idx], "go", label=f"P-пики ({len(p_idx)})")
    for i in r_idx:
        ax2.annotate("R", (t[i], filt[i]), textcoords="offset points", xytext=(0, 6),
                     ha="center", fontsize=7, color="red")
    for i in p_idx:
        ax2.annotate("P", (t[i], filt[i]), textcoords="offset points", xytext=(0, 6),
                     ha="center", fontsize=7, color="green")
    ax2.set_title("Отфильтрованный сигнал с обнаруженными событиями")
    ax2.set_xlabel("Время, с")
    ax2.set_ylabel("Амплитуда, мВ")
    ax2.legend(loc="upper right")
    ax2.grid(alpha=0.3)

    fig.tight_layout()
    out = os.path.join(HERE, "result_plot.png")
    fig.savefig(out, dpi=150)
    print(f"График сохранён: {out}")
    if not args.no_show:
        plt.show()


if __name__ == "__main__":
    main()
