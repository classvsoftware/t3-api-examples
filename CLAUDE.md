Example scripts for the T3 API, built on t3api-utils (https://classvsoftware.github.io/t3api-python-utils/).

- Follow STYLE_GUIDE.md for every script: PEP 723 header, run with `uv run`, the standard flags, validate-show-confirm for writes.
- Check scripts with `uv run tools/check-scripts.py` (offline, no credentials) before finishing.
- Never submit anything to the real Metrc instance while developing or testing: no `submit=True`, no `--yes`, no "y" at a submit prompt. Test writes as dry runs (answer "n" at the prompt) or in the sandbox with explicit approval.
