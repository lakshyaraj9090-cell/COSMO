"""Check model release ordering without loading large weights."""
import unittest
from unittest.mock import patch

from galaxy_backend import Engine


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        events = self.events

        class Model:
            def close(self):
                events.append('text closed')

            def tokenize(self, text):
                return list(text)

        self.model = Model()
        self.engine = Engine()
        self.engine.model = self.model
        self.engine.active_model = 'Test model'

    def test_switch_closes_before_opening(self):
        def open_model(name):
            self.events.append('new opened')
            return self.model, {}

        with patch('local_chat.open_local_model', side_effect=open_model):
            self.engine.load_model('Other model', self.model)
        self.assertEqual(self.events, ['text closed', 'new opened'])

    def test_vision_releases_text_before_start_and_restores_after_exit(self):
        def vision(*args):
            self.events.append('vision started')
            try:
                yield 'Hello'
            finally:
                self.events.append('vision stopped')

        def open_model(name):
            self.events.append('text reopened')
            return self.model, {}

        with patch('local_chat.stream_vision', side_effect=vision), \
                patch('local_chat.open_local_model', side_effect=open_model):
            self.engine.generate('Describe the image', False, ['image'])
        self.assertEqual(self.events, ['text closed', 'vision started', 'vision stopped', 'text reopened'])


if __name__ == '__main__':
    unittest.main()
