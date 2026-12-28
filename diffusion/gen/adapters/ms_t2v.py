from __future__ import annotations

from .base import Adapter, job_errors


class ModelScopeTextToVideo(Adapter):
    """ModelScope text-to-video (damo-vilab) on PyTorch."""

    tasks = ("text2video",)

    def run(self, job, model, output):
        import imageio.v3 as imageio
        import torch
        from diffusers import TextToVideoSDPipeline

        from compute import select_torch_device, select_torch_dtype

        params = model.settings(job)
        options = model.merged_options(job)
        with job_errors():
            device, backend = select_torch_device(
                allow_cpu=bool(options.get("allow_cpu")), device=options.get("device", "auto")
            )
            torch_dtype, dtype_name = select_torch_dtype(options.get("dtype", "auto"), backend=backend)

        print("Using PyTorch backend:", backend)
        print("Using PyTorch device:", device)
        print("Using PyTorch dtype:", dtype_name)
        seed = params.get("seed")
        if seed:
            torch.manual_seed(seed)

        pipe = TextToVideoSDPipeline.from_pretrained(model.resolve_source(job.source), torch_dtype=torch_dtype)
        pipe.enable_attention_slicing()
        pipe = pipe.to(device)

        call = {
            "num_frames": params["frames"],
            "num_inference_steps": params["steps"],
            "guidance_scale": params["cfg"],
            "width": params["width"],
            "height": params["height"],
        }
        if job.negative_prompt:
            call["negative_prompt"] = job.negative_prompt
        with torch.no_grad():
            frames = pipe(job.prompt, **call).frames[0]

        imageio.imwrite(output, frames, fps=params["fps"])
        return output
