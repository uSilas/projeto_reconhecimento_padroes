using System.Net.Http;
using System.Net.Http.Headers;

public class PythonApiClient
{
    private readonly HttpClient _http = new HttpClient();

    public async Task<string> SendAudioAsync(string filePath)
    {
        using var form = new MultipartFormDataContent();
        using var fileStream = File.OpenRead(filePath);

        var fileContent = new StreamContent(fileStream);
        fileContent.Headers.ContentType = new MediaTypeHeaderValue("audio/wav");

        form.Add(fileContent, "file", Path.GetFileName(filePath));

        var response = await _http.PostAsync("http://localhost:8000/predict", form);

        var json = await response.Content.ReadAsStringAsync();

        // parse simples (melhor usar JSON lib depois)
        return json;
    }
}

