from __future__ import annotations

import importlib

from ..jobs import JobError
from .base import Adapter

ADAPTERS = {
    "sd15": "gen.adapters.sd15:StableDiffusion15",
    "sd15_onnx": "gen.adapters.sd15_onnx:StableDiffusion15Onnx",
    "ms_t2v": "gen.adapters.ms_t2v:ModelScopeTextToVideo",
    "qwen_image": "gen.adapters.qwen_image:QwenImage",
    "ltx": "gen.adapters.ltx:LTXVideo",
}


def load_adapter(name: str) -> Adapter:
    """Load an adapter by registered name, or by ``module:Class`` for out-of-tree adapters."""
    target = ADAPTERS.get(name, name)
    module_name, sep, class_name = target.partition(":")
    if not sep:
        raise JobError(f"Unknown adapter {name!r}. Known adapters: {', '.join(sorted(ADAPTERS))}")
    try:
        adapter_class = getattr(importlib.import_module(module_name), class_name)
    except (ImportError, AttributeError) as exc:
        raise JobError(f"Cannot load adapter {name!r} ({target}): {exc}") from exc
    return adapter_class()
