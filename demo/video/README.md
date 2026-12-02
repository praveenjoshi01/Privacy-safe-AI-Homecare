# Demo video

Records the real UI (Playwright, 1280x720) following `docs/demo-video-flow.md`, burns the English captions into the page, and cuts each wait for a model to about 3 seconds with ffmpeg. All data is synthetic. Passwords are read from the README "Demo logins" table at run time; the password field stays masked.

## Re-record

From the repository root, once:

```bash
make db-start
make seed        # empties and reloads the demo database
make demo        # backend with config.demo.yaml + frontend on http://localhost:5173 (leave running)
cd demo/video && pnpm install
```

Then, in another terminal (about 6 to 8 minutes, most of it the local models drafting):

```bash
cd demo/video && make -C ../.. seed && pnpm record
```

Run `make seed` before every recording: the script approves a draft, so the visits must start without entries. Needs Ollama running with `qwen3.8-27b` and `gemma3-27b`, the macOS voice Ioana (for the Romanian clip, made into `out/demo-ro.webm`), ffmpeg at `/opt/homebrew/bin/ffmpeg` (or set `FFMPEG`), and the Playwright Chromium browser. The hosted model is never selected.

Result: `out/demo.mp4` (plus `out/raw.webm`, `out/scenes.json` with the start second of each scene). `./frames.sh` writes one frame per scene to `out/frames/` for checking. `out/` is not tracked.
