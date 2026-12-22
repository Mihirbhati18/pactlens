import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pactlens.evidence import evidence_ok, read_pdf
from pactlens.pilot.extraction import FIELDS, MODEL, live
from pactlens.pilot.run import BASE, answer_key, judge, metrics, run


class Checks(unittest.TestCase):
    def test_labels_exist_in_pdf(self):
        truth = answer_key()
        self.assertEqual(len(truth), 5)
        self.assertEqual(sum(item is not None for t in truth.values() for item in t.values()), 30)
        for key, terms in truth.items():
            pages = read_pdf(BASE / (key + '.pdf'))
            self.assertEqual(len(pages), 2)
            for value in terms.values():
                if value:
                    self.assertTrue(evidence_ok(pages, value), (key, value))

    def test_wrap_and_amount(self):
        pages = ['Fees are INR\n  800,000.']
        self.assertTrue(evidence_ok(pages, dict(page=1, quote='Fees are INR 800,000.')))
        self.assertFalse(evidence_ok(pages, dict(page=1, quote='Fees are INR 80,000.')))

    def test_wrong_page(self):
        for page in (0, 2, 3, True, -1, '1'):
            self.assertFalse(evidence_ok(['A','B'], dict(page=page, quote='A')))

    def test_blank(self):
        self.assertFalse(evidence_ok(['sample'], dict(page=1, quote='  ')))
        self.assertFalse(evidence_ok(['sample'], None))

    def test_valid_but_irrelevant(self):
        actual = dict(page=1, quote='Price is fixed.')
        result = judge(['Price is fixed.'], None, actual)
        self.assertEqual((result['missing_quote'], result['fp']), (0,1))

    def test_wrong_sentence_positive(self):
        result = judge(['A. B.'], dict(page=1,quote='B.'), dict(page=1,quote='A.'))
        self.assertEqual((result['fp'],result['fn']), (1,1))

    def test_no_denominator(self):
        self.assertIsNone(metrics([judge(['A'], None, None)])['f1'])

    def test_rider(self):
        self.assertIn('6%',answer_key()['quartz']['increase']['quote'])
        self.assertEqual(answer_key()['quartz']['increase']['page'], 2)

    def test_mocked_cache(self):
        mock_record = {'model': MODEL, 'choices': [{'finish_reason':'stop',
                       'message':{'content':json.dumps(dict.fromkeys(FIELDS))}}]}
        with tempfile.TemporaryDirectory() as folder, patch.dict('os.environ', {'GROQ_API_KEY':'fake'}), \
                patch('urllib.request.urlopen') as request:
            request.return_value.__enter__.return_value.read.return_value = json.dumps(mock_record)
            r, first = live(['A'], cache_dir=Path(folder))
            _, second = live(['A'], cache_dir=Path(folder))
            _, third = live(['A'], draft=r['answers'], cache_dir=Path(folder))
            self.assertEqual((first,second,third,request.call_count), (False,True,False,2))

    def test_baseline_counts(self):
        with patch('builtins.print'):
            report = run()
        result = report['metrics']['keyword_raw']['all']
        self.assertEqual((result['tp'],result['fp'],result['fn']), (24,11,6))
        self.assertEqual(len(report['rows']), 80)

    def test_mocked_live_rejection(self):
        def predict(pages, draft):
            data = dict.fromkeys(FIELDS)
            data['notice'] = dict(page=1, quote='Invented quote.')
            return dict(answers=data), False
        with patch('pactlens.pilot.run.live',side_effect=predict), patch('builtins.print'), \
                patch('pathlib.Path.write_text'):
            result = run(True)['metrics']
        self.assertEqual(result['single_raw']['all']['missing_quote'],5)
        self.assertEqual(result['reviewed_checked']['all']['returned'],0)
        self.assertEqual(result['reviewed_checked']['all']['fn'],30)
