## Summary
- What changed and why?

## Security & Test Checklist
- [ ] `python3 -m unittest discover -s tests -v` passes
- [ ] `python3 -m pulseflow audit` passes (`7 / 7`)
- [ ] No `eval()`, `exec()`, `pickle`, or `shell=True` introduced
- [ ] No untrusted `innerHTML` introduced in `web/`
