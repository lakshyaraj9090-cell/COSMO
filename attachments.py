"""Read user-selected files locally for chat. No file contents are executed."""
import base64
import io
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_BYTES = 25 * 1024 * 1024
TEXT_EXT = {'.txt', '.md', '.rst', '.py', '.pyw', '.c', '.h', '.cpp', '.hpp', '.ino',
            '.js', '.ts', '.jsx', '.tsx', '.java', '.cs', '.rs', '.go', '.json', '.csv',
            '.tsv', '.yaml', '.yml', '.toml', '.ini', '.xml', '.html', '.css', '.sql',
            '.log', '.sh', '.ps1', '.ipynb', '.vhd', '.v', '.sv'}
IMAGE_EXT = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif', '.tif', '.tiff'}
OFFICE_EXT = {'.docx', '.pptx', '.xlsx'}


@dataclass
class Attachment:
    name: str
    text: str = ''
    images: list[str] = field(default_factory=list)


def image_url(image):
    from PIL import Image, ImageOps
    image = ImageOps.exif_transpose(image).convert('RGB')
    image.thumbnail((1024, 1024))
    output = io.BytesIO()
    image.save(output, format='JPEG', quality=88)
    return 'data:image/jpeg;base64,' + base64.b64encode(output.getvalue()).decode('ascii')


def office_text(path):
    with zipfile.ZipFile(path) as archive:
        if sum(item.file_size for item in archive.infolist()) > 80 * 1024 * 1024:
            raise ValueError('Expanded Office document exceeds 80 MB.')
        suffix = path.suffix.lower()
        if suffix == '.docx':
            names = ['word/document.xml']
        elif suffix == '.pptx':
            names = sorted((n for n in archive.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml', n)),
                           key=lambda n: int(re.search(r'(\d+)\.xml', n).group(1)))
        else:
            names = sorted(n for n in archive.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml', n))
            shared = []
            if 'xl/sharedStrings.xml' in archive.namelist():
                shared = [''.join(e.text or '' for e in si.iter() if e.tag.endswith('}t'))
                          for si in ET.fromstring(archive.read('xl/sharedStrings.xml'))]
            parts = []
            for name in names:
                rows = []
                for row in ET.fromstring(archive.read(name)).iter():
                    if not row.tag.endswith('}row'):
                        continue
                    cells = []
                    for cell in row:
                        val = ''.join(e.text or '' for e in cell.iter()
                                      if e.tag.endswith('}v') or e.tag.endswith('}t'))
                        if cell.get('t') == 's' and val.isdigit() and int(val) < len(shared):
                            val = shared[int(val)]
                        cells.append(f"{cell.get('r', '')}={val}")
                    rows.append(' | '.join(cells))
                parts.append(name + '\n' + '\n'.join(rows))
            return '\n'.join(parts)
        return '\n\n'.join(name + '\n' + '\n'.join(e.text or '' for e in
                    ET.fromstring(archive.read(name)).iter() if e.tag.endswith('}t')) for name in names)


def read_attachment(filename):
    path = Path(filename)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('Files must be 25 MB or smaller.')
    ext = path.suffix.lower()
    item = Attachment(path.name)
    if ext in IMAGE_EXT:
        from PIL import Image
        with Image.open(path) as image:
            item.images.append(image_url(image))
    elif ext == '.pdf':
        import pymupdf
        from PIL import Image
        parts = []
        omitted_images = 0
        with pymupdf.open(path) as doc:
            if doc.needs_pass:
                raise ValueError('This PDF is password protected.')
            for index in range(min(len(doc), 30)):
                page = doc[index]
                content = page.get_text().strip()
                if content:
                    parts.append(f'[Page {index + 1}]\n{content}')
                elif len(item.images) < 2:
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False)
                    with Image.open(io.BytesIO(pix.tobytes('png'))) as image:
                        item.images.append(image_url(image))
                    parts.append(f'[Page {index + 1}: image page]')
                else:
                    omitted_images += 1
            if len(doc) > 30:
                parts.append('[Only the first 30 pages were extracted.]')
            if omitted_images:
                parts.append(f'[{omitted_images} additional image pages were skipped.]')
        item.text = '\n'.join(parts)
    elif ext in OFFICE_EXT:
        item.text = office_text(path)
    elif ext in TEXT_EXT or path.name.lower() in {'readme', 'license', 'makefile', 'dockerfile'}:
        raw = path.read_bytes()
        if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
            item.text = raw.decode('utf-16')
        else:
            if b'\x00' in raw[:4096]:
                raise ValueError('This appears to be a binary file.')
            try:
                item.text = raw.decode('utf-8-sig')
            except UnicodeDecodeError:
                item.text = raw.decode('cp1252', errors='replace')
    else:
        raise ValueError('Unsupported file type.')
    if len(item.text) > 80000:
        item.text = item.text[:80000] + '\n[File extraction limited to 80,000 characters.]'
    return item
