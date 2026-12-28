# COSMO

COSMO is a Windows desktop chat app for local GGUF language models. It includes streaming chat, Markdown and code formatting, file attachments, chat history, and a light/dark interface. Text inference runs on the device without Ollama.

## Quick start on Windows

1. Install **64-bit Python 3.12** with the Python launcher (`py`), and the **Microsoft Edge WebView2 Runtime** if it is not already installed.
2. Download this repository and extract it to a folder you can write to.
3. Double-click `setup.cmd`. Choose **yes** to download the default Qwen 3.5 4B Q4_K_M model (about 3 GB), or copy your own compatible GGUF into `models/`.
4. Optionally enable voice input, image analysis, and the desktop shortcut when prompted.
5. Double-click `COSMO.vbs`. Wait for **Offline · Ready** and start chatting.

Setup needs internet access and several GB of free disk space. After setup, local inference works offline. The app uses CPU inference by default. Available RAM and model size determine performance. A 4B quantized model generally needs several GB of free RAM in addition to Windows.

Python: https://www.python.org/downloads/ · WebView2: https://developer.microsoft.com/microsoft-edge/webview2/

## Add a model

Copy a compatible instruct/chat GGUF into `models/`. Keep split shards together with their original names. Open Settings and click **Refresh models**, then select it in the top bar. The installed llama.cpp version must support the model architecture and chat template.

## Optional features

- **Voice** uses the local Vosk English model and a microphone. Enable it during setup or rerun `py -3.12 setup_cosmo.py --voice` from this folder.
- **Images and scanned PDFs** require Qwen 3.5 4B, its matching projector, and the Windows llama.cpp vision runtime. Enable them during setup or run `py -3.12 setup_cosmo.py --vision`. If the latest runtime download is unavailable, see the manual steps below.
- Text PDFs, code, text, Office documents and other supported attachments are read locally. Images require the Qwen vision setup.

For manual vision setup, place `llama-server.exe` and its accompanying DLLs from a Windows CPU x64 release of [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) in `llama-vision/`. Place `mmproj-Qwen3.5-4B-Q8_0.gguf` from the [Qwen GGUF repository](https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF) in the COSMO root. Use the matching Qwen model in `models/`.

## Setup options

From a terminal in the project folder, `py -3.12 setup_cosmo.py --help` lists options. For unattended setup, `--non-interactive` downloads the default model if none is present and creates a shortcut. Add `--no-shortcut` to skip the shortcut, `--skip-model` to skip downloading, and `--voice` or `--vision` for optional features.

If the CPU wheel for `llama-cpp-python` is unavailable for your system, setup stops with an error. Follow the [upstream Windows installation instructions](https://github.com/abetlen/llama-cpp-python#installation) for a compatible build of version 0.3.18, then rerun setup. The default installer uses the upstream CPU wheel index.

## Local data

Chat history stays in memory by default. If you enable saving, conversations and extracted document text are stored in `galaxy_data.json` beside the app. Images remain in memory. Logs are written locally. Model weights, environments, logs and saved chats are excluded from this repository.

## Verify and develop

After setup, run `venv\Scripts\python.exe verify_install.py`. Add `--inference` to load the first installed model and generate a short completion. Run `venv\Scripts\python.exe -m unittest test_model_lifecycle` for lifecycle tests.

The UI lives in `galaxy/`. `galaxy_backend.py` connects it to `local_chat.py`; `attachments.py`, `vision_runtime.py` and `voice_local.py` handle local attachments and optional media features.

## Model and dependency licenses

Models and third-party libraries are downloaded separately and remain subject to their own licenses. The default model is [ggml-org/Qwen3.5-4B-GGUF](https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF). Review the relevant terms before downloading or redistributing them.
