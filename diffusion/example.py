import argparse
import os

from compute import DEFAULT_IMAGE_MODEL, DEFAULT_IMAGE_SYSTEM_PROMPT, DEFAULT_IMAGE_VARIANT, DEFAULT_TORCH_DTYPE
from gen.jobs import Job
from gen.legacy import image_prompt_options, run_or_exit, torch_image_options


def main():
    parser = argparse.ArgumentParser(description="Stable Diffusion text2img using a required PyTorch GPU backend")
    parser.add_argument("--prompt", required=True, help="Text description of the image to generate")
    parser.add_argument("--output", default="output.png")
    parser.add_argument("--negative", default="", help="Additional negative prompt; appended to the shared photorealistic negative prompt")
    parser.add_argument("--system-prompt", default=DEFAULT_IMAGE_SYSTEM_PROMPT, help="Prompt prefix used to bias image generation")
    parser.add_argument("--no-system-prompt", action="store_true", help="Do not prepend the shared photorealistic prompt prefix")
    parser.add_argument("--model", default=DEFAULT_IMAGE_MODEL)
    parser.add_argument("--variant", default=DEFAULT_IMAGE_VARIANT, help="Optional diffusers weight variant, for example fp16")
    parser.add_argument("--dtype", default=DEFAULT_TORCH_DTYPE, help="Torch dtype: auto, float32, or float16")
    parser.add_argument("--steps", type=int, default=25)
    parser.add_argument("--cfg", type=float, default=7.5)
    parser.add_argument("--width", type=int, default=512)
    parser.add_argument("--height", type=int, default=512)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--attention-slicing", action="store_true", help="Enable diffusers attention slicing")
    parser.add_argument("--device", choices=("auto", "gpu", "cpu"), default="auto", help="Torch device selection")
    parser.add_argument("--allow-cpu", action="store_true", help="Allow CPU fallback; generation requires a GPU by default")
    parser.add_argument("--allow-slow-directml", action="store_true", help="Allow DirectML profiles known to hang on this laptop")
    args = parser.parse_args()

    output_path = args.output.strip() or "output.png"
    if not os.path.splitext(output_path)[1]:
        parser.error("--output must include a file extension, for example output.png")

    run_or_exit(parser, Job(
        task="text2img",
        model="sd15",
        source=args.model,
        prompt=args.prompt,
        negative_prompt=args.negative,
        output=output_path,
        params={"steps": args.steps, "cfg": args.cfg, "seed": args.seed, "width": args.width, "height": args.height},
        options={**image_prompt_options(args), **torch_image_options(args), "scheduler": "dpmpp_karras"},
    ))


if __name__ == "__main__":
    main()
