# Security Policy

## Reporting a Vulnerability

Please do **not** open public GitHub issues for suspected security vulnerabilities in AXIOMTRACE (such as path traversal, symlink/junction escapes, parser DoS, or unsafe execution).

Report security issues privately via GitHub Security Advisories on `aaryx/AXIOMTRACE` or by contacting the maintainer (`@aaryx`). Include:
- Affected component and commit SHA
- Minimal reproduction fixture or test case
- Expected vs. observed containment/verification behavior

## Security Design Guarantees

- Read-only static/symbolic analysis by default; target repository code is never executed.
- Bounded resource consumption (`ResourceLimits`) across directory depth, file count, byte sizes, AST depth, and IR nodes.
- See [`docs/architecture/THREAT_MODEL.md`](docs/architecture/THREAT_MODEL.md) and [`docs/security/FILESYSTEM_LIMITATIONS.md`](docs/security/FILESYSTEM_LIMITATIONS.md).
