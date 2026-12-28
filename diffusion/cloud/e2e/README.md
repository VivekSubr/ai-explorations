# E2E Networks GPU connector

The connector sends a generation job to an already-running E2E Networks Linux GPU node over SSH, runs it with the project's worker (`python -m gen.worker`), then downloads the result. It does not provision or stop nodes, install packages, or copy the repository. Running nodes can incur charges even when idle.

## One-time setup

1. Follow [E2E's Linux GPU node connection guide](https://docs.e2enetworks.com/myaccount/gpu-node/how-to/connect-to-a-linux-gpu-node/). Use the node's IP and assigned username, allow SSH from your client, and verify the server fingerprint before accepting it into `known_hosts`. The connector requires an existing trusted host key and non-interactive authentication. Use your usual OpenSSH config or SSH agent; for example:

   ```sshconfig
   Host e2e-gpu
       HostName <gpu-node-ip>
       User <node-username>
       IdentityFile ~/.ssh/<private-key-file>
       IdentitiesOnly yes
   ```

2. On the VM, make the repository checkout available at `~/ai-explorations` (or pass `--remote-dir` for another checkout). `gen/`, `models.json`, and the scripts must match your local copy; if they are not committed, copy them from the local `diffusion` directory:

   ```bash
   ssh e2e-gpu mkdir -p ai-explorations/diffusion
   rsync -az --exclude ".venv*" --exclude models/ --exclude "*.png" --exclude "*.mp4" --exclude __pycache__ ./ e2e-gpu:ai-explorations/diffusion/
   ```

   Do not run `make setup` on the node: it installs the laptop DirectML packages. The Makefile keeps an existing `.venv`, so `make setup-qwen` and `make setup-ltx` are safe there. From its `diffusion` directory, prepare a virtual environment unless the VM already has a usable CUDA PyTorch environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   Use the [PyTorch installer selector](https://pytorch.org/get-started/locally/) for Linux/Pip/CUDA to install a CUDA build compatible with the node's NVIDIA driver. Then install the generation dependencies into that environment:

   ```bash
   python -m pip install diffusers==0.31.0 transformers==4.46.3 accelerate numpy pillow "imageio[ffmpeg]"
   ```

   The VM needs access to the model weights, either in its Hugging Face cache or via a download. If a model requires authentication, configure it on the VM; this connector does not forward credentials.

   That `.venv` is the `torch` runtime used by `sd15` and `ms-t2v`. To run `qwen-image-2.1` or `ltx-2.5` on the node, also run `make setup-qwen` or `make setup-ltx` there, and put their weights where `models.json` expects them (`models/Qwen-Image-2.1`, `models/ltx-2.5`). Keep the node's checkout in sync with your local one; the worker reads the node's `gen/` package and `models.json`.

## Run from your workstation

From the local `diffusion` directory, with Python 3.10+ and OpenSSH (`ssh` and `scp`) on `PATH`:

```text
python cloud/e2e/e2e.py --target e2e-gpu check
python cloud/e2e/e2e.py --target e2e-gpu text2img --prompt "a small robot on a desk" --steps 20 --output robot.png
python cloud/e2e/e2e.py --target e2e-gpu img2img --input robot.png --prompt "a watercolor painting of a robot" --output watercolor.png
python cloud/e2e/e2e.py --target e2e-gpu video --prompt "a slow pan across a small robot" --output robot.mp4
python cloud/e2e/e2e.py --target e2e-gpu video --model ltx-2.5 --prompt "a slow pan across a small robot" --output robot.mp4
```

The remote Python comes from the model's runtime in `models.json`; `--remote-python` before the subcommand overrides it for every model. `check` runs `nvidia-smi` and a real PyTorch CUDA operation without downloading a model. Every generation job also checks CUDA and will not fall back to CPU. Each job uses the task's default model unless you pass `--model`, and that model's defaults from `models.json`; `--steps` is optional. For other tasks, such as `image2video`, use `python -m gen run ... --on ssh:e2e-gpu` from the `diffusion` directory. Image outputs are PNG and video outputs are MP4. Each job uploads only its job file and, for image-to-image, the selected input to a temporary directory on the VM. An existing local output is replaced only after a successful download.
