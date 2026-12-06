## What and why

## Checklist

- [ ] `python3 -I -W error -m unittest discover -s tests` passes
- [ ] `python3 -I tools/build.py --check` passes (ran `tools/build.py` after changing `SKILL.md` or `product.json`)
- [ ] New or changed behaviour has a test, including one that must fail without the change
- [ ] Docs and numbers updated (`product.json` `facts` if a count changed)
- [ ] Examples are fictional; no secrets, personal paths or real project names
