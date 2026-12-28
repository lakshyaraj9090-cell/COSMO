"""Headless integration checks for the Galaxy desktop bridge."""
import time
from attachments import Attachment
from galaxy_backend import GalaxyBridge, render_markdown

bridge = GalaxyBridge()
deadline = time.monotonic() + 180
while bridge.state()['loading'] and time.monotonic() < deadline:
    time.sleep(.25)
assert bridge.state()['selected'], bridge.poll()
assert not bridge.state()['loading']
bridge._pending = [Attachment('example.py', 'def square(x):\n    return x * x')]
result = bridge.send('What does this function do? Answer briefly.')
assert 'state' in result, result
while bridge.state()['busy'] and time.monotonic() < deadline:
    time.sleep(.25)
events = bridge.poll()
assert not bridge.state()['busy'], 'Generation timed out'
turn = bridge.state()['turns'][-1]
assert turn['answer'].strip(), events
assert turn['files'] == ['example.py']
assert '<table>' in render_markdown('| A | B |\n|---|---|\n| 1 | 2 |')
fence = chr(96) * 3
assert 'code-block' in render_markdown(fence + 'python\nprint(1)\n' + fence)
assert bridge.feedback(turn['id'], 'up')['turns'][-1]['feedback'] == 'up'
key = bridge.state()['active']
assert bridge.new_chat()['active'] is None
assert bridge.open_chat(key)['turns'][-1]['id'] == turn['id']
bridge._shutdown()
bridge._engine.model.close()
print('Galaxy local inference, attachment, Markdown, feedback and history checks passed.')
