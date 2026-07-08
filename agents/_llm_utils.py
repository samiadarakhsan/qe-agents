"""Small shared utilities used by all three agents that call Claude
directly (Execution doesn't call an LLM at all).

Why this exists: Claude's response can include non-text content blocks
(for example a ThinkingBlock holding its internal reasoning) ahead of the
actual answer. Assuming content[0] is always the text answer breaks the
moment that ordering changes -- which is exactly what happened during
testing. This finds the real text block regardless of position, so all
three agents are robust to that instead of each guessing independently.

Also handles a second real issue hit during testing: Claude occasionally
emits a trailing comma right before a closing bracket/brace (e.g.
'"x",\\n]'), which is invalid strict JSON even though it's a harmless,
common style in hand-written JSON/JS. Rather than treat every trailing
comma as a hard failure, strip it before parsing -- this is a narrow,
well-defined fix (only touches whitespace+comma immediately before ] or
}), not a general "be lenient about anything" parser.
"""
import json
import re


def extract_text(resp) -> str:
    for block in resp.content:
        if getattr(block, "type", None) == "text":
            return block.text
    raise ValueError("No text block found in Claude's response")


def _strip_trailing_commas(text: str) -> str:
    return re.sub(r",(\s*[\]}])", r"\1", text)


def parse_json_response(text: str, agent_name: str):
    """Parse JSON from an LLM response, with one repair attempt and a
    clear diagnostic print if it still fails, instead of a bare traceback."""
    cleaned = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass  # try the repair below before giving up

    repaired = _strip_trailing_commas(cleaned)
    try:
        return json.loads(repaired)
    except json.JSONDecodeError as e:
        print(f"\n!!! {agent_name} returned invalid JSON ({e}) even after "
              f"trailing-comma repair. Last 300 chars of raw response:\n"
              f"...{cleaned[-300:]}\n")
        raise
