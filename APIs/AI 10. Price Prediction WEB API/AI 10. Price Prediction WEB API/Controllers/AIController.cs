using AI_10._Price_Prediction_WEB_API.DTOs;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;

namespace AI_10._Price_Prediction_WEB_API.Controllers;

[Route("api/[controller]")]
[ApiController]
public class AIController : ControllerBase
{
    private readonly HttpClient _httpClient;
    
    private readonly HttpClient _longHttpClient;

    public AIController(IHttpClientFactory factory)
    {
        _httpClient = factory.CreateClient("ai");
        _longHttpClient = factory.CreateClient("aiLong");
    }

    [HttpPost("predict")]
    public async Task<IActionResult> Predict([FromBody] PredictIn predict)
    {
        var res = await _httpClient.PostAsJsonAsync("/predict", predict);

        if (!res.IsSuccessStatusCode)
        {
            return StatusCode((int)res.StatusCode, await res.Content.ReadAsStringAsync());
        }

        var prediction = await res.Content.ReadFromJsonAsync<PredictOut>();
        return Ok(prediction);
    }

    /// <summary>Добавляет одну квартиру в датасет (через FastAPI POST /apartments).</summary>
    [HttpPost("apartments")]
    public async Task<IActionResult> AddApartment([FromBody] ApartmentIn apartment)
    {
        try
        {
            var res = await _httpClient.PostAsJsonAsync("/apartments", apartment);
            return await HandleAiResponseAsync(res);
        }
        catch (HttpRequestException)
        {
            return AiServiceUnavailable();
        }
        catch (TaskCanceledException)
        {
            return AiServiceTimeout();
        }
    }

    /// <summary>Импортирует квартиры из CSV-файла (через FastAPI POST /apartments/import).</summary>
    [HttpPost("apartments/import")]
    public async Task<IActionResult> ImportApartments(IFormFile file)
    {
        if (file is null || file.Length == 0)
        {
            return BadRequest("Файл CSV не выбран или пуст.");
        }

        try
        {
            using var content = new MultipartFormDataContent();
            await using var stream = file.OpenReadStream();
            var fileContent = new StreamContent(stream);
            fileContent.Headers.ContentType =
                new System.Net.Http.Headers.MediaTypeHeaderValue("text/csv");
            content.Add(fileContent, "file", file.FileName);

            var res = await _httpClient.PostAsync("/apartments/import", content);
            return await HandleAiResponseAsync(res);
        }
        catch (HttpRequestException)
        {
            return AiServiceUnavailable();
        }
        catch (TaskCanceledException)
        {
            return AiServiceTimeout();
        }
    }

    /// <summary>Запускает переобучение модели (через FastAPI POST /retrain).</summary>
    [HttpPost("retrain")]
    public async Task<IActionResult> Retrain()
    {
        try
        {
            var res = await _longHttpClient.PostAsync("/retrain", content: null);
            return await HandleAiResponseAsync(res);
        }
        catch (HttpRequestException)
        {
            return AiServiceUnavailable();
        }
        catch (TaskCanceledException)
        {
            return AiServiceTimeout("Превышено время ожидания переобучения модели.");
        }
    }

    /// <summary>Текущее количество записей в датасете.</summary>
    [HttpGet("apartments/count")]
    public async Task<IActionResult> ApartmentsCount()
    {
        try
        {
            var res = await _httpClient.GetAsync("/apartments/count");
            return await HandleAiResponseAsync(res);
        }
        catch (HttpRequestException)
        {
            return AiServiceUnavailable();
        }
        catch (TaskCanceledException)
        {
            return AiServiceTimeout();
        }
    }

    /// <summary>Возвращает клиенту ответ FastAPI как есть (тот же JSON), либо понятную ошибку.</summary>
    private async Task<IActionResult> HandleAiResponseAsync(HttpResponseMessage res)
    {
        var body = await res.Content.ReadAsStringAsync();

        if (!res.IsSuccessStatusCode)
        {
            return StatusCode((int)res.StatusCode, body);
        }

        return Content(body, "application/json");
    }

    private IActionResult AiServiceUnavailable() =>
        StatusCode(StatusCodes.Status503ServiceUnavailable,
            "AI-сервис недоступен. Убедитесь, что FastAPI запущен (http://localhost:8000).");

    private IActionResult AiServiceTimeout(string? message = null) =>
        StatusCode(StatusCodes.Status504GatewayTimeout,
            message ?? "Превышено время ожидания ответа AI-сервиса.");
}

