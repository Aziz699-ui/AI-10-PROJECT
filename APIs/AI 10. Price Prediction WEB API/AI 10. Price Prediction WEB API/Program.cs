var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddOpenApi();
builder.Services.AddSwaggerGen();

var aiBasedUrl = builder.Configuration["AI_BASE"] ?? "http://localhost:8000";
builder.Services.AddHttpClient("ai", client =>
{
    client.BaseAddress = new Uri(aiBasedUrl);
});
builder.Services.AddHttpClient("aiLong", client =>
{
    client.BaseAddress = new Uri(aiBasedUrl);
    client.Timeout = TimeSpan.FromMinutes(10);
});

builder.Services.AddCors(
    opt=>
    {
        opt.AddPolicy("ReactApp", policy =>
        {
            policy.WithOrigins("http://localhost:5173")
            .AllowAnyHeader()
            .AllowAnyMethod()
            .AllowCredentials();
        });
    }
    );

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
    app.MapOpenApi();
}
app.UseCors("ReactApp");
app.UseAuthorization();

app.MapControllers();

app.Run();
