"""Executor-to-adapter contract: ``python -m gen.worker JOB_JSON --out-dir DIR``.

Runs one job in the current Python environment and writes its single artifact to
``DIR/<job output file name>``. Exit status 2 means the job was invalid; 3 means a
package the model needs is not installed in this environment.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import load_adapter
from .jobs import Job, JobError
from .registry import Registry

MISSING_PACKAGE_EXIT = 3


def execute(job: Job, output: Path, registry: Registry | None = None, announce: bool = True) -> Path:
    registry = registry or Registry.load()
    entry = registry.model_for(job.validate())
    adapter = load_adapter(entry.adapter)
    if job.task not in adapter.tasks:
        raise JobError(f"Adapter {entry.adapter} cannot run {job.task}")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    result = adapter.run(job, entry, output)
    if announce:
        print(f"Saved: {result}")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run one diffusion job file in this Python environment")
    parser.add_argument("job", type=Path, help="Path to a job JSON file")
    parser.add_argument("--out-dir", type=Path, required=True, help="Directory for the generated artifact")
    args = parser.parse_args(argv)
    try:
        job = Job.load(args.job)
        execute(job, args.out_dir / Path(job.output).name)
    except JobError as exc:
        print(f"gen.worker: error: {exc}", file=sys.stderr)
        return 2
    except ModuleNotFoundError as exc:
        print(f"gen.worker: error: {sys.executable} cannot import {exc.name!r}; install the model's runtime packages", file=sys.stderr)
        return MISSING_PACKAGE_EXIT
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
