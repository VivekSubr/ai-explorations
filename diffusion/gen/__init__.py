"""Decoupled diffusion generation: job specs, model adapters, and executors.

A job (what to generate) is independent of the model adapter (how a model runs it)
and of the executor (where it runs). Executors hand a job file to the worker,
``python -m gen.worker job.json --out-dir DIR``, in the model's runtime environment.
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
