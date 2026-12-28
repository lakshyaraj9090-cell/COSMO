"""Offline, pixel-inspired desktop layout for Local Coder."""
import random
import tkinter as tk

PALETTES = {
    'OVERWORLD': dict(base='#1e1c1a', grid='#282522', wood='#4a3525', deep='#38271b',
                      header='#3c2b1e', panel='#2d2d2f', slot='#3b3b3f', field='#232326',
                      edge='#6e6e75', shadow='#151517', accent='#5b9e3e',
                      bright='#91d664', dark='#345c24', highlight='#4adede'),
    'NETHER': dict(base='#180c0e', grid='#271216', wood='#381b20', deep='#241013',
                   header='#2d1519', panel='#291619', slot='#3e2227', field='#1d0f11',
                   edge='#78424b', shadow='#120809', accent='#c75225',
                   bright='#ff9251', dark='#813315', highlight='#f5b82e'),
}
TEXT, MUTED = '#f2f2f0', '#bdb5ac'
FACTS = [
    ('EMBEDDED', 'An ESP32 can run FreeRTOS tasks on two cores on many variants. Some ESP32 variants have only one core.'),
    ('MACHINE LEARNING', 'A validation set helps you choose model settings without tuning directly on your test set.'),
    ('IOT', 'MQTT uses a publish/subscribe pattern. A sensor can publish to a topic without knowing its subscribers.'),
    ('AGENTS', 'A tool-calling agent can request a function by name. Your program decides whether to run it.'),
    ('HARDWARE', 'A pull-up resistor gives a digital input a defined high level when a switch is open.'),
    ('MACHINE LEARNING', 'Quantization reduces the precision of model weights and can make inference use less memory.'),
    ('EMBEDDED', 'I2C typically uses two signal lines, SDA for data and SCL for the clock.'),
    ('IOT', 'A timestamp on every sensor reading makes it easier to detect missing samples.'),
    ('AGENTS', 'An agent loop can observe a tool result, choose another step, and stop when its goal is met.'),
    ('HARDWARE', 'A multimeter in continuity mode can help check whether two points are electrically connected.'),
]


def pixel_block(parent, p, size=38):
    canvas = tk.Canvas(parent, width=size, height=size, bg=p['deep'], bd=0, highlightthickness=0)
    scale = size / 16
    def rect(x, y, w, h, color):
        canvas.create_rectangle(x*scale, y*scale, (x+w)*scale, (y+h)*scale, fill=color, outline='')
    rect(0, 0, 16, 16, '#79553a')
    for x, y, w, h in [(2, 7, 3, 2), (10, 9, 3, 2), (5, 12, 4, 2)]:
        rect(x, y, w, h, '#593d29')
    rect(12, 13, 2, 2, '#9b7250')
    rect(0, 0, 16, 5, p['accent'])
    rect(0, 0, 16, 2, p['bright'])
    for x, h in [(0, 2), (6, 2), (10, 1), (13, 2)]:
        rect(x, 5, 3 if x != 10 else 2, h, p['accent'])
    return canvas


class ChatLayout:
    def build_layout(self):
        if not hasattr(self, 'theme_name'):
            self.theme_name = 'OVERWORLD'
        p = self.palette = PALETTES[self.theme_name]
        if not hasattr(self, '_layout_started'):
            self.root.geometry('1180x760')
            self._layout_started = True
        self.root.minsize(740, 500)
        self.root.configure(bg=p['base'])
        self.sessions, self.transcript, self.session_id = [], [], None
        self.welcome = True
        self.sidebar = tk.Frame(self.root, bg=p['wood'], width=195, bd=2, relief='raised')
        self.sidebar.pack(side='left', fill='y')
        self.sidebar.pack_propagate(False)
        brand = tk.Frame(self.sidebar, bg=p['deep'], padx=10, pady=14)
        brand.pack(fill='x')
        pixel_block(brand, p, 32).pack(side='left', padx=(0, 8))
        tk.Label(brand, text='LOCAL CODER', bg=p['deep'], fg=TEXT,
                 font=('Consolas', 12, 'bold')).pack(side='left')
        self.new = self.stone_button(self.sidebar, '+ NEW CHAT', self.reset, primary=True)
        self.new.pack(fill='x', padx=10, pady=12)
        tk.Label(self.sidebar, text='SAVED THIS SESSION', bg=p['wood'], fg=MUTED,
                 font=('Consolas', 9, 'bold'), anchor='w').pack(fill='x', padx=12, pady=(10, 6))
        self.recent = tk.Listbox(self.sidebar, bg=p['deep'], fg=TEXT, selectbackground=p['accent'],
                                 selectforeground=TEXT, highlightthickness=1, highlightbackground=p['shadow'],
                                 bd=0, activestyle='none', font=('Segoe UI', 10))
        self.recent.pack(fill='both', expand=True, padx=10, pady=(0, 12))
        self.recent.bind('<<ListboxSelect>>', self.select_session)
        foot = tk.Frame(self.sidebar, bg=p['deep'], padx=10, pady=12)
        foot.pack(fill='x')
        tk.Label(foot, text='● LOCAL WORKSPACE', bg=p['deep'], fg=p['highlight'],
                 font=('Consolas', 9, 'bold')).pack(anchor='w')
        tk.Label(foot, text='Offline inference', bg=p['deep'], fg=MUTED,
                 font=('Segoe UI', 9)).pack(anchor='w', pady=(4, 0))

        self.facts_panel = tk.Frame(self.root, bg=p['wood'], width=190, bd=2, relief='raised')
        self.facts_panel.pack(side='right', fill='y')
        self.facts_panel.pack_propagate(False)
        tk.Label(self.facts_panel, text='FIELD NOTES', bg=p['deep'], fg=p['highlight'],
                 font=('Consolas', 12, 'bold'), padx=10, pady=14).pack(fill='x')
        fact_card = tk.Frame(self.facts_panel, bg=p['panel'], bd=2, relief='raised', padx=10, pady=12)
        fact_card.pack(fill='x', padx=9, pady=14)
        tk.Label(fact_card, text='✦ FUN FACT', bg=p['panel'], fg=p['bright'],
                 font=('Consolas', 11, 'bold')).pack(anchor='w')
        self.fact_category = tk.Label(fact_card, bg=p['panel'], fg=p['highlight'],
                                      font=('Consolas', 9, 'bold'), anchor='w')
        self.fact_category.pack(fill='x', pady=(14, 5))
        self.fact_text = tk.Label(fact_card, bg=p['panel'], fg=TEXT, justify='left', wraplength=142,
                                  font=('Segoe UI', 10))
        self.fact_text.pack(fill='x', anchor='w')
        self.stone_button(fact_card, '↻ NEXT FACT', self.next_fact).pack(fill='x', pady=(14, 0))
        self.next_fact()
        tk.Label(self.facts_panel, text='Curated offline facts\nRotate every 45 seconds', bg=p['wood'],
                 fg=MUTED, font=('Segoe UI', 9), justify='left').pack(anchor='w', padx=12)

        self.main = tk.Frame(self.root, bg=p['base'])
        self.main.pack(side='left', fill='both', expand=True)
        self.glow = tk.Canvas(self.main, bg=p['base'], highlightthickness=0, bd=0)
        self.glow.place(x=0, y=0, relwidth=1, relheight=1)
        self.header = tk.Frame(self.main, bg=p['header'], bd=2, relief='raised')
        self.header.place(x=0, y=0, relwidth=1, height=54)
        self.status = tk.Label(self.header, text='Loading model…', bg=p['header'], fg=p['highlight'],
                               font=('Consolas', 9, 'bold'))
        self.status.pack(side='right', padx=10)
        self.theme_button = self.stone_button(self.header, self.theme_name, self.toggle_theme)
        self.theme_button.pack(side='right', padx=6)
        menu = tk.OptionMenu(self.header, self.model_choice, *self.model_names, command=self.change_model)
        menu.configure(bg=p['slot'], fg=TEXT, activebackground=p['accent'], activeforeground=TEXT,
                       highlightthickness=1, highlightbackground=p['edge'], bd=0,
                       font=('Consolas', 9), cursor='hand2')
        menu['menu'].configure(bg=p['slot'], fg=TEXT, activebackground=p['accent'])
        self.model_menu = menu
        menu.pack(side='left', padx=8)
        self.copy = self.stone_button(self.header, 'COPY', self.copy_reply)
        self.copy.pack(side='left')
        self.chat_panel = tk.Frame(self.main, bg=p['panel'], bd=2, relief='sunken')
        self.chat = tk.Text(self.chat_panel, wrap='word', bg=p['panel'], fg=TEXT,
                            insertbackground=TEXT, font=('Segoe UI', 12), relief='flat',
                            padx=18, pady=12, state='disabled', bd=0)
        scroll = tk.Scrollbar(self.chat_panel, command=self.chat.yview, bg=p['slot'],
                              troughcolor=p['deep'], activebackground=p['accent'], bd=0)
        self.chat.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.chat.pack(side='left', fill='both', expand=True)
        self.chat.tag_configure('user', foreground=p['bright'], font=('Consolas', 11, 'bold'))
        self.chat.tag_configure('assistant', foreground=p['highlight'], font=('Consolas', 11, 'bold'))
        self.chat.tag_configure('note', foreground=MUTED, font=('Segoe UI', 10))

        # A detached, beveled composer with a visible shadow and side margins.
        self.composer = tk.Frame(self.main, bg=p['shadow'], padx=3, pady=3)
        self.inner = tk.Frame(self.composer, bg=p['panel'], bd=2, relief='raised')
        self.inner.pack(fill='both', expand=True)
        self.input = tk.Text(self.inner, height=2, bg=p['field'], fg=TEXT, insertbackground=TEXT,
                             font=('Segoe UI', 12), relief='sunken', bd=2, padx=8, pady=5, wrap='word')
        self.input.pack(fill='both', expand=True, padx=8, pady=(8, 0))
        self.attachment_strip = tk.Label(self.inner, bg=p['deep'], fg=p['highlight'],
                                         anchor='w', font=('Consolas', 9), padx=8, pady=4,
                                         cursor='hand2')
        self.attachment_strip.bind('<Button-1>', lambda event: self.manage_attachments())
        self.input.bind('<Return>', self.enter)
        self.input.bind('<KeyRelease>', self.update_placeholder, add='+')
        self.placeholder = tk.Label(self.input, text='Type a message…', bg=p['field'], fg=MUTED,
                                    font=('Segoe UI', 11), cursor='xterm')
        self.placeholder.place(x=9, y=5)
        self.placeholder.bind('<Button-1>', lambda event: self.input.focus_set())
        bar = tk.Frame(self.inner, bg=p['panel'])
        bar.pack(fill='x', padx=8, pady=7)
        self.stone_button(bar, '+ FILE', self.attach_files).pack(side='left', padx=(0, 6))
        self.think = tk.BooleanVar(value=False)
        self.think_button = tk.Checkbutton(bar, text='Thinking', variable=self.think, bg=p['panel'],
                         fg=MUTED, activebackground=p['panel'], activeforeground=TEXT,
                         selectcolor=p['deep'], bd=0, font=('Segoe UI', 9))
        self.think_button.pack(side='left')
        tk.Label(bar, text='Enter to send', bg=p['panel'], fg=MUTED,
                 font=('Consolas', 9)).pack(side='left', padx=5)
        self.send = self.stone_button(bar, 'SEND ▶', self.send_message, primary=True)
        self.send.pack(side='right')
        self.stop = self.stone_button(bar, 'STOP', self.cancel.set)
        self.stop.pack(side='right', padx=6)
        self.stop.configure(state='disabled')
        self.send.configure(state='disabled')
        self.main.bind('<Configure>', self.layout_main)
        self.root.bind('<Configure>', self.resize_facts)
        self.root.after_idle(self.layout_main)
        if not getattr(self, '_fact_timer_started', False):
            self._fact_timer_started = True
            self.root.after(45000, self.rotate_fact)

    def stone_button(self, parent, label, action, primary=False):
        p = self.palette
        return tk.Button(parent, text=label, command=action, bg=p['accent'] if primary else p['slot'],
                         fg=TEXT, activebackground=p['dark'], activeforeground=TEXT,
                         bd=2, relief='raised', padx=8, pady=5, cursor='hand2',
                         font=('Consolas', 10, 'bold'))

    def next_fact(self):
        choices = [f for f in FACTS if f != getattr(self, 'current_fact', None)]
        self.current_fact = random.choice(choices)
        self.fact_category.configure(text=self.current_fact[0])
        self.fact_text.configure(text=self.current_fact[1])

    def rotate_fact(self):
        self.next_fact()
        self.root.after(45000, self.rotate_fact)

    def resize_facts(self, event):
        if event.widget is not self.root or not hasattr(self, 'main'):
            return
        if event.width < 1000 and self.facts_panel.winfo_manager():
            self.facts_panel.pack_forget()
        elif event.width >= 1000 and not self.facts_panel.winfo_manager():
            self.facts_panel.pack(side='right', fill='y', before=self.main)

    def update_placeholder(self, event=None):
        if self.input.get('1.0', 'end').strip():
            self.placeholder.place_forget()
        else:
            self.placeholder.place(x=9, y=5)

    def update_attachments(self):
        if self.attachments:
            names = ', '.join(a.name for a in self.attachments)
            self.attachment_strip.configure(text=('FILES  ' + names)[:90] + '  ·  click to manage')
            self.attachment_strip.pack(fill='x', padx=8, pady=(5, 0), before=self.input)
        else:
            self.attachment_strip.pack_forget()
        self.layout_main()

    def layout_main(self, event=None):
        w, h = self.main.winfo_width(), self.main.winfo_height()
        if w < 20 or h < 20:
            return
        p = self.palette
        composer_height = 150 if self.attachments else 122
        self.glow.delete('all')
        # Stone grid and small pixel clusters are drawn entirely on the device.
        for x in range(0, w, 24):
            self.glow.create_line(x, 54, x, h, fill=p['grid'])
        for y in range(54, h, 24):
            self.glow.create_line(0, y, w, y, fill=p['grid'])
        if self.welcome:
            self.chat_panel.place_forget()
            self.glow.create_text(w/2, h*.32, text='LOCAL CODER', fill=p['bright'],
                                  font=('Consolas', 26, 'bold'))
            self.glow.create_text(w/2, h*.32+40, text='Your offline coding workspace', fill=MUTED,
                                  font=('Segoe UI', 12))
            y = int(h*.43)
        else:
            width = max(200, min(780, w-36))
            self.chat_panel.place(x=(w-width)//2, y=66, width=width, height=max(70, h-composer_height-103))
            y = h-composer_height-21
        width = max(200, min(780, w-36))
        self.composer.place(x=(w-width)//2, y=y, width=width, height=composer_height)
        self.header.lift()

    def save_session(self):
        if self.session_id is not None:
            self.sessions[self.session_id]['messages'] = list(self.messages)
            self.sessions[self.session_id]['transcript'] = list(self.transcript)

    def ensure_session(self, value):
        if self.session_id is None:
            title = ' '.join(value.split())[:22]
            self.session_id = len(self.sessions)
            self.sessions.append({'title': title, 'messages': [], 'transcript': []})
            self.recent.insert('end', title)
            self.recent.selection_clear(0, 'end')
            self.recent.selection_set(self.session_id)
        self.welcome = False
        self.layout_main()

    def select_session(self, event=None):
        selection = self.recent.curselection()
        if self.busy or not selection or selection[0] == self.session_id:
            return
        self.save_session()
        self.session_id = selection[0]
        session = self.sessions[self.session_id]
        self.messages = list(session['messages'])
        self.transcript = list(session['transcript'])
        self.chat.configure(state='normal')
        self.chat.delete('1.0', 'end')
        for value, tag in self.transcript:
            self.chat.insert('end', value, tag or ())
        self.chat.configure(state='disabled')
        self.welcome = False
        self.layout_main()

    def reset(self):
        if self.busy:
            return
        self.save_session()
        self.attachments = []
        self.update_attachments()
        self.session_id, self.transcript = None, []
        self.messages = [{'role': 'system', 'content': self.system_prompt}]
        self.recent.selection_clear(0, 'end')
        self.chat.configure(state='normal')
        self.chat.delete('1.0', 'end')
        self.chat.configure(state='disabled')
        self.welcome = True
        self.layout_main()
        self.input.focus_set()

    def toggle_theme(self):
        if self.busy or self.loading:
            return
        self.save_session()
        sessions, sid, transcript = self.sessions, self.session_id, self.transcript
        messages, welcome = self.messages, self.welcome
        draft, thinking = self.input.get('1.0', 'end'), self.think.get()
        for child in self.root.winfo_children():
            child.destroy()
        self.theme_name = 'NETHER' if self.theme_name == 'OVERWORLD' else 'OVERWORLD'
        self.build_layout()
        self.sessions, self.session_id, self.transcript = sessions, sid, transcript
        self.messages, self.welcome = messages, welcome
        for session in sessions:
            self.recent.insert('end', session['title'])
        if sid is not None:
            self.recent.selection_set(sid)
        self.chat.configure(state='normal')
        for value, tag in transcript:
            self.chat.insert('end', value, tag or ())
        self.chat.configure(state='disabled')
        self.input.insert('1.0', draft.rstrip('\n'))
        self.think.set(thinking)
        self.update_placeholder()
        self.update_attachments()
        self.status.configure(text='● OFFLINE' if self.model else 'MODEL ERROR')
        self.send.configure(state='normal' if self.model else 'disabled')
        self.root.after_idle(self.layout_main)
