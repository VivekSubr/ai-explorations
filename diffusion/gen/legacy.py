"""Run a job built by a legacy entry-point script (text2img.py, img2img.py, example.py, text2video.py)."""

from __future__ import annotations

from .jobs import Job, JobError
from .worker import execute


def run_or_exit(parser, job: Job) -> None:
    """Run in this Python, reporting invalid jobs through argparse as the scripts always have."""
    try:
        execute(job, job.output)
    except JobError as exc:
        parser.error(str(exc))


def image_prompt_options(args) -> dict:
    return {"system_prompt": args.system_prompt, "no_system_prompt": args.no_system_prompt, "allow_cpu": args.allow_cpu}


def torch_image_options(args) -> dict:
    return {
        "variant": args.variant,
        "dtype": args.dtype,
        "device": args.device,
        "attention_slicing": args.attention_slicing,
        "allow_slow_directml": args.allow_slow_directml,
    }
