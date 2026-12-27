# frame-check

A free skill for making animated videos from code with Claude. It makes Claude show you still pictures first, and it checks every single frame for things that cover each other.

## Install

- **Claude on the web or desktop:** open the Plugins page (claude.ai/plugins), press Add, then Upload plugin, and pick `frame-check.skill` (it is a normal zip file).
- **Claude Code:** unzip it into `~/.claude/skills/`, so you have `~/.claude/skills/frame-check/SKILL.md`.
- **Anything else:** the script works alone, see "Running it" in `SKILL.md`.

Read the files before you install them. That is a good habit for every skill you get from the internet, including this one.

## Try it

```bash
pip install playwright && playwright install chromium
python scripts/check_frames.py example/demo.html --save out
```

Only check pages you trust, because the script opens them in a browser on your computer.

Then ask Claude: "Make a 10 second animated explainer about ... and use frame-check."

MIT license. Made by dev.byus.
