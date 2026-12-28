from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

from ..jobs import JobError
from .base import Adapter

COMPONENT_FLAGS = (
    ("transformer", "--transformer-path"),
    ("text_encoder", "--text-encoder-path"),
    ("video_vae", "--video-vae-path"),
    ("audio_vae", "--audio-vae-path"),
    ("spatial_upsampler", "--spatial-upsampler-path"),
)
DEFAULT_MODULE = "ltx_pipelines.distilled"


class LTXVideo(Adapter):
    """LTX-2.5 split checkpoints through Lightricks' ltx-pipelines CLI (video with audio)."""

    tasks = ("text2video", "image2video")

    def build_command(self, job, model, output, python=None) -> list:
        root = Path(model.resolve_source(job.source))
        paths = {name: root / model.files.get(name, "") for name, _ in COMPONENT_FLAGS}
        missing = [str(path) for name, path in paths.items() if not model.files.get(name) or not path.is_file()]
        if missing:
            raise JobError(
                "Missing LTX-2.5 weights:\n  " + "\n  ".join(missing)
                + "\nDownload them with `hf download Lightricks/LTX-2.5 ... --local-dir models/ltx-2.5`."
            )

        params = model.settings(job)
        options = model.merged_options(job)
        frames = params.get("frames")
        if frames is not None and (frames - 1) % 8:
            raise JobError(f"LTX frames must be 8*k + 1 (for example 121); got {frames}")
        for name in ("width", "height"):
            if params.get(name) is not None and params[name] % 64:
                raise JobError(f"LTX {name} must be divisible by 64; got {params[name]}")

        command = [python or sys.executable, "-m", options.get("module", DEFAULT_MODULE)]
        for name, flag in COMPONENT_FLAGS:
            command += [flag, str(paths[name])]
        command += ["--prompt", job.prompt, "--output-path", str(output)]
        for key, flag in (("frames", "--num-frames"), ("width", "--width"), ("height", "--height"), ("fps", "--frame-rate"), ("seed", "--seed")):
            if params.get(key):
                command += [flag, str(params[key])]
        if job.task == "image2video":
            command += ["--image", str(job.input), "0", str(params.get("strength", 1.0))]
        if options.get("enhance_prompt"):
            command.append("--enhance-prompt")
        if options.get("quantization"):
            command += ["--quantization", str(options["quantization"])]
        return command

    def run(self, job, model, output):
        if importlib.util.find_spec("ltx_pipelines") is None:
            raise JobError(
                "ltx_pipelines is not installed in this Python. Run LTX-2.5 in the ltx runtime "
                "(make setup-ltx, which runs `uv sync --extra natten` in models/LTX-2)."
            )
        command = self.build_command(job, model, output)
        if job.negative_prompt:
            print("Ignoring negative prompt: the distilled LTX pipeline runs without CFG.")
        print("Running:", command[2], "->", output, flush=True)
        result = subprocess.run(command)
        if result.returncode != 0:
            raise RuntimeError(f"{command[2]} failed with exit code {result.returncode}")
        if not Path(output).is_file():
            raise RuntimeError(f"{command[2]} finished but did not write {output}")
        return output
