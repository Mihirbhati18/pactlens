"""Simple reference methods. Anything we build has to beat these.

keyword       first matching number for each term, as a careless reader would do it
always_pass   approves everything
always_fail   rejects everything
"""
import re

from pactlens.benchmark.facts import RULES, TERMS, Facts, Policy, commitments, verdicts, yearly_costs
from pactlens.evidence import norm

MONEY = re.compile(r'(?:INR|Rs\.?)\s([\d,]+(?:\.\d+)?)( lakh)?', re.I)


def first(sentences, topic, value):
    """First sentence that mentions the topic and holds a value: (page, sentence, match)."""
    for page, sentence in sentences:
        if re.search(topic, sentence, re.I):
            match = re.search(value, sentence, re.I)
            if match:
                return page, sentence, match
    return None


def read_facts(pages: list[str]) -> tuple[Facts | None, dict]:
    sentences = [(n, s) for n, page in enumerate(pages, 1)
                 for s in re.split(r'(?<!Rs\.)(?<=[a-z%\d]\.)\s+(?=[A-Z\d])', norm(page))]
    hits = {
        'fee': first(sentences, r'year|annual|annum|month', MONEY.pattern),
        'increase': first(sentences, r'rais|rise|increas|index|escalat|price up', r'(\d+(?:\.\d+)?)%'),
        'payment': first(sentences, r'invoice', r'(\d+) days'),
        'uptime': first(sentences, r'availab|uptime|\bup\b', r'(\d+(?:\.\d+)?)%'),
        'term': first(sentences, r'term|contract|period|signing', r'(\d+) months'),
    }
    evidence = {k: dict(page=h[0], quote=h[1]) for k, h in hits.items() if h}
    if not hits['fee']:
        return None, evidence
    match = hits['fee'][2]
    rupees = float(match[1].replace(',', '')) * (100_000 if match[2] else 1)
    if re.search(r'month', hits['fee'][1], re.I):
        rupees *= 12

    def number(key, scale=1):
        return round(float(hits[key][2][1]) * scale) if hits[key] else None

    months = number('term') or 12
    return Facts(base=round(rupees) * 100, extra=0, increase_bp=number('increase', 100),
                 payment_days=number('payment'), uptime_bp=number('uptime', 100),
                 term_months=months if months % 12 == 0 else 12), evidence


def keyword(pages: list[str], policy: Policy, agreed: Facts | None) -> dict:
    facts, found = read_facts(pages)
    if facts is None:
        return dict(rules=dict.fromkeys(RULES, 'unclear'), yearly_costs=None, evidence={},
                    commitments=dict.fromkeys(TERMS, 'unclear') if agreed else None)
    sources = {'annual_cost': ('fee', 'increase', 'term'), 'annual_increase': ('increase',),
               'payment_days': ('payment',), 'uptime': ('uptime',)}
    return dict(rules=verdicts(facts, policy), yearly_costs=yearly_costs(facts),
                commitments=commitments(agreed, facts) if agreed else None,
                evidence={rule: [found[k] for k in keys if k in found] for rule, keys in sources.items()})


def constant(verdict: str, status: str):
    def predict(pages, policy, agreed):
        return dict(rules=dict.fromkeys(RULES, verdict), yearly_costs=None, evidence={},
                    commitments=dict.fromkeys(TERMS, status) if agreed else None)
    return predict


METHODS = {'keyword': keyword, 'always_pass': constant('pass', 'kept'),
           'always_fail': constant('fail', 'changed')}
