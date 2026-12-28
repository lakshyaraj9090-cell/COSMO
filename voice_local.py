"""One-shot offline dictation. Audio stays in memory."""
import json
import queue
import time
from pathlib import Path

MODEL = Path(__file__).resolve().parent / 'speech-models' / 'vosk-model-small-en-us-0.15'


def listen():
    import sounddevice as sd
    from vosk import Model, KaldiRecognizer, SetLogLevel
    SetLogLevel(-1)
    model = Model(str(MODEL))
    recognizer = KaldiRecognizer(model, 16000)
    blocks = queue.Queue()
    def callback(data, frames, timing, status):
        blocks.put(bytes(data))
    deadline = time.monotonic() + 15
    words = []
    with sd.RawInputStream(samplerate=16000, blocksize=4000, dtype='int16', channels=1,
                           callback=callback):
        while time.monotonic() < deadline:
            try:
                data = blocks.get(timeout=1)
            except queue.Empty:
                continue
            if recognizer.AcceptWaveform(data):
                text = json.loads(recognizer.Result()).get('text', '').strip()
                if text:
                    words.append(text)
                    break
    tail = json.loads(recognizer.FinalResult()).get('text', '').strip()
    if tail:
        words.append(tail)
    return ' '.join(words)


if __name__ == '__main__':
    try:
        result = listen()
        print(json.dumps({'text': result} if result else {'error': 'No speech detected.'}))
    except Exception as exc:
        print(json.dumps({'error': 'Could not use the microphone or local speech model: ' + str(exc)}))
