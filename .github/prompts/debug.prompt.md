---
description: "Use when debugging a bug or error report in RightConnect/RightOffers with few tokens: find the owner file, make a small fix, run only the related test."
argument-hint: "What is wrong (error text, URL, log line, or steps)"
agent: "agent"
---
Fix this problem with the fewest reads and tool calls: ${input:problem:What is wrong? Paste the error, log line, URL or steps}

1. Use the map in `.github/copilot-instructions.md` to pick the owner file. Do not browse the repo or read whole large files: `grep -n` the error text, endpoint path, function or `STRINGS` key, then view only ~40 lines around the hit.
2. If the report is about WhatsApp/Meta, follow `.github/instructions/whatsapp-debugging.instructions.md` first.
3. State the cause in one sentence before editing. If it is a setting/data problem (Render env, Meta, database), say what to change instead of changing code.
4. Make the smallest fix. Keep conventions: `esc()`/`safeUrl()` in frontend HTML, pure standard library in `offers/rules.py`, migrations mirrored into `db/schema/`.
5. Verify with only the related check: the matching `test_*.py` (`PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p '<file>'`), `node --check` for JS, or one Playwright spec. No full test suites.
6. Restore any tracked `__pycache__/*.pyc` you changed (`git checkout -- '*.pyc'`). Do not commit.
7. Reply in at most 5 lines: cause, files changed, test run and result, anything the user must do.
