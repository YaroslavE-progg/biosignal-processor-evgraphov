"""FastAPI-сервер анализа ЭКГ."""

import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile

from config import (
    ALLOWED_EXTENSIONS,
    DEFAULT_FS,
    MAX_ABS_AMPLITUDE,
    MAX_SAMPLES,
    MAX_UPLOAD_BYTES,
)
from signal_processor import process_biosignal

app = FastAPI(title="Biosignal Processor", version="1.0.0")


@app.post("/analyze")
async def analyze(fs: float = DEFAULT_FS, file: UploadFile = File(...)):
    filename = (file.filename or "").lower()
    if not filename.endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(status_code=400, detail="Допустимы только файлы .txt и .csv")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Файл превышает лимит 10 МБ")
    if not content.strip():
        raise HTTPException(status_code=400, detail="Файл пуст")

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Файл должен быть в кодировке UTF-8")

    values = []
    for number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            value = float(line)
        except ValueError:
            raise HTTPException(
                status_code=400, detail=f"Строка {number}: не число ({line[:30]!r})"
            )
        if not np.isfinite(value):
            raise HTTPException(
                status_code=400, detail=f"Строка {number}: NaN или Infinity недопустимы"
            )
        if abs(value) > MAX_ABS_AMPLITUDE:
            raise HTTPException(
                status_code=400,
                detail=f"Строка {number}: амплитуда превышает {MAX_ABS_AMPLITUDE}",
            )
        values.append(value)
        if len(values) > MAX_SAMPLES:
            raise HTTPException(
                status_code=400, detail=f"Превышено максимальное число отсчётов {MAX_SAMPLES}"
            )

    if not values:
        raise HTTPException(status_code=400, detail="Файл не содержит данных")

    try:
        result = process_biosignal(values, fs)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {"status": "success", "fs": fs, **result}
