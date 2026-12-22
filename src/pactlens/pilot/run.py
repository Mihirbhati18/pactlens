"""Run from the project root. Offline by default. --live opts into external calls."""
import argparse
import json
from pathlib import Path
from urllib.error import HTTPError

from pactlens.evidence import evidence_ok, norm, read_pdf
from pactlens.pilot.extraction import FIELDS, keyword, live

BASE = Path('data/pilot')


def answer_key():
    labels = json.loads((BASE/'gold.json').read_text(encoding='utf8'))
    result = {}
    for block in (BASE/'source.txt').read_text(encoding='utf8').split('# ')[1:]:
        head, *pages = block.strip().split('@ ')
        key = head.split(' | ')[0]
        bank = {f'{n}.{j}': dict(page=n, quote=item.split(' | ')[1])
                for n, page in enumerate(pages, 1)
                for j, item in enumerate(page.strip().splitlines()[1:], 1)}
        result[key] = {field: bank[label] if label else None
                       for field, label in zip(FIELDS, labels[key], strict=True)}
    if set(result) != set(labels):
        raise ValueError('Labels and fixture inventory differ')
    return result


def judge(pages, expected, actual):
    valid = actual is not None and evidence_ok(pages, actual)
    exact = valid and expected is not None and (
        expected['page'] == actual['page'] and norm(expected['quote']) == norm(actual['quote']))
    return dict(tp=int(exact), fp=int(actual is not None and not exact),
                fn=int(expected is not None and not exact),
                missing_quote=int(actual is not None and not valid),
                returned=int(actual is not None), positive=int(expected is not None))


def metrics(rows):
    totals = {k: sum(row[k] for row in rows) for k in
              ('tp', 'fp', 'fn', 'missing_quote', 'returned', 'positive')}
    tp, fp, fn = (totals[k] for k in ('tp', 'fp', 'fn'))
    def ratio(a, b):
        return round(a/b, 5) if b else None
    return dict(**totals, slots=len(rows), f1=ratio(2*tp, 2*tp+fp+fn),
                precision=ratio(tp, tp+fp), recall=ratio(tp, tp+fn),
                wrong_quote_or_field_rate=ratio(fp, totals['returned']),
                missing_quote_rate=ratio(totals['missing_quote'], totals['returned']),
                coverage=ratio(totals['returned'], len(rows)))


def run(use_live=False):
    rows, calls = [], []
    for key, truth in answer_key().items():
        pages = read_pdf(BASE/(key+'.pdf'))
        methods = {'keyword': keyword(pages)}
        if use_live:
            draft = None
            for name in ('single', 'reviewed'):
                record, hit = live(pages, draft)
                draft = record['answers']
                calls.append(dict(case=key, method=name, cached=hit,
                                  **{k: v for k,v in record.items() if k != 'answers'}))
                methods[name] = draft
        for name, predictions in methods.items():
            for field, answer in predictions.items():
                ok = evidence_ok(pages, answer)
                for check, candidate in [('raw', answer), ('checked', answer if ok else None)]:
                    rows.append(dict(case=key, field=field, method=name+'_'+check,
                                     expected=truth[field], actual=candidate,
                                     **judge(pages, truth[field], candidate)))
    groups = {'all': list(FIELDS), 'cuad_related': list(FIELDS)[:5],
              'commercial': list(FIELDS)[5:], **{k:[k] for k in FIELDS}}
    summary = {}
    for name in sorted({r['method'] for r in rows}):
        summary[name] = {group: metrics([r for r in rows if r['method']==name
                                         and r['field'] in fields])
                         for group, fields in groups.items()}
        print(name, summary[name]['all'])
    report = dict(dataset='5 synthetic development PDFs, no CUAD documents',
                  metrics=summary, calls=calls, rows=rows)
    out = Path('runs')/('live.json' if use_live else 'offline.json')
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding='utf8')
    print('Saved', out)
    return report


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--live', action='store_true', help='Send the five fictional PDFs as text to Groq')
    try:
        run(cli.parse_args().live)
    except HTTPError as e:
        raise SystemExit(f'Provider error {e.code}. No score for incomplete runs. '
                         f'Retry-After: {e.headers.get("Retry-After", "unspecified")}. '
                         'Check access, model availability and quota. Re-run to resume.') from None
