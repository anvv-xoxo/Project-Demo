# Hands-on 4: Structured Logging and Request Tracing

Add JSON application events, a validated request ID propagated through each request, safe error/completion logs, and top-level sensitive-field redaction.

## Implementation and evidence

- [Logging configuration](../../app/logging_config.py)
- [Request middleware and exception handlers](../../app/main.py)
- [Logging tests](../../tests/test_logging_config.py)
- [Request tracing evidence](../../docs/evidence/netpulse-request-tracing/README.md)
- [Hands-on 4 screenshots](../../docs/evidence/screenshots-2/)
- [Hands-on 4 submission PDF](../../docs/evidence/Netpulse-Hands-on-4-submission.pdf)

This lab continues the same SQLite-backed application; it does not introduce another service or database.