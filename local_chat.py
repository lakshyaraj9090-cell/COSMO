"""Native, offline Qwen3 chat using the adjacent GGUF model."""
import os
import queue
import re
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from chat_ui import ChatLayout
from attachments import read_attachment
from vision_runtime import available as vision_available, stream_vision
from local_models import MODELS

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / 'qwen3-4b.gguf'
CONTEXT = 4096
SYSTEM = 'You are a helpful, concise coding assistant. Provide correct code and clear explanations.'
BG, PANEL, FIELD = '#10151e', '#192231', '#202c3c'
FG, MUTED, ACCENT = '#e5edf7', '#9aacc3', '#6ee7c5'


def open_local_model(name):
    """Open one model and prepare its optional chat handlers."""
    path = MODELS[name]
    if not path.is_file():
        raise FileNotFoundError(f'Missing model: {path}')
    from llama_cpp import Llama
    model = Llama(model_path=str(path), n_ctx=CONTEXT,
                  n_threads=max(1, min(8, (os.cpu_count() or 4) // 2)),
                  n_batch=256, verbose=False)
    try:
        handlers = {}
        if name == 'Qwen3.5 4B':
            from llama_cpp.llama_chat_format import Jinja2ChatFormatter
            template = model.metadata['tokenizer.chat_template']
            def token_text(token):
                return model.detokenize([token], special=True).decode('utf-8') if token >= 0 else ''
            for thinking in (False, True):
                prefix = '{% set enable_thinking = ' + ('true' if thinking else 'false') + ' %}'
                handlers[thinking] = Jinja2ChatFormatter(
                    template=prefix + template, eos_token=token_text(model.token_eos()),
                    bos_token=token_text(model.token_bos()),
                    stop_token_ids=[model.token_eos()]).to_chat_handler()
        return model, handlers
    except Exception:
        model.close()
        raise


def set_windows_app_identity():
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        setter = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        setter.argtypes = [wintypes.LPCWSTR]
        setter.restype = ctypes.c_long
        setter('COSMO.LocalAI.Desktop')


def set_windows_window_icon(root):
    if os.name != 'nt' or not (ROOT / 'cosmo.ico').is_file():
        return
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.GetParent.argtypes = [wintypes.HWND]
    user32.GetParent.restype = wintypes.HWND
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                 ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    root.update_idletasks()
    hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
    # Keep the icon handles alive for the lifetime of the window.
    root._native_icons = []
    for size, kind in ((32, 1), (16, 0)):
        icon = user32.LoadImageW(None, str(ROOT / 'cosmo.ico'), 1, size, size, 0x10)
        if icon:
            root._native_icons.append(icon)
            user32.SendMessageW(hwnd, 0x0080, kind, icon)


class ChatApp(ChatLayout):
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.model = None
        self.attachments = []
        self.active_model = None
        self.loading = True
        self.model_names = [name for name, path in MODELS.items() if path.is_file()] or list(MODELS)
        self.model_choice = tk.StringVar(root, value=self.model_names[0])
        self.think_handlers = {}
        self.messages = [{'role': 'system', 'content': SYSTEM}]
        self.busy = False
        root.title('COSMO')
        if (ROOT / 'cosmo.ico').is_file():
            root.iconbitmap(str(ROOT / 'cosmo.ico'))
        set_windows_window_icon(root)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.icon_png = ROOT / 'cosmo-icon.png'
        self.system_prompt = SYSTEM
        self.build_layout()
        threading.Thread(target=self.load_model, args=(self.model_choice.get(),), daemon=True).start()
        root.after(50, self.poll)

    def button(self, parent, label, action, accent=False):
        return tk.Button(parent, text=label, command=action, relief='flat', borderwidth=0,
                         padx=14, pady=7, bg=ACCENT if accent else FIELD,
                         fg=BG if accent else FG, activebackground=ACCENT, activeforeground=BG,
                         font=('Segoe UI', 10, 'bold' if accent else 'normal'), cursor='hand2')

    def append(self, value, tag=None):
        self.transcript.append((value, tag))
        self.chat.configure(state='normal')
        self.chat.insert('end', value, tag or ())
        self.chat.see('end')
        self.chat.configure(state='disabled')

    def note(self, value):
        self.append(value, 'note')

    def load_model(self, name, previous=None):
        try:
            if previous is not None:
                previous.close()
            self.think_handlers = {}
            self.model, self.think_handlers = open_local_model(name)
            self.events.put(('ready', name))
        except Exception as exc:
            self.events.put(('error_load', str(exc)))

    def change_model(self, name):
        if self.loading or self.busy:
            self.model_choice.set(self.active_model or self.model_names[0])
            return
        if name == self.active_model:
            return
        pending = self.attachments
        self.reset()
        self.attachments = pending
        self.update_attachments()
        previous, self.model = self.model, None
        self.active_model = None
        self.loading = True
        self.send.configure(state='disabled')
        self.status.configure(text='LOADING…')
        threading.Thread(target=self.load_model, args=(name, previous), daemon=True).start()

    def enter(self, event):
        if event.state & 1:
            return None
        self.send_message()
        return 'break'

    def reset(self):
        super().reset()

    def copy_reply(self):
        for msg in reversed(self.messages):
            if msg['role'] == 'assistant':
                self.root.clipboard_clear()
                self.root.clipboard_append(msg['content'])
                return

    def attach_files(self):
        if self.busy:
            return
        files = filedialog.askopenfilenames(
            parent=self.root, title='Attach files for analysis',
            filetypes=[('Documents, code and images',
                        '*.pdf *.txt *.py *.pyw *.md *.rst *.c *.h *.cpp *.hpp *.ino *.js *.ts *.java *.cs *.rs *.go *.json *.csv *.tsv *.yaml *.yml *.toml *.ini *.xml *.html *.css *.sql *.log *.sh *.ps1 *.ipynb *.vhd *.v *.sv *.docx *.pptx *.xlsx *.jpg *.jpeg *.png *.webp *.bmp *.gif *.tif *.tiff'),
                       ('All files', '*.*')])
        errors = []
        for filename in files:
            try:
                item = read_attachment(filename)
                if sum(len(a.images) for a in self.attachments) + len(item.images) > 2:
                    raise ValueError('Attach at most two images or scanned PDF pages per message.')
                self.attachments.append(item)
            except Exception as exc:
                errors.append(f'{os.path.basename(filename)}: {exc}')
        self.update_attachments()
        if errors:
            messagebox.showwarning('Some files could not be attached', '\n'.join(errors), parent=self.root)
        self.input.focus_set()

    def manage_attachments(self):
        if not self.attachments:
            return
        dialog = tk.Toplevel(self.root)
        dialog.title('Attached files')
        dialog.transient(self.root)
        dialog.geometry('420x250')
        listing = tk.Listbox(dialog, font=('Segoe UI', 11))
        listing.pack(fill='both', expand=True, padx=12, pady=12)
        for item in self.attachments:
            listing.insert('end', item.name)
        def remove():
            selection = listing.curselection()
            if selection:
                del self.attachments[selection[0]]
                listing.delete(selection[0])
                self.update_attachments()
        buttons = tk.Frame(dialog)
        buttons.pack(fill='x', padx=12, pady=(0, 12))
        tk.Button(buttons, text='Remove selected', command=remove).pack(side='left')
        tk.Button(buttons, text='Done', command=dialog.destroy).pack(side='right')
        dialog.grab_set()

    def prepare_attachment_prompt(self, question):
        sections = [f'--- {a.name} ---\n{a.text}' for a in self.attachments if a.text]
        if not sections:
            return question, False
        prefix = question + '\n\nAttached reference files:\n'
        body = '\n\n'.join(sections)
        def count(value):
            return len(self.model.tokenize(value.encode('utf-8')))
        if count(prefix + body) <= 2800:
            return prefix + body, False
        low, high = 0, len(body)
        while low < high:
            middle = (low + high + 1) // 2
            if count(prefix + body[:middle] + '\n[Attachment text truncated.]') <= 2800:
                low = middle
            else:
                high = middle - 1
        return prefix + body[:low] + '\n[Attachment text truncated.]', True

    def send_message(self):
        if self.busy or self.model is None:
            return
        value = self.input.get('1.0', 'end').strip()
        if not value and not self.attachments:
            return
        value = value or 'Analyze the attached files and summarize the key points.'
        images = [image for item in self.attachments for image in item.images]
        if images and (self.active_model != 'Qwen3.5 4B' or not vision_available()):
            messagebox.showwarning('Vision model required',
                'Select Qwen3.5 4B and ensure the local vision runtime is installed to analyze images.',
                parent=self.root)
            return
        model_value, truncated = self.prepare_attachment_prompt(value)
        if truncated and not messagebox.askyesno('Attachment length',
                'The files exceed the chat context. Analyze the first part of their extracted text?',
                parent=self.root):
            return
        # Reserve room for the response and chat-template formatting.
        if len(self.model.tokenize(value.encode('utf-8'))) > CONTEXT - 1200:
            messagebox.showwarning('Message too long', 'Please shorten your message to fit the context window.')
            return
        self.input.delete('1.0', 'end')
        self.update_placeholder()
        self.ensure_session(value)
        self.append('\nYOU\n', 'user')
        self.append(value + '\n')
        if self.attachments:
            self.note('Attached: ' + ', '.join(a.name for a in self.attachments) + '\n')
        self.attachments = []
        self.update_attachments()
        self.append('\n' + (self.active_model or 'ASSISTANT').upper() + '\n', 'assistant')
        self.busy = True
        self.cancel.clear()
        self.send.configure(state='disabled')
        self.new.configure(state='disabled')
        self.stop.configure(state='normal')
        self.status.configure(text='Generating…')
        thinking = self.think.get()
        threading.Thread(target=self.generate, args=(model_value, thinking, images), daemon=True).start()

    def generate(self, value, thinking, images=None):
        reply = ''
        pending = ''
        filtering = not thinking
        try:
            history = list(self.messages)
            if self.active_model == 'Qwen3.5 4B':
                self.model.chat_handler = self.think_handlers[thinking]
                history.append({'role': 'user', 'content': value})
                if thinking:
                    reply = '<think>\n'
                    self.events.put(('chunk', reply))
            else:
                self.model.chat_handler = None
                suffix = ('\n/think' if thinking else '\n/no_think') if self.active_model == 'Qwen3 4B' else ''
                history.append({'role': 'user', 'content': value + suffix})
            def size():
                return sum(len(self.model.tokenize(m['content'].encode('utf-8'))) + 16 for m in history)
            while len(history) > 2 and size() > CONTEXT - 900:
                del history[1:3]
            vision = None
            restore_model = None
            if images:
                self.events.put(('status', 'LOADING VISION…'))
                # The vision server loads the same weights. Release the text
                # runtime first so only one model is resident at a time.
                restore_model = self.active_model
                self.think_handlers = {}
                self.model.close()
                self.model = None
                vision = stream_vision(history, images, thinking, self.cancel)
                stream = ({'choices': [{'delta': {'content': part}}]}
                          for part in vision)
            else:
                stream = self.model.create_chat_completion(messages=history, stream=True,
                             temperature=0.6 if thinking else 0.2, max_tokens=768)
            try:
                for chunk in stream:
                    if self.cancel.is_set():
                        break
                    delta = chunk['choices'][0].get('delta', {})
                    piece = delta.get('content') or ''
                    if piece:
                        reply += piece
                        if filtering:
                            pending += piece
                            start = pending.lstrip()
                            if '<think>'.startswith(start):
                                continue
                            if start.startswith('<think>'):
                                if '</think>' not in start:
                                    continue
                                pending = start.split('</think>', 1)[1].lstrip()
                                piece, pending = pending, ''
                                filtering = False
                            else:
                                filtering = False
                                piece, pending = pending, ''
                        if piece:
                            self.events.put(('chunk', piece))
            finally:
                try:
                    stream.close()
                    if vision is not None:
                        vision.close()
                finally:
                    if restore_model:
                        try:
                            self.model, self.think_handlers = open_local_model(restore_model)
                        except Exception as exc:
                            self.events.put(('error_load', f'Could not reload model: {exc}'))
                            raise
            # Retain only the context actually sent and the user's original text.
            history[-1] = {'role': 'user', 'content': value}
            cleaned = re.sub(r'<think>.*?</think>\s*', '', reply, flags=re.S).strip()
            if cleaned and not cleaned.startswith('<think>'):
                self.messages = history + [{'role': 'assistant', 'content': cleaned}]
        except Exception as exc:
            self.events.put(('error', str(exc)))
        finally:
            self.events.put(('done', self.cancel.is_set()))

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == 'ready':
                    self.loading = False
                    self.active_model = value
                    self.model_choice.set(value)
                    self.status.configure(text='● OFFLINE')
                    self.send.configure(state='normal')
                    self.input.focus_set()
                elif kind == 'error_load':
                    self.loading = False
                    self.status.configure(text='Model unavailable')
                    self.welcome = False
                    self.layout_main()
                    self.note('\nCould not load model: ' + value + '\n')
                elif kind == 'chunk':
                    self.append(value)
                elif kind == 'status':
                    self.status.configure(text=value)
                elif kind == 'error':
                    self.note('\nGeneration error: ' + value + '\n')
                elif kind == 'done':
                    self.busy = False
                    self.note('\n[Stopped]\n' if value else '\n')
                    self.status.configure(text='● OFFLINE')
                    self.send.configure(state='normal')
                    self.new.configure(state='normal')
                    self.stop.configure(state='disabled')
        except queue.Empty:
            pass
        self.root.after(50, self.poll)

    def close(self):
        self.cancel.set()
        self.root.destroy()


if __name__ == '__main__':
    set_windows_app_identity()
    window = tk.Tk()
    ChatApp(window)
    window.mainloop()
