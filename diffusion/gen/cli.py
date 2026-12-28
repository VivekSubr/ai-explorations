"""Command line: ``python -m gen {models,run,check}``."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .executors import LocalExecutor, SSHExecutor
from .jobs import TASKS, Job, JobError, default_output
from .registry import Registry

PARAM_FLAGS = (
    ("steps", int, "Denoising steps"),
    ("cfg", float, "Guidance scale"),
    ("seed", int, "Random seed (0 = random)"),
    ("width", int, "Output width in pixels"),
    ("height", int, "Output height in pixels"),
    ("size", int, "img2img: resize the input to SIZE x SIZE"),
    ("strength", float, "img2img: how far to move from the input; image2video: conditioning strength"),
    ("frames", int, "Video frames"),
    ("fps", int, "Video frames per second"),
)


def parse_setting(text: str) -> tuple[str, object]:
    key, sep, raw = text.partition("=")
    if not sep or not key:
        raise argparse.ArgumentTypeError(f"expected KEY=VALUE, got {text!r}")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        value = raw
    return key.replace("-", "_"), value


def parse_target(text: str) -> tuple[str, str | None]:
    if text == "local":
        return "local", None
    kind, sep, target = text.partition(":")
    if kind == "ssh" and sep and target:
        return "ssh", target
    raise argparse.ArgumentTypeError("--on must be 'local' or 'ssh:<alias or user@host>'")


def add_executor_args(parser: argparse.ArgumentParser, default: str = "local") -> None:
    parser.add_argument("--on", type=parse_target, default=parse_target(default), metavar="local|ssh:TARGET", help=f"Where to run (default: {default})")
    parser.add_argument("--runtime", help="Force one of the model's runtimes, for example torch or directml")
    parser.add_argument("--remote-dir", default="ai-explorations/diffusion", help="ssh: project checkout on the remote host")
    parser.add_argument("--remote-python", help="ssh: remote Python for every runtime (default: from models.json)")


def make_executor(args, registry: Registry):
    kind, target = args.on
    if kind == "ssh":
        return SSHExecutor(target, args.remote_dir, args.remote_python, registry, args.runtime)
    return LocalExecutor(registry, args.runtime, getattr(args, "allow_heavy", False))


def list_models(registry: Registry) -> None:
    defaults = {}
    for task, model_id in registry.default_models.items():
        defaults.setdefault(model_id, []).append(task)
    for entry in registry.models.values():
        where = "cloud-only" if entry.cloud_only else "local or cloud"
        local = [name for name in entry.runtimes if registry.runtime(name).available_locally()]
        print(f"{entry.id}")
        print(f"  tasks:    {', '.join(entry.tasks)}" + (f" (default for {', '.join(defaults[entry.id])})" if entry.id in defaults else ""))
        print(f"  runtimes: {', '.join(entry.runtimes)} (set up here: {', '.join(local) or 'none'})")
        print(f"  weights:  {entry.resolve_source()}")
        print(f"  where:    {where}" + (f" - {entry.notes}" if entry.notes else ""))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m gen", description="Run diffusion jobs on any registered model, locally or on a GPU host")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("models", help="List registered models and which runtimes are set up here")

    check = commands.add_parser("check", help="Verify the NVIDIA driver and a PyTorch CUDA operation on an SSH host")
    add_executor_args(check, default="local")

    run = commands.add_parser("run", help="Generate an image or video")
    run.add_argument("task", choices=TASKS)
    run.add_argument("--prompt", required=True)
    run.add_argument("--model", help="Registered model id (default: the task's default in models.json)")
    run.add_argument("--input", help="Input image for img2img or image2video")
    run.add_argument("--output", help="Output file (default: output.png or output.mp4)")
    run.add_argument("--negative", default="", help="Negative prompt, for models that use one")
    run.add_argument("--source", help="Override the model's weights location (local path or Hugging Face id)")
    for name, kind, help_text in PARAM_FLAGS:
        run.add_argument(f"--{name}", type=kind, help=help_text)
    run.add_argument("--set", dest="settings", type=parse_setting, action="append", default=[], metavar="KEY=VALUE", help="Adapter option, for example dtype=float16 or cpu_offload=true")
    run.add_argument("--allow-heavy", action="store_true", help="Run a cloud-only model locally anyway")
    add_executor_args(run)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        registry = Registry.load()
        if args.command == "models":
            list_models(registry)
            return 0
        if args.command == "check":
            if args.on[0] != "ssh":
                parser.error("check needs --on ssh:<target>")
            make_executor(args, registry).check()
            return 0

        job = Job(
            task=args.task,
            model=args.model or registry.default_model(args.task),
            prompt=args.prompt,
            output=args.output or default_output(args.task),
            negative_prompt=args.negative,
            input=args.input,
            source=args.source,
            params={name: getattr(args, name) for name, _, _ in PARAM_FLAGS if getattr(args, name) is not None},
            options=dict(args.settings),
        )
        output = Path(job.output)
        result = make_executor(args, registry).run(job, output)
        print(f"Saved: {result}")
    except JobError as exc:
        parser.exit(2, f"{parser.prog}: error: {exc}\n")
    except subprocess.CalledProcessError as exc:
        print(f"{exc.cmd[0]} failed (exit {exc.returncode}); see the output above", file=sys.stderr)
        return 1
    except (OSError, RuntimeError) as exc:
        print(f"{parser.prog}: {exc}", file=sys.stderr)
        return 1
    return 0
