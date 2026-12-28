import argparse
import os

from compute import DEFAULT_IMAGE_MODEL, DEFAULT_IMAGE_SYSTEM_PROMPT, DEFAULT_IMAGE_VARIANT, DEFAULT_TORCH_DTYPE
from gen.jobs import Job
from gen.legacy import image_prompt_options, run_or_exit, torch_image_options


def output_path_or_error(parser, output):
    output_path = output.strip() or "output.png"
    if not os.path.splitext(output_path)[1]:
        parser.error("--output must include a file extension, for example output.png")
    return output_path


def main():
    ap = argparse.ArgumentParser(description="Stable Diffusion text2img using PyTorch DirectML by default, or ONNX Runtime with --ort_dir")
    ap.add_argument("--prompt", required=True, help="Text description of the image to generate")
    ap.add_argument("--output", default="out.png")
    ap.add_argument("--negative", default="", help="Additional negative prompt; appended to the shared photorealistic negative prompt")
    ap.add_argument("--system-prompt", default=DEFAULT_IMAGE_SYSTEM_PROMPT, help="Prompt prefix used to bias image generation")
    ap.add_argument("--no-system-prompt", action="store_true", help="Do not prepend the shared photorealistic prompt prefix")
    ap.add_argument("--model", default=DEFAULT_IMAGE_MODEL)
    ap.add_argument("--variant", default=DEFAULT_IMAGE_VARIANT, help="Optional diffusers weight variant, for example fp16")
    ap.add_argument("--dtype", default=DEFAULT_TORCH_DTYPE, help="Torch dtype for PyTorch mode: auto, float32, or float16")
    ap.add_argument("--ort_dir", help="Path to exported ORT pipeline directory; enables ONNX Runtime mode")
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--cfg", type=float, default=7.5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--width", type=int, default=512)
    ap.add_argument("--height", type=int, default=512)
    ap.add_argument("--provider", help="Optional ONNX Runtime provider override, for example DmlExecutionProvider")
    ap.add_argument("--attention-slicing", action="store_true", help="Enable diffusers attention slicing in PyTorch mode")
    ap.add_argument("--device", choices=("auto", "gpu", "cpu"), default="auto", help="Torch device selection")
    ap.add_argument("--allow_cpu", "--allow-cpu", dest="allow_cpu", action="store_true", help="Allow CPU fallback; generation requires a GPU by default")
    ap.add_argument("--allow-slow-directml", action="store_true", help="Allow DirectML profiles known to hang on this laptop")
    args = ap.parse_args()

    output_path = output_path_or_error(ap, args.output)
    options = image_prompt_options(args)
    if args.ort_dir:
        model, source = "sd15-onnx", args.ort_dir
        options["provider"] = args.provider
    else:
        model, source = "sd15", args.model
        options.update(torch_image_options(args), scheduler="default")

    run_or_exit(ap, Job(
        task="text2img",
        model=model,
        source=source,
        prompt=args.prompt,
        negative_prompt=args.negative,
        output=output_path,
        params={"steps": args.steps, "cfg": args.cfg, "seed": args.seed, "width": args.width, "height": args.height},
        options=options,
    ))


if __name__ == "__main__":
    main()