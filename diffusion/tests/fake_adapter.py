from pathlib import Path

from gen.adapters.base import Adapter
from gen.jobs import JobError


class EchoAdapter(Adapter):
    """Test adapter: writes the prompt, input contents, and resolved steps to the output."""

    tasks = ("text2img", "img2img")

    def run(self, job, model, output):
        if job.prompt == "fail":
            raise RuntimeError("simulated failure")
        if job.prompt == "reject":
            raise JobError("simulated rejection")
        if job.prompt == "needs-package":
            import gen_test_missing_package  # noqa: F401
        given = Path(job.input).read_text() if job.input else ""
        Path(output).write_text(f"{job.prompt}|{given}|{model.settings(job).get('steps')}")
        return output
