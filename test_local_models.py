"""Check local GGUF discovery without loading or downloading weights."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import local_models

with TemporaryDirectory() as folder:
    directory = Path(folder)
    for filename in ('Coder-Q4.gguf', 'mmproj-test.gguf', 'mtp-test.gguf',
                     'Split-00001-of-00002.gguf', 'Split-00002-of-00002.gguf'):
        (directory / filename).touch()
    with patch.object(local_models, 'MODEL_DIR', directory):
        models = local_models.discover_models()
    assert 'Coder-Q4' in models
    assert 'Split-00001-of-00002' in models
    assert 'Split-00002-of-00002' not in models
    assert not any(name.startswith(('mmproj', 'mtp')) for name in models)

print('Local model discovery checks passed.')
