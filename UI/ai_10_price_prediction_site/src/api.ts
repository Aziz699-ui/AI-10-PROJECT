const API = "http://localhost:5032/api";

export type PredictIn = {
    bedrooms:number,
    bathrooms:number,
    sqm:number,
    city:string,
}

export type ApartmentInput = {
    bedrooms:number,
    bathrooms:number,
    sqm:number,
    city:string,
    priceAZN:number,
}

export type AddApartmentResult = {
    message:string,
    totalRecords:number,
}

export type ImportResult = {
    message:string,
    addedRows:number,
    totalRecords:number,
}

export type RetrainMetrics = {
    mae:number,
    mse:number,
    rmse:number,
    r2:number,
}

export type RetrainResult = {
    message:string,
    recordsUsed:number,
    trainRecords:number,
    testRecords:number,
    metrics:RetrainMetrics,
    finishedAt:string,
}

async function extractError(response: Response): Promise<string> {
    try {
        const data = await response.json();
        const detail = data?.detail ?? data;
        if (typeof detail === "string" && detail.trim()) {
            return detail;
        }
        if (detail?.errors && Array.isArray(detail.errors) && detail.errors.length > 0) {
            return `${detail.message ?? "Ошибка"}:\n${detail.errors.join("\n")}`;
        }
        if (detail?.message) {
            return String(detail.message);
        }
    } catch {
        
    }
    return `Ошибка запроса: HTTP ${response.status} ${response.statusText}`;
}

async function parseJson<T>(response: Response): Promise<T> {
    if (!response.ok) {
        throw new Error(await extractError(response));
    }
    return response.json() as Promise<T>;
}

export async function predict(data: PredictIn) {
    const response = await fetch(`${API}/AI/predict`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
    });
    return parseJson<{priceAZN:number}>(response);
}

export async function addApartment(data: ApartmentInput) {
    const response = await fetch(`${API}/AI/apartments`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
    });
    return parseJson<AddApartmentResult>(response);
}

export async function importApartmentsCsv(file: File) {
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetch(`${API}/AI/apartments/import`, {
        method: "POST",
        body: formData,
    });
    return parseJson<ImportResult>(response);
}

export async function retrainModel() {
    const response = await fetch(`${API}/AI/retrain`, {
        method: "POST",
    });
    return parseJson<RetrainResult>(response);
}

export async function getRecordsCount() {
    const response = await fetch(`${API}/AI/apartments/count`);
    return parseJson<{totalRecords:number}>(response);
}
