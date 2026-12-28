"""Discover local llama.cpp GGUF weights without downloading anything."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / 'models'
BUILTINS = {'Qwen3.5 4B': 'Qwen3.5-4B-Q4_K_M.gguf', 'Qwen3 4B': 'qwen3-4b.gguf',
            'Nemotron 3 Nano 4B': 'NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf'}


def discover_models():
    found = {}
    for name, filename in BUILTINS.items():
        for folder in (MODEL_DIR, ROOT):
            path = folder / filename
            if path.is_file():
                found[name] = path
                break
    if MODEL_DIR.is_dir():
        for path in sorted(MODEL_DIR.glob('*.gguf'), key=lambda p: p.name.lower()):
            lower = path.name.lower()
            if path in found.values() or lower.startswith(('mmproj', 'mtp')):
                continue
            # Split GGUF files are loaded through their first shard.
            shard = re.search(r'-(\d{5})-of-(\d{5})\.gguf$', lower)
            if shard and shard.group(1) != '00001':
                continue
            name = path.stem
            if name in found:
                name += ' (local)'
            found[name] = path
    return found


MODELS = discover_models()


def refresh_models():
    MODELS.clear()
    MODELS.update(discover_models())
    return MODELS
