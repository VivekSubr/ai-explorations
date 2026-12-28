from __future__ import annotations

from ..jobs import JobError
from .base import Adapter, filter_kwargs, job_errors

TORCH_DTYPES = {
    "bfloat16": "bfloat16",
    "bf16": "bfloat16",
    "float16": "float16",
    "fp16": "float16",
    "float32": "float32",
    "fp32": "float32",
}


class QwenImage(Adapter):
    """Qwen-Image-2.1 via Diffusers' QwenImage21Pipeline: text-to-image and reference-image editing."""

    tasks = ("text2img", "img2img")

    def run(self, job, model, output):
        import torch

        try:
            from diffusers import QwenImage21Pipeline
        except ImportError as exc:
            raise JobError(
                "This Python's diffusers has no QwenImage21Pipeline. Run Qwen-Image-2.1 in the qwen runtime "
                "(make setup-qwen), which installs diffusers from source."
            ) from exc
        from PIL import Image

        from compute import select_torch_device

        params = model.settings(job)
        options = model.merged_options(job)
        dtype_name = TORCH_DTYPES.get(str(options.get("dtype", "bfloat16")).lower())
        if dtype_name is None:
            raise JobError("dtype must be one of: bfloat16, float16, float32")
        with job_errors():
            device, backend = select_torch_device(
                allow_cpu=bool(options.get("allow_cpu")), device=options.get("device", "auto")
            )

        print("Using PyTorch backend:", backend)
        print("Using PyTorch device:", device)
        print("Using PyTorch dtype:", dtype_name)

        pipe = QwenImage21Pipeline.from_pretrained(
            model.resolve_source(job.source), torch_dtype=getattr(torch, dtype_name)
        )
        if options.get("cpu_offload"):
            pipe.enable_model_cpu_offload()
        else:
            pipe = pipe.to(device)

        call = {"prompt": job.prompt, "num_inference_steps": params["steps"]}
        if job.negative_prompt:
            call["negative_prompt"] = job.negative_prompt
        for name in ("width", "height"):
            if params.get(name):
                call[name] = params[name]
        if job.task == "img2img":
            call["image"] = Image.open(job.input)
        seed = params.get("seed")
        if seed:
            generator_device = "cuda" if getattr(device, "type", str(device)) == "cuda" else "cpu"
            call["generator"] = torch.Generator(generator_device).manual_seed(seed)
        kept, dropped = filter_kwargs(pipe.__call__, call)
        if params.get("cfg") is not None:
            guidance, _ = filter_kwargs(pipe.__call__, {"true_cfg_scale": None, "guidance_scale": None})
            if guidance:
                kept[next(iter(guidance))] = params["cfg"]
            else:
                dropped.append("cfg")
        if dropped:
            print("Ignoring settings QwenImage21Pipeline does not accept:", ", ".join(dropped))

        with torch.inference_mode():
            image = pipe(**kept).images[0]
        image.save(output)
        return output
