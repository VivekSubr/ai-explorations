## Architecture

![Architecture](architecture.svg)

Generation is split into three independent parts:

- **Job** (`gen/jobs.py`): what to generate: task, model id, prompt, input image, settings, and output file name. It is plain JSON with no device or machine details.
- **Model adapter** (`gen/adapters/`): how one model family runs a job. `models.json` maps each model id to its adapter, weights, Python environments (runtimes), and defaults.
- **Executor** (`gen/executors/`): where the job runs. `LocalExecutor` runs it on this machine in the model's runtime; `SSHExecutor` runs it on a GPU host such as an E2E Networks node.

Executors only hand a job file to the worker, `python -m gen.worker job.json --out-dir DIR`, in the model's runtime. Adding a model means adding an adapter and a `models.json` entry, with no executor changes. The scripts below are thin wrappers that build a job and run it in the current Python, so their flags and output are unchanged.

| Model | Tasks | Runtime | Set up with |
| --- | --- | --- | --- |
| `sd15` | text2img, img2img | `directml` (`.venv`) or `torch` (`.venv` on a CUDA host) | `make setup` |
| `sd15-onnx` | text2img, img2img | `directml` or `torch` | `make setup` |
| `ms-t2v` | text2video | `directml` or `torch` | `make setup` |
| `qwen-image-2.1` | text2img, img2img | `qwen` (`.venv-qwen`) | `make setup-qwen` |
| `ltx-2.5` | text2video, image2video | `ltx` (`models/LTX-2/.venv`) | `make setup-ltx` |

List models and which runtimes are set up on this machine,

```
python3 -m gen models
```

Run any registered model locally, or on a GPU host with `--on ssh:<alias>`,

```
python3 -m gen run text2img --prompt "a small robot on a desk"
python3 -m gen run text2img --model qwen-image-2.1 --prompt "a neon shop sign" --on ssh:e2e-gpu
python3 -m gen run image2video --model ltx-2.5 --input robot.png --prompt "the robot waves" --on ssh:e2e-gpu
```

Qwen-Image-2.1 and LTX-2.5 are marked cloud-only because their weights are far larger than the laptop GPU's memory; pass `--allow-heavy` to try them locally anyway. Pass adapter options with `--set KEY=VALUE`, for example `--set cpu_offload=true` for Qwen. Point a runtime at another Python with `GEN_PYTHON_<RUNTIME>`, for example `GEN_PYTHON_QWEN`. Run `make unit-test` for tests that need no GPU packages.

## Scripts

Everything for the laptop lives in one WSL virtual environment, `.venv`. `make setup` creates it with its own Python 3.12 in `.venv/.python` (torch-directml has no build for newer Python) and installs `requirements-directml.txt`: the CPU-only PyTorch build plus `torch-directml`, which reaches the AMD GPU through WSL's `/dev/dxg`. Deleting `.venv` removes all of it. Every Makefile target activates `.venv` first. Pass extra pip arguments with `PIP_ARGS`, for example `make setup PIP_ARGS="--index-url https://pypi.org/simple"`.

Use img2img as,

```
python img2img.py ^
  --input input.jpg ^
  --output output.png ^
  --prompt "clean studio product photo, softbox lighting, high detail" ^
  --strength 0.5 --steps 25 --cfg 7.5 --size 512
```

Use text2img as,

```
python text2img.py ^
  --output output.png ^
  --prompt "clean studio product photo, softbox lighting, high detail" ^
  --steps 25 --cfg 7.5 --width 512 --height 512
```

Or use the Makefile with only a prompt,

```
make PROMPT="clean studio product photo, softbox lighting, high detail"
```

Check Python GPU setup,

```
make gpu-info
```

Run the PyTorch example,

```
make example
make example PROMPT="clean studio product photo, softbox lighting, high detail"
```

The default `make example` settings use `imagepipeline/EpiCRealism-Natural-Sin` with the `fp16` Diffusers variant and DirectML on the laptop GPU at `512x512` for `20` steps. The shared compute layer disables DirectML tiled resources by default, and attention slicing is opt-in because it makes this model hang on DirectML.

The image scripts (`example.py`, `text2img.py`, and `img2img.py`) default to `imagepipeline/EpiCRealism-Natural-Sin` with the `fp16` Diffusers variant. `text2img.py` and `img2img.py` still support exported ONNX Runtime models when `--ort_dir` is passed.

The image scripts also prepend a shared photorealistic prompt prefix and apply a shared negative prompt by default. Override the prefix with `--system-prompt "..."`, disable it with `--no-system-prompt`, and add more negative terms with `--negative "..."`.

GPU/device selection and image-model defaults live in `compute.py`, shared by the PyTorch, ONNX Runtime, video, and GPU-info scripts.

Run script smoke tests,

```
make test
```

Clean generated outputs and Python caches, including all `*.png` files in this directory (not recursively):

```
make clean
```

Check the prompt-to-video CLI/import/device-selection path without downloading the full video model,

```
make video-check
```

Run prompt-to-video generation when you are ready to download the video model,

```
make video-example PROMPT="cinematic pan across a small robot on a desk"
```

AMD GPU note: generation now requires a local GPU provider by default. On this laptop, the PyTorch scripts use DirectML from WSL through `torch-directml`. ONNX Runtime has no DirectML provider on Linux, so the `--ort_dir` ONNX path needs native Windows (`DmlExecutionProvider` from `onnxruntime-directml`) or a supported ROCm ONNX Runtime setup (`ROCMExecutionProvider`). `AzureExecutionProvider` and `CPUExecutionProvider` are not the laptop GPU, and the scripts refuse to use them unless `--allow_cpu` (ONNX scripts) or `--allow-cpu` (PyTorch scripts) is passed explicitly.

For native Windows instead of WSL, `python -m pip install -r requirements-directml.txt` with Windows Python 3.12 installs the same packages plus `onnxruntime-directml`.

To run text-to-image, image-to-image, or video generation on an existing E2E Networks NVIDIA GPU VM, use the [E2E Networks SSH connector](cloud/e2e/README.md). It runs inference on the VM and downloads the result locally without changing the DirectML setup.