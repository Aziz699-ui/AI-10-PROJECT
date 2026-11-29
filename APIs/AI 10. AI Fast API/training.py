"""Модуль переобучения модели прогнозирования стоимости квартир.

Логика перенесена из ноутбука "AI 10. Train Model.ipynb":
- признаки: Bedrooms, Bathrooms, Sqm, City; целевой столбец: PriceAZN;
- подготовка данных (импутация + масштабирование + OneHot) и
  RandomForestRegressor объединены в один sklearn Pipeline;
- подготовка данных обучается только на обучающей выборке (fit вызывается
  внутри pipeline на X_train);
- успешно обученная модель сохраняется в models/models_az.pkl в формате,
  совместимом с загрузкой в FastAPI (dict с ключами 'pipeline' и 'featured_order').
"""

import os
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    root_mean_squared_error,
)
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler

FEATURED_ORDER = ["Bedrooms", "Bathrooms", "Sqm", "City"]
TARGET = "PriceAZN"

NUMERIC_FEATURES = ["Bedrooms", "Bathrooms", "Sqm"]
CATEGORICAL_FEATURES = ["City"]


def build_pipeline() -> Pipeline:
    """Собирает pipeline подготовки данных и RandomForestRegressor (как в ноутбуке)."""
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            # handle_unknown="ignore": при переобучении город может попасть
            # только в тестовую выборку — тогда трансформ не должен падать.
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ]
    )

    rf = RandomForestRegressor(n_estimators=300, random_state=42, n_jobs=-1)

    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("model", rf),
        ]
    )


def train_model(csv_path: Path, model_path: Path) -> dict:
    """Читает основной CSV и обучает модель (удобно для standalone-запуска)."""
    return train_model_from_dataframe(pd.read_csv(csv_path), model_path)


def train_model_from_dataframe(data: pd.DataFrame, model_path: Path) -> dict:
    """Обучает модель на переданном DataFrame и сохраняет её на диск.

    Возвращает словарь с количеством использованных записей, метриками
    (MAE, MSE, RMSE, R2) и временем завершения обучения.

    При любой ошибке исключение пробрасывается наружу — предыдущая модель
    остаётся на диске нетронутой (запись выполняется через временный файл).
    """
    missing_columns = [c for c in FEATURED_ORDER + [TARGET] if c not in data.columns]
    if missing_columns:
        raise ValueError(f"В CSV отсутствуют столбцы: {', '.join(missing_columns)}")

    data = data[FEATURED_ORDER + [TARGET]].copy()
    data = data.dropna()

    for column in NUMERIC_FEATURES + [TARGET]:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.dropna()

    data = data[
        (data[NUMERIC_FEATURES] > 0).all(axis=1) & (data[TARGET] > 0)
        & data[CATEGORICAL_FEATURES[0]].astype(str).str.strip().ne("")
    ]

    records_used = len(data)
    if records_used < 10:
        raise ValueError(
            f"Недостаточно данных для обучения: {records_used} записей (минимум 10)"
        )

    y = data[TARGET].astype(float)
    X = data[FEATURED_ORDER]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    pipe = build_pipeline()
    pipe.fit(X_train, y_train)

    y_pred = pipe.predict(X_test)
    mae = float(mean_absolute_error(y_test, y_pred))
    mse = float(mean_squared_error(y_test, y_pred))
    rmse = float(root_mean_squared_error(y_test, y_pred))
    r2 = float(r2_score(y_test, y_pred))

    bundle = {
        "pipeline": pipe,
        "featured_order": FEATURED_ORDER,
    }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = model_path.with_suffix(model_path.suffix + ".tmp")
    joblib.dump(bundle, tmp_path)
    os.replace(tmp_path, model_path)

    return {
        "records_used": records_used,
        "train_records": int(len(X_train)),
        "test_records": int(len(X_test)),
        "metrics": {
            "mae": mae,
            "mse": mse,
            "rmse": rmse,
            "r2": r2,
        },
        "finished_at": datetime.now(timezone.utc).isoformat(),
    }