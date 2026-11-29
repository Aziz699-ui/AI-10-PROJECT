namespace AI_10._Price_Prediction_WEB_API.DTOs;

public class ApartmentIn
{
    public int Bedrooms { get; set; }
    public int Bathrooms { get; set; }
    public double Sqm { get; set; }
    public string City { get; set; } = string.Empty;
    public double PriceAZN { get; set; }
}
