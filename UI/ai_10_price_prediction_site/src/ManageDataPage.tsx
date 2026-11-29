import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import {
  addApartment,
  getRecordsCount,
  importApartmentsCsv,
  retrainModel,
  type RetrainResult,
} from "./api";
import { cities } from "./cities";

import "./App.css";

type AddFormState = {
  city: string;
  bedrooms: string;
  bathrooms: string;
  sqm: string;
  priceAZN: string;
};

const emptyForm: AddFormState = {
  city: "",
  bedrooms: "",
  bathrooms: "",
  sqm: "",
  priceAZN: "",
};

function validateForm(form: AddFormState): string | null {
  if (!form.city) {
    return "Выберите город.";
  }

  const bedrooms = Number(form.bedrooms);
  if (!Number.isInteger(bedrooms) || bedrooms < 1) {
    return "Количество спален должно быть положительным целым числом.";
  }

  const bathrooms = Number(form.bathrooms);
  if (!Number.isInteger(bathrooms) || bathrooms < 1) {
    return "Количество ванных комнат должно быть положительным целым числом.";
  }

  const sqm = Number(form.sqm);
  if (!Number.isFinite(sqm) || sqm <= 0) {
    return "Площадь должна быть положительным числом.";
  }

  const priceAZN = Number(form.priceAZN);
  if (!Number.isFinite(priceAZN) || priceAZN <= 0) {
    return "Стоимость должна быть положительным числом.";
  }

  return null;
}

const formatMetric = (value: number) =>
    new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(value);

function ManageDataPage() {
  const [form, setForm] = useState<AddFormState>(emptyForm);
  const [adding, setAdding] = useState(false);
  const [addMessage, setAddMessage] = useState<string | null>(null);
  const [addError, setAddError] = useState<string | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importMessage, setImportMessage] = useState<string | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  const [retraining, setRetraining] = useState(false);
  const [retrainResult, setRetrainResult] = useState<RetrainResult | null>(null);
  const [retrainError, setRetrainError] = useState<string | null>(null);

  const [totalRecords, setTotalRecords] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    getRecordsCount()
        .then((res) => {
          if (!cancelled) setTotalRecords(res.totalRecords);
        })
        .catch(() => {
          
        });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleChange = (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const { name, value } = event.target;
    setForm((previous) => ({ ...previous, [name]: value }));
    setAddMessage(null);
    setAddError(null);
  };

  const handleAddSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (adding) return;

    const validationError = validateForm(form);
    if (validationError) {
      setAddError(validationError);
      setAddMessage(null);
      return;
    }

    setAdding(true);
    setAddError(null);
    setAddMessage(null);

    try {
      const response = await addApartment({
        bedrooms: Number(form.bedrooms),
        bathrooms: Number(form.bathrooms),
        sqm: Number(form.sqm),
        city: form.city,
        priceAZN: Number(form.priceAZN),
      });
      setTotalRecords(response.totalRecords);
      setAddMessage(`${response.message} Всего записей в датасете: ${response.totalRecords}.`);
      setForm(emptyForm);
    } catch (error) {
      setAddError(
          error instanceof Error
              ? error.message
              : "Не удалось добавить квартиру. Попробуйте ещё раз.",
      );
    } finally {
      setAdding(false);
    }
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    setFile(event.target.files?.[0] ?? null);
    setImportMessage(null);
    setImportError(null);
  };

  const handleImport = async () => {
    if (importing) return;
    if (!file) {
      setImportError("Выберите CSV-файл для импорта.");
      return;
    }

    setImporting(true);
    setImportError(null);
    setImportMessage(null);

    try {
      const response = await importApartmentsCsv(file);
      setTotalRecords(response.totalRecords);
      setImportMessage(
          `${response.message} Всего записей в датасете: ${response.totalRecords}.`,
      );
      setFile(null);
    } catch (error) {
      setImportError(
          error instanceof Error
              ? error.message
              : "Не удалось импортировать CSV-файл.",
      );
    } finally {
      setImporting(false);
    }
  };

  const handleRetrain = async () => {
    if (retraining) return;

    setRetraining(true);
    setRetrainError(null);
    setRetrainResult(null);

    try {
      const result = await retrainModel();
      setRetrainResult(result);
    } catch (error) {
      setRetrainError(
          error instanceof Error
              ? error.message
              : "Не удалось переобучить модель.",
      );
    } finally {
      setRetraining(false);
    }
  };

  return (
      <main className="main-layout manage-layout">
        <section className="calculator manage-card">
          <div className="eyebrow">
            <span className="accent-line" />
            УПРАВЛЕНИЕ ДАННЫМИ
          </div>

          <h1>
            Датасет —
            <br />
            <em>основа модели.</em>
          </h1>

          <p className="intro">
            Добавляйте новые квартиры и переобучайте модель.
            {totalRecords !== null ? (
                <strong className="records-counter">
                  {" "}Записей в датасете: {totalRecords}.
                </strong>
            ) : null}
          </p>

          {/* --------------------- Добавление одной квартиры -------------------- */}
          <form onSubmit={handleAddSubmit} aria-busy={adding}>
            <fieldset disabled={adding}>
              <legend className="sr-only">Добавление квартиры</legend>

              <div className="section-heading">
                <span>01 — Добавить одну квартиру</span>
                <span>Все поля обязательны</span>
              </div>

              <div className="field city-field">
                <label htmlFor="manage-city">Город</label>
                <div className="select-wrapper">
                  <select
                      id="manage-city"
                      name="city"
                      value={form.city}
                      onChange={handleChange}
                      required
                  >
                    <option value="" disabled>
                      Выберите расположение
                    </option>
                    {cities.map((city) => (
                        <option key={city} value={city}>
                          {city}
                        </option>
                    ))}
                  </select>
                  <span className="select-arrow" aria-hidden="true">↘</span>
                </div>
              </div>

              <div className="numeric-fields">
                <div className="field">
                  <label htmlFor="manage-sqm">Площадь</label>
                  <div className="input-wrapper">
                    <input
                        id="manage-sqm"
                        name="sqm"
                        type="number"
                        min="0.01"
                        step="0.01"
                        required
                        value={form.sqm}
                        onChange={handleChange}
                    />
                    <span className="unit">м²</span>
                  </div>
                </div>

                <div className="field">
                  <label htmlFor="manage-bedrooms">Спальни</label>
                  <input
                      id="manage-bedrooms"
                      name="bedrooms"
                      type="number"
                      min="1"
                      step="1"
                      required
                      value={form.bedrooms}
                      onChange={handleChange}
                  />
                </div>

                <div className="field">
                  <label htmlFor="manage-bathrooms">Ванные</label>
                  <input
                      id="manage-bathrooms"
                      name="bathrooms"
                      type="number"
                      min="1"
                      step="1"
                      required
                      value={form.bathrooms}
                      onChange={handleChange}
                  />
                </div>

                <div className="field">
                  <label htmlFor="manage-price">Цена, ₼</label>
                  <input
                      id="manage-price"
                      name="priceAZN"
                      type="number"
                      min="1"
                      step="0.01"
                      required
                      value={form.priceAZN}
                      onChange={handleChange}
                  />
                </div>
              </div>

              <button className="submit-button" type="submit">
                <span>{adding ? "Добавляем…" : "Добавить квартиру"}</span>
                {adding ? (
                    <span className="spinner" aria-hidden="true" />
                ) : (
                    <span className="button-arrow" aria-hidden="true">↗</span>
                )}
              </button>
            </fieldset>

            {addMessage && (
                <p className="success-message" role="status">
                  {addMessage}
                </p>
            )}
            {addError && (
                <p className="error-message" role="alert">
                  {addError}
                </p>
            )}
          </form>

          {/* --------------------------- Импорт CSV --------------------------- */}
          <div className="manage-section">
            <div className="section-heading">
              <span>02 — Импорт квартир из CSV</span>
              <span>PriceAZN, Bedrooms, Bathrooms, Sqm, City</span>
            </div>

            <div className="import-row">
              <label className="file-label" htmlFor="import-file">
                {file ? file.name : "Выберите CSV-файл…"}
                <input
                    id="import-file"
                    type="file"
                    accept=".csv,text/csv"
                    onChange={handleFileChange}
                    disabled={importing}
                />
              </label>

              <button
                  className="submit-button import-button"
                  type="button"
                  onClick={handleImport}
                  disabled={importing || !file}
              >
                <span>{importing ? "Импортируем…" : "Импортировать"}</span>
                {importing && <span className="spinner" aria-hidden="true" />}
              </button>
            </div>

            <p className="form-footnote">
              Формат файла: заголовок <code>PriceAZN,Bedrooms,Bathrooms,Sqm,City</code> и
              строки данных. Строки добавляются в конец основного датасета. Если хотя бы
              одна строка некорректна — импорт полностью отклоняется.
            </p>

            {importMessage && (
                <p className="success-message" role="status">
                  {importMessage}
                </p>
            )}
            {importError && (
                <p className="error-message import-error" role="alert">
                  {importError}
                </p>
            )}
          </div>

          {/* ----------------------------- Retrain ---------------------------- */}
          <div className="manage-section">
            <div className="section-heading">
              <span>03 — Переобучение модели</span>
              <span>RandomForestRegressor</span>
            </div>

            <button
                className="submit-button retrain-button"
                type="button"
                onClick={handleRetrain}
                disabled={retraining}
            >
              <span>
                {retraining ? "Идёт переобучение…" : "Retrain — переобучить модель"}
              </span>
              {retraining ? (
                  <span className="spinner" aria-hidden="true" />
              ) : (
                  <span className="button-arrow" aria-hidden="true">↻</span>
              )}
            </button>

            <p className="form-footnote">
              Модель обучается на всех актуальных записях основного CSV. Метрики
              рассчитываются на тестовой выборке (20 % данных).
            </p>

            {retrainResult && (
                <div className="retrain-result" role="status">
                  <p className="success-message">{retrainResult.message}</p>
                  <dl className="metrics-list">
                    <div>
                      <dt>Записей использовано</dt>
                      <dd>{retrainResult.recordsUsed}</dd>
                    </div>
                    <div>
                      <dt>Обучающая выборка</dt>
                      <dd>{retrainResult.trainRecords}</dd>
                    </div>
                    <div>
                      <dt>Тестовая выборка</dt>
                      <dd>{retrainResult.testRecords}</dd>
                    </div>
                    <div>
                      <dt>MAE</dt>
                      <dd>{formatMetric(retrainResult.metrics.mae)} ₼</dd>
                    </div>
                    <div>
                      <dt>MSE</dt>
                      <dd>{formatMetric(retrainResult.metrics.mse)}</dd>
                    </div>
                    <div>
                      <dt>RMSE</dt>
                      <dd>{formatMetric(retrainResult.metrics.rmse)} ₼</dd>
                    </div>
                    <div>
                      <dt>R²</dt>
                      <dd>{retrainResult.metrics.r2.toFixed(4)}</dd>
                    </div>
                    <div>
                      <dt>Завершено</dt>
                      <dd>
                        {new Date(retrainResult.finishedAt).toLocaleString("ru-RU")}
                      </dd>
                    </div>
                  </dl>
                </div>
            )}

            {retrainError && (
                <p className="error-message" role="alert">
                  {retrainError}
                </p>
            )}
          </div>
        </section>
      </main>
  );
}

export default ManageDataPage;


