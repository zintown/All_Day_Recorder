# Progress

## 2026-12-03 — G0/G1/G4 and public repository bootstrap

- G0: public documentation and investigation leads collected; S6 automatic full-transcript sync, official MCP and expiry entitlements remain unknown.
- G1: offline Python MVP, standard library only, synthetic transcript fixtures. Local test suite rerun: 10 passed, 1 skipped (optional MCP SDK unavailable). Previous synthetic CLI experiment: first import 2, repeat import 0 (2 unchanged), Chinese search 1 hit.
- G4: three read-only MCP tools and a real stdio smoke test implemented. Dependency installation was unsuccessful in the earlier environment; no actual MCP protocol/Host PASS.
- No S6 hardware, vendor account, external cloud API or scheduled job was used.
- Public release preparation: inspect source and synthetic fixtures, omit private repository publishing script, strengthen ignore rules, add contribution guide and MIT license for project-owned code. Maintain the existing s6bridge implementation as a first adapter prototype. Public repository commit and tests of the uploaded tree are separately verifiable from Git history.
- Next: install MCP SDK on a suitable host; validate two non-sensitive S6 recordings using docs/DEVICE_VALIDATION.md; choose authorized source; implement incremental adapter and recovery tests.
- Security limitations: local trusted inbox only, no application-level database encryption or multi-user ACL; no complete filesystem isolation against malicious local processes; host must control model data destinations.
