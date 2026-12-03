# All Day Recorder

**Local-first recording and transcript bridge for personal agents.**

开放式录音设备接入、转写归档和个人 Agent 集成平台。第一阶段优先验证讯飞 S6，其后扩展 reSpeaker Clip、PLAUD 等设备。

> Early development / v0.1.0. Offline MVP only. No S6 hardware or vendor-cloud integration has been verified. This is an independent community project, not an official iFLYTEK product.

## What works today

- Import authorized TXT, Markdown, JSON and DOCX transcript exports into local SQLite.
- Incremental import, duplicate detection and revision preservation.
- Chinese text search and paginated retrieval.
- Read-only MCP tools for Pi, AionCore and other MCP hosts (protocol integration test still pending).
- Synthetic fixtures and automated regression tests.

## Quick start

Requires Python 3.11 or later. The offline core uses only the standard library.

```bash
git clone https://github.com/zintown/All_Day_Recorder.git
cd All_Day_Recorder
python -m unittest discover -s tests -v
python -m s6bridge.cli --db data/demo.sqlite3 sync --inbox fixtures --min-age-seconds 0
python -m s6bridge.cli --db data/demo.sqlite3 list
python -m s6bridge.cli --db data/demo.sqlite3 search 验证
```

Run sync again to confirm that no duplicate record is added. For real exports, use the ignored inbox/ directory, never fixtures/. Keep one stable inbox per database. JSON import expects a project-defined object with title and text fields, not a vendor response. DOCX import extracts main-document text only.

```bash
mkdir -p inbox data
python -m s6bridge.cli sync
python -m s6bridge.cli list
```

## Agent integration (experimental)

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[mcp]'
python -m unittest discover -s tests -v
S6BRIDGE_DB="$PWD/data/transcripts.sqlite3" python -m s6bridge.mcp_server
```

Configure the MCP host to launch the stdio service using config/mcp.example.json (absolute paths). The three tools list_transcripts, search_transcripts and get_transcript expose read-only data. Host-specific configuration and actual protocol interoperability still require validation. This service does not record, automatically transcribe audio or access a vendor account.

## Roadmap / 研发路线

```mermaid
flowchart TD
    S6[IFLYTEK S6: first target] --> A[Authorized export / sync adapter]
    Other[Other recorders: planned] --> A
    A --> Inbox[Local inbox]
    Inbox --> DB[Local transcript archive]
    DB --> MCP[Read-only MCP]
    MCP --> Agent[Personal Agent]
```

See [PLAN.md](PLAN.md), [research notes](docs/RESEARCH.md), [device validation](docs/DEVICE_VALIDATION.md) and [progress](docs/PROGRESS.md).

## Privacy and contribution

Use recordings only with appropriate permission. Never commit real recordings, transcripts, identifiers, credentials, session files or network captures. Transcript text is untrusted data, not agent instructions. The default archive is local, not encrypted at application level; the host must separately authorize any model/cloud disclosure. No automated cloud deletion, login bypass or vendor API scraping is implemented.

Issues and contributions are welcome, especially reproducible, non-sensitive device capability observations. See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md). Only project-owned code is included; do not import third-party code without license review.

MIT License.
