from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

TASKS = ("text2img", "img2img", "text2video", "image2video")
INPUT_TASKS = frozenset({"img2img", "image2video"})
VIDEO_TASKS = frozenset({"text2video", "image2video"})
POSITIVE_INT_PARAMS = ("steps", "width", "height", "size", "frames", "fps")


class JobError(ValueError):
    """A job that cannot run as specified; reported to the user without a traceback."""


@dataclass
class Job:
    """What to generate. Contains no device, environment, or machine details."""

    task: str
    model: str
    prompt: str
    output: str
    negative_prompt: str = ""
    input: str | None = None
    source: str | None = None
    params: dict = field(default_factory=dict)
    options: dict = field(default_factory=dict)

    def validate(self) -> Job:
        if self.task not in TASKS:
            raise JobError(f"Unknown task {self.task!r}; expected one of: {', '.join(TASKS)}")
        if not (self.model or "").strip():
            raise JobError("A model id is required.")
        if not (self.prompt or "").strip():
            raise JobError("Prompt cannot be empty.")
        if not Path(self.output or "").suffix:
            raise JobError("--output must include a file extension, for example output.png")
        if self.task in INPUT_TASKS and not self.input:
            raise JobError(f"Task {self.task} requires an input image.")
        if self.task not in INPUT_TASKS and self.input:
            raise JobError(f"Task {self.task} does not take an input image.")
        for name in POSITIVE_INT_PARAMS:
            value = self.params.get(name)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 1):
                raise JobError(f"{name} must be a positive integer")
        return self

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Job:
        known = {f.name for f in fields(cls)}
        unknown = sorted(set(data) - known)
        if unknown:
            raise JobError(f"Unknown job fields: {', '.join(unknown)}")
        try:
            return cls(**data)
        except TypeError as exc:
            raise JobError(f"Invalid job: {exc}") from exc

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> Job:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise JobError(f"Cannot read job file {path}: {exc}") from exc
        if not isinstance(data, dict):
            raise JobError(f"Job file {path} must contain a JSON object")
        return cls.from_dict(data)


def default_output(task: str) -> str:
    return "output.mp4" if task in VIDEO_TASKS else "output.png"
