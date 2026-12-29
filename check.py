"""Offline, read-only working-tree checks. Python 3.9+."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

SKIP = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', '.tox', '.mypy_cache'}
LIMIT = 2 * 1024 * 1024
SUSPECT = re.compile(
    r'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----'
    r'|\bgh[pousr]_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{50,}\b'
    r'|\bAKIA[0-9A-Z]{16}\b'
)
TEST_NAME = re.compile(r'(^test_.*\.py$|.*_test\.(?:go|py)$|.*\.(?:spec|test)\.[cm]?[jt]sx?$|.*Test\.java$)', re.I)

def audit(root):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError('Expected a project directory')
    issues, skipped = [], []
    scanned = tests = 0

    def note(level, code, file='.', line=None):
        issues.append(dict(level=level, code=code, path=str(file), line=line))

    names = {p.stem.lower() for p in root.iterdir()
             if not p.is_symlink() and p.is_file() and p.stat().st_size}
    if 'readme' not in names:
        note('warning', 'missing_readme')
    if not names.intersection({'license', 'licence', 'copying'}):
        note('warning', 'missing_license')
    if (root / '.git').exists():
        try:
            result = subprocess.run(
                ['git', '-c', 'core.fsmonitor=false', '--no-optional-locks', 'status',
                 '--porcelain', '--untracked-files=normal', '--ignore-submodules=all'],
                cwd=root, timeout=12, capture_output=True, check=True)
            if result.stdout:
                note('warning', 'dirty_tree')
        except (OSError, subprocess.SubprocessError):
            note('warning', 'git_status_unavailable')
    else:
        note('warning', 'no_git_metadata')

    def failed(err):
        note('warning', 'directory_unreadable', os.path.relpath(err.filename, root))

    for folder, dirs, files in os.walk(root, onerror=failed, followlinks=False):
        base = Path(folder)
        for name in sorted(dirs):
            p = base / name
            if name in SKIP or p.is_symlink():
                skipped.append(str(p.relative_to(root)))
                dirs.remove(name)
        dirs.sort()
        for name in sorted(files):
            p = base / name
            rel = p.relative_to(root)
            if name == '.git':
                continue
            if (name == '.env' or name.startswith('.env.') and
                    name not in {'.env.sample', '.env.example', '.env.template'}):
                note('block', 'review_env_file', rel)
            try:
                if p.is_symlink() or not p.is_file() or p.stat().st_size > LIMIT:
                    skipped.append(str(rel))
                    continue
                with p.open('rb') as src:
                    raw = src.read(LIMIT + 1)
                if len(raw) > LIMIT or b'\x00' in raw:
                    skipped.append(str(rel))
                    continue
            except OSError:
                note('warning', 'file_unreadable', rel)
                continue
            scanned += 1
            tests += bool(TEST_NAME.fullmatch(name))
            for n, line in enumerate(raw.decode('utf-8', 'replace').splitlines(), 1):
                if SUSPECT.search(line):
                    note('block', 'possible_credential', rel, n)
    if not scanned:
        note('block', 'no_text_files_scanned')
    if not tests:
        note('warning', 'no_recognized_tests')
    return dict(scanned=scanned, test_files=tests, skipped=skipped, findings=issues)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        result = audit(args.project)
    except (OSError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print('Scanned {scanned} text files. Recognized {test_files} test files.'.format(**result))
        for item in result['findings']:
            print(item['level'], item['code'], ascii(item['path']), item['line'] or '')
        print('Skipped files/directories:', len(result['skipped']), '(use --json for list)')
    return int(any(item['level'] == 'block' for item in result['findings']))

if __name__ == '__main__':
    sys.exit(main())
