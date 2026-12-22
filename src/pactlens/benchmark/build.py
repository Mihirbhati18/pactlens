"""Generate the benchmark PDFs and cases.json. Usage: python -m pactlens.benchmark.build"""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from pactlens.benchmark.cases import RUPEE, Case, build_cases
from pactlens.benchmark.facts import commitments, verdicts, yearly_costs
from pactlens.benchmark.wording import COMPONENTS, DISTRACTORS, FILLER, VOICES, WORDS, Voice
from pactlens.evidence import evidence_ok, read_pdf

OUT = Path('data/benchmark')
WIDTH, HEIGHT, MARGIN = 595, 842, 56


def percent(bp: int) -> str:
    return f'{bp / 100:.2f}'.rstrip('0').rstrip('.') + '%'


def money(voice: Voice, paise: int, form: str = 'annual') -> str:
    if form == 'monthly':
        assert paise % (12 * RUPEE) == 0
        paise //= 12
    rupees = paise // RUPEE
    if form == 'lakh':
        text = f'{rupees / 100_000:.3f}'.rstrip('0').rstrip('.')
        assert round(float(text) * 100_000) == rupees
        return f'{voice.money}{text} lakh'
    return voice.money + voice.grouping(rupees)


def core_clauses(case: Case) -> list[tuple[str, str, str]]:
    """The commercial clauses of a case as (slot, heading, text)."""
    v, f, forms = VOICES[case.template], case.facts, case.forms
    out = []

    def add(slot, key, **values):
        heading, text = v.clauses[key]
        out.append((slot, heading, text.format(**values)))

    fee = forms.get('fee', 'annual')
    add('fee', 'fee_monthly' if fee == 'monthly' else 'fee_annual', fee=money(v, f.base, fee))

    extra = forms.get('extra', 'included')
    if extra == 'included':
        add('included', 'included')
    else:
        add('exclusion', 'exclusion')
        add('extra', extra, extra=money(v, f.extra) if f.extra else None)

    form = forms.get('increase', 'pct')
    if form == 'vague':
        add('increase', 'increase_vague')
    else:
        shown = forms.get('increase_first', f.increase_bp)
        add('increase', 'increase_pct',
            inc=WORDS[shown // 100] + ' per cent' if form == 'words' else percent(shown))
        if form == 'override':
            add('increase_override', 'increase_override', inc=percent(f.increase_bp))

    form = forms.get('payment', 'days')
    if form == 'vague':
        add('payment', 'payment_vague')
    else:
        shown = forms.get('payment_first', f.payment_days)
        add('payment', 'payment_days', days=WORDS[shown] if form == 'words' else shown)
        if form == 'override':
            add('payment_override', 'payment_override', days=f.payment_days)

    form = forms.get('uptime', 'pct')
    if form == 'vague':
        add('uptime', 'uptime_vague')
    elif form == 'downtime':
        add('uptime', 'uptime_downtime', down=percent(10_000 - f.uptime_bp))
    elif form != 'missing':
        add('uptime', 'uptime_pct', up=percent(forms.get('uptime_first', f.uptime_bp)))
        if form == 'override':
            add('uptime_override', 'uptime_override', up=percent(f.uptime_bp))

    years = f.term_months // 12
    if forms.get('term') == 'years':
        add('term', 'term_years', years=f'{WORDS[years]} year' + 's' * (years > 1))
    else:
        add('term', 'term_months', months=f.term_months)
    return out


def filler(voice: Voice, rng: random.Random) -> list[tuple[str, str]]:
    names = dict(product=voice.product, supplier=voice.supplier, customer=voice.customer,
                 Supplier=voice.supplier[0].upper() + voice.supplier[1:],
                 Customer=voice.customer[0].upper() + voice.customer[1:])
    items = [(f'{aspect} {c}', ' '.join(rng.choice(options).format(c=c, **names) for options in slots))
             for aspect, slots in FILLER.items() for c in COMPONENTS]
    rng.shuffle(items)
    return items


def arrange(case: Case, padding: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Place commercial clauses among background clauses, at the template's positions."""
    v = VOICES[case.template]
    flip = case.forms.get('order') == 'reversed'
    placed = [(1 - v.position[slot] if flip else v.position[slot], heading, text)
              for slot, heading, text in core_clauses(case)]
    budget = case.policy.max_annual_cost
    numbers = dict(small=money(v, budget // 50), large=money(v, budget * 2))
    placed += [(pos, heading, text.format(**numbers)) for pos, heading, text in DISTRACTORS]
    placed += [((i + .5) / len(padding), heading, text) for i, (heading, text) in enumerate(padding)]
    return [(heading, text) for _, heading, text in sorted(placed, key=lambda item: item[0])]


def paginate(voice: Voice, clauses: list[tuple[str, str]]) -> list[list[tuple[float, bool, str]]]:
    """Lay out clauses, keeping each on one page. Returns (y, bold, line) for each page."""
    lead = voice.size * 1.45
    pages, page, y = [], [], HEIGHT - 150
    for n, (heading, text) in enumerate(clauses, 1):
        lines = simpleSplit(text, voice.font, voice.size, WIDTH - 2 * MARGIN)
        if y - lead * (len(lines) + 1) < 80:
            pages.append(page)
            page, y = [], HEIGHT - 100
        page.append((y, True, f'{voice.number.format(n=n)} {heading}'))
        for line in lines:
            y -= lead
            page.append((y, False, line))
        y -= lead * 2
    return [*pages, page]


def render(case: Case, path: Path) -> None:
    v = VOICES[case.template]
    padding = filler(v, random.Random(case.id))
    count, pages = 0, []
    while count < len(padding) and len(pages) < case.pages:
        count += max(1, 3 * (case.pages - len(pages)) if pages else 4)
        pages = paginate(v, arrange(case, padding[:count]))
    bold = {'Helvetica': 'Helvetica-Bold', 'Times-Roman': 'Times-Bold'}[v.font]
    c = canvas.Canvas(str(path), pagesize=(WIDTH, HEIGHT), invariant=1)
    c.setTitle(f'{v.title} (fictional)')
    for number, page in enumerate(pages, 1):
        c.setFont(bold, 9)
        c.drawString(MARGIN, HEIGHT - 50, f'{v.vendor} | {v.title}')
        c.drawRightString(WIDTH - MARGIN, HEIGHT - 50, 'FICTIONAL TEST DOCUMENT')
        if number == 1:
            c.setFont(bold, 18)
            c.drawString(MARGIN, HEIGHT - 105, v.title)
        for y, is_bold, line in page:
            c.setFont(bold if is_bold else v.font, v.size)
            c.drawString(MARGIN, y, line)
        c.setFont(v.font, 9)
        c.drawRightString(WIDTH - MARGIN, 45, f'Page {number} of {len(pages)}')
        c.showPage()
    c.save()


def decisive_slots(case: Case) -> dict[str, list[str]]:
    """The clauses a reader needs in order to reach each verdict."""
    slots = {slot for slot, _, _ in core_clauses(case)}
    result = {}
    for rule, slot in (('annual_increase', 'increase'), ('payment_days', 'payment'), ('uptime', 'uptime')):
        final = slot + '_override' if slot + '_override' in slots else slot
        result[rule] = [final] if final in slots else []
    costs, limit = yearly_costs(case.facts), case.policy.max_annual_cost
    result['annual_cost'] = ['fee'] + (['extra'] if 'extra' in slots else [])
    if case.facts.increase_bp is None or (costs and costs[0] <= limit and case.facts.term_months > 12):
        result['annual_cost'] += result['annual_increase'] + ['term']
    return result


def build_one(case: Case, out: Path) -> dict:
    path = out / 'pdf' / f'{case.id}.pdf'
    render(case, path)
    pages = read_pdf(path)
    text = {slot: body for slot, _, body in core_clauses(case)}

    def locate(slot):
        found = [n for n in range(1, len(pages) + 1) if evidence_ok(pages, dict(page=n, quote=text[slot]))]
        if len(found) != 1:
            raise ValueError(f'{case.id}: clause {slot} found on pages {found}')
        return dict(page=found[0], quote=text[slot])

    return dict(
        id=case.id, category=case.category, template=case.template, split=case.split, note=case.note,
        pdf=f'pdf/{case.id}.pdf', pages=len(pages), policy=case.policy.__dict__,
        agreed=case.agreed.as_dict() if case.agreed else None,
        answer=dict(
            facts=case.facts.as_dict(), yearly_costs=yearly_costs(case.facts),
            rules=verdicts(case.facts, case.policy),
            commitments=commitments(case.agreed, case.facts) if case.agreed else None,
            evidence={rule: [locate(s) for s in slots] for rule, slots in decisive_slots(case).items()}))


def build(out: Path = OUT, workers: int = 4) -> list[dict]:
    (out / 'pdf').mkdir(parents=True, exist_ok=True)
    cases = build_cases()
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(build_one, cases, [out] * len(cases)))
    (out / 'cases.json').write_text(json.dumps(rows, indent=1) + '\n', encoding='utf8', newline='\n')
    return rows


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', type=Path, default=OUT)
    built = build(cli.parse_args().out)
    lengths = [r['pages'] for r in built]
    print(f'{len(built)} cases, {sum(lengths)} pages, {min(lengths)} to {max(lengths)} pages each')
