from __future__ import annotations

from .base import Adapter, image_prompts, job_errors, load_image, print_prompt_policy

DEFAULT_SCHEDULERS = {"text2img": "default", "img2img": "dpmpp_karras"}


class StableDiffusion15(Adapter):
    """Stable Diffusion 1.5 checkpoints in Diffusers format on PyTorch (DirectML, CUDA, ROCm, or CPU)."""

    tasks = ("text2img", "img2img")

    def run(self, job, model, output):
        import torch
        from diffusers import DPMSolverMultistepScheduler, StableDiffusionImg2ImgPipeline, StableDiffusionPipeline

        from compute import select_torch_device, select_torch_dtype, validate_torch_diffusion_profile

        params = model.settings(job)
        options = model.merged_options(job)
        source = model.resolve_source(job.source)
        variant = (options.get("variant") or "").strip()
        attention_slicing = bool(options.get("attention_slicing"))
        with job_errors():
            device, backend = select_torch_device(
                allow_cpu=bool(options.get("allow_cpu")), device=options.get("device", "auto")
            )
            torch_dtype, dtype_name = select_torch_dtype(options.get("dtype", "auto"), backend=backend, variant=variant)
        prompt, negative_prompt = image_prompts(job, options)
        with job_errors():
            validate_torch_diffusion_profile(
                model=source,
                backend=backend,
                attention_slicing=attention_slicing,
                allow_slow_directml=bool(options.get("allow_slow_directml")),
            )

        print("Using PyTorch backend:", backend)
        print("Using PyTorch device:", device)
        print("Using PyTorch dtype:", dtype_name)
        print_prompt_policy(options, negative_prompt)
        seed = params.get("seed")
        if seed:
            torch.manual_seed(seed)

        pipeline_class = StableDiffusionPipeline if job.task == "text2img" else StableDiffusionImg2ImgPipeline
        pipe = pipeline_class.from_pretrained(
            source,
            variant=variant or None,
            torch_dtype=torch_dtype,
            safety_checker=None,
            feature_extractor=None,
            requires_safety_checker=False,
        )
        if options.get("scheduler", DEFAULT_SCHEDULERS[job.task]) == "dpmpp_karras":
            pipe.scheduler = DPMSolverMultistepScheduler.from_config(
                pipe.scheduler.config,
                algorithm_type="dpmsolver++",
                use_karras_sigmas=True,
            )
        if attention_slicing:
            pipe.enable_attention_slicing()
        pipe = pipe.to(device)

        call = {
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "guidance_scale": params["cfg"],
            "num_inference_steps": params["steps"],
        }
        if job.task == "text2img":
            call.update(width=params["width"], height=params["height"])
        else:
            init_image = load_image(job.input, size=params["size"])
            call.update(image=init_image, strength=params["strength"])
        with torch.no_grad():
            image = pipe(**call).images[0]

        image.save(output)
        return output
