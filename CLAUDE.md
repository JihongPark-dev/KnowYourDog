@AGENTS.md

## Claude-specific
- At the end of each session, update `docs/PROGRESS.md` and append to `docs/SESSION_LOG.md`.
  Add to `docs/DECISIONS.md` when a product or technical decision is made.
- The npm cache at `~/.npm` may be unreadable in sandboxed shells; use `npm_config_cache=$TMPDIR/npm-cache`.
