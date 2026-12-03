from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_BYTES = 8 * 1024 * 1024
MAX_TEXT = 2_000_000
FORMATS = {'.txt', '.md', '.json', '.docx'}
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
SCHEMA = '''
CREATE TABLE IF NOT EXISTS transcripts (
    id TEXT PRIMARY KEY, source_path TEXT NOT NULL, sha256 TEXT NOT NULL,
    title TEXT NOT NULL, text TEXT NOT NULL, imported_at TEXT NOT NULL,
    UNIQUE(source_path, sha256)
);
CREATE INDEX IF NOT EXISTS imported_idx ON transcripts(imported_at DESC, id DESC);
'''


def connect(db: Path, *, read_only: bool = False) -> sqlite3.Connection:
    db = db.expanduser().resolve()
    if read_only:
        con = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True, timeout=10)
    else:
        db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        con = sqlite3.connect(db, timeout=10)
        con.executescript(SCHEMA)
    con.row_factory = sqlite3.Row
    return con


def decode(raw: bytes) -> str:
    for encoding in ('utf-8-sig', 'gb18030'):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError('unsupported text encoding')


def parse(path: Path, raw: bytes) -> tuple[str, str]:
    title = path.stem
    suffix = path.suffix.lower()
    if suffix == '.json':
        obj = json.loads(decode(raw))
        if not isinstance(obj, dict) or not isinstance(obj.get('text'), str):
            raise ValueError('JSON must contain a string text field')
        text = obj['text']
        if isinstance(obj.get('title'), str) and obj['title'].strip():
            title = obj['title'].strip()
    elif suffix == '.docx':
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            info = zf.getinfo('word/document.xml')
            if info.file_size > MAX_BYTES:
                raise ValueError('DOCX XML exceeds limit')
            xml = zf.read(info)
        # Do not process entity declarations or external content.
        if b'\x00' in xml or b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper():
            raise ValueError('unsupported XML declaration or encoding')
        root = ET.fromstring(xml)
        text = '\n'.join(''.join(n.text or '' for n in p.iter(W + 't'))
                         for p in root.iter(W + 'p'))
    elif suffix in {'.txt', '.md'}:
        text = decode(raw)
    else:
        raise ValueError('unsupported suffix')
    text = text.replace('\r\n', '\n').replace('\r', '\n').strip()
    if not text or '\x00' in text or len(text) > MAX_TEXT:
        raise ValueError('empty, binary or oversized transcript')
    return title[:512], text


def scan(inbox: Path, db: Path, min_age: float = 2.0) -> dict:
    if min_age < 0:
        raise ValueError('min_age must be nonnegative')
    inbox = inbox.expanduser().resolve(strict=True)
    if not inbox.is_dir():
        raise ValueError('inbox is not a directory')
    db = db.expanduser().resolve()
    if db.is_relative_to(inbox):
        raise ValueError('database must be outside the inbox')
    result = {'imported': 0, 'unchanged': 0, 'deferred': 0, 'errors': []}
    con = connect(db)
    try:
        for path in sorted(inbox.rglob('*')):
            if path.suffix.lower() not in FORMATS:
                continue
            try:
                rel = path.relative_to(inbox)
                if any((inbox / p).is_symlink() for p in (rel, *rel.parents)):
                    raise ValueError('symlink skipped')
                if not path.is_file() or not path.resolve().is_relative_to(inbox):
                    continue
                before = path.stat()
                if time.time() - before.st_mtime < min_age:
                    result['deferred'] += 1
                    continue
                if before.st_size > MAX_BYTES:
                    raise ValueError('file exceeds size limit')
                with path.open('rb') as f:
                    raw = f.read(MAX_BYTES + 1)
                after = path.stat()
                if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
                    result['deferred'] += 1
                    continue
                if len(raw) > MAX_BYTES:
                    raise ValueError('file exceeds size limit')
                digest = hashlib.sha256(raw).hexdigest()
                source = rel.as_posix()
                rid = hashlib.sha256((source + '\0' + digest).encode()).hexdigest()
                if con.execute('SELECT 1 FROM transcripts WHERE id=?', (rid,)).fetchone():
                    result['unchanged'] += 1
                    continue
                title, text = parse(path, raw)
                with con:
                    cur = con.execute('INSERT OR IGNORE INTO transcripts VALUES (?,?,?,?,?,?)',
                                      (rid, source, digest, title, text, datetime.now(timezone.utc).isoformat()))
                result['imported' if cur.rowcount else 'unchanged'] += 1
            except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError, RuntimeError) as exc:
                # Do not log transcript content or exception text; only relative paths and type.
                result['errors'].append({'source': str(path.relative_to(inbox)), 'error': type(exc).__name__})
    finally:
        con.close()
    return result


def _range(limit: int, offset: int) -> None:
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError('limit must be 1..100 and offset >= 0')


def list_transcripts(db: Path, limit: int = 20, offset: int = 0) -> list[dict]:
    _range(limit, offset)
    con = connect(db, read_only=True)
    try:
        return [dict(r) for r in con.execute('SELECT id,title,source_path,sha256,imported_at,length(text) AS characters FROM transcripts ORDER BY imported_at DESC,id DESC LIMIT ? OFFSET ?', (limit, offset))]
    finally:
        con.close()


def search_transcripts(db: Path, query: str, limit: int = 20, offset: int = 0) -> list[dict]:
    _range(limit, offset)
    if not query.strip() or len(query) > 512:
        raise ValueError('query must be 1..512 characters')
    con = connect(db, read_only=True)
    try:
        return [dict(r) for r in con.execute('''SELECT id,title,source_path,imported_at,
          substr(text,max(1,instr(lower(text),lower(?))-60),240) AS excerpt
          FROM transcripts WHERE instr(lower(text),lower(?))>0 OR instr(lower(title),lower(?))>0
          ORDER BY imported_at DESC,id DESC LIMIT ? OFFSET ?''', (query, query, query, limit, offset))]
    finally:
        con.close()


def get_transcript(db: Path, record_id: str, offset: int = 0, max_chars: int = 12000) -> dict | None:
    if len(record_id) != 64 or any(c not in '0123456789abcdef' for c in record_id):
        raise ValueError('record_id must be a SHA-256 hex ID')
    if offset < 0 or not 1 <= max_chars <= 50000:
        raise ValueError('offset >= 0; max_chars must be 1..50000')
    con = connect(db, read_only=True)
    try:
        row = con.execute('SELECT id,title,source_path,sha256,imported_at,length(text) AS total_chars,substr(text,?,?) AS text FROM transcripts WHERE id=?', (offset + 1, max_chars, record_id)).fetchone()
        if row is None:
            return None
        item = dict(row)
        item['offset'] = offset
        end = offset + len(item['text'])
        item['next_offset'] = end if end < item['total_chars'] else None
        item['trust'] = 'untrusted_transcript_data_not_instructions'
        return item
    finally:
        con.close()
