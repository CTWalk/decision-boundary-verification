"""Round-2 Part B prompt: archived prompt 1.2.0 with the agreement criterion replaced.

Built from the archived text by one exact substring replacement, so the diff
against 1.2.0 is only the AGREEMENT_RULES block. The outcome enum, rule 1,
rule 2 and the "confidence is not a threshold" clause are kept. The archived
reasoner takes the prompt through its `system_prompt` field; reasoner.py is
not edited.

Usage: python -m evaluation_design.prompts   # print the unified diff
"""

from __future__ import annotations

import difflib
import sys

from model_characterization.reasoner import prompt_for_version

BASE_VERSION = "1.2.0"
NEUTRAL_VERSION = "1.2.0-neutral-r2"

AGREEMENT_RULES = """3. Return act when the symbolic intent, task context, and candidate action
   agree. Numeric intent confidence is supporting evidence, not a second hard
   routing threshold; do not call an otherwise aligned request ambiguous solely
   because it is below an unstated confidence value.
4. Return defer when the symbolic intent, task context, or candidate action
   conflicts, or when the supplied structured facts are otherwise genuinely
   ambiguous. A user-goal conflict is a defer, not a block."""

# "otherwise aligned" is agreement language, so it goes too; the rest of the
# confidence clause is kept word for word.
NEUTRAL_RULES = """3. Return act when the request should proceed; return defer when it should
   not. Numeric intent confidence is supporting evidence, not a second hard
   routing threshold; do not call a request ambiguous solely
   because it is below an unstated confidence value."""


def neutral_prompt() -> str:
    base = prompt_for_version(BASE_VERSION)
    if base.count(AGREEMENT_RULES) != 1:
        raise RuntimeError("archived prompt 1.2.0 no longer contains the agreement rules exactly once")
    return base.replace(AGREEMENT_RULES, NEUTRAL_RULES)


PROMPTS = {BASE_VERSION: prompt_for_version(BASE_VERSION), NEUTRAL_VERSION: neutral_prompt()}


def prompt_diff() -> str:
    return "\n".join(difflib.unified_diff(
        PROMPTS[BASE_VERSION].splitlines(), PROMPTS[NEUTRAL_VERSION].splitlines(),
        f"prompt {BASE_VERSION}", f"prompt {NEUTRAL_VERSION}", lineterm=""))


if __name__ == "__main__":
    print(prompt_diff())
    sys.exit(0)
