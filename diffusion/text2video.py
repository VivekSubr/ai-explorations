import argparse

from compute import DEFAULT_TORCH_DTYPE, DEFAULT_VIDEO_MODEL, select_torch_device, select_torch_dtype
from gen.jobs import Job
from gen.legacy import run_or_exit


def main():
    parser = argparse.ArgumentParser(description="Text-to-video using a required PyTorch GPU backend")
    parser.add_argument("--prompt", help="Text description of the video to generate")
    parser.add_argument("--output", default="video/output.mp4")
    parser.add_argument("--model", default=DEFAULT_VIDEO_MODEL)
    parser.add_argument("--frames", type=int, default=16)
    parser.add_argument("--steps", type=int, default=20)
    parser.add_argument("--fps", type=int, default=8)
    parser.add_argument("--cfg", type=float, default=7.5)
    parser.add_argument("--width", type=int, default=256)
    parser.add_argument("--height", type=int, default=256)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--dtype", default=DEFAULT_TORCH_DTYPE, help="Torch dtype: auto, float32, or float16")
    parser.add_argument("--allow-cpu", action="store_true", help="Allow CPU fallback; generation requires a GPU by default")
    parser.add_argument("--check", action="store_true", help="Only verify imports and GPU device selection; do not load the model")
    args = parser.parse_args()

    if not args.prompt and not args.check:
        parser.error("--prompt is required unless --check is used")

    if args.check:
        try:
            device, backend = select_torch_device(allow_cpu=args.allow_cpu)
            _, dtype_name = select_torch_dtype(args.dtype, backend=backend)
        except RuntimeError as exc:
            parser.error(str(exc))
        print("Using PyTorch backend:", backend)
        print("Using PyTorch device:", device)
        print("Using PyTorch dtype:", dtype_name)
        print("Video DirectML smoke check passed.")
        return

    run_or_exit(parser, Job(
        task="text2video",
        model="ms-t2v",
        source=args.model,
        prompt=args.prompt,
        output=args.output,
        params={
            "frames": args.frames,
            "steps": args.steps,
            "fps": args.fps,
            "cfg": args.cfg,
            "width": args.width,
            "height": args.height,
            "seed": args.seed,
        },
        options={"dtype": args.dtype, "allow_cpu": args.allow_cpu},
    ))


if __name__ == "__main__":
    main()
