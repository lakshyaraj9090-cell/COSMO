"""Run Qwen3.5 image inference in a temporary, local llama.cpp process."""
import json
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from local_models import MODELS

ROOT = Path(__file__).resolve().parent
SERVER = ROOT / 'llama-vision' / 'llama-server.exe'
PROJECTOR = ROOT / 'mmproj-Qwen3.5-4B-Q8_0.gguf'


def available():
    model = MODELS.get('Qwen3.5 4B')
    return bool(model and all(p.is_file() for p in (SERVER, PROJECTOR, model)))


def stream_vision(messages, images, thinking, cancel):
    if not available():
        raise RuntimeError('Vision files are missing. Run setup_attachments.ps1.')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    command = [str(SERVER), '-m', str(MODELS['Qwen3.5 4B']), '--mmproj', str(PROJECTOR),
               '--host', '127.0.0.1', '--port', str(port), '-c', '8192', '-ngl', '0',
               '--no-mmproj-offload', '--parallel', '1', '--threads', '4', '--no-webui']
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    process = subprocess.Popen(command, cwd=SERVER.parent, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, creationflags=flags)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f'http://127.0.0.1:{port}'
    try:
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if cancel.is_set():
                return
            if process.poll() is not None:
                raise RuntimeError('The local vision runtime could not start.')
            try:
                with opener.open(base + '/health', timeout=2) as response:
                    if response.status == 200:
                        break
            except (OSError, urllib.error.URLError):
                time.sleep(.5)
        else:
            raise RuntimeError('The local vision runtime timed out while loading.')
        request_messages = [dict(m) for m in messages]
        content = [{'type': 'text', 'text': request_messages[-1]['content']}]
        content += [{'type': 'image_url', 'image_url': {'url': image}} for image in images]
        request_messages[-1]['content'] = content
        body = json.dumps({'messages': request_messages, 'stream': True, 'max_tokens': 768,
                           'temperature': .6 if thinking else .2,
                           'chat_template_kwargs': {'enable_thinking': thinking}}).encode('utf-8')
        request = urllib.request.Request(base + '/v1/chat/completions', data=body,
                                         headers={'Content-Type': 'application/json'})
        final_started = False
        try:
            with opener.open(request, timeout=180) as response:
                for line in response:
                    if cancel.is_set():
                        return
                    if not line.startswith(b'data: '):
                        continue
                    data = line[6:].strip()
                    if data == b'[DONE]':
                        break
                    packet = json.loads(data)
                    choices = packet.get('choices', [])
                    if choices:
                        delta = choices[0].get('delta', {})
                        if thinking and delta.get('reasoning_content') and not final_started:
                            yield delta['reasoning_content']
                        content = delta.get('content') or ''
                        if content:
                            if thinking and not final_started:
                                yield '</think>\n'
                            final_started = True
                            yield content
        except urllib.error.HTTPError as exc:
            detail = exc.read(2048).decode('utf-8', errors='replace')
            raise RuntimeError('Local vision request failed: ' + detail) from exc
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
