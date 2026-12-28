import contextlib
import dataclasses
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gen.adapters import ADAPTERS
from gen.adapters.base import filter_kwargs
from gen.adapters.ltx import LTXVideo
from gen.cli import parse_setting, parse_target
from gen.executors import LocalExecutor
from gen.jobs import Job, JobError
from gen.registry import ModelEntry, Registry, same_interpreter


def make_job(**overrides):
    fields = {"task": "text2img", "model": "echo", "prompt": "a robot", "output": "out.png"}
    fields.update(overrides)
    return Job(**fields)


class JobTest(unittest.TestCase):
    def test_round_trips_through_a_job_file(self):
        job = make_job(params={"steps": 3}, options={"dtype": "float16"})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "job.json"
            job.save(path)
            self.assertEqual(Job.load(path), job)

    def test_rejects_invalid_jobs(self):
        cases = [
            ({"task": "paint"}, "Unknown task"),
            ({"prompt": "  "}, "Prompt cannot be empty"),
            ({"output": "out"}, "file extension"),
            ({"task": "img2img"}, "requires an input"),
            ({"input": "in.png"}, "does not take an input"),
            ({"params": {"steps": 0}}, "steps must be a positive integer"),
        ]
        for overrides, message in cases:
            with self.subTest(overrides=overrides):
                with self.assertRaisesRegex(JobError, message):
                    make_job(**overrides).validate()
        with self.assertRaisesRegex(JobError, "Unknown job fields: device"):
            Job.from_dict({**make_job().to_dict(), "device": "cuda"})


class ProjectRegistryTest(unittest.TestCase):
    def test_project_registry_is_consistent(self):
        registry = Registry.load()
        for entry in registry.models.values():
            self.assertIn(entry.adapter, ADAPTERS, entry.id)
        self.assertTrue(registry.model("ltx-2.5").cloud_only)

    def test_resolves_weights_from_project_path_then_hugging_face(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            relative = str(Path(directory).relative_to(Path(__file__).parents[1]))
            entry = ModelEntry(id="m", adapter="x", source=relative, tasks=("text2img",), runtimes=(), hf_id="org/m")
            self.assertEqual(entry.resolve_source(), str(Path(__file__).parents[1] / relative))
        self.assertEqual(entry.resolve_source(), "org/m")
        self.assertEqual(entry.resolve_source("other/path"), "other/path")


class LocalExecutorTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.directory))
        self.runtime_python = self.directory / "bin" / "python"
        self.runtime_python.parent.mkdir()
        self.runtime_python.symlink_to(sys.executable)

    def registry(self, python=None, cloud_only=False, requires=()):
        path = self.directory / "models.json"
        path.write_text(json.dumps({
            "runtimes": {"here": {"python": str(python or self.runtime_python), "setup": "make setup-here", "requires": list(requires)}},
            "models": {"echo": {
                "adapter": "tests.fake_adapter:EchoAdapter",
                "source": "unused",
                "tasks": ["text2img", "img2img"],
                "runtimes": ["here"],
                "cloud_only": cloud_only,
                "defaults": {"img2img": {"steps": 9}},
            }},
        }))
        return Registry.load(path)

    def run_job(self, executor, job, output):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return executor.run(job, output)

    def leftovers(self):
        return [p.name for p in self.directory.iterdir() if p.name.startswith(".gen-")]

    def test_runs_the_worker_in_the_runtime_python_and_passes_the_input(self):
        source = self.directory / "in.txt"
        source.write_text("pixels")
        output = self.directory / "out" / "result.png"
        result = self.run_job(LocalExecutor(self.registry()), make_job(task="img2img", input=str(source)), output)
        self.assertEqual(result, output.absolute())
        self.assertEqual(output.read_text(), "a robot|pixels|9")
        self.assertEqual(self.leftovers(), [])

    def test_failure_keeps_existing_output_and_reports_invalid_jobs_as_job_errors(self):
        output = self.directory / "existing.png"
        output.write_text("keep me")
        executor = LocalExecutor(self.registry())
        with self.assertRaisesRegex(RuntimeError, "exit code 1"):
            self.run_job(executor, make_job(prompt="fail"), output)
        with self.assertRaises(JobError):
            self.run_job(executor, make_job(prompt="reject"), output)
        self.assertEqual(output.read_text(), "keep me")
        self.assertEqual(self.leftovers(), [])

    def test_runs_in_process_when_the_runtime_is_this_python(self):
        output = self.directory / "result.png"
        with patch("gen.executors.local.subprocess.run", side_effect=AssertionError("spawned a process")):
            self.run_job(LocalExecutor(self.registry(python=sys.executable)), make_job(), output)
        self.assertEqual(output.read_text(), "a robot||None")
        sibling = self.runtime_python.with_name("python3")
        sibling.symlink_to(sys.executable)
        self.assertTrue(same_interpreter(self.runtime_python, sibling))
        self.assertFalse(same_interpreter(self.runtime_python, sys.executable))

    def test_refuses_cloud_only_models_and_missing_runtimes_with_guidance(self):
        with self.assertRaisesRegex(JobError, "cloud-only.*--allow-heavy"):
            LocalExecutor(self.registry(cloud_only=True)).run(make_job(), self.directory / "o.png")
        with self.assertRaisesRegex(JobError, "make setup-here"):
            LocalExecutor(self.registry(python=self.directory / "missing")).run(make_job(), self.directory / "o.png")

    def test_runtime_without_its_packages_is_not_ready_and_missing_imports_name_the_setup(self):
        registry = self.registry(requires=["json", "gen_test_missing_package"])
        self.assertFalse(registry.runtime("here").available_locally())
        with self.assertRaisesRegex(JobError, r"missing gen_test_missing_package.*make setup-here"):
            LocalExecutor(registry).run(make_job(), self.directory / "o.png")
        self.assertTrue(self.registry(requires=["json"]).runtime("here").available_locally())
        for python in (self.runtime_python, sys.executable):
            with self.subTest(python=python), self.assertRaisesRegex(JobError, "missing .*make setup-here"):
                self.run_job(LocalExecutor(self.registry(python=python)), make_job(prompt="needs-package"), self.directory / "o.png")


class LTXCommandTest(unittest.TestCase):
    def setUp(self):
        self.weights = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.weights))
        self.entry = dataclasses.replace(Registry.load().model("ltx-2.5"), source=str(self.weights))
        for relative in self.entry.files.values():
            (self.weights / relative).parent.mkdir(parents=True, exist_ok=True)
            (self.weights / relative).touch()

    def test_builds_the_distilled_cli_with_every_component_and_image_conditioning(self):
        job = make_job(task="image2video", model="ltx-2.5", input="start.png", output="clip.mp4", params={"seed": 7})
        command = LTXVideo().build_command(job, self.entry, Path("/out/clip.mp4"), python="py")
        self.assertEqual(command[:3], ["py", "-m", "ltx_pipelines.distilled"])
        flags = dict(zip(command[3::2], command[4::2]))
        for name, relative in self.entry.files.items():
            self.assertIn(str(self.weights / relative), command, name)
        self.assertEqual(flags["--output-path"], "/out/clip.mp4")
        self.assertEqual(command[command.index("--num-frames") + 1], "121")
        self.assertEqual(command[command.index("--seed") + 1], "7")
        self.assertEqual(command[command.index("--image"):command.index("--image") + 4], ["--image", "start.png", "0", "1.0"])

    def test_rejects_invalid_sizes_and_missing_weights(self):
        with self.assertRaisesRegex(JobError, "8\\*k \\+ 1"):
            LTXVideo().build_command(make_job(task="text2video", params={"frames": 120}), self.entry, Path("o.mp4"))
        with self.assertRaisesRegex(JobError, "divisible by 64"):
            LTXVideo().build_command(make_job(task="text2video", params={"width": 1000}), self.entry, Path("o.mp4"))
        next(self.weights.rglob("*.safetensors")).unlink()
        with self.assertRaisesRegex(JobError, "Missing LTX-2.5 weights"):
            LTXVideo().build_command(make_job(task="text2video"), self.entry, Path("o.mp4"))


class HelpersTest(unittest.TestCase):
    def test_filter_kwargs_drops_unsupported_settings(self):
        def call(prompt, width=1):
            return prompt, width

        self.assertEqual(filter_kwargs(call, {"prompt": "p", "seed": 1}), ({"prompt": "p"}, ["seed"]))

    def test_cli_parses_settings_and_targets(self):
        self.assertEqual(parse_setting("cpu-offload=true"), ("cpu_offload", True))
        self.assertEqual(parse_setting("dtype=float16"), ("dtype", "float16"))
        self.assertEqual(parse_target("ssh:user@gpu-1"), ("ssh", "user@gpu-1"))
        self.assertEqual(parse_target("local"), ("local", None))


if __name__ == "__main__":
    unittest.main()
