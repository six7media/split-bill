#!/usr/bin/env python3
"""Public-source release scan: nothing private goes out with the public source (licensing standard, B33).

Fails on secrets in the tree or history (gitleaks), private addresses, hostnames and paths (from the
installed kit profile, plus Tailscale and private ranges), and runtime data files. Email addresses outside
the allow-list are listed for review. Run it on the exact commit or export you intend to publish.
"""
import argparse
import ipaddress
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = Path.home() / '.config/the-kupo-nut/current/profiles'
IPV4 = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b(?!/\d)')  # a network in CIDR form isn't a host address
EMAIL = re.compile(r'\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b')
RUNTIME = re.compile(r'(\.(sqlite3?|db|dump|bak|log|pem|key|p12|pfx)$|(^|/)\.env$|(^|/)secrets?\.env$)', re.I)
PRIVATE_NETS = [ipaddress.ip_network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '100.64.0.0/10')]
ALLOWED_EMAIL = re.compile(r'@(example\.(com|org|net)|users\.noreply\.github\.com)$|^noreply@', re.I)


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def private_terms(profile_json):
    """Literal strings that must never be published: hosts, addresses and private paths from the profile."""
    terms = set()
    for path in [profile_json] if profile_json else sorted(PROFILE.glob('*/profile.json')):
        data = json.loads(Path(path).read_text())
        for machine in data.get('devices', []) + data.get('servers', []):
            for key in ('tailscale_ip', 'public_ipv4', 'lan_ip'):
                value = str(machine.get(key, '')).split(' ')[0]
                if IPV4.fullmatch(value):
                    terms.add(value)
            terms.update(a for a in machine.get('ssh_aliases', []))
        terms.update(data.get('guard', {}).get('secrets_paths', []))
    return sorted(terms)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--profile-json', help='profile.json to read private terms from (default: the installed kit)')
    parser.add_argument('--allow', action='append', default=[], help='a public string to allow, such as the contact email')
    args = parser.parse_args()
    failures, review = [], []
    if not shutil.which('gitleaks'):
        failures.append('gitleaks is not installed; the secret scan of tree and history did not run')
    elif subprocess.run(['gitleaks', 'git', '--redact', '--no-banner', str(ROOT)]).returncode:
        failures.append('gitleaks found secrets in the tree or history: rotate them first, then publish a clean export')
    terms = [t for t in private_terms(args.profile_json) if t not in args.allow]
    files = [f for f in git('ls-files').splitlines() if f]
    for rel in files:
        if RUNTIME.search(rel) and not rel.endswith(('.env.example', '.example')):
            failures.append(f'runtime or key file in the source: {rel}')
    sources = {rel: (ROOT / rel).read_text(errors='replace') for rel in files if (ROOT / rel).is_file()}
    sources['(history)'] = git('log', '-p', '--all', '--no-color')
    for rel, text in sources.items():
        for term in terms:
            if term in text:
                failures.append(f'private fact {term!r} in {rel}')
        for address in set(IPV4.findall(text)):
            try:
                ip = ipaddress.ip_address(address)
            except ValueError:
                continue
            if any(ip in net for net in PRIVATE_NETS) and address not in args.allow:
                failures.append(f'private address {address} in {rel}')
        for match in {m.group(0) for m in EMAIL.finditer(text)}:
            if not ALLOWED_EMAIL.search(match) and match not in args.allow:
                review.append(f'email {match} in {rel}')
    for line in sorted(set(review)):
        print(f'REVIEW {line}')
    for line in sorted(set(failures)):
        print(f'FAIL {line}')
    print(f'{"FAIL" if failures else "PASS"}: {len(set(failures))} problem(s), {len(set(review))} item(s) to review')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
