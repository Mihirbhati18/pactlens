"""Go through the sample deal on a running server, as a check after starting or deploying it.

Usage: python -m pactlens.web.smoke [http://127.0.0.1:8000]
"""
import json
import sys
import time
import urllib.request
from http.cookiejar import CookieJar


class Browser:
    def __init__(self, base: str):
        self.base = base.rstrip('/')
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base + path, data, {'Content-Type': 'application/json'},
                                         method=method)
        with self.opener.open(request, timeout=90) as response:  # a sleeping free host needs a minute
            text = response.read()
        return json.loads(text) if text else {}

    def site(self) -> None:
        with self.opener.open(self.base + '/', timeout=90) as page:
            if b'<div id="root">' not in page.read():
                raise SystemExit('The site was not served')

    def wait_until_read(self, deal: str, kind: str) -> dict:
        for _ in range(60):
            view = self.call('GET', deal)
            if view[kind]['status'] == 'done':
                return view
            if view[kind]['status'] == 'failed':
                raise SystemExit(f'The {kind} contract was not read: {view[kind]["note"]}')
            time.sleep(1)
        raise SystemExit(f'The {kind} contract was not read in time')


def check(base: str) -> str:
    web = Browser(base)
    web.site()
    deal = '/api/deals/' + web.call('POST', '/api/deals/sample')['id']
    web.wait_until_read(deal, 'first')
    view = web.call('POST', deal + '/negotiation', {})
    while view['negotiation']['status'] != 'agreed':
        step = dict(version=view['negotiation']['version'])
        if view['negotiation']['status'] == 'waiting_for_approval':
            view = web.call('POST', deal + '/negotiation/approve', step | {'name': 'Smoke check'})
        else:
            view = web.call('POST', deal + '/negotiation/practice-reply', step)
    web.call('POST', deal + '/sample-final')
    report = web.wait_until_read(deal, 'final')['report']
    web.call('DELETE', deal)
    found = report['recommendation'], report['impact']['extra_cost']
    if found != ('do_not_approve', 225_000_00):
        raise SystemExit(f'Wrong result: {found}')
    return 'The sample deal works: the broken promise was found, and it costs 2,25,000 rupees'


if __name__ == '__main__':
    print(check(sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8000'))
