#!/usr/bin/env python3
"""Check a release-evidence record before deploying; a non-zero exit blocks the release.

Run from the project root (standard library only):
    python3 scripts/check_release_evidence.py --commit "$(git rev-parse HEAD)"

The record is `release-evidence.json`; accepted exceptions come from `exceptions.json`.
Evidence fails closed: a missing, unreadable or incomplete record is an error, never a warning.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import re
import sys

STAGES = ('development', 'demo', 'production')
# Checks a stage may not omit, mark not-applicable or cover with an exception.
# Development and demo deployments are internet-facing, which triggers a security review.
MANDATORY = {
    'development': ('tests', 'secret-scan', 'security-review'),
    'demo': ('tests', 'secret-scan', 'security-review'),
    'production': ('tests', 'secret-scan', 'security-review', 'dependency-license-review',
                   'public-source-release', 'rollback-plan'),
}
# Web projects (`web.site` true in the manifest) add the deployed-route probe at production (D-12).
WEB_MANDATORY = {'production': ('site-baseline',)}
RESULTS = ('pass', 'fail', 'not-run', 'not-applicable')
AREAS = ('security', 'privacy', 'accessibility', 'performance', 'license', 'design', 'infrastructure', 'other')
SEVERITIES = ('low', 'medium', 'high', 'critical')
EXCEPTION_STATUSES = ('proposed', 'accepted', 'closed')
EXCEPTION_FIELDS = ('id', 'area', 'status', 'risk', 'severity', 'scope', 'owner', 'mitigation', 'review_by')
APPROVAL_FIELDS = ('approver', 'approval_reference', 'accepted_on')
TRIGGERS = ('authentication', 'personal-data', 'uploads', 'payments', 'ai-tool-access', 'public-api',
            'background-jobs', 'privileged-admin', 'internet-facing')
MAX_EXCEPTION_DAYS = 366
CLOCK_SKEW = dt.timedelta(minutes=5)
CHECK_ID = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*')
COMMIT = re.compile(r'[0-9a-f]{7,64}')


def filled(value):
    return isinstance(value, str) and value.strip() != ''


def timestamp(value):
    """An ISO 8601 date-time with a UTC offset, or None."""
    if not filled(value):
        return None
    try:
        parsed = dt.datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


def day(value):
    try:
        return dt.date.fromisoformat(value) if filled(value) else None
    except ValueError:
        return None


def check_register(register, today):
    """Returns (errors, warnings, usable): usable maps each accepted, unexpired exception id to its record."""
    errors, warnings, usable, seen = [], [], {}, set()
    if not isinstance(register, dict) or register.get('schema_version') != 1 \
            or not isinstance(register.get('exceptions'), list):
        return ['exceptions.json: needs schema_version 1 and an exceptions list'], warnings, usable
    for index, row in enumerate(register['exceptions']):
        where = f'exceptions.json entry {index + 1}'
        if not isinstance(row, dict):
            errors.append(f'{where}: not an object')
            continue
        if filled(row.get('id')):
            where = f'exception {row["id"]}'
            if row['id'] in seen:
                errors.append(f'{where}: duplicate id')
            seen.add(row['id'])
        needed = EXCEPTION_FIELDS + (APPROVAL_FIELDS if row.get('status') == 'accepted' else ())
        missing = [name for name in needed if not filled(row.get(name))]
        if missing:
            errors.append(f'{where}: missing {", ".join(missing)}')
            continue
        for key, allowed in [('area', AREAS), ('severity', SEVERITIES), ('status', EXCEPTION_STATUSES)]:
            if row[key] not in allowed:
                errors.append(f'{where}: {key} must be one of {", ".join(allowed)}')
        review = day(row['review_by'])
        accepted = day(row.get('accepted_on')) if filled(row.get('accepted_on')) else None
        if review is None or (filled(row.get('accepted_on')) and accepted is None):
            errors.append(f'{where}: accepted_on and review_by must be YYYY-MM-DD dates')
            continue
        if accepted and not 0 <= (review - accepted).days <= MAX_EXCEPTION_DAYS:
            errors.append(f'{where}: review_by must fall within 12 months after accepted_on')
        elif row['status'] == 'accepted' and review < today:
            warnings.append(f'{where}: expired on {row["review_by"]}; review, renew with fresh approval, or close it')
        elif row['status'] == 'accepted' and row['area'] in AREAS and row['severity'] in SEVERITIES:
            usable[row['id']] = row
    return errors, warnings, usable


def check_manifest(manifest):
    if not isinstance(manifest, dict):
        return ['project.manifest.json: not an object']
    triggers = (manifest.get('security') or {}).get('review_triggers', [])
    if not isinstance(triggers, list) or any(item not in TRIGGERS for item in triggers):
        return [f'project.manifest.json: security.review_triggers may only list {", ".join(TRIGGERS)}']
    return []


def manual_evidence(name, ref, root):
    if not filled(ref):
        return [f'{name}: needs evidence (a project file or https URL)']
    if ref.startswith('https://'):
        return []
    base = root.resolve()
    path = (base / ref).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        return [f'{name}: evidence file {ref} not found in the project']
    if name == 'security-review' and not re.search(r'^Review status:\s*complete\s*$',
                                                   path.read_text(errors='replace'), re.M | re.I):
        return [f'security-review: {ref} is not marked "Review status: complete"']
    return []


def check_row(row, mandatory, covered, now, recorded, root):
    name, result = row['id'], row.get('result')
    if result not in RESULTS:
        return [f'{name}: result must be one of {", ".join(RESULTS)}']
    errors = []
    if result in ('pass', 'fail'):
        if not filled(row.get('command')):
            errors.append(f'{name}: record the command that ran, or "manual" with evidence')
        ran = timestamp(row.get('ran_at'))
        if ran is None:
            errors.append(f'{name}: ran_at needs an ISO 8601 date-time with UTC offset')
        elif ran > now + CLOCK_SKEW or (recorded and ran > recorded):
            errors.append(f'{name}: ran_at is later than the record or the current time')
        if row.get('command') == 'manual' or name == 'security-review':
            errors += manual_evidence(name, row.get('evidence'), root)
    if result == 'pass':
        return errors
    if mandatory:
        return errors + [f'{name}: mandatory check is {result}; it must pass '
                         '(an exception can accept a finding, never waive the check)']
    if result == 'not-applicable':
        return errors + ([] if filled(row.get('evidence')) else [f'{name}: not-applicable needs the reason in evidence'])
    return errors + ([] if covered else [f'{name}: {result} without an accepted exception'])


def mandatory_checks(stage, manifest=None):
    web = (manifest or {}).get('web') or {}
    return MANDATORY[stage] + (WEB_MANDATORY.get(stage, ()) if web.get('site') is True else ())


def check_release(record, register, now, root=Path('.'), commit=None, pending_approval=False, manifest=None):
    """Returns (errors, warnings). No errors means the record is complete for its stage."""
    if not isinstance(record, dict) or record.get('schema_version') != 1:
        return ['release-evidence.json: needs schema_version 1'], []
    stage = record.get('stage')
    if stage not in STAGES:
        return [f'stage must be one of {", ".join(STAGES)}'], []
    errors = [f'missing {key}' for key in ['release_id', 'commit', 'destination', 'owner', 'recorded_at']
              if not filled(record.get(key))]
    if filled(record.get('commit')):
        if not COMMIT.fullmatch(record['commit']):
            errors.append('commit must be a lowercase hexadecimal Git object ID')
        elif commit and not (commit.startswith(record['commit']) or record['commit'].startswith(commit)):
            errors.append(f'evidence is for commit {record["commit"]}, not {commit}')
    recorded = timestamp(record.get('recorded_at'))
    if filled(record.get('recorded_at')) and recorded is None:
        errors.append('recorded_at needs an ISO 8601 date-time with UTC offset')
    if stage == 'production' and not pending_approval and not filled(record.get('approval_reference')):
        errors.append('production needs approval_reference: the user\'s explicit approval naming this release and destination')

    required = record.get('required_checks')
    if not isinstance(required, list) or not all(isinstance(i, str) and CHECK_ID.fullmatch(i) for i in required) \
            or len(set(required)) != len(required):
        errors.append('required_checks must be a list of unique lowercase-hyphenated check ids')
        required = [i for i in required if isinstance(i, str)] if isinstance(required, list) else []
    mandatory = mandatory_checks(stage, manifest)
    errors += [f'required_checks omits mandatory {stage} check {name}' for name in mandatory if name not in required]

    rows = {}
    checks = record.get('checks')
    if not isinstance(checks, list):
        errors.append('checks must be a list')
        checks = []
    for row in checks:
        if not isinstance(row, dict) or not filled(row.get('id')):
            errors.append('every check needs an id')
        elif row['id'] in rows:
            errors.append(f'duplicate check {row["id"]}')
        else:
            rows[row['id']] = row

    register_errors, warnings, usable = check_register(register, now.date())
    errors += register_errors
    covered = set()
    listed = record.get('accepted_exceptions')
    if not isinstance(listed, list):
        errors.append('accepted_exceptions must be a list')
        listed = []
    for entry in listed:
        if not isinstance(entry, dict) or not filled(entry.get('exception_id')) or not filled(entry.get('check')):
            errors.append('each accepted exception needs exception_id and check')
        elif entry['exception_id'] not in usable:
            errors.append(f'exception {entry["exception_id"]} is not an accepted, unexpired entry in exceptions.json')
        elif entry['check'] not in rows:
            errors.append(f'exception {entry["exception_id"]} names unknown check {entry["check"]}')
        else:
            covered.add(entry['check'])

    # Mandatory checks are enforced even when the record leaves them out of required_checks.
    for name in dict.fromkeys([*mandatory, *required]):
        if name not in rows:
            errors.append(f'no evidence for required check {name}')
        else:
            errors += check_row(rows[name], name in mandatory, name in covered, now, recorded, root)
    return errors, warnings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--root', default='.', help='project root (default: current directory)')
    parser.add_argument('--commit', help='Git commit being released; must match the record')
    parser.add_argument('--pending-approval', action='store_true',
                        help='allow a missing production approval_reference while presenting the prepared release; '
                             'rerun without it before applying')
    parser.add_argument('--now', help=argparse.SUPPRESS)  # fixed clock for tests
    args = parser.parse_args(argv)
    root = Path(args.root)
    now = timestamp(args.now) if args.now else dt.datetime.now().astimezone()
    if now is None:
        parser.error('--now needs an ISO 8601 date-time with UTC offset')
    try:
        record = json.loads((root / 'release-evidence.json').read_text())
        register = json.loads((root / 'exceptions.json').read_text())
        manifest_path = root / 'project.manifest.json'
        manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f'BLOCKED: cannot read release evidence: {exc}', file=sys.stderr)
        return 1
    errors, warnings = check_release(record, register, now, root, args.commit, args.pending_approval, manifest)
    errors += check_manifest(manifest)
    for line in warnings:
        print(f'WARN: {line}')
    for line in errors:
        print(f'BLOCKED: {line}', file=sys.stderr)
    if errors:
        print(f'BLOCKED: {len(errors)} problem(s); this release must not proceed', file=sys.stderr)
        return 1
    pending = args.pending_approval and record['stage'] == 'production' and not filled(record.get('approval_reference'))
    print(f'PASS: {record["stage"]} release {record["release_id"]} evidence complete'
          + ('; approval pending, rerun without --pending-approval before applying' if pending else ''))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
