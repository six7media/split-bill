#!/usr/bin/env python3
"""Probe a deployed web route for launch basics (register row D-12); a non-zero exit means a failure.

Standard library only. Run against the deployed URL, never a production site you weren't asked to touch:
    python3 scripts/site_baseline.py --url https://<demo domain>/<slug>/ --demo
    python3 scripts/site_baseline.py --url https://<production domain>/ --public-content --json site-baseline.json

Every web project gets the base checks. ``--public-content`` adds the search checks for public content
sites (``web.public_content`` in the manifest). ``--demo`` expects the demo host's noindex header.
"""
import argparse
import datetime as dt
from html.parser import HTMLParser
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET

AGENT = 'site-baseline/1.0 (+https://github.com/six7media)'
SECURITY_HEADERS = ['x-content-type-options', 'referrer-policy', 'permissions-policy']
SENSITIVE = {'.git/HEAD': r'^ref:', '.git/config': r'\[core\]', '.env': r'^[A-Z_]+=', '.DS_Store': r'Bud1',
             'server-status': r'Apache Server Status', 'phpinfo.php': r'phpinfo'}
PLACEHOLDER = re.compile(r'lorem ipsum|\bTODO\b|\bTBD\b|\bFIXME\b|placeholder text|your company name|'
                         r'example\.com|555-0\d\d\d|xxx-xxx', re.I)
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
COPYRIGHT = re.compile(r'(?:©|&copy;|copyright)\s*(?:\d{4}\s*[-–]\s*)?(\d{4})', re.I)


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.links, self.meta, self.icons, self.canonical = '', [], {}, [], None
        self.jsonld, self.text, self.assets = [], [], []
        self._in_title = self._in_jsonld = False
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = {k: v or '' for k, v in attrs}
        if tag == 'title':
            self._in_title = True
        elif tag == 'a' and attrs.get('href'):
            self.links.append(attrs['href'])
        elif tag == 'meta' and attrs.get('name'):
            self.meta[attrs['name'].lower()] = attrs.get('content', '')
        elif tag == 'link':
            rel = attrs.get('rel', '').lower()
            if 'icon' in rel:
                self.icons.append(attrs.get('href', ''))
            if rel == 'canonical':
                self.canonical = attrs.get('href')
        elif tag == 'script' and attrs.get('type') == 'application/ld+json':
            self._in_jsonld = True
            self.jsonld.append('')
        elif tag in {'script', 'style'}:
            self._skip += 1
        if tag in {'script', 'img', 'source', 'video', 'audio', 'iframe'} and attrs.get('src'):
            self.assets.append(attrs['src'])
        if tag == 'link' and attrs.get('href') and attrs.get('rel', '').lower() != 'canonical':
            self.assets.append(attrs['href'])

    def handle_endtag(self, tag):
        if tag == 'title':
            self._in_title = False
        elif tag == 'script' and self._in_jsonld:
            self._in_jsonld = False
        elif tag in {'script', 'style'} and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif self._in_jsonld:
            self.jsonld[-1] += data
        elif not self._skip:
            self.text.append(data)


def fetch(url, method='GET', timeout=15):
    """(status, headers, body text); status 0 when the request failed outright."""
    if urllib.parse.urlsplit(url).scheme not in ('http', 'https'):  # a page's link could say file://
        return 0, {}, ''
    request = urllib.request.Request(url, method=method, headers={'User-Agent': AGENT})
    try:
        # http and https only, checked above.
        # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(2_000_000).decode('utf-8', 'replace') if method == 'GET' else ''
            return response.status, {k.lower(): v for k, v in response.headers.items()}, body
    except urllib.error.HTTPError as error:
        body = error.read(200_000).decode('utf-8', 'replace') if method == 'GET' else ''
        return error.code, {k.lower(): v for k, v in error.headers.items()}, body
    except (urllib.error.URLError, OSError, ValueError):
        return 0, {}, ''


def parse(body):
    page = Page()
    page.feed(body)
    return page


class Report:
    def __init__(self):
        self.rows = []

    def add(self, check, result, detail=''):
        self.rows.append({'check': check, 'result': result, 'detail': detail})

    def failed(self):
        return any(row['result'] == 'fail' for row in self.rows)


def crawl(base, limit):
    """Same-origin pages under the base path, breadth first."""
    seen, queue, pages = set(), [base], {}
    prefix = base if base.endswith('/') else base.rsplit('/', 1)[0] + '/'
    while queue and len(pages) < limit:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        status, headers, body = fetch(url)
        pages[url] = (status, headers, body)
        if status == 200 and 'html' in headers.get('content-type', ''):
            for href in parse(body).links:
                target = urllib.parse.urljoin(url, href).split('#')[0]
                if target.startswith(prefix) and target not in seen:
                    queue.append(target)
    return pages


def base_checks(report, base, pages, demo, year):
    status, headers, body = pages[base]
    report.add('reachable', 'pass' if status == 200 else 'fail', f'HTTP {status}')
    if status != 200:
        return
    missing = [h for h in SECURITY_HEADERS if h not in headers]
    if base.startswith('https:') and 'strict-transport-security' not in headers:
        missing.append('strict-transport-security')
    if 'x-frame-options' not in headers and 'frame-ancestors' not in headers.get('content-security-policy', ''):
        missing.append('x-frame-options or CSP frame-ancestors')
    report.add('security-headers', 'fail' if missing else 'pass', ', '.join(missing) or 'all present')
    report.add('content-security-policy', 'pass' if 'content-security-policy' in headers else 'warn',
               'present' if 'content-security-policy' in headers else 'missing; set one per project')
    if 'server' in headers and re.search(r'\d', headers['server']):
        report.add('server-version-hidden', 'warn', f'Server header shows {headers["server"]}')
    if demo:
        tag = headers.get('x-robots-tag', '')
        report.add('demo-noindex', 'pass' if 'noindex' in tag else 'fail', tag or 'X-Robots-Tag missing')
    exposed = []
    root = base if base.endswith('/') else base + '/'
    for path, pattern in SENSITIVE.items():
        code, _, text = fetch(urllib.parse.urljoin(root, path))
        if code == 200 and re.search(pattern, text[:2000], re.M):
            exposed.append(path)
    report.add('nothing-sensitive-served', 'fail' if exposed else 'pass', ', '.join(exposed) or 'none exposed')
    listings = [u for u, (c, _, b) in pages.items() if c == 200 and re.search(r'<title>\s*Index of /', b, re.I)]
    report.add('no-directory-listing', 'fail' if listings else 'pass', ', '.join(listings[:5]) or 'none found')
    code, _, text = fetch(urllib.parse.urljoin(root, f'kupo-baseline-{uuid.uuid4().hex[:8]}'))
    report.add('custom-404', 'pass' if code == 404 and '<title' in text.lower() else 'fail',
               f'HTTP {code}' + ('' if '<title' in text.lower() else ', no page title'))
    html_pages = {u: parse(b) for u, (c, h, b) in pages.items() if c == 200 and 'html' in h.get('content-type', '')}
    untitled = [u for u, p in html_pages.items() if not p.title.strip()]
    report.add('page-titles', 'fail' if untitled else 'pass', ', '.join(untitled[:5]) or f'{len(html_pages)} pages titled')
    home = html_pages.get(base)
    icon_ok = bool(home and home.icons) or fetch(urllib.parse.urljoin(base, '/favicon.ico'), 'HEAD')[0] == 200
    report.add('favicon', 'pass' if icon_ok else 'fail', 'found' if icon_ok else 'no icon link or /favicon.ico')
    broken = []
    for url, page in html_pages.items():
        for href in page.links:
            target = urllib.parse.urljoin(url, href).split('#')[0]
            if target.startswith(('http:', 'https:')) and target not in pages:
                code = fetch(target, 'HEAD')[0]
                if code in (405, 403, 0):
                    code = fetch(target)[0]
                pages[target] = (code, {}, '')
            code = pages.get(target, (200,))[0]
            if target.startswith(('http:', 'https:')) and (code == 0 or code >= 400):
                broken.append(f'{target} ({code})')
    report.add('working-links', 'fail' if broken else 'pass', '; '.join(sorted(set(broken))[:10]) or 'no broken links')
    texts = {u: ' '.join(p.text) for u, p in html_pages.items()}
    placeholders = [u for u, t in texts.items() if PLACEHOLDER.search(t)]
    report.add('no-placeholder-text', 'fail' if placeholders else 'pass', ', '.join(placeholders[:5]) or 'none found')
    years = {int(y) for t in texts.values() for y in COPYRIGHT.findall(t)}
    if years:
        report.add('copyright-year', 'pass' if max(years) == year else 'fail', f'latest {max(years)}, expected {year}')
    else:
        report.add('copyright-year', 'warn', 'no copyright notice found')
    bad = [h for p in html_pages.values() for h in p.links
           if (h.startswith('tel:') and not re.fullmatch(r'tel:\+?[\d\-. ()]{5,}', h))
           or (h.startswith('mailto:') and '@' not in h)]
    unlinked = {e for u, t in texts.items() for e in EMAIL.findall(t)
                if not any(h.startswith('mailto:') and e in h for h in html_pages[u].links)}
    report.add('tel-and-mailto-links', 'fail' if bad or unlinked else 'pass',
               '; '.join(bad[:5] + sorted(unlinked)[:5]) or 'well formed')


def subpath_checks(report, base, pages):
    """A demo under a base path keeps its assets, cookies and service workers inside that path (B48)."""
    split = urllib.parse.urlsplit(base)
    prefix = split.path if split.path.endswith('/') else split.path.rsplit('/', 1)[0] + '/'
    if prefix == '/':
        return
    escaped, outside_links, cookies, workers = set(), set(), set(), set()
    for url, (status, headers, body) in pages.items():
        for path in re.findall(r'(?i)\bpath=([^;,\s]+)', headers.get('set-cookie', '')):
            if not (path.rstrip('/') + '/').startswith(prefix):
                cookies.add(path)
        if status != 200 or 'html' not in headers.get('content-type', ''):
            continue
        page = parse(body)
        icons = set(page.icons)
        for refs, bucket in (([a for a in page.assets if a not in icons], escaped), (page.links + page.icons, outside_links)):
            for ref in refs:
                target = urllib.parse.urlsplit(urllib.parse.urljoin(url, ref))
                if target.netloc == split.netloc and not target.path.startswith(prefix):
                    bucket.add(ref)
        for script, scope in re.findall(r"serviceWorker\.register\(\s*['\"]([^'\"]+)['\"](?:\s*,\s*\{[^}]*scope\s*:\s*['\"]([^'\"]+))?", body):
            where = urllib.parse.urlsplit(urllib.parse.urljoin(url, scope or script.rsplit('/', 1)[0] + '/')).path
            if not where.startswith(prefix):
                workers.add(where)
    report.add('subpath: assets load from under the base path', 'fail' if escaped else 'pass', ', '.join(sorted(escaped)[:5]))
    report.add('subpath: links leaving the base path', 'warn' if outside_links else 'pass',
               ', '.join(sorted(outside_links)[:5]) + (' (intended?)' if outside_links else ''))
    report.add('subpath: cookies scoped to the base path', 'fail' if cookies else 'pass', ', '.join(sorted(cookies)))
    report.add('subpath: service workers scoped to the base path', 'fail' if workers else 'pass', ', '.join(sorted(workers)))


def public_checks(report, base, pages):
    html_pages = {u: parse(b) for u, (c, h, b) in pages.items() if c == 200 and 'html' in h.get('content-type', '')}
    descriptions = [p.meta.get('description', '').strip() for p in html_pages.values()]
    missing = [u for u, p in html_pages.items() if not p.meta.get('description', '').strip()]
    duplicates = len(descriptions) - len(set(descriptions))
    report.add('meta-descriptions', 'fail' if missing or duplicates else 'pass',
               ', '.join(missing[:5]) or (f'{duplicates} duplicates' if duplicates else 'unique on every page'))
    no_canonical = [u for u, p in html_pages.items() if not p.canonical]
    report.add('canonical-tags', 'fail' if no_canonical else 'pass', ', '.join(no_canonical[:5]) or 'present')
    broken_ld, found = [], 0
    for url, page in html_pages.items():
        for block in page.jsonld:
            found += 1
            try:
                json.loads(block)
            except ValueError:
                broken_ld.append(url)
    report.add('json-ld', 'fail' if broken_ld or not found else 'pass',
               ', '.join(broken_ld[:5]) or (f'{found} blocks parse' if found else 'no JSON-LD found'))
    host = urllib.parse.urljoin(base, '/')
    code, _, robots = fetch(host + 'robots.txt')
    blocks_all = bool(re.search(r'User-agent:\s*\*\s*\n\s*Disallow:\s*/\s*$', robots, re.I | re.M))
    report.add('robots-txt', 'pass' if code == 200 and not blocks_all else 'fail',
               f'HTTP {code}' + (', disallows everything' if blocks_all else ''))
    sitemap = (re.findall(r'^Sitemap:\s*(\S+)', robots, re.I | re.M) or [host + 'sitemap.xml'])[0]
    code, _, xml = fetch(sitemap)
    try:
        ok = code == 200 and ET.fromstring(xml) is not None
    except ET.ParseError:
        ok = False
    report.add('sitemap', 'pass' if ok else 'fail', f'{sitemap} HTTP {code}')
    code = fetch(host + 'llms.txt')[0]
    report.add('llms-txt', 'pass' if code == 200 else 'fail', f'HTTP {code}')
    lighthouse = shutil.which('lighthouse')
    if not lighthouse:
        report.add('lighthouse', 'warn', 'not run: lighthouse is not installed on this machine')
        return
    try:
        result = subprocess.run([lighthouse, base, '--output=json', '--quiet', '--chrome-flags=--headless=new'],
                                capture_output=True, text=True, timeout=240)
        scores = {k: round(v['score'] * 100) for k, v in json.loads(result.stdout)['categories'].items()
                  if v.get('score') is not None}
        low = {k: v for k, v in scores.items() if v < 90}
        report.add('lighthouse', 'warn' if low else 'pass', json.dumps(scores))
    except (subprocess.TimeoutExpired, ValueError, KeyError) as exc:
        report.add('lighthouse', 'warn', f'not run: {exc}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--url', required=True, help='the deployed route, ending in / for a base path')
    parser.add_argument('--public-content', action='store_true', help='also run the search checks')
    parser.add_argument('--demo', action='store_true', help='expect the demo host noindex header')
    parser.add_argument('--max-pages', type=int, default=30)
    parser.add_argument('--json', help='write the results to this file')
    args = parser.parse_args(argv)
    if not args.url.startswith(('http://', 'https://')):
        parser.error('--url must start with http:// or https://')
    report = Report()
    pages = crawl(args.url, args.max_pages)
    base_checks(report, args.url, pages, args.demo, dt.date.today().year)
    subpath_checks(report, args.url, pages)
    if args.public_content and pages[args.url][0] == 200:
        public_checks(report, args.url, pages)
    for row in report.rows:
        print(f'{row["result"].upper():4} {row["check"]}: {row["detail"]}')
    if args.json:
        with open(args.json, 'w') as stream:
            json.dump({'url': args.url, 'ran_at': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
                       'results': report.rows}, stream, indent=2)
    return 1 if report.failed() else 0


if __name__ == '__main__':
    raise SystemExit(main())
