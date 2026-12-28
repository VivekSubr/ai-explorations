from __future__ import annotations

import os

from ..jobs import JobError
from .base import Adapter, image_prompts, job_errors, load_image, print_prompt_policy


def validate_ort_dir(path):
    if not os.path.isdir(path):
        raise JobError(f"ORT model directory does not exist: {path}")
    if not os.path.isfile(os.path.join(path, "model_index.json")):
        raise JobError(f"ORT model directory is missing model_index.json: {path}")


class StableDiffusion15Onnx(Adapter):
    """Stable Diffusion 1.5 pipelines exported to ONNX, on a local ONNX Runtime GPU provider."""

    tasks = ("text2img", "img2img")

    def run(self, job, model, output):
        import numpy as np
        from optimum.onnxruntime import ORTStableDiffusionImg2ImgPipeline, ORTStableDiffusionPipeline

        from compute import get_onnx_providers, select_onnx_provider

        params = model.settings(job)
        options = model.merged_options(job)
        ort_dir = model.resolve_source(job.source)
        providers = get_onnx_providers()
        with job_errors():
            provider = select_onnx_provider(
                requested_provider=options.get("provider"),
                allow_cpu=bool(options.get("allow_cpu")),
                providers=providers,
            )
        validate_ort_dir(ort_dir)
        prompt, negative_prompt = image_prompts(job, options)

        print("Available providers:", providers)
        print("Using provider:", provider)
        print_prompt_policy(options, negative_prompt)

        pipeline_class = ORTStableDiffusionPipeline if job.task == "text2img" else ORTStableDiffusionImg2ImgPipeline
        pipe = pipeline_class.from_pretrained(ort_dir, provider=provider)
        pipe.safety_checker = None
        pipe.feature_extractor = None

        seed = params.get("seed") or 0
        call = {
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "guidance_scale": params["cfg"],
            "num_inference_steps": params["steps"],
        }
        if job.task == "text2img":
            call.update(
                width=params["width"],
                height=params["height"],
                generator=np.random.RandomState(seed) if seed != 0 else None,
            )
        else:
            call.update(
                image=load_image(job.input, size=params["size"]),
                strength=params["strength"],
                seed=seed if seed != 0 else None,
            )
        result = pipe(**call)

        result.images[0].save(output)
        return output
