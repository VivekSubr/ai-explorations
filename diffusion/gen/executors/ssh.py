from __future__ import annotations

import dataclasses
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from ..jobs import Job, JobError
from ..registry import Registry

SSH_OPTIONS = ("-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ForwardAgent=no")
TARGET_PATTERN = re.compile(r"(?:[A-Za-z0-9_][A-Za-z0-9_.-]*@)?[A-Za-z0-9_][A-Za-z0-9_.-]*")
REMOTE_TMP_PATTERN = re.compile(r"/tmp/gen-job\.[A-Za-z0-9]{10}")
CUDA_CHECK = (
    "import torch\n"
    "if not torch.version.cuda or not torch.cuda.is_available():\n"
    "    raise SystemExit('CUDA is unavailable in the remote PyTorch environment')\n"
    "torch.ones(1, device='cuda').add_(1).item()\n"
    "print(torch.cuda.get_device_name(0))"
)


class SSHExecutor:
    """Runs jobs on an existing Linux NVIDIA GPU host (for example an E2E Networks node) over SSH.

    The host needs a checkout of this project at ``remote_dir`` and the model's runtime there.
    It does not provision machines, install packages, or forward credentials.
    """

    def __init__(
        self,
        target: str,
        remote_dir: str = "ai-explorations/diffusion",
        remote_python: str | None = None,
        registry: Registry | None = None,
        runtime: str | None = None,
    ):
        if not TARGET_PATTERN.fullmatch(target or ""):
            raise JobError("--target must be an SSH alias or user@host")
        self.target = target
        self.remote_dir = remote_dir
        self.remote_python_override = remote_python
        self.registry = registry or Registry.load()
        self.runtime = runtime

    def _ssh(self, command: str, **kwargs):
        return subprocess.run(["ssh", "-T", *SSH_OPTIONS, self.target, command], check=True, **kwargs)

    @staticmethod
    def _scp(source: str, destination: str, directory):
        subprocess.run(["scp", *SSH_OPTIONS, source, destination], cwd=directory, check=True)

    def _in_project(self) -> str:
        return f"cd -- {shlex.quote(self.remote_dir)}"

    def remote_python(self, entry=None) -> str:
        if self.remote_python_override:
            return self.remote_python_override
        names = [self.runtime] if self.runtime else list(entry.runtimes if entry else self.registry.runtimes)
        for name in names:
            runtime = self.registry.runtime(name)
            if runtime.platform != "windows":
                return runtime.python
        what = entry.id if entry else "this registry"
        raise JobError(f"No Linux runtime is defined for {what}; pass --remote-python")

    def check(self) -> None:
        python = self.remote_python(self.registry.model(self.registry.default_model("text2img")))
        self._ssh(f"{self._in_project()} && nvidia-smi && {shlex.join([python, '-c', CUDA_CHECK])}")

    def run(self, job: Job, output: Path) -> Path:
        entry = self.registry.model_for(job.validate())
        python = self.remote_python(entry)
        output = Path(output).absolute()
        if output.is_dir() or not output.parent.is_dir():
            raise JobError("--output must be a file in an existing directory")
        source = Path(job.input).absolute() if job.input else None
        if source and not source.is_file():
            raise JobError("--input must be an existing local file")

        with tempfile.TemporaryDirectory(dir=output.parent, prefix=".gen-") as local_dir:
            remote_dir = self._ssh(
                "mktemp -d /tmp/gen-job.XXXXXXXXXX", stdout=subprocess.PIPE, text=True
            ).stdout.strip()
            if not REMOTE_TMP_PATTERN.fullmatch(remote_dir):
                raise RuntimeError("Unexpected remote temporary directory returned by mktemp")
            try:
                remote_job = dataclasses.replace(
                    job,
                    input=f"{remote_dir}/input{source.suffix.lower()}" if source else None,
                    output=f"output{output.suffix.lower()}",
                )
                remote_job.save(Path(local_dir) / "job.json")
                self._scp(f".{os.sep}job.json", f"{self.target}:{remote_dir}/job.json", local_dir)
                if source:
                    self._scp(f".{os.sep}{source.name}", f"{self.target}:{remote_job.input}", source.parent)
                worker = shlex.join([python, "-m", "gen.worker", f"{remote_dir}/job.json", "--out-dir", f"{remote_dir}/out"])
                cuda_check = shlex.join([python, "-c", CUDA_CHECK])
                self._ssh(f"{self._in_project()} && {cuda_check} && {worker}")
                self._scp(f"{self.target}:{remote_dir}/out/{remote_job.output}", "result", local_dir)
                (Path(local_dir) / "result").replace(output)
            finally:
                try:
                    self._ssh(f"rm -rf -- {remote_dir}")
                except (OSError, subprocess.CalledProcessError) as exc:
                    print(f"Warning: could not clean up {remote_dir} on {self.target}: {exc}", file=sys.stderr)
        return output
