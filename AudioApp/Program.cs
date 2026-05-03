using System;

class Program
{
    static void Main(string[] args)
    {
        var audioService = new AudioCaptureService();

        audioService.OnAudioChunk += chunk =>
        {
            // opcional: debug 
            // Console.WriteLine($"Chunk recebido: {chunk.Length}");
        };

        int counter = 0;

        var apiNotifier = new ApiNotifier();
        var pythonClient = new PythonApiClient();

        audioService.OnSpeechDetected += async speech =>
        {
            var processed = AudioPostProcessor.Process(speech);

            if (processed == null)
            {
                Console.WriteLine("DESCARTADO (fora do padrão)");
                return;
            }

            Console.WriteLine("ÁUDIO VÁLIDO!!!");

            string filename = $"speech_{counter++}.wav";

            // ✅ usa o áudio processado
            AudioUtils.SaveAsWav(processed, filename);

            Console.WriteLine($"Salvo: {filename}");

            // ✅ chama API Python
            var prediction = await pythonClient.SendAudioAsync(filename); 

            Console.WriteLine($"Predição: {prediction}");

            await apiNotifier.SendAsync(prediction);

            float duration = processed.Length / 16000f;

            Console.WriteLine($"Duração: {duration:F2}s");
            Console.WriteLine($"Samples: {processed.Length}");
            Console.WriteLine("-----------------------------------");
        };

        Console.WriteLine("🎤 Capturando áudio... (pressione ENTER para parar)");
        audioService.Start();

        Console.ReadLine();

        audioService.Stop();
        Console.WriteLine("🛑 Finalizado.");
    }
}