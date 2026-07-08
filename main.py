"""
End-to-end demo entrypoint.

Lifecycle note: the SUT needs to be running BEFORE Planning starts (it
reads the live OpenAPI spec), not just before Execution -- so this script
owns starting/stopping the SUT for the whole run, rather than leaving that
to the Execution node.

    export ANTHROPIC_API_KEY=sk-...     (or put it in a .env file)
    python main.py

Requires Docker running locally for full sandboxed execution; falls back
to "you must run `uvicorn app.sut:app --port 8000` yourself in another
terminal first" if Docker isn't available (weaker isolation -- see
agents/executor_subprocess_fallback.py).

Set QE_DEBUG=1 to see full Python tracebacks on failure; by default,
failures print one clean line instead of a full stack trace, since a raw
traceback is noisy to read live and mid-demo isn't the moment to debug --
the underlying error is still surfaced (main.py catches and reports it),
just without the internal call-stack detail. See _display.py for the
output formatting helpers used throughout the pipeline.

Writes final state to artifacts/state.json for eval/run_eval.py.
"""
import json
import os
import sys
import time
from pathlib import Path
import requests
from dotenv import load_dotenv
load_dotenv()

from state import PipelineState
from graph import build_graph
from agents import executor
from _display import banner, info, warn

OPENAPI_URL = "http://127.0.0.1:8000/openapi.json"


def wait_for_sut(timeout=15):
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(OPENAPI_URL, timeout=1)
            if r.status_code == 200:
                return
        except requests.exceptions.RequestException:
            pass
        time.sleep(0.5)
    raise RuntimeError("SUT did not become reachable at " + OPENAPI_URL)


def run_pipeline():
    use_docker = executor.docker_available()
    if use_docker:
        info("Docker detected — starting SUT + building sandboxed runner image...")
        executor.ensure_network()
        executor.build_images()
        executor.start_sut()
    else:
        warn("Docker not found. Make sure you've started the SUT yourself:")
        info("    uvicorn app.sut:app --port 8000")
        warn("Falling back to subprocess+allowlist isolation for execution.")

    try:
        wait_for_sut()
        prd = Path("app/PRD.md").read_text()
        spec = json.dumps(requests.get(OPENAPI_URL, timeout=5).json())

        state = PipelineState(raw_artifacts={"prd": prd, "openapi_spec": spec})
        graph = build_graph()
        final_state = graph.invoke(state)

        Path("artifacts").mkdir(exist_ok=True)
        out_path = Path("artifacts/state.json")
        out_path.write_text(json.dumps(final_state, default=str, indent=2))

        banner("SUMMARY")
        info(f"Scenarios planned:  {len(final_state.get('test_plan', {}).get('scenarios', []))}")
        info(f"Tests generated:    {len(final_state.get('generated_tests', []))}")
        info(f"Defects filed:      {len(final_state.get('defects', []))}")
        if final_state.get("human_gate_notes"):
            info("Human gate decisions:")
            for note in final_state["human_gate_notes"]:
                info(f"  - {note}")
        info(f"Full state saved to: {out_path}")
    finally:
        if use_docker:
            executor.stop_sut()


def main():
    debug = os.environ.get("QE_DEBUG") == "1"
    try:
        run_pipeline()
    except Exception as e:
        if debug:
            raise
        banner("RUN FAILED")
        warn(f"{type(e).__name__}: {e}")
        info("Set QE_DEBUG=1 before running for a full Python traceback.")
        sys.exit(1)


if __name__ == "__main__":
    main()
