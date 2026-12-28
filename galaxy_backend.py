"""Desktop bridge for the Galaxy interface. Uses the existing local inference engine."""
import html
import json
import os
import queue
import random
import re
import subprocess
import threading
import uuid
from collections import deque
from pathlib import Path

from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

from attachments import read_attachment
from local_chat import ChatApp, MODELS, SYSTEM
from local_models import refresh_models
from vision_runtime import available as vision_available
from chat_ui import FACTS

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'galaxy_data.json'
DEFAULTS = {'theme': 'sunset', 'name': 'Local workspace', 'reduce_motion': False,
            'save_history': False, 'font_size': 16, 'thinking': False}


class Engine:
    load_model = ChatApp.load_model
    generate = ChatApp.generate

    def __init__(self):
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.model = None
        self.active_model = None
        self.think_handlers = {}
        self.messages = [{'role': 'system', 'content': SYSTEM}]


def render_markdown(text):
    md = MarkdownIt('commonmark', {'html': False, 'linkify': False}).enable('table')
    md.disable('image')
    def fence(tokens, idx, options, env):
        token = tokens[idx]
        language = token.info.strip().split(maxsplit=1)[0] if token.info.strip() else 'text'
        try:
            lexer = get_lexer_by_name(language)
        except ClassNotFound:
            lexer = TextLexer()
        code = highlight(token.content, lexer, HtmlFormatter(nowrap=True))
        return ('<div class="code-block"><div class="code-head"><span>' + html.escape(language) +
                '</span><button class="copy-code">Copy code</button></div><pre><code>' +
                code + '</code></pre></div>')
    md.renderer.rules['fence'] = fence
    return md.render(text)


class GalaxyBridge:
    def __init__(self):
        self._engine = Engine()
        self._lock = threading.RLock()
        self._events = deque()
        self._chats = {}
        self._active = None
        self._pending = []
        self._busy = False
        self._loading = True
        self._window = None
        self._voice = None
        self._prefs = dict(DEFAULTS)
        self._models = [name for name, path in MODELS.items() if path.is_file()]
        self._selected = self._models[0] if self._models else None
        try:
            saved = json.loads(DATA.read_text(encoding='utf-8'))
            self._prefs.update({k: v for k, v in saved.get('preferences', {}).items() if k in DEFAULTS})
            if self._prefs['theme'] not in ('sunset', 'night'):
                self._prefs['theme'] = 'sunset'
            if self._prefs['save_history']:
                self._chats = saved.get('chats', {})
        except (OSError, ValueError, TypeError):
            pass
        threading.Thread(target=self._collect, daemon=True).start()
        if self._selected:
            threading.Thread(target=self._engine.load_model, args=(self._selected,), daemon=True).start()
        else:
            self._loading = False
            self._events.append({'kind': 'error', 'value': 'No local model files found.'})

    def _save(self):
        saved = {}
        if self._prefs['save_history']:
            for key, chat in self._chats.items():
                turns = [{k: v for k, v in turn.items() if k != 'images'} for turn in chat['turns']]
                saved[key] = {**chat, 'turns': turns}
        temp = DATA.with_suffix('.tmp')
        temp.write_text(json.dumps({'preferences': self._prefs, 'chats': saved},
                                   ensure_ascii=False), encoding='utf-8')
        temp.replace(DATA)

    def _collect(self):
        while True:
            kind, value = self._engine.events.get()
            with self._lock:
                if kind == 'ready':
                    self._loading = False
                    self._selected = self._engine.active_model = value
                elif kind == 'error_load':
                    self._loading = False
                    self._selected = self._engine.active_model = None
                    kind = 'error'
                elif kind == 'chunk':
                    if self._active in self._chats and self._chats[self._active]['turns']:
                        self._chats[self._active]['turns'][-1]['answer'] += value
                elif kind == 'done':
                    self._busy = False
                    if self._prefs['save_history']:
                        self._save()
                self._events.append({'kind': kind, 'value': value})

    def _snapshot(self):
        chat = self._chats.get(self._active)
        turns = [] if not chat else [{k: t.get(k) for k in ('id', 'user', 'files', 'answer', 'feedback')}
                                    for t in chat['turns']]
        return {'models': self._models, 'selected': self._selected, 'loading': self._loading,
                'busy': self._busy, 'preferences': dict(self._prefs), 'active': self._active,
                'chats': [{'id': k, 'title': v['title']} for k, v in reversed(list(self._chats.items()))],
                'turns': turns, 'pending': [a.name for a in self._pending]}

    def state(self):
        with self._lock:
            return self._snapshot()

    def poll(self):
        with self._lock:
            events = list(self._events)
            self._events.clear()
            return events

    def new_chat(self):
        with self._lock:
            if not self._busy:
                self._active = None
                self._pending = []
                self._engine.messages = [{'role': 'system', 'content': SYSTEM}]
            return self._snapshot()

    def _restore(self, turns):
        messages = [{'role': 'system', 'content': SYSTEM}]
        for turn in turns:
            if turn.get('answer'):
                messages.extend([{'role': 'user', 'content': turn.get('request', turn['user'])},
                                 {'role': 'assistant', 'content': re.sub(r'<think>.*?</think>\s*', '', turn['answer'], flags=re.S).strip()}])
        self._engine.messages = messages

    def open_chat(self, key):
        with self._lock:
            if not self._busy and key in self._chats:
                self._active = key
                self._pending = []
                self._restore(self._chats[key]['turns'])
            return self._snapshot()

    def select_model(self, name):
        with self._lock:
            if self._busy or self._loading or name not in self._models or name == self._selected:
                return self._snapshot()
            previous = self._engine.model
            self._engine.model = None
            self._engine.think_handlers = {}
            self._engine.active_model = None
            self._loading = True
            self._selected = name
            threading.Thread(target=self._engine.load_model, args=(name, previous), daemon=True).start()
            return self._snapshot()

    def refresh_local_models(self):
        with self._lock:
            if not self._busy and not self._loading:
                refresh_models()
                self._models = list(MODELS)
                if self._selected is None and self._models:
                    self._selected = self._models[0]
                    self._loading = True
                    threading.Thread(target=self._engine.load_model, args=(self._selected,), daemon=True).start()
            return self._snapshot()

    def set_theme(self, theme):
        with self._lock:
            if theme in ('sunset', 'night'):
                self._prefs['theme'] = theme
                self._save()
            return self._snapshot()

    def choose_files(self, images_only=False):
        import webview
        if self._busy:
            return self.state()
        types = ('Images (*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.gif;*.tif;*.tiff)', 'All files (*.*)') if images_only else (
            'Documents and images (*.*)',)
        files = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True, file_types=types)
        errors = []
        for file in files or ():
            try:
                item = read_attachment(file)
                if sum(len(a.images) for a in self._pending) + len(item.images) > 2:
                    raise ValueError('At most two images per message.')
                self._pending.append(item)
            except Exception as exc:
                errors.append(f'{Path(file).name}: {exc}')
        return {'state': self.state(), 'errors': errors}

    def remove_file(self, index):
        with self._lock:
            if 0 <= index < len(self._pending):
                del self._pending[index]
            return self._snapshot()

    def _start(self, request, thinking, images):
        self._busy = True
        self._engine.cancel.clear()
        threading.Thread(target=self._engine.generate, args=(request, thinking, images), daemon=True).start()

    def send(self, text, thinking=False, truncate=False):
        with self._lock:
            if self._busy or self._loading or self._engine.model is None:
                return {'error': 'The model is not ready.'}
            text = text.strip() or ('Analyze the attached files and summarize the key points.' if self._pending else '')
            if not text:
                return {'error': 'Enter a message first.'}
            if len(self._engine.model.tokenize(text.encode())) > 2800:
                return {'error': 'Please shorten your message.'}
            images = [i for a in self._pending for i in a.images]
            if images and (self._selected != 'Qwen3.5 4B' or not vision_available()):
                return {'error': 'Select Qwen3.5 4B with the local vision runtime for images.'}
            request, clipped = self._prepare(text)
            if clipped and not truncate:
                return {'confirm_truncate': True}
            if self._active is None:
                self._active = uuid.uuid4().hex
                self._chats[self._active] = {'title': ' '.join(text.split())[:44], 'turns': []}
            turns = self._chats[self._active]['turns']
            turns.append({'id': uuid.uuid4().hex, 'user': text, 'request': request,
                          'files': [a.name for a in self._pending], 'images': images, 'had_images': bool(images),
                          'answer': '', 'feedback': ''})
            self._pending = []
            self._restore(turns[:-1])
            self._start(request, bool(thinking), images)
            return {'state': self._snapshot()}

    def _prepare(self, text):
        # The existing extraction prompt helper only needs the model and attachments.
        self._engine.attachments = self._pending
        try:
            return ChatApp.prepare_attachment_prompt(self._engine, text)
        finally:
            self._engine.attachments = []

    def regenerate(self):
        with self._lock:
            if self._busy or self._loading or self._active not in self._chats:
                return self._snapshot()
            turns = self._chats[self._active]['turns']
            if not turns:
                return self._snapshot()
            last = turns[-1]
            if last.get('had_images') and not last.get('images'):
                return {'error': 'Reattach the image to analyze it again.'}
            if last.get('files') and not last.get('request'):
                return self._snapshot()
            last['answer'], last['feedback'] = '', ''
            self._restore(turns[:-1])
            self._start(last['request'], bool(self._prefs['thinking']), last.get('images', []))
            return self._snapshot()

    def stop(self):
        self._engine.cancel.set()

    def feedback(self, turn_id, value):
        with self._lock:
            if self._active in self._chats and value in ('up', 'down', ''):
                for turn in self._chats[self._active]['turns']:
                    if turn['id'] == turn_id:
                        turn['feedback'] = value
                        break
                if self._prefs['save_history']:
                    self._save()
            return self._snapshot()

    def settings(self, values):
        with self._lock:
            if self._busy:
                return self._snapshot()
            if values.get('theme') in ('sunset', 'night'):
                self._prefs['theme'] = values['theme']
            if isinstance(values.get('name'), str):
                self._prefs['name'] = values['name'].strip()[:32] or DEFAULTS['name']
            for key in ('reduce_motion', 'save_history', 'thinking'):
                if isinstance(values.get(key), bool):
                    self._prefs[key] = values[key]
            if values.get('font_size') in (14, 16, 18, 20):
                self._prefs['font_size'] = values['font_size']
            self._save()
            return self._snapshot()

    def markdown(self, text):
        return render_markdown(str(text))

    def fact(self, previous=''):
        return random.choice([text for _, text in FACTS if text != previous])

    def copy_text(self, text):
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        subprocess.run(['clip.exe'], input=('\ufeff' + str(text)).encode('utf-16le'),
                       check=True, creationflags=flags)

    def voice_start(self):
        with self._lock:
            if self._voice is not None:
                return
            flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
            try:
                self._voice_cancelled = False
                self._voice = subprocess.Popen([str(ROOT / 'venv' / 'Scripts' / 'python.exe'),
                    str(ROOT / 'voice_local.py')], stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, creationflags=flags)
            except OSError as exc:
                self._events.append({'kind': 'voice_error', 'value': str(exc)})
                return
            threading.Thread(target=self._voice_result, daemon=True).start()

    def _voice_result(self):
        process = self._voice
        out, err = process.communicate()
        with self._lock:
            self._voice = None
            if self._voice_cancelled:
                return
            try:
                result = json.loads(out.decode('utf-8-sig'))
                self._events.append({'kind': 'voice' if result.get('text') else 'voice_error',
                                     'value': result.get('text') or result.get('error', 'No speech detected.')})
            except (ValueError, UnicodeError):
                self._events.append({'kind': 'voice_error', 'value': 'Windows speech recognition is unavailable.'})

    def voice_stop(self):
        with self._lock:
            if self._voice:
                self._voice_cancelled = True
                self._voice.terminate()

    def _shutdown(self):
        self._engine.cancel.set()
        self.voice_stop()
