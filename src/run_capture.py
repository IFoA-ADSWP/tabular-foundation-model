"""Compatibility shim: implementation lives in the pinned tfm-harness package."""

from __future__ import annotations

import tfm_harness.run_capture as _impl
from tfm_harness.run_capture import main  # noqa: F401

for _name in dir(_impl):
    if not _name.startswith("__"):
        globals()[_name] = getattr(_impl, _name)


def __getattr__(name):
    return getattr(_impl, name)


if __name__ == "__main__":
    raise SystemExit(main())
