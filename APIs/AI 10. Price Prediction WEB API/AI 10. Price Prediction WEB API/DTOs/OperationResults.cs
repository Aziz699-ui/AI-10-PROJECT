namespace AI_10._Price_Prediction_WEB_API.DTOs;

public class AddApartmentResult
{
    public string Message { get; set; } = string.Empty;
    public int TotalRecords { get; set; }
}

public class ImportResult
{
    public string Message { get; set; } = string.Empty;
    public int AddedRows { get; set; }
    public int TotalRecords { get; set; }
}

public class RecordsCountResult
{
    public int TotalRecords { get; set; }
}

public class RetrainMetrics
{
    public double Mae { get; set; }
    public double Mse { get; set; }
    public double Rmse { get; set; }
    public double R2 { get; set; }
}

public class RetrainResult
{
    public string Message { get; set; } = string.Empty;
    public int RecordsUsed { get; set; }
    public int TrainRecords { get; set; }
    public int TestRecords { get; set; }
    public RetrainMetrics Metrics { get; set; } = new();
    public string FinishedAt { get; set; } = string.Empty;
}
