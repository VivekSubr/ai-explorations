from __future__ import annotations

import dataclasses
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .. import PROJECT_ROOT
from ..jobs import Job, JobError
from ..registry import Registry, Runtime, same_interpreter
from ..worker import MISSING_PACKAGE_EXIT


def _missing_package_message(runtime: Runtime, module: str | None) -> str:
    what = f"the {module!r} package" if module else "a package (see the message above)"
    return f"Runtime {runtime.name} ({runtime.local_python()}) is missing {what}. Setup: {runtime.setup}"


def _runtime_path_converter(python: Path):
    """Windows Python launched from WSL needs Windows paths."""
    if sys.platform.startswith("linux") and python.suffix.lower() == ".exe" and shutil.which("wslpath"):
        def convert(path) -> str:
            return subprocess.run(
                ["wslpath", "-w", str(path)], check=True, stdout=subprocess.PIPE, text=True
            ).stdout.strip()
        return convert
    return str


class LocalExecutor:
    """Runs jobs on this machine, in the first set-up runtime the model supports."""

    def __init__(self, registry: Registry | None = None, runtime: str | None = None, allow_heavy: bool = False):
        self.registry = registry or Registry.load()
        self.runtime = runtime
        self.allow_heavy = allow_heavy

    def select_runtime(self, entry) -> Runtime:
        if self.runtime and self.runtime not in entry.runtimes:
            raise JobError(f"Model {entry.id} does not run in runtime {self.runtime!r}; it supports: {', '.join(entry.runtimes)}")
        names = [self.runtime] if self.runtime else list(entry.runtimes)
        runtimes = [self.registry.runtime(name) for name in names]
        for runtime in runtimes:
            if runtime.available_locally():
                return runtime
        hints = "; ".join(f"{r.name}: {r.status()} (setup: {r.setup}; or point {r.env_override} at a ready Python)" for r in runtimes)
        raise JobError(f"No local runtime for {entry.id} is ready. {hints}")

    def run(self, job: Job, output: Path) -> Path:
        entry = self.registry.model_for(job.validate())
        if entry.cloud_only and not self.allow_heavy:
            raise JobError(
                f"{entry.id} is marked cloud-only ({entry.notes or 'too large for this machine'}). "
                "Run it with --on ssh:<target>, or pass --allow-heavy to try locally."
            )
        if job.input and not Path(job.input).is_file():
            raise JobError(f"Input image does not exist: {job.input}")
        runtime = self.select_runtime(entry)
        python = runtime.local_python()
        output = Path(output).absolute()
        output.parent.mkdir(parents=True, exist_ok=True)
        if same_interpreter(python, sys.executable):
            from ..worker import execute

            try:
                return execute(job, output, self.registry, announce=False)
            except ModuleNotFoundError as exc:
                raise JobError(_missing_package_message(runtime, exc.name)) from exc
        return self._run_in(runtime, job, output)

    def _run_in(self, runtime: Runtime, job: Job, output: Path) -> Path:
        python = runtime.local_python()
        convert = _runtime_path_converter(python)
        source = job.source
        if source and Path(source).exists():
            source = convert(Path(source).absolute())
        with tempfile.TemporaryDirectory(dir=output.parent, prefix=".gen-") as directory:
            directory = Path(directory)
            staged = dataclasses.replace(
                job,
                input=convert(Path(job.input).absolute()) if job.input else None,
                source=source,
                output=output.name,
            )
            staged.save(directory / "job.json")
            env = dict(os.environ)
            if self.registry.path:
                env["GEN_REGISTRY"] = convert(Path(self.registry.path).absolute())
            command = [str(python), "-m", "gen.worker", convert(directory / "job.json"), "--out-dir", convert(directory / "out")]
            result = subprocess.run(command, cwd=PROJECT_ROOT, env=env)
            if result.returncode == 2:
                raise JobError(f"The worker rejected the job (see the message above); runtime: {python}")
            if result.returncode == MISSING_PACKAGE_EXIT:
                raise JobError(_missing_package_message(runtime, None))
            if result.returncode != 0:
                raise RuntimeError(f"Worker failed with exit code {result.returncode}; runtime: {python}")
            produced = directory / "out" / output.name
            if not produced.is_file():
                raise RuntimeError(f"Worker finished but did not write {produced.name}")
            produced.replace(output)
        return output
