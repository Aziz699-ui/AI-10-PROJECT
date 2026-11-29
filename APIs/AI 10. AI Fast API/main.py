import csv
import io
import threading
import traceback
from pathlib import Path

import pandas as pd
import joblib
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, field_validator

from training import train_model_from_dataframe

app = FastAPI(title="Price Prediction AI Service")


BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "housing_az_realistic.csv"
MODEL_PATH = PROJECT_ROOT / "models" / "models_az.pkl"

CSV_COLUMNS = ["PriceAZN", "Bedrooms", "Bathrooms", "Sqm", "City"]
REQUIRED_IMPORT_COLUMNS = ["PriceAZN", "Bedrooms", "Bathrooms", "Sqm", "City"]


csv_lock = threading.Lock()
retrain_lock = threading.Lock()


def load_model(path: Path):
    loaded = joblib.load(path)
    if isinstance(loaded, dict) and "pipeline" in loaded:
        bundle = loaded
        pipeline = bundle["pipeline"]
        features = bundle.get("featured_order", ["Bedrooms", "Bathrooms", "Sqm", "City"])
        return bundle, pipeline, features
    raise ValueError("Неожиданный формат файла модели")


try:
    BUNDLE, PIPELINE, FEATURES = load_model(MODEL_PATH)
    print(f"Model loaded from {MODEL_PATH}")
except Exception as e:
    print(f"Failed to load model from {MODEL_PATH} - {e}")
    traceback.print_exc()
    BUNDLE = None
    PIPELINE = None
    FEATURES = ["Bedrooms", "Bathrooms", "Sqm", "City"]


def validate_apartment(bedrooms, bathrooms, sqm, city, price_azn) -> str | None:
    """Возвращает None, если запись корректна, иначе текст причины ошибки."""
    for name, value in (("Bedrooms", bedrooms), ("Bathrooms", bathrooms)):
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            return f"{name} должно быть положительным целым числом, получено: {value!r}"

    for name, value in (("Sqm", sqm), ("PriceAZN", price_azn)):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
            return f"{name} должно быть положительным числом, получено: {value!r}"

    if not isinstance(city, str) or not city.strip():
        return "City не должен быть пустым"

    return None


def csv_record(bedrooms, bathrooms, sqm, city, price_azn) -> list[str]:
    """Имена полей JSON -> названия столбцов существующего датасета."""
    return [
        str(price_azn),
        str(bedrooms),
        str(bathrooms),
        str(sqm),
        city.strip(),
    ]



def append_records(rows: list[list[str]]) -> int:
    """Дописывает строки в конец основного CSV без повторного заголовка.

    Работает под блокировкой, чтобы параллельные импорты не теряли данные.
    """
    if not rows:
        return 0

    with csv_lock:
        file_exists = DATA_PATH.exists() and DATA_PATH.stat().st_size > 0
        if not file_exists:
            DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(DATA_PATH, "w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerow(CSV_COLUMNS)

        
        needs_newline = False
        if file_exists and DATA_PATH.stat().st_size > 0:
            with open(DATA_PATH, "rb") as f:
                f.seek(-1, 2)
                needs_newline = f.read(1) != b"\n"

        with open(DATA_PATH, "a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            if needs_newline:
                f.write("\n")
            for row in rows:
                writer.writerow(row)

    return len(rows)


def count_records() -> int:
    """Количество строк данных в основном CSV (без заголовка)."""
    with csv_lock:
        if not DATA_PATH.exists():
            return 0
        with open(DATA_PATH, "r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header is None:
                return 0
            return sum(1 for row in reader if row)


def read_records_for_training():
    """Читает основной CSV под той же блокировкой, что и запись, чтобы
    не прочитать частично записанный файл."""
    with csv_lock:
        if not DATA_PATH.exists():
            raise FileNotFoundError(f"Файл данных не найден: {DATA_PATH}")
        return pd.read_csv(DATA_PATH)


# ------------------------------- Модели запросов ------------------------------

class PredictIn(BaseModel):
    bedrooms: float
    bathrooms: float
    sqm: float
    city: str


class ApartmentIn(BaseModel):
    bedrooms: int
    bathrooms: int
    sqm: float
    city: str
    priceAZN: float

    @field_validator("bedrooms", "bathrooms")
    @classmethod
    def positive_int(cls, value: int, info):
        if value < 1:
            raise ValueError(f"{info.field_name} должно быть положительным целым числом")
        return value

    @field_validator("sqm", "priceAZN")
    @classmethod
    def positive_number(cls, value: float, info):
        if value <= 0:
            raise ValueError(f"{info.field_name} должно быть положительным числом")
        return value

    @field_validator("city")
    @classmethod
    def city_not_empty(cls, value: str):
        if not value.strip():
            raise ValueError("city не должен быть пустым")
        return value.strip()



# ---------------------------------- Endpoints ---------------------------------

@app.post("/predict")
async def predict(request: PredictIn):
    if PIPELINE is None:
        raise HTTPException(status_code=503, detail="No Model loaded")

    try:
        features = {
            "Bedrooms": [request.bedrooms],
            "Bathrooms": [request.bathrooms],
            "City": [request.city]
        }
        if 'Sqm' in FEATURES:
            features['Sqm'] = [request.sqm]
        features_data = pd.DataFrame(features, columns=FEATURES)
        prediction = PIPELINE.predict(features_data)[0]
        return {'priceAZN': float(prediction)}
    except Exception as e:
        print(f'Error predicting {e}')
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Prediction failed: {e}")


@app.post("/apartments")
async def add_apartment(apartment: ApartmentIn):
    """Добавляет одну квартиру в конец основного CSV.

    PriceAZN здесь — известная цена, введённая пользователем (не прогноз модели).
    """
    error = validate_apartment(
        apartment.bedrooms,
        apartment.bathrooms,
        apartment.sqm,
        apartment.city,
        apartment.priceAZN,
    )
    if error:
        raise HTTPException(status_code=422, detail=error)

    append_records(
        [
            csv_record(
                apartment.bedrooms,
                apartment.bathrooms,
                apartment.sqm,
                apartment.city,
                apartment.priceAZN,
            )
        ]
    )

    return {
        "message": "Квартира успешно добавлена",
        "totalRecords": count_records(),
    }



@app.post("/apartments/import")
async def import_apartments(file: UploadFile = File(...)):
    """Импортирует квартиры из CSV-файла (multipart/form-data).

    Файл должен содержать столбцы PriceAZN,Bedrooms,Bathrooms,Sqm,City.
    Если хотя бы одна строка некорректна — весь импорт отклоняется,
    основной файл не изменяется.
    """
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Ожидается файл с расширением .csv")

    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Файл должен быть в кодировке UTF-8")

    reader = csv.DictReader(io.StringIO(text))
    header = reader.fieldnames
    if not header:
        raise HTTPException(status_code=400, detail="CSV-файл пуст или не содержит заголовка")

    missing = [c for c in REQUIRED_IMPORT_COLUMNS if c not in header]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"В CSV отсутствуют столбцы: {', '.join(missing)}",
        )

    rows: list[list[str]] = []
    errors: list[str] = []

    for row_number, row in enumerate(reader, start=2):  # строка 1 — заголовок
        values = {}
        invalid = False
        for column in REQUIRED_IMPORT_COLUMNS:
            raw_value = (row.get(column) or "").strip()
            if not raw_value:
                errors.append(f"Строка {row_number}: пустое значение в столбце {column}")
                invalid = True
                continue
            values[column] = raw_value

        if invalid:
            continue

        try:
            bedrooms = int(values["Bedrooms"])
        except ValueError:
            errors.append(f"Строка {row_number}: Bedrooms должно быть целым числом, получено '{values['Bedrooms']}'")
            continue

        try:
            bathrooms = int(values["Bathrooms"])
        except ValueError:
            errors.append(f"Строка {row_number}: Bathrooms должно быть целым числом, получено '{values['Bathrooms']}'")
            continue

        try:
            sqm = float(values["Sqm"].replace(",", "."))
        except ValueError:
            errors.append(f"Строка {row_number}: Sqm должно быть числом, получено '{values['Sqm']}'")
            continue

        try:
            price_azn = float(values["PriceAZN"].replace(",", "."))
        except ValueError:
            errors.append(f"Строка {row_number}: PriceAZN должно быть числом, получено '{values['PriceAZN']}'")
            continue

        error = validate_apartment(bedrooms, bathrooms, sqm, values["City"], price_azn)
        if error:
            errors.append(f"Строка {row_number}: {error}")
            continue

        rows.append(csv_record(bedrooms, bathrooms, sqm, values["City"], price_azn))

    if errors:
        raise HTTPException(
            status_code=400,
            detail={"message": "Импорт отклонён: найдены некорректные строки", "errors": errors},
        )

    if not rows:
        raise HTTPException(status_code=400, detail="В CSV-файле нет ни одной строки данных")

    added = append_records(rows)

    return {
        "message": f"Импорт выполнен успешно, добавлено строк: {added}",
        "addedRows": added,
        "totalRecords": count_records(),
    }



@app.get("/apartments/count")
async def apartments_count():
    return {"totalRecords": count_records()}


@app.post("/retrain")
async def retrain():
    """Переобучает модель на актуальных данных основного CSV.

    Одновременный запуск нескольких переобучений запрещён. Добавление данных
    само по себе обучение не запускает — переобучение выполняется только здесь.
    """
    if not retrain_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail="Переобучение уже выполняется, дождитесь завершения",
        )

    try:
        result = train_model_from_dataframe(read_records_for_training(), MODEL_PATH)
    except HTTPException:
        raise
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Обучение невозможно: {e}")
    except Exception as e:
        print(f"Retrain failed: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Ошибка переобучения: {e}")
    finally:
        retrain_lock.release()

    # Обновляем модель в памяти: последующие /predict используют новую модель
    # без перезапуска FastAPI.
    global BUNDLE, PIPELINE, FEATURES
    try:
        BUNDLE, PIPELINE, FEATURES = load_model(MODEL_PATH)
    except Exception as e:
        print(f"Failed to reload model after retrain: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Не удалось загрузить новую модель: {e}")

    return {
        "message": "Модель успешно переобучена",
        "recordsUsed": result["records_used"],
        "trainRecords": result["train_records"],
        "testRecords": result["test_records"],
        "metrics": result["metrics"],
        "finishedAt": result["finished_at"],
    }




