from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from . import PROJECT_ROOT
from .jobs import TASKS, JobError

REGISTRY_ENV = "GEN_REGISTRY"


@dataclass(frozen=True)
class Runtime:
    """A Python environment that can run some adapters."""

    name: str
    python: str
    platform: str = "any"
    description: str = ""
    setup: str = ""
    requires: tuple = ()

    @property
    def env_override(self) -> str:
        return f"GEN_PYTHON_{self.name.upper().replace('-', '_')}"

    def local_python(self) -> Path:
        path = Path(os.environ.get(self.env_override) or self.python).expanduser()
        return path if path.is_absolute() else PROJECT_ROOT / path

    def missing_packages(self) -> list | None:
        """Required modules this runtime's Python cannot import; None when the Python itself is missing."""
        python = self.local_python()
        if not python.is_file():
            return None
        key = (str(python), self.requires)
        if key not in _MISSING_CACHE:
            _MISSING_CACHE[key] = _find_missing(python, self.requires)
        return list(_MISSING_CACHE[key])

    def available_locally(self) -> bool:
        return self.missing_packages() == []

    def status(self) -> str:
        missing = self.missing_packages()
        if missing is None:
            return f"no Python at {self.local_python()}"
        if missing:
            return f"{self.local_python()} is missing {', '.join(missing)}"
        return "ready"


def same_interpreter(left, right) -> bool:
    """True for the same Python, including python/python3 links in one venv's bin directory.

    Symlinks are not followed across directories: a venv's python links to its base interpreter.
    """
    left, right = os.path.abspath(left), os.path.abspath(right)
    if os.path.normcase(left) == os.path.normcase(right):
        return True
    if os.path.normcase(os.path.dirname(left)) != os.path.normcase(os.path.dirname(right)):
        return False
    try:
        return os.path.samefile(left, right)
    except OSError:
        return False


_MISSING_CACHE: dict = {}
_FIND_MISSING = "import importlib.util, sys; print(' '.join(m for m in sys.argv[1:] if importlib.util.find_spec(m) is None))"


def _find_missing(python: Path, modules: tuple) -> tuple:
    if not modules:
        return ()
    if same_interpreter(python, sys.executable):
        return tuple(m for m in modules if importlib.util.find_spec(m) is None)
    try:
        result = subprocess.run(
            [str(python), "-c", _FIND_MISSING, *modules],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return tuple(modules)
    if result.returncode != 0:
        return tuple(modules)
    return tuple(result.stdout.split())


@dataclass(frozen=True)
class ModelEntry:
    """How to run one model: its adapter, weights, environments, and defaults."""

    id: str
    adapter: str
    source: str
    tasks: tuple
    runtimes: tuple
    cloud_only: bool = False
    hf_id: str | None = None
    defaults: dict = field(default_factory=dict)
    options: dict = field(default_factory=dict)
    files: dict = field(default_factory=dict)
    notes: str = ""

    def resolve_source(self, override: str | None = None) -> str:
        """Return the weights location on this machine.

        An explicit override is used verbatim. A relative registry source is resolved
        against the project root when present, otherwise the Hugging Face id is used.
        """
        if override:
            return override
        candidate = Path(self.source).expanduser()
        if not candidate.is_absolute():
            rooted = PROJECT_ROOT / candidate
            if rooted.exists():
                return str(rooted)
            if self.hf_id:
                return self.hf_id
        return self.source

    def settings(self, job) -> dict:
        """Model defaults for the task, overridden by explicitly set job params."""
        merged = dict(self.defaults.get(job.task, {}))
        merged.update({key: value for key, value in job.params.items() if value is not None})
        return merged

    def merged_options(self, job) -> dict:
        merged = dict(self.options)
        merged.update({key: value for key, value in job.options.items() if value is not None})
        return merged


class Registry:
    def __init__(self, data: dict, path: Path | None = None):
        self.path = path
        try:
            self.runtimes = {
                name: Runtime(name=name, **{**spec, "requires": tuple(spec.get("requires", ()))})
                for name, spec in data.get("runtimes", {}).items()
            }
            self.models = {
                model_id: ModelEntry(
                    id=model_id,
                    **{
                        **spec,
                        "tasks": tuple(spec["tasks"]),
                        "runtimes": tuple(spec["runtimes"]),
                    },
                )
                for model_id, spec in data.get("models", {}).items()
            }
        except (KeyError, TypeError) as exc:
            raise JobError(f"Invalid model registry {path or ''}: {exc}") from exc
        self.default_models = dict(data.get("default_models", {}))
        self._check()

    def _check(self) -> None:
        for entry in self.models.values():
            for task in entry.tasks:
                if task not in TASKS:
                    raise JobError(f"Model {entry.id} declares unknown task {task!r}")
            for name in entry.runtimes:
                if name not in self.runtimes:
                    raise JobError(f"Model {entry.id} uses undefined runtime {name!r}")
        for task, model_id in self.default_models.items():
            if model_id not in self.models or task not in self.models[model_id].tasks:
                raise JobError(f"Default model {model_id!r} cannot run task {task!r}")

    @classmethod
    def load(cls, path: Path | None = None) -> Registry:
        path = Path(path or os.environ.get(REGISTRY_ENV) or PROJECT_ROOT / "models.json")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise JobError(f"Cannot read model registry {path}: {exc}") from exc
        return cls(data, path)

    def model(self, model_id: str) -> ModelEntry:
        try:
            return self.models[model_id]
        except KeyError:
            raise JobError(
                f"Unknown model {model_id!r}. Registered models: {', '.join(sorted(self.models))}"
            ) from None

    def runtime(self, name: str) -> Runtime:
        try:
            return self.runtimes[name]
        except KeyError:
            raise JobError(f"Unknown runtime {name!r}. Defined runtimes: {', '.join(sorted(self.runtimes))}") from None

    def default_model(self, task: str) -> str:
        try:
            return self.default_models[task]
        except KeyError:
            raise JobError(f"No default model for task {task!r}; pass --model") from None

    def model_for(self, job) -> ModelEntry:
        entry = self.model(job.model)
        if job.task not in entry.tasks:
            raise JobError(f"Model {entry.id} does not support {job.task}; it supports: {', '.join(entry.tasks)}")
        return entry
