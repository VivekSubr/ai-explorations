"""Executors decide where a job runs. Each hands the job to ``gen.worker``."""

from .local import LocalExecutor
from .ssh import SSHExecutor

__all__ = ["LocalExecutor", "SSHExecutor"]
