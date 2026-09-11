#!/usr/bin/env python3
"""Verify that a built docx embeds exactly the figures the repository has committed.

Counting `word/media/` entries is not enough. A build that runs while another
worker has an uncommitted render in the working tree embeds that render, and a
checksum check against the working tree then passes even though the committed
figure differs (Task 8 review, finding B3). This script compares the embedded
images against `git show <ref>:<path>` rather than against the files on disk, so
it fails in exactly that case.

Usage:  python scripts/analysis/verify_docx_figures.py [ref]
        ref defaults to HEAD.
"""
import hashlib
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(subprocess.run(['git', 'rev-parse', '--show-toplevel'],
                           capture_output=True, text=True, check=True).stdout.strip())
PAIRS = [('docs/jamt/Manuscript.docx', 'docs/jamt/Manuscript.md'),
         ('docs/jamt/Supplemental.docx', 'docs/jamt/Supplemental.md')]


def committed_blob(ref, path):
    r = subprocess.run(['git', 'show', f'{ref}:{path}'], capture_output=True, cwd=ROOT)
    return r.stdout if r.returncode == 0 else None


def main():
    ref = sys.argv[1] if len(sys.argv) > 1 else 'HEAD'
    failures = 0
    for docx, md in PAIRS:
        blob = committed_blob(ref, md)
        if blob is None:
            print(f'{md}: not committed at {ref}')
            failures += 1
            continue
        text = blob.decode('utf-8')
        paths = re.findall(r'!\[\]\((\.\./\.\./figures/[^)]+)\)', text)
        resolved = [os.path.normpath(os.path.join('docs/jamt', p)) for p in paths]

        with zipfile.ZipFile(ROOT / docx) as z:
            media = sorted(n for n in z.namelist() if n.startswith('word/media/'))
            embedded = {hashlib.sha256(z.read(n)).hexdigest(): n for n in media}

        print(f'\n{docx}: {len(media)} embedded, {len(resolved)} referenced by {md}')
        if len(media) != len(resolved):
            print(f'  COUNT MISMATCH: {len(media)} embedded against {len(resolved)} referenced')
            failures += 1
        matched = 0
        for src in resolved:
            data = committed_blob(ref, src)
            if data is None:
                print(f'  NOT COMMITTED  {src}')
                failures += 1
                continue
            h = hashlib.sha256(data).hexdigest()
            if h in embedded:
                matched += 1
                print(f'  ok  {h[:12]}  {os.path.basename(src)}')
            else:
                disk = (ROOT / src).read_bytes()
                same_as_disk = hashlib.sha256(disk).hexdigest() == h
                print(f'  STALE  {os.path.basename(src)}: committed {h[:12]} '
                      f'({len(data)} bytes) is not embedded; working tree '
                      f'{"matches" if same_as_disk else "also differs"}')
                failures += 1
        print(f'  matched {matched}/{len(resolved)} against committed content')
    print('\nRESULT:', 'PASS' if failures == 0 else f'FAIL ({failures} problem(s))')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
