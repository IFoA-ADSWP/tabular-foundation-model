"""Compatibility shim: implementation lives in the pinned tfm-harness package."""

from __future__ import annotations

import tfm_harness.capture_reader as _impl

for _name in dir(_impl):
    if not _name.startswith("__"):
        globals()[_name] = getattr(_impl, _name)


def __getattr__(name):
    return getattr(_impl, name)
