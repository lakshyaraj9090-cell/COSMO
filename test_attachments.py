"""Local document and optional vision smoke tests."""
import io
import sys
import tempfile
import threading
from pathlib import Path
from PIL import Image, ImageDraw
import pymupdf
from attachments import image_url, read_attachment
from vision_runtime import stream_vision

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / 'example.py').write_text('print("hello")', encoding='utf-8')
    assert 'hello' in read_attachment(root / 'example.py').text
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), 'Temperature is 25 degrees.')
    doc.save(root / 'example.pdf')
    doc.close()
    assert '25 degrees' in read_attachment(root / 'example.pdf').text
    image = Image.new('RGB', (320, 240), 'white')
    ImageDraw.Draw(image).rectangle((70, 40, 250, 200), fill='red')
    image.save(root / 'example.png')
    assert read_attachment(root / 'example.png').images
    print('Document and image extraction passed.')
    if '--vision' in sys.argv:
        messages = [{'role': 'user', 'content': 'What color and shape do you see?'}]
        reply = ''.join(stream_vision(messages, [image_url(image)], False, threading.Event()))
        print('Vision reply:', ascii(reply))
        assert reply.strip()
