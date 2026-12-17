#!/usr/bin/env python3
"""Reduced-motion check: every animation or transition has a reduced form.

A file that declares motion passes when it has a `prefers-reduced-motion` media query, when its durations
use the motion tokens (`var(--motion-...)`, which drop to 0 under reduced motion), or when the project has
a global reduced-motion reset (a `prefers-reduced-motion: reduce` block that overrides `*` durations).
The browser test in tests/a11y.spec.ts checks the rendered result as well.
"""
import re
import sys
from pathlib import Path

SKIP = {'node_modules', 'dist', 'build', '.git', '.svelte-kit', '.next', '.astro', 'coverage', '.lighthouseci'}
SUFFIXES = {'.css', '.scss', '.sass', '.less', '.html', '.vue', '.svelte', '.astro', '.jsx', '.tsx'}
MOTION = re.compile(r'(?<![\w-])(animation(-name)?|transition)\s*:\s*(?!\s*none\b)([^;}{]+)', re.I)
QUERY = re.compile(r'prefers-reduced-motion', re.I)
GLOBAL_RESET = re.compile(r'prefers-reduced-motion\s*:\s*reduce\s*\)\s*\{[^@]*\*[^{]*\{[^}]*(animation|transition)-duration', re.I | re.S)


def files(root):
    for path in sorted(root.rglob('*')):
        if path.suffix in SUFFIXES and path.is_file() and not SKIP.intersection(path.relative_to(root).parts):
            yield path


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
    texts = {path: path.read_text(errors='replace') for path in files(root)}
    if any(GLOBAL_RESET.search(text) for text in texts.values()):
        print('PASS: a global reduced-motion reset covers every file')
        return 0
    problems = []
    for path, text in texts.items():
        if QUERY.search(text):
            continue
        for match in MOTION.finditer(text):
            if 'var(--motion' not in match.group(3):
                line = text.count('\n', 0, match.start()) + 1
                problems.append(f'{path.relative_to(root)}:{line}: `{match.group(0).strip()[:70]}` has no reduced form')
    for problem in problems:
        print(problem)
    print(f'{"FAIL" if problems else "PASS"}: {len(problems)} declaration(s) without a reduced-motion form')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
