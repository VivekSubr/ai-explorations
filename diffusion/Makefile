SHELL := /bin/bash
# Every recipe line runs in its own shell, so each one activates .venv first.
ACTIVATE := source .venv/bin/activate &&

# .venv is self-contained: its own Python 3.12 lives in .venv/.python (torch-directml has no newer build).
PYTHON_STANDALONE_URL ?= https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-x86_64-unknown-linux-gnu-install_only.tar.gz
# Extra pip arguments for setup targets, e.g. PIP_ARGS="--index-url https://pypi.org/simple"
PIP_ARGS ?=
PYTHON ?= .venv/bin/python
GPU_INFO_PYTHON ?= $(PYTHON)
ORT_DIR ?= /mnt/c/models/sd15-ort-text2img
IMAGE_MODEL ?= imagepipeline/EpiCRealism-Natural-Sin
IMAGE_VARIANT ?= fp16
IMAGE_DTYPE ?= auto
IMAGE_ATTENTION_SLICING ?= 0
IMAGE_STEPS ?= 20
IMAGE_WIDTH ?= 512
IMAGE_HEIGHT ?= 512
EXAMPLE_PROMPT ?= sexy indian woman
EXAMPLE_OUTPUT ?= output.png
TEXT2IMG_OUTPUT ?= output.png
TEXT2IMG_MODEL ?= $(IMAGE_MODEL)
TEXT2IMG_VARIANT ?= $(IMAGE_VARIANT)
TEXT2IMG_DTYPE ?= $(IMAGE_DTYPE)
TEXT2IMG_ATTENTION_SLICING ?= $(IMAGE_ATTENTION_SLICING)
TEXT2IMG_STEPS ?= $(IMAGE_STEPS)
TEXT2IMG_WIDTH ?= $(IMAGE_WIDTH)
TEXT2IMG_HEIGHT ?= $(IMAGE_HEIGHT)
TEXT2IMG_ORT_DIR ?=
EXAMPLE_MODEL ?= $(IMAGE_MODEL)
EXAMPLE_VARIANT ?= $(IMAGE_VARIANT)
EXAMPLE_DTYPE ?= $(IMAGE_DTYPE)
EXAMPLE_ATTENTION_SLICING ?= $(IMAGE_ATTENTION_SLICING)
EXAMPLE_STEPS ?= $(IMAGE_STEPS)
EXAMPLE_WIDTH ?= $(IMAGE_WIDTH)
EXAMPLE_HEIGHT ?= $(IMAGE_HEIGHT)
VIDEO_OUTPUT ?= video/output.mp4
VIDEO_MODEL ?= damo-vilab/text-to-video-ms-1.7b
VIDEO_DTYPE ?= auto
VIDEO_FRAMES ?= 8
VIDEO_STEPS ?= 5
VIDEO_WIDTH ?= 256
VIDEO_HEIGHT ?= 256
VIDEO_FPS ?= 8

.DEFAULT_GOAL := text2img

.PHONY: setup setup-directml setup-qwen setup-ltx text2img example video-example video-check gpu-info test-gpu test unit-test models clean
setup: .venv/.requirements.stamp
setup-directml: setup
setup-qwen: .venv-qwen/.requirements.stamp

setup-ltx: | .venv/bin/activate
	$(ACTIVATE) cd models/LTX-2 && uv sync --extra natten

# Bootstrap (cannot activate yet): only when no .venv exists, so an existing CUDA .venv on a GPU node is kept.
.venv/bin/activate:
	mkdir -p .venv/.python
	curl -fsSL "$(PYTHON_STANDALONE_URL)" | tar -xz -C .venv/.python --strip-components=1
	.venv/.python/bin/python3.12 -m venv .venv

.venv/.requirements.stamp: requirements-directml.txt | .venv/bin/activate
	$(ACTIVATE) "$(PYTHON)" -m pip install $(PIP_ARGS) --upgrade pip
	$(ACTIVATE) "$(PYTHON)" -m pip install $(PIP_ARGS) -r requirements-directml.txt
	$(ACTIVATE) touch .venv/.requirements.stamp

.venv-qwen/bin/python: | .venv/bin/activate
	$(ACTIVATE) python3 -m venv .venv-qwen

.venv-qwen/.requirements.stamp: requirements-qwen.txt .venv-qwen/bin/python | .venv/bin/activate
	$(ACTIVATE) .venv-qwen/bin/python -m pip install $(PIP_ARGS) --upgrade pip
	$(ACTIVATE) .venv-qwen/bin/python -m pip install $(PIP_ARGS) -r requirements-qwen.txt
	$(ACTIVATE) touch .venv-qwen/.requirements.stamp

text2img: .venv/.requirements.stamp | .venv/bin/activate
	$(ACTIVATE) "$(PYTHON)" text2img.py --prompt "$(if $(PROMPT),$(PROMPT),$(EXAMPLE_PROMPT))" --output "$(if $(strip $(TEXT2IMG_OUTPUT)),$(TEXT2IMG_OUTPUT),output.png)" $(if $(strip $(TEXT2IMG_ORT_DIR)),--ort_dir "$(TEXT2IMG_ORT_DIR)",--model "$(TEXT2IMG_MODEL)" --variant "$(TEXT2IMG_VARIANT)" --dtype "$(TEXT2IMG_DTYPE)" $(if $(filter 1 true yes on,$(TEXT2IMG_ATTENTION_SLICING)),--attention-slicing,)) --steps "$(TEXT2IMG_STEPS)" --width "$(TEXT2IMG_WIDTH)" --height "$(TEXT2IMG_HEIGHT)"

example: .venv/.requirements.stamp | .venv/bin/activate
	$(ACTIVATE) "$(PYTHON)" example.py --prompt "$(if $(PROMPT),$(PROMPT),$(EXAMPLE_PROMPT))" --output "$(if $(strip $(EXAMPLE_OUTPUT)),$(EXAMPLE_OUTPUT),output.png)" --model "$(EXAMPLE_MODEL)" --variant "$(EXAMPLE_VARIANT)" --dtype "$(EXAMPLE_DTYPE)" $(if $(filter 1 true yes on,$(EXAMPLE_ATTENTION_SLICING)),--attention-slicing,) --steps "$(EXAMPLE_STEPS)" --width "$(EXAMPLE_WIDTH)" --height "$(EXAMPLE_HEIGHT)"

video-example: .venv/.requirements.stamp | .venv/bin/activate
	$(ACTIVATE) "$(PYTHON)" text2video.py --prompt "$(if $(PROMPT),$(PROMPT),$(EXAMPLE_PROMPT))" --output "$(VIDEO_OUTPUT)" --model "$(VIDEO_MODEL)" --dtype "$(VIDEO_DTYPE)" --frames "$(VIDEO_FRAMES)" --steps "$(VIDEO_STEPS)" --width "$(VIDEO_WIDTH)" --height "$(VIDEO_HEIGHT)" --fps "$(VIDEO_FPS)"

video-check: .venv/.requirements.stamp | .venv/bin/activate
	$(ACTIVATE) "$(PYTHON)" text2video.py --check --dtype "$(VIDEO_DTYPE)"

gpu-info: | .venv/bin/activate
	$(ACTIVATE) "$(GPU_INFO_PYTHON)" gpu_info.py --ort-dir "$(ORT_DIR)"

test-gpu: | .venv/bin/activate
	$(ACTIVATE) "$(GPU_INFO_PYTHON)" gpu_info.py --ort-dir "$(ORT_DIR)" --require-gpu

test: .venv/.requirements.stamp | .venv/bin/activate
	$(ACTIVATE) bash test_scripts.sh

unit-test: | .venv/bin/activate
	$(ACTIVATE) python3 -m unittest discover -s tests -t .
	$(ACTIVATE) cd cloud/e2e && python3 -m unittest

models: | .venv/bin/activate
	$(ACTIVATE) python3 -m gen models

clean: | .venv/bin/activate
	$(ACTIVATE) rm -f -- *.png video/output.mp4
	$(ACTIVATE) rm -rf -- __pycache__ video/__pycache__ .pytest_cache test-output