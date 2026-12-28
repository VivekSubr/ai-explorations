from __future__ import annotations

import contextlib
import inspect
from pathlib import Path

from ..jobs import JobError


class Adapter:
    """Runs one model family. Imports heavy libraries only inside ``run``."""

    tasks: tuple = ()

    def run(self, job, model, output: Path) -> Path:
        raise NotImplementedError


@contextlib.contextmanager
def job_errors():
    """Report setup checks from compute.py (RuntimeError) as job errors."""
    try:
        yield
    except RuntimeError as exc:
        raise JobError(str(exc)) from exc


def image_prompts(job, options: dict) -> tuple[str, str]:
    from compute import apply_image_prompt_defaults

    with job_errors():
        return apply_image_prompt_defaults(
            job.prompt,
            negative_prompt=job.negative_prompt,
            system_prompt=options.get("system_prompt"),
            disable_system_prompt=bool(options.get("no_system_prompt")),
        )


def print_prompt_policy(options: dict, negative_prompt: str) -> None:
    from compute import DEFAULT_IMAGE_SYSTEM_PROMPT

    system_prompt = options.get("system_prompt")
    shown = DEFAULT_IMAGE_SYSTEM_PROMPT if system_prompt is None else system_prompt
    print("Using system prompt:", "disabled" if options.get("no_system_prompt") else shown)
    print("Using negative prompt:", negative_prompt)


def load_image(path, size: int | None = None):
    from PIL import Image

    image = Image.open(path).convert("RGB")
    return image.resize((size, size)) if size else image


def filter_kwargs(function, kwargs: dict) -> tuple[dict, list]:
    """Split kwargs into those ``function`` accepts and the names it does not."""
    parameters = inspect.signature(function).parameters
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values()):
        return dict(kwargs), []
    kept = {key: value for key, value in kwargs.items() if key in parameters}
    return kept, sorted(set(kwargs) - set(kept))
