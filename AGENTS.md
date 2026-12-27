# Agent notes

A Home Assistant custom integration (HACS) for Cinabun. The app and its API live
in the separate `zebapy/cinabun` repo; this repo only reads that API with a
`mat_` API key and reads Cinemeta.

- Code: `custom_components/cinabun/`. Logic without Home Assistant goes in
  `models.py` so it tests fast.
- API keys can only read. A new endpoint needs `requireProfileOrApiToken` on a
  GET route in the app repo first (its test refuses anything else).
- Playing on the TV is `webostv.command` with `system.launcher/launch` and the
  app's launch params (`play`, `title` + `type`, `q`). The webOS app id stays
  `codes.zeb.bijo`.
- Check: `uv run ruff format . && uv run ruff check . && uv run pytest`.
- Conventional Commits for commits and PR titles; release-please owns versions
  in `manifest.json` and `pyproject.toml`.
