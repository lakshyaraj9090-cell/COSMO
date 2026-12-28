"""Check a COSMO installation. Use --inference to load a local model."""
import argparse
import importlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inference', action='store_true')
    args = parser.parse_args()
    for module in ('tkinter', 'webview', 'llama_cpp', 'markdown_it', 'pygments', 'pymupdf', 'PIL'):
        importlib.import_module(module)
        print('OK:', module)
    for name in ('COSMO.vbs', 'cosmo.ico', 'galaxy/index.html', 'galaxy/base.css',
                 'galaxy/desktop.css', 'galaxy/desktop.js', 'galaxy/cosmo-icon.png'):
        if not (ROOT / name).is_file():
            raise FileNotFoundError(name)
    from local_models import MODELS
    print('Models:', ', '.join(MODELS) or 'none yet')
    if args.inference:
        if not MODELS:
            raise SystemExit('Add a GGUF model to models/ first.')
        from llama_cpp import Llama
        name, path = next(iter(MODELS.items()))
        model = Llama(model_path=str(path), n_ctx=512, n_threads=4, verbose=False)
        try:
            result = model.create_chat_completion(messages=[{'role': 'user', 'content': 'Say hello.'}], max_tokens=16)
            assert result['choices'], 'No completion returned'
            print('Inference OK:', name)
        finally:
            model.close()
    print('Installation checks passed.')


if __name__ == '__main__':
    main()
