from __future__ import annotations

import argparse
import json
import os
import sqlite3
from pathlib import Path

from . import store


def main() -> int:
    os.umask(0o077)
    p = argparse.ArgumentParser(description='Ingest authorized local transcript exports')
    p.add_argument('--db', type=Path, default=Path('data/transcripts.sqlite3'))
    sub = p.add_subparsers(dest='action', required=True)
    sync = sub.add_parser('sync')
    sync.add_argument('--inbox', type=Path, default=Path('inbox'))
    sync.add_argument('--min-age-seconds', type=float, default=2.0)
    for name in ('list', 'search'):
        cmd = sub.add_parser(name)
        cmd.add_argument('--limit', type=int, default=20)
        cmd.add_argument('--offset', type=int, default=0)
        if name == 'search':
            cmd.add_argument('query')
    show = sub.add_parser('get')
    show.add_argument('record_id')
    show.add_argument('--offset', type=int, default=0)
    show.add_argument('--max-chars', type=int, default=12000)
    a = p.parse_args()
    try:
        if a.action == 'sync':
            value = store.scan(a.inbox, a.db, a.min_age_seconds)
            code = int(bool(value['errors']))
        elif a.action == 'list':
            value, code = store.list_transcripts(a.db, a.limit, a.offset), 0
        elif a.action == 'search':
            value, code = store.search_transcripts(a.db, a.query, a.limit, a.offset), 0
        else:
            value = store.get_transcript(a.db, a.record_id, a.offset, a.max_chars)
            code = 0 if value is not None else 1
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return code
    except (OSError, ValueError, sqlite3.Error) as exc:
        p.exit(2, f'Error: {type(exc).__name__}: check database, input or arguments\n')


if __name__ == '__main__':
    raise SystemExit(main())
