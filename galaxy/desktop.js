const $ = id => document.getElementById(id);
let api, state, polling = false, changing = false, listening = false, timer;
let followOutput = true;
function atBottom() {
  const chat = $('chat');
  return chat.scrollHeight - chat.clientHeight - chat.scrollTop <= 48;
}
function followLatest() {
  if (followOutput) $('chat').scrollTop = $('chat').scrollHeight;
  $('jump-latest').hidden = followOutput || !state?.busy;
}
const icons = {
  new:'<path d="M12 5H5v14h14v-7M10 14l1-4 7-7 3 3-7 7z"/>',
  collapse:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16"/>',
  expand:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16"/>',
  settings:'<path d="M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z"/><path d="m9 3 1 2h4l1-2 3 2-1 3 3 2 2 1-1 4-3 1-2 3-1 2h-5l-1-3-3-2-3-1 1-4 3-2 1-3z"/>',
  light:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>',
  dark:'<path d="M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z"/>',
  attach:'<path d="m8 14 8-8a4 4 0 0 1 6 6L12 22a6 6 0 0 1-8-8l9-9"/>',
  voice:'<rect x="9" y="3" width="6" height="12" rx="3"/><path d="M6 11a6 6 0 0 0 12 0m-6 6v4m-4 0h8"/>',
  search:'<circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/>'
};
const icon = name => '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">'+icons[name]+'</svg>';
for (const name of ['new','collapse','expand','settings','light','dark','attach','voice']) $(name).innerHTML = icon(name);
document.querySelector('.search-wrap > span').innerHTML = icon('search');

function notice(text) {
  $('notice').textContent = text; $('notice').hidden = false;
  clearTimeout(timer); timer = setTimeout(() => $('notice').hidden = true, 3500);
}
function fillSettings() {
  $('refresh').disabled = state.busy || state.loading;
  $('history-save').checked = state.preferences.save_history;
  $('thinking').checked = state.preferences.thinking;
  $('font').value = state.preferences.font_size;
}
function renderHistory() {
  const query = $('search').value.toLowerCase();
  $('history').replaceChildren();
  const chats = state.chats.filter(c => c.title.toLowerCase().includes(query));
  if (!chats.length) $('history').textContent = 'No conversations found.';
  for (const chat of chats) {
    const b = document.createElement('button'); b.className = 'chat-item' + (chat.id === state.active ? ' active' : ''); b.textContent = chat.title; b.disabled = state.busy;
    b.onclick = async () => { state = await api.open_chat(chat.id); followOutput = true; document.body.classList.remove('mobile-open'); render(); };
    $('history').append(b);
  }
}
function renderFiles() {
  $('files-list').replaceChildren();
  state.pending.forEach((name, i) => {
    const b = document.createElement('button'); b.className = 'chip'; b.textContent = name + ' ×';
    b.title = 'Remove attachment';
    b.onclick = async () => { state = await api.remove_file(i); renderFiles(); };
    $('files-list').append(b);
  });
}
function updateControls() {
  const dark = state.preferences.theme === 'night';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  $('light').classList.toggle('active', !dark); $('dark').classList.toggle('active', dark);
  document.documentElement.style.setProperty('--size', state.preferences.font_size + 'px');
  $('status').textContent = state.loading ? 'Loading model…' : state.busy ? 'Generating…' : state.selected ? 'Offline · Ready' : 'No model selected';
  $('model').replaceChildren();
  for (const name of state.models) {
    const option = document.createElement('option'); option.value = option.textContent = name; $('model').append(option);
  }
  $('model').value = state.selected || ''; $('model').disabled = state.busy || state.loading;
  renderHistory();
  $('send').textContent = state.busy ? '■' : '↑';
  $('send').title = state.busy ? 'Stop generation' : 'Send';
  $('send').setAttribute('aria-label', $('send').title);
  $('send').disabled = state.loading || (!state.selected && !state.busy);
  $('new').disabled = $('attach').disabled = state.busy;
  $('jump-latest').hidden = followOutput || !state.busy;
}
function render() {
  const previousTop = $('chat').scrollTop;
  updateControls();
  const chat = $('chat-inner'); chat.replaceChildren();
  if (!state.turns.length) {
    const welcome = document.createElement('div'); welcome.className = 'welcome';
    welcome.innerHTML = '<img class="cosmo-mark" src="cosmo-icon.png" alt=""><h1 class="welcome-headline">COSMO</h1><p class="welcome-sub">Your private AI workspace. Ask a question to begin.</p>';
    const grid = document.createElement('div'); grid.className = 'suggestion-grid';
    for (const [title, prompt] of [['Generate code','Write a Python function that '],['Explain a concept','Explain this concept with an example: '],['Analyze a file','Analyze the attached file and summarize it.'],['Write something','Help me write ']]) {
      const b = document.createElement('button'); b.className = 'suggestion-card'; b.textContent = title;
      b.onclick = async () => { $('prompt').value = prompt; $('prompt').focus(); resize(); if (title === 'Analyze a file') $('attach').click(); };
      grid.append(b);
    }
    welcome.append(grid); chat.append(welcome);
  }
  state.turns.forEach((turn, i) => {
    const user = document.createElement('div'); user.className = 'user-bubble'; user.textContent = turn.user;
    chat.append(user);
    if (turn.files?.length) {
      const files = document.createElement('div'); files.className = 'chip'; files.textContent = turn.files.join(', '); chat.append(files);
    }
    const answer = document.createElement('div'); answer.className = 'assistant'; chat.append(answer);
    if (state.busy && i === state.turns.length - 1) {
      answer.id = 'live-answer'; answer.textContent = turn.answer || 'Thinking…';
    } else if (turn.answer) {
      format(answer, turn, i);
    }
  });
  if (!followOutput) $('chat').scrollTop = previousTop;
  followLatest(); renderFiles();
}
async function format(answer, turn, index) {
  try {
    let text = turn.answer;
    const thinking = text.match(/^<think>([\s\S]*?)<\/think>\s*/);
    if (thinking) {
      const d = document.createElement('details'), s = document.createElement('summary');
      s.textContent = 'Reasoning'; d.append(s, document.createTextNode(thinking[1])); answer.append(d);
      text = text.slice(thinking[0].length);
    }
    const content = document.createElement('div'); content.innerHTML = await api.markdown(text);
    answer.append(content);
    content.querySelectorAll('.copy-code').forEach(b => b.onclick = () => copy(b.closest('.code-block').querySelector('code').textContent));
    content.querySelectorAll('a').forEach(a => a.onclick = e => { e.preventDefault(); notice(a.getAttribute('href')); });
    const actions = document.createElement('div'); actions.className = 'actions';
    const add = (label, fn) => { const b = document.createElement('button'); b.textContent = label; b.onclick = fn; actions.append(b); };
    add('Copy', () => copy(turn.answer));
    if (index === state.turns.length - 1) add('Regenerate', async () => {
      const result = await api.regenerate(); if (result.error) notice(result.error); else { state = result; followOutput = true; render(); }
    });
    for (const [label, value] of [['Helpful','up'],['Unhelpful','down']]) add(label, async () => {
      state = await api.feedback(turn.id, value); notice('Feedback saved locally');
    });
    answer.append(actions);
  } catch (_) { answer.textContent = turn.answer; }
}
async function copy(text) { await api.copy_text(text); notice('Copied'); }
async function send() {
  if (changing) return;
  if (state.busy) { await api.stop(); return; }
  const text = $('prompt').value;
  if (!text.trim() && !state.pending.length) return;
  changing = true;
  try {
    let result = await api.send(text, state.preferences.thinking, false);
    if (result.confirm_truncate) {
      if (!confirm('Analyze only the first part of the attachment?')) return;
      result = await api.send(text, state.preferences.thinking, true);
    }
    if (result.error) { notice(result.error); return; }
    state = result.state; $('prompt').value = ''; resize(); followOutput = true; render();
  } finally { changing = false; }
}
function resize() {
  const p = $('prompt'); p.style.height = 'auto'; p.style.height = Math.min(p.scrollHeight, 110) + 'px';
}
async function poll() {
  if (!polling && !changing) {
    polling = true;
    try {
      const events = await api.poll(); let refresh = false;
      for (const e of events) {
        if (e.kind === 'chunk') {
          const turn = state.turns[state.turns.length - 1];
          if (turn) turn.answer = (turn.answer || '') + e.value;
        } else if (['ready','done','error'].includes(e.kind)) {
          refresh = true; if (e.kind === 'error') notice(e.value);
        } else if (e.kind === 'voice' || e.kind === 'voice_error') {
          listening = false; $('voice').innerHTML = icon('voice');
          if (e.kind === 'voice') { $('prompt').value += ($('prompt').value ? ' ' : '') + e.value; resize(); }
          else notice(e.value);
        }
      }
      if (refresh) {
        const next = await api.state();
        const live = $('live-answer');
        if (live && state.busy && !next.busy && next.active === state.active) {
          state = next;
          const turn = state.turns[state.turns.length - 1];
          const formatted = document.createElement('div');
          if (turn?.answer) await format(formatted, turn, state.turns.length - 1);
          live.removeAttribute('id'); live.replaceChildren(...formatted.childNodes);
          updateControls(); followLatest();
        } else { state = next; render(); }
      }
      else if ($('live-answer') && state.turns.length) {
        $('live-answer').textContent = state.turns[state.turns.length - 1].answer || 'Thinking…';
        followLatest();
      }
    } finally { polling = false; }
  }
  setTimeout(poll, 100);
}
window.addEventListener('pywebviewready', async () => {
  api = window.pywebview.api; state = await api.state(); render();
  $('chat').addEventListener('scroll', () => { followOutput = atBottom(); $('jump-latest').hidden = followOutput || !state.busy; }, {passive:true});
  $('chat').addEventListener('wheel', e => {
    if (e.deltaY < 0 && state.busy) { followOutput = false; $('jump-latest').hidden = false; }
  }, {passive:true});
  $('jump-latest').onclick = () => { followOutput = true; followLatest(); };
  const toggleSidebar = () => window.innerWidth <= 900
    ? document.body.classList.toggle('mobile-open') : document.body.classList.toggle('sidebar-hidden');
  $('collapse').onclick = $('expand').onclick = toggleSidebar;
  $('backdrop').onclick = () => document.body.classList.remove('mobile-open');
  const openSettings = () => { fillSettings(); $('settings-dialog').showModal(); };
  $('settings').onclick = $('sidebar-settings').onclick = openSettings;
  $('close-settings').onclick = () => $('settings-dialog').close();
  const theme = async value => { state = await api.set_theme(value); render(); };
  $('light').onclick = () => theme('sunset'); $('dark').onclick = () => theme('night');
  $('search').oninput = renderHistory;
  $('new').onclick = $('new-bottom').onclick = async () => { state = await api.new_chat(); followOutput = true; render(); $('prompt').focus(); };
  $('composer').onsubmit = e => { e.preventDefault(); send(); };
  $('prompt').oninput = resize;
  $('prompt').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); } };
  $('attach').onclick = async () => {
    const result = await api.choose_files(false); state = result.state || result; renderFiles();
    if (result.errors?.length) notice(result.errors.join(' · '));
  };
  $('voice').onclick = async () => {
    if (listening) { await api.voice_stop(); listening = false; $('voice').innerHTML = icon('voice'); }
    else { listening = true; $('voice').textContent = '■'; await api.voice_start(); notice('Listening locally…'); }
  };
  $('model').onchange = async () => { state = await api.select_model($('model').value); render(); fillSettings(); };
  $('refresh').onclick = async () => { state = await api.refresh_local_models(); fillSettings(); render(); notice('Models refreshed'); };
  $('save').onclick = async () => {
    state = await api.settings({save_history:$('history-save').checked, thinking:$('thinking').checked, font_size:Number($('font').value)});
    $('settings-dialog').close(); render(); notice('Settings saved');
  };
  const nextFact = async () => { $('fact').textContent = await api.fact($('fact').textContent); };
  $('next-fact').onclick = nextFact; nextFact();
  poll();
});
