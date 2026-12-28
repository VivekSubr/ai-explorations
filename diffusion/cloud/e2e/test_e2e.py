import contextlib
import io
import json
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import e2e


REMOTE = "/tmp/gen-job.Abc123Def4"


class ConnectorTest(unittest.TestCase):
    def setUp(self):
        self.commands = []
        self.uploaded_jobs = []
        self.fail_download = False
        self.fail_generation = False

    def run_command(self, command, **kwargs):
        self.commands.append(command)
        if command[0] == "ssh" and command[-1].startswith("mktemp"):
            return subprocess.CompletedProcess(command, 0, stdout=f"{REMOTE}\n")
        if command[0] == "ssh" and self.fail_generation and "gen.worker" in command[-1]:
            raise subprocess.CalledProcessError(1, command)
        if command[0] == "scp" and command[-2].endswith("job.json"):
            self.uploaded_jobs.append(json.loads((Path(kwargs["cwd"]) / "job.json").read_text()))
        if command[0] == "scp" and command[-1] == "result":
            (Path(kwargs["cwd"]) / "result").write_bytes(b"remote image")
            if self.fail_download:
                raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 0)

    def invoke(self, *args):
        with patch.object(e2e.ssh_executor.subprocess, "run", side_effect=self.run_command):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return e2e.main(["--target", "e2e-gpu", "--remote-dir", "checkout with spaces", *args])

    def test_check_verifies_driver_and_runs_cuda_operation_without_transferring_files(self):
        self.assertEqual(self.invoke("check"), 0)
        command, = self.commands
        self.assertIn("StrictHostKeyChecking=yes", command)
        self.assertEqual(shlex.split(command[-1])[:7], [
            "cd", "--", "checkout with spaces", "&&", "nvidia-smi", "&&", ".venv/bin/python",
        ])
        self.assertIn("device='cuda'", shlex.split(command[-1])[-1])

    def test_img2img_sends_a_job_file_and_input_and_never_puts_the_prompt_on_the_shell(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source image.png"
            source.touch()
            output = Path(directory) / "result.png"
            prompt = "robot's desk; $(echo hello)"
            self.assertEqual(self.invoke(
                "img2img", "--input", str(source), "--prompt", prompt, "--output", str(output)
            ), 0)
            self.assertEqual(output.read_bytes(), b"remote image")
        _, upload_job, upload_input, generation, download, cleanup = self.commands
        self.assertEqual(upload_job[-1], f"e2e-gpu:{REMOTE}/job.json")
        self.assertEqual(upload_input[-1], f"e2e-gpu:{REMOTE}/input.png")
        job, = self.uploaded_jobs
        self.assertEqual((job["task"], job["model"], job["prompt"]), ("img2img", "sd15", prompt))
        self.assertEqual((job["input"], job["output"], job["options"]), (f"{REMOTE}/input.png", "output.png", {"device": "gpu"}))
        self.assertEqual(shlex.split(generation[-1])[:3], ["cd", "--", "checkout with spaces"])
        self.assertEqual(shlex.split(generation[-1])[-6:], [
            ".venv/bin/python", "-m", "gen.worker", f"{REMOTE}/job.json", "--out-dir", f"{REMOTE}/out",
        ])
        self.assertNotIn("echo hello", generation[-1])
        self.assertEqual(download[-2], f"e2e-gpu:{REMOTE}/out/output.png")
        self.assertTrue(cleanup[-1].endswith(f"rm -rf -- {REMOTE}"))

    def test_video_with_a_registered_model_uses_that_models_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "clip.mp4"
            self.assertEqual(self.invoke("video", "--model", "ltx-2.5", "--prompt", "robot", "--output", str(output)), 0)
        job, = self.uploaded_jobs
        self.assertEqual((job["task"], job["model"], job["output"], job["options"]), ("text2video", "ltx-2.5", "output.mp4", {}))
        generation = next(c for c in self.commands if c[0] == "ssh" and "gen.worker" in c[-1])
        self.assertIn("models/LTX-2/.venv/bin/python -m gen.worker", generation[-1])

    def test_unknown_model_fails_before_contacting_the_host(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out.png"
            self.assertEqual(self.invoke("text2img", "--model", "nope", "--prompt", "robot", "--output", str(output)), 2)
        self.assertEqual(self.commands, [])

    def test_failed_generation_or_download_keeps_local_output_and_cleans_remote_files(self):
        for generation_fails in (True, False):
            with self.subTest(generation_fails=generation_fails), tempfile.TemporaryDirectory() as directory:
                self.commands.clear()
                self.fail_generation = generation_fails
                self.fail_download = not generation_fails
                output = Path(directory) / "existing.png"
                output.write_bytes(b"keep me")
                self.assertEqual(self.invoke("text2img", "--prompt", "robot", "--output", str(output)), 1)
                self.assertEqual(output.read_bytes(), b"keep me")
                self.assertEqual(list(Path(directory).iterdir()), [output])
                downloaded = any(command[0] == "scp" and command[-1] == "result" for command in self.commands)
                self.assertEqual(downloaded, not generation_fails)
                self.assertTrue(self.commands[-1][-1].endswith(f"rm -rf -- {REMOTE}"))


if __name__ == "__main__":
    unittest.main()
