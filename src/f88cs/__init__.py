"""Chấm điểm tín dụng cho khoản vay cầm cố đăng ký xe."""
import sys

# Console Windows mặc định không in được tiếng Việt.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
