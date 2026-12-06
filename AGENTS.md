# Contributor notes for agents

- The skill lives in `skills/mena-payops/`. Edit `SKILL.md`, `scripts/` and `references/` there.
- Do not edit generated files by hand: `.claude-plugin/*`, `gemini-extension.json`, `GEMINI.md`, `skills/mena-payops/agents/openai.yaml`, `adapters/*` and the install block in `README.md`. Change `SKILL.md` or `product.json`, then run `python3 -I tools/build.py`.
- Before finishing: `python3 -I -W error -m unittest discover -s tests` and `python3 -I tools/build.py --check` must both pass.
- Standard library only, no network calls, no secrets in files, fictional names in examples.
