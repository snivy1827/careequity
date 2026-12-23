import json
import unittest
from unittest.mock import patch
from publication import done, datetime, TZ, W


class RetryTests(unittest.TestCase):
    @patch('publication.published', return_value=True)
    def test_skip_only_verified_schedule(self, public):
        now = datetime(2026, 12, 23, 16, 23, tzinfo=TZ)
        def check(event='schedule', when=now, ledger='{"2026-W52":{}}'):
            return done({'source.json': json.dumps(dict(
                event=event, checked=now.isoformat(), week='2026-W50')),
                'archive.json': ledger}, when)
        self.assertFalse(check('workflow_dispatch'))
        self.assertFalse(check(when=now+W))
        self.assertFalse(check(ledger='{}'))
        public.assert_not_called()
        self.assertTrue(check())
        self.assertTrue(check(when=now+W/7))
        public.return_value = False
        self.assertFalse(check())
