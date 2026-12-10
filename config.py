"""Константы проекта (вариант 5: полосовой фильтр Баттерворта 0.5-150 Гц, R- и P-пики)."""

# --- Частота дискретизации ---
# Критерий Найквиста: 500 > 2 * 150 = 300
DEFAULT_FS = 500.0

# --- Полосовой фильтр Баттерворта ---
LOW_CUTOFF_HZ = 0.5
HIGH_CUTOFF_HZ = 150.0
FILTER_ORDER = 4

# --- Детекция R-пиков ---
R_THRESHOLD_FRACTION = 0.5     # доля от опорной амплитуды сигнала
R_REFERENCE_PERCENTILE = 99.5  # перцентиль для опорной амплитуды
R_MIN_DISTANCE_S = 0.25        # минимальное расстояние между R-пиками, с

# --- Детекция P-пиков (окно относительно R) ---
P_WINDOW_START_MS = -250.0
P_WINDOW_END_MS = -100.0

# --- Лимиты входных данных ---
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_SAMPLES = 500_000
MAX_ABS_AMPLITUDE = 1e6
MIN_SAMPLES = 100
ALLOWED_EXTENSIONS = (".txt", ".csv")
