using System.Net.Http;
using System.Text;
using System.Threading.Tasks;

public class ApiNotifier
{
    private readonly HttpClient _http = new HttpClient();

    public async Task SendAsync(string command)
    {
        var json = $"{{\"command\":\"{command}\"}}";

        var content = new StringContent(json, Encoding.UTF8, "application/json");

        await _http.PostAsync("http://localhost:5000/command", content);
    }
}