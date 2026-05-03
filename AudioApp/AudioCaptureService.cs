using NAudio.Wave;
using System;
using System.Collections.Generic;

public class AudioCaptureService
{
    private WaveInEvent? _waveIn;

    public event Action<float[]>? OnAudioChunk;
    public event Action<float[]>? OnSpeechDetected;

    // 🔊 VAD config
    private bool isSpeaking = false;
    private int silenceFrames = 0;

    private const float THRESHOLD = 0.02f;
    private const int MAX_SILENCE_FRAMES = 10;

    private List<float> speechBuffer = new List<float>();

    public void Start()
    {
        _waveIn = new WaveInEvent
        {
            WaveFormat = new WaveFormat(16000, 1),
            BufferMilliseconds = 50
        };

        _waveIn.DataAvailable += (s, e) =>
        {
            int sampleCount = e.BytesRecorded / 2;
            float[] buffer = new float[sampleCount];

            double sum = 0;

            for (int i = 0; i < sampleCount; i++)
            {
                short sample = BitConverter.ToInt16(e.Buffer, i * 2);
                float normalized = sample / 32768f;

                buffer[i] = normalized;
                sum += normalized * normalized;
            }

            // 🔊 RMS (energia)
            float rms = (float)Math.Sqrt(sum / sampleCount);

            // 🔁 continua emitindo stream normal
            OnAudioChunk?.Invoke(buffer);

            // 🧠 VAD
            if (rms > THRESHOLD)
            {
                if (!isSpeaking)
                {
                    Console.WriteLine("🎤 Início da fala");
                    isSpeaking = true;
                    speechBuffer.Clear();
                }

                silenceFrames = 0;
                speechBuffer.AddRange(buffer);
            }
            else
            {
                if (isSpeaking)
                {
                    silenceFrames++;
                    speechBuffer.AddRange(buffer);

                    if (silenceFrames > MAX_SILENCE_FRAMES)
                    {
                        Console.WriteLine("🛑 Fim da fala");

                        isSpeaking = false;
                        silenceFrames = 0;

                        // 🔥 dispara evento com recorte
                        OnSpeechDetected?.Invoke(speechBuffer.ToArray());

                        speechBuffer.Clear();
                    }
                }
            }
        };

        _waveIn.StartRecording();
    }

    public void Stop()
    {
        _waveIn?.StopRecording();
    }
}
public static class AudioUtils
{
    public static void SaveAsWav(float[] samples, string filePath)
    {
        var waveFormat = new WaveFormat(16000, 16, 1);

        using var writer = new WaveFileWriter(filePath, waveFormat);

        foreach (var sample in samples)
        {
            // clamp pra garantir que tá entre -1 e 1
            float clamped = Math.Max(-1f, Math.Min(1f, sample));

            short intSample = (short)(clamped * 32767);
            writer.WriteByte((byte)(intSample & 0xFF));
            writer.WriteByte((byte)((intSample >> 8) & 0xFF));
        }
    }
}

public static class AudioPostProcessor
{
    private const int SAMPLE_RATE = 16000;
    private const float MIN_DURATION = 0.75f;
    private const float MAX_DURATION = 3.92f;

    private static readonly int TARGET_SAMPLES = (int)(MAX_DURATION * SAMPLE_RATE);

    public static float[]? Process(float[] speech)
    {
        float duration = speech.Length / (float)SAMPLE_RATE;

        // ❌ muito curto → ignora
        if (duration < MIN_DURATION)
            return null;

        // ❌ muito longo → ignora
        if (duration > MAX_DURATION)
            return null;

        // ✅ normaliza tamanho (padding centralizado)
        return PadCenter(speech, TARGET_SAMPLES);
    }

    private static float[] PadCenter(float[] input, int targetLength)
    {
        float[] output = new float[targetLength];

        int start = (targetLength - input.Length) / 2;

        for (int i = 0; i < input.Length; i++)
        {
            output[start + i] = input[i];
        }

        return output;
    }
}