# Biosignal Processor — вариант 5

Практическая работа по дисциплине «Программные средства обработки биомедицинских данных» (СПбГЭТУ «ЛЭТИ»).
Студент: Евграфов Ярослав Олегович.

Веб-сервис на FastAPI для обработки ЭКГ: фильтрация, детекция R- и P-пиков, расчёт признаков.

## Алгоритм варианта 5

1. **Фильтрация.** Полосовой фильтр Баттерворта 4-го порядка, полоса 0.5–150 Гц, реализован через
   секции второго порядка (`sosfiltfilt`) — нуль-фазовая фильтрация, фазовых искажений нет.
   Частота дискретизации по умолчанию `DEFAULT_FS = 500 Гц`; критерий Найквиста выполнен: 500 > 2·150 = 300.
2. **Детекция R-пиков.** Порог = 0.5 × 99.5-й перцентиль отфильтрованного сигнала;
   `scipy.signal.find_peaks` с минимальным расстоянием 250 мс.
3. **Детекция P-пиков.** Для каждого R ищется максимум в окне от −250 до −100 мс относительно R.
   Если окно выходит за начало записи, P для этого R не определяется (`p_index = null`).
4. **Признаки.**
   - `mean_pr_interval_ms` — средний интервал P-R (от P-пика до R-пика), мс;
   - `pr_amplitude_ratio` — коэффициент P/R: средняя амплитуда P-пиков / средняя амплитуда R-пиков;
   - `r_peaks_count`, `p_peaks_count`, `mean_amplitude`, `std_amplitude`.

## Структура

```
biosignal-processor-evgraphov/
├── .gitignore
├── requirements.txt
├── config.py            # константы
├── signal_processor.py  # чистые функции обработки
├── app.py               # FastAPI-сервер
└── test_data/
    ├── generate_signal.py  # генератор синтетической ЭКГ (seed=42)
    ├── test_client.py      # клиент + график result_plot.png
    └── verify.py           # unittest
```

## Установка и запуск

Требуется Python 3.12.

### Windows PowerShell

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

### Linux / macOS

```bash
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

### Тестовые данные, клиент, тесты (в другом терминале с активным venv)

```
python test_data/generate_signal.py
python test_data/test_client.py --no-show
python test_data/verify.py
```

## Пример запроса

```bash
curl -X POST "http://127.0.0.1:8000/analyze?fs=500" -F "file=@test_data/raw_signal.txt"
```

Формат файла: `.txt` или `.csv`, UTF-8 (допускается BOM), одно число на строку.
Ограничения: 10 МБ, 500 000 отсчётов, |амплитуда| ≤ 1e6, fs > 300 Гц.
При нарушении возвращается HTTP 400 с полем `detail`.

## Пример ответа (сокращён)

```json
{
  "status": "success",
  "fs": 500.0,
  "raw_signal": [0.012345, 0.013210],
  "filtered_signal": [0.001234, 0.001987],
  "detected_events": [
    {"r_index": 300, "p_index": 220},
    {"r_index": 626, "p_index": 546}
  ],
  "calculated_features": {
    "mean_pr_interval_ms": 160.0,
    "pr_amplitude_ratio": 0.125,
    "r_peaks_count": 34,
    "p_peaks_count": 34,
    "mean_amplitude": 0.0004,
    "std_amplitude": 0.21
  }
}
```

(Числа в примере иллюстративные; реальные значения зависят от сигнала.)
