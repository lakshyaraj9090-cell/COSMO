"""Set up COSMO on Windows with 64-bit Python 3.12."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import urllib.request
import venv
import zipfile

ROOT = Path(__file__).resolve().parent
HF = 'https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF/resolve/main/'
MODEL = 'Qwen3.5-4B-Q4_K_M.gguf'
PROJECTOR = 'mmproj-Qwen3.5-4B-Q8_0.gguf'
CPU_INDEX = 'https://abetlen.github.io/llama-cpp-python/whl/cpu'


def run(*args):
    subprocess.run([str(a) for a in args], cwd=ROOT, check=True)


def ask(question):
    return input(question + ' [y/N] ').strip().lower() in ('y', 'yes')


def download(url, dest, gguf=False):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        if gguf:
            with dest.open('rb') as f:
                if f.read(4) != b'GGUF':
                    raise ValueError(f'{dest.name} is not a GGUF file. Move it aside and retry.')
        print('Already present:', dest.name)
        return
    part = dest.with_name(dest.name + '.part')
    offset = part.stat().st_size if part.exists() else 0
    headers = {'User-Agent': 'COSMO-setup/1.0'}
    if offset:
        headers['Range'] = f'bytes={offset}-'
    print('Downloading', dest.name, flush=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=90) as response:
        append = offset > 0 and response.status == 206
        if append and not response.headers.get('Content-Range', '').startswith(f'bytes {offset}-'):
            raise ValueError('Unexpected download range. Remove the .part file and retry.')
        total = int(response.headers.get('Content-Length', 0)) + (offset if append else 0)
        done = offset if append else 0
        last = -1
        with part.open('ab' if append else 'wb') as out:
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
                done += len(chunk)
                if total and done * 100 // total // 10 != last:
                    last = done * 100 // total // 10
                    print(f'  {min(100, done * 100 // total)}%', flush=True)
        if total and done != total:
            raise IOError('Download was incomplete. Run setup again to resume.')
    if gguf:
        with part.open('rb') as f:
            if f.read(4) != b'GGUF':
                raise ValueError('Downloaded file is not a GGUF. Remove the .part file and retry.')
    part.replace(dest)


def install_voice(python):
    run(python, '-m', 'pip', 'install', '-r', 'requirements-voice.txt')
    name = 'vosk-model-small-en-us-0.15'
    target = ROOT / 'speech-models'
    if (target / name).is_dir():
        return
    archive = ROOT / '.downloads' / (name + '.zip')
    download('https://alphacephei.com/vosk/models/' + name + '.zip', archive)
    target.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            path = PurePosixPath(entry.filename)
            if path.parts and path.parts[0] == name and '..' not in path.parts:
                z.extract(entry, target)
    if not (target / name / 'am' / 'final.mdl').is_file():
        raise ValueError('Speech model extraction failed.')


def install_vision():
    download(HF + PROJECTOR + '?download=true', ROOT / PROJECTOR, gguf=True)
    target = ROOT / 'llama-vision'
    if (target / 'llama-server.exe').is_file():
        return
    req = urllib.request.Request('https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=30',
                                 headers={'User-Agent': 'COSMO-setup/1.0'})
    with urllib.request.urlopen(req, timeout=60) as response:
        releases = json.load(response)
    assets = [a for release in releases for a in release['assets']
              if re.search(r'win-cpu-x64\.zip$', a['name'], re.I)]
    if not assets:
        raise ValueError('No Windows CPU x64 archive found. See README for manual vision setup.')
    archive = ROOT / '.downloads' / assets[0]['name']
    download(assets[0]['browser_download_url'], archive)
    target.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        servers = [n for n in z.namelist() if PurePosixPath(n).name == 'llama-server.exe']
        if not servers:
            raise ValueError('Archive does not contain llama-server.exe.')
        parent = PurePosixPath(servers[0]).parent
        for entry in z.infolist():
            path = PurePosixPath(entry.filename)
            if path.parent == parent and (path.suffix.lower() == '.dll' or
                                         path.name == 'llama-server.exe' or path.name.startswith('LICENSE')):
                with z.open(entry) as src, (target / path.name).open('wb') as dst:
                    shutil.copyfileobj(src, dst)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--skip-model', action='store_true')
    parser.add_argument('--voice', action='store_true')
    parser.add_argument('--vision', action='store_true')
    parser.add_argument('--no-shortcut', action='store_true')
    parser.add_argument('--non-interactive', action='store_true')
    args = parser.parse_args()
    if sys.platform != 'win32' or sys.version_info[:2] != (3, 12) or platform.architecture()[0] != '64bit':
        raise SystemExit('Use 64-bit Python 3.12 on Windows.')
    env = ROOT / 'venv'
    python = env / 'Scripts' / 'python.exe'
    if not python.exists():
        venv.EnvBuilder(with_pip=True).create(env)
    run(python, '-m', 'pip', 'install', '--upgrade', 'pip')
    run(python, '-m', 'pip', 'install', 'llama-cpp-python==0.3.18',
        '--extra-index-url', CPU_INDEX, '--only-binary=llama-cpp-python')
    run(python, '-m', 'pip', 'install', '-r', 'requirements.txt')
    (ROOT / 'models').mkdir(exist_ok=True)
    from local_models import discover_models
    have_model = bool(discover_models())
    if not args.skip_model and not have_model and (args.non_interactive or ask('Download the Qwen 3.5 4B model (about 3 GB)?')):
        download(HF + MODEL + '?download=true', ROOT / 'models' / MODEL, gguf=True)
    if args.voice or (not args.non_interactive and ask('Set up offline voice input?')):
        install_voice(python)
    if args.vision or (not args.non_interactive and ask('Set up Qwen image analysis?')):
        install_vision()
    run(python, 'verify_install.py')
    if not args.no_shortcut and (args.non_interactive or ask('Create a COSMO desktop shortcut?')):
        run('cscript.exe', '//nologo', 'create_shortcut.vbs')
    print('Ready. Launch COSMO.vbs. Add GGUF files to models/ if needed.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print('Setup failed:', exc, file=sys.stderr)
        sys.exit(1)
