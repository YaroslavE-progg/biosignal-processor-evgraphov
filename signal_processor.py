"""Чистые функции обработки ЭКГ (без зависимостей от FastAPI)."""

import numpy as np
from scipy.signal import butter, find_peaks, sosfiltfilt

from config import (
    DEFAULT_FS,
    FILTER_ORDER,
    HIGH_CUTOFF_HZ,
    LOW_CUTOFF_HZ,
    MAX_ABS_AMPLITUDE,
    MAX_SAMPLES,
    MIN_SAMPLES,
    P_WINDOW_END_MS,
    P_WINDOW_START_MS,
    R_MIN_DISTANCE_S,
    R_REFERENCE_PERCENTILE,
    R_THRESHOLD_FRACTION,
)


def _validate(data, fs: float) -> np.ndarray:
    """Проверяет сигнал и частоту дискретизации, возвращает float-массив."""
    try:
        fs = float(fs)
    except (TypeError, ValueError):
        raise ValueError("Частота дискретизации должна быть числом")
    if not np.isfinite(fs) or fs <= 0:
        raise ValueError("Частота дискретизации должна быть конечным положительным числом")
    if fs <= 2 * HIGH_CUTOFF_HZ:
        raise ValueError(
            f"Нарушен критерий Найквиста: fs={fs} Гц должна быть больше "
            f"{2 * HIGH_CUTOFF_HZ} Гц (2 * {HIGH_CUTOFF_HZ} Гц)"
        )
    try:
        arr = np.asarray(data, dtype=float)
    except (TypeError, ValueError):
        raise ValueError("Сигнал должен состоять из чисел")
    if arr.ndim != 1:
        raise ValueError("Сигнал должен быть одномерным массивом")
    if arr.size == 0:
        raise ValueError("Сигнал пуст")
    if arr.size < MIN_SAMPLES:
        raise ValueError(f"Слишком короткий сигнал: минимум {MIN_SAMPLES} отсчётов")
    if arr.size > MAX_SAMPLES:
        raise ValueError(f"Слишком длинный сигнал: максимум {MAX_SAMPLES} отсчётов")
    if not np.all(np.isfinite(arr)):
        raise ValueError("Сигнал содержит NaN или Infinity")
    if np.max(np.abs(arr)) > MAX_ABS_AMPLITUDE:
        raise ValueError(f"Амплитуда превышает допустимый предел {MAX_ABS_AMPLITUDE}")
    return arr


def filter_signal(raw_data: np.ndarray, fs: float, **kwargs) -> np.ndarray:
    """Полосовой фильтр Баттерворта (нуль-фазовый, sosfiltfilt)."""
    low = kwargs.get("low_cutoff", LOW_CUTOFF_HZ)
    high = kwargs.get("high_cutoff", HIGH_CUTOFF_HZ)
    order = kwargs.get("order", FILTER_ORDER)
    data = _validate(raw_data, fs)
    if not (0 < low < high < fs / 2):
        raise ValueError("Частоты среза должны удовлетворять 0 < low < high < fs/2")
    sos = butter(order, [low, high], btype="bandpass", fs=fs, output="sos")
    return sosfiltfilt(sos, data)


def detect_events(filtered_data: np.ndarray, fs: float, **kwargs) -> list:
    """Находит R-пики и предшествующие P-пики.

    Возвращает список словарей {"r_index": int, "p_index": int | None}.
    P-пик — максимум в окне [-250; -100] мс относительно R.
    """
    data = _validate(filtered_data, fs)
    fraction = kwargs.get("threshold_fraction", R_THRESHOLD_FRACTION)
    percentile = kwargs.get("reference_percentile", R_REFERENCE_PERCENTILE)
    min_dist_s = kwargs.get("min_distance_s", R_MIN_DISTANCE_S)
    win_start = kwargs.get("p_window_start_ms", P_WINDOW_START_MS)
    win_end = kwargs.get("p_window_end_ms", P_WINDOW_END_MS)

    reference = float(np.percentile(data, percentile))
    if reference <= 0:
        return []
    threshold = fraction * reference
    distance = max(1, int(round(min_dist_s * fs)))
    r_peaks, _ = find_peaks(data, height=threshold, distance=distance)

    # окно поиска P в отсчётах (оба смещения отрицательные)
    start_off = int(round(win_start * fs / 1000.0))
    end_off = int(round(win_end * fs / 1000.0))

    events = []
    for r in r_peaks:
        r = int(r)
        lo = r + start_off
        hi = r + end_off
        p_index = None
        if lo >= 0 and hi > lo:
            p_index = int(lo + np.argmax(data[lo:hi + 1]))
        events.append({"r_index": r, "p_index": p_index})
    return events


def extract_features(filtered_data: np.ndarray, detected_events: list, fs: float) -> dict:
    """Признаки: средний интервал P-R (мс), коэффициент P/R, mean/std амплитуды."""
    data = _validate(filtered_data, fs)
    pairs = [e for e in detected_events if e.get("p_index") is not None]

    mean_pr_ms = 0.0
    pr_ratio = 0.0
    if pairs:
        pr = [(e["r_index"] - e["p_index"]) * 1000.0 / fs for e in pairs]
        p_amp = [data[e["p_index"]] for e in pairs]
        r_amp = [data[e["r_index"]] for e in pairs]
        mean_pr_ms = float(np.mean(pr))
        mean_r = float(np.mean(r_amp))
        pr_ratio = float(np.mean(p_amp) / mean_r) if mean_r != 0 else 0.0

    return {
        "mean_pr_interval_ms": float(mean_pr_ms),
        "pr_amplitude_ratio": float(pr_ratio),
        "r_peaks_count": int(len(detected_events)),
        "p_peaks_count": int(len(pairs)),
        "mean_amplitude": float(np.mean(data)),
        "std_amplitude": float(np.std(data)),
    }


def process_biosignal(raw_signal_list: list, fs: float = DEFAULT_FS) -> dict:
    """Полный конвейер: валидация -> фильтрация -> детекция -> признаки."""
    raw = _validate(raw_signal_list, fs)
    filtered = filter_signal(raw, fs)
    events = detect_events(filtered, fs)
    features = extract_features(filtered, events, fs)
    return {
        "raw_signal": [float(x) for x in raw],
        "filtered_signal": [float(x) for x in filtered],
        "detected_events": events,
        "calculated_features": features,
    }
