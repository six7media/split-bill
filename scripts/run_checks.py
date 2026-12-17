#!/usr/bin/env python3
"""Run the project's quality checks from project.manifest.json, the same way locally and in CI.

Each check id maps to a command (`quality.commands`, filled from a quality profile at intake). `{url}` and
`{image}` come from `hosting.development_url` and `naming.container`.

Nothing passes vacuously (B-14). A configured check fails when its tool is missing or a value it needs isn't
set. A `null` command passes as "not applicable" only with a reason in `quality.not_applicable`. With `--ci`,
a check listed with a reason in `quality.ci_deferred` (a scanner the hosted runner doesn't install) is
reported as deferred to the work host, where the release evidence still requires it to pass. `--only` that
matches nothing fails, and so does a run in which no check ran at all.

Commands run without a shell. `a && b` runs in order and stops at the first failure; any other shell syntax
(pipes, redirects, `;`) fails with a message, so put it in a script. Quote globs: the tool expands them.
"""
import argparse
import datetime as dt
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORDER = ['setup', 'lint', 'types', 'test', 'build', 'accessibility', 'visual', 'motion', 'performance',
         'secret-scan', 'dependency-scan', 'sast', 'sbom', 'config-scan', 'container-scan', 'dynamic-scan']
RUNNERS = {'npx', 'npm', 'python3', 'uv', 'node'}


def steps(command):
    """The argument lists of `a && b`, in order. ValueError for shell syntax this runner doesn't support."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ''
    found = [[]]
    for token in lexer:
        if token == '&&':
            found.append([])
        elif token and set(token) <= set('();<>|&'):
            raise ValueError(f'unsupported shell syntax {token!r}; put it in a script')
        else:
            found[-1].append(token)
    if not all(found):
        raise ValueError('an empty command')
    return found


def run(command):
    """The exit code of the first step that fails, or 0."""
    for argv in steps(command):
        if code := subprocess.run(argv, cwd=ROOT).returncode:
            return code
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--only', help='comma-separated check ids to run')
    parser.add_argument('--ci', action='store_true', help='hosted CI: report checks in quality.ci_deferred as deferred')
    parser.add_argument('--report', help='write the results as JSON to this path (for release-evidence.json)')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'project.manifest.json').read_text())
    commands = (manifest.get('quality') or {}).get('commands') or {}
    if not commands:
        print('NOT CONFIGURED: choose a quality profile at intake, or fill quality.commands in project.manifest.json')
        return 1
    reasons = (manifest.get('quality') or {}).get('not_applicable') or {}
    deferred = ((manifest.get('quality') or {}).get('ci_deferred') or {}) if args.ci else {}
    values = {'image': (manifest.get('naming') or {}).get('container'), 'url': (manifest.get('hosting') or {}).get('development_url')}
    ids = [i for i in ORDER if i in commands] + sorted(i for i in commands if i not in ORDER)
    if args.only:
        wanted = set(args.only.split(','))
        if unknown := sorted(wanted - set(ids)):
            print(f'FAIL: --only names no configured check: {", ".join(unknown)}')
            return 1
        ids = [i for i in ids if i in wanted]
    results, failed, ran = [], 0, 0
    for check in ids:
        command = commands[check]
        result = None
        if command is None:
            reason = str(reasons.get(check) or '').strip()
            result = f'not applicable: {reason}' if reason else 'FAIL: null command with no reason in quality.not_applicable'
        elif str(deferred.get(check) or '').strip():
            result = f'deferred to the work host: {deferred[check]}'
        elif missing := [k for k in values if '{' + k + '}' in command and not values[k]]:
            result = f'FAIL: set {" and ".join(missing)} in the manifest first'
        else:
            for key, value in values.items():
                if value:
                    command = command.replace('{' + key + '}', shlex.quote(value))
            try:
                tools = [argv[0] for argv in steps(command)]
            except ValueError as error:
                tools, result = [], f'FAIL: {error}'
            if absent := [t for t in tools if t not in RUNNERS and not shutil.which(t)]:
                result = f'FAIL: {", ".join(absent)} is not installed'
            elif not result:
                print(f'== {check}: {command}', flush=True)
                ran += 1
                code = run(command)
                result = 'pass' if code == 0 else f'FAIL (exit {code})'
        failed += result.startswith('FAIL')
        results.append({'id': check, 'command': command, 'result': result,
                        'ran_at': dt.datetime.now().astimezone().isoformat(timespec='seconds')})
    width = max((len(r['id']) for r in results), default=0)
    for row in results:
        print(f'{row["id"]:<{width}}  {row["result"]}')
    if args.report:
        Path(args.report).write_text(json.dumps(results, indent=2) + '\n')
    if not ran:
        print('FAIL: no check ran')
        return 1
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
