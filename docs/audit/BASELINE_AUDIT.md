# Baseline audit

The starting checkout was clean at `ba738a6` on `main`. The configured remote is https://github.com/trun106/Smart-Home-IoT.git. Work is isolated on `feature/smart-home-v2`.

- All three firmware sketches and both CoreIOT Python modules were placeholders. There was no PlatformIO configuration or CoreIOT export.
- The USB bridge created simulated state in hardware mode and mutated actuator state when it wrote serial bytes.
- The registry supported extensible simulated sensors and QR provisioning. Hardware pairing was absent.
- TinyRAG used explicit rules, feature hashing and FAISS, with shared conversation context and implicit activation paths.
- The existing dashboard and stdio MCP adapter addressed the local API. The bundled desktop plugin depended on an upstream host interface without evidence of compatibility.
- The report directory had a placeholder. The announcement, Word report template, TinyRAG paper and reference archive were supplied outside the repo.
- Required live inputs include the exact USB board identity, peer MACs, installed wiring, CoreIOT Gateway credentials, an optional model endpoint and a paired XiaoZhi client. No secrets belong in the repository.

The announcement and Word template define grading and submission. The pasted request defines this implementation. The paper's measurements belong to the cited paper.
Baseline verification on Windows / Python 3.10: **8 tests passed** with a workspace pytest temp directory. The original Next.js production build and TypeScript checks passed after `npm ci`.
