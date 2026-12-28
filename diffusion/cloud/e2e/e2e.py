import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from gen.executors import ssh as ssh_executor  # noqa: E402
from gen.jobs import Job, JobError  # noqa: E402
from gen.registry import Registry  # noqa: E402

JOBS = {"text2img": "text2img", "img2img": "img2img", "video": "text2video"}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run diffusion workloads on an existing E2E Networks GPU node")
    parser.add_argument("--target", required=True, help="SSH config alias or user@host (hostname or IPv4)")
    parser.add_argument("--remote-dir", default="ai-explorations/diffusion", help="Remote diffusion checkout")
    parser.add_argument("--remote-python", help="Remote Python for every model (default: the model's runtime in models.json)")
    jobs = parser.add_subparsers(dest="job", required=True)
    jobs.add_parser("check", help="Verify the NVIDIA driver and a PyTorch CUDA operation")
    for name, task in JOBS.items():
        job = jobs.add_parser(name)
        job.add_argument("--prompt", required=True)
        job.add_argument("--model", help=f"Registered model id (default: the {task} default in models.json)")
        job.add_argument("--output", type=Path, default=Path("output.mp4" if name == "video" else "output.png"))
        job.add_argument("--steps", type=int)
        if name == "img2img":
            job.add_argument("--input", required=True, type=Path)
    args = parser.parse_args(argv)

    if args.job != "check":
        output = args.output.absolute()
        suffix = ".mp4" if args.job == "video" else ".png"
        if output.suffix.lower() != suffix or not output.parent.is_dir() or output.is_dir():
            parser.error(f"--output must be a {suffix} file in an existing directory")
        if args.steps is not None and args.steps < 1:
            parser.error("--steps must be positive")
        if args.job == "img2img" and not args.input.is_file():
            parser.error("--input must be an existing local file")

    try:
        registry = Registry.load()
        executor = ssh_executor.SSHExecutor(args.target, args.remote_dir, args.remote_python, registry)
    except JobError as exc:
        parser.error(str(exc))

    try:
        if args.job == "check":
            executor.check()
        else:
            task = JOBS[args.job]
            executor.run(Job(
                task=task,
                model=args.model or registry.default_model(task),
                prompt=args.prompt,
                output=output.name,
                input=str(args.input) if args.job == "img2img" else None,
                params={} if args.steps is None else {"steps": args.steps},
                options={} if task == "text2video" else {"device": "gpu"},
            ), output)
            print(f"Saved: {output}")
    except JobError as exc:
        print(f"E2E connector: {exc}", file=sys.stderr)
        return 2
    except subprocess.CalledProcessError as exc:
        print(f"{exc.cmd[0]} failed (exit {exc.returncode}); see the output above", file=sys.stderr)
        return 1
    except (OSError, RuntimeError) as exc:
        print(f"E2E connector: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
