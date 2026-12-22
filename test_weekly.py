import unittest
from unittest.mock import patch
from weekly import *

class Tests(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(label(date(2025,12,28)),'2025-W53')
        self.assertEqual(label(date(2026,12,27)),'2026-W52')
        self.assertEqual(label(date(2027,1,3)),'2027-W01')

    def test_lock_and_score(self):
        now=datetime(2026,12,22,9,tzinfo=TZ)
        start=sunday(now.date())
        table={start-W:[300]*19}
        with patch('weekly.issue',return_value={'forecast':[100]*19}):
            book=update(table,{},now,'a')
            before=json.dumps(book)
            self.assertEqual(json.dumps(update(table,book,now,'b')),before)
            table[start+W]=[123]*19
            update(table,book,now+2*W,'c')
            table[start+W]=[999]*19
            update(table,book,now+2*W,'d')
            self.assertEqual(book['2026-W52']['actual'],[123]*19)
            self.assertEqual(book['2026-W52']['source_sha256'],'a')
            self.assertEqual(book['2026-W52']['forecast'],[100]*19)
        with self.assertRaises(ValueError):update({},book,now,'a')

    def test_live(self):
        book=json.loads(Path('archive.json').read_text('utf8'))
        self.assertTrue(book)
        for k,r in book.items():
            d=date.fromisoformat(r['start'])
            self.assertEqual(k,label(d))
            self.assertLess(datetime.fromisoformat(r['issued']).date(),d)
            self.assertEqual(label(d-2*W),r['through'])
            if 'actual' in r:
                self.assertGreater(datetime.fromisoformat(r['observed']).date(),date.fromisoformat(r['end']))
                self.assertTrue(complete(r['actual']))
            self.assertEqual(len(r['forecast']),19)
            self.assertEqual(len(r['teams']),11)
            for i,plan in enumerate(r['teams']):
                self.assertEqual(sum(plan),10)
                self.assertGreaterEqual(sum(plan[j] for j in r['low']),i)
        self.assertEqual(render(book),Path('index.html').read_text('utf8'))
