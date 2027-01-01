# Rebuild the Stockroom walkthrough

The [finished movie](../docs/assets/demo.mp4) is 153 seconds long. Open [the site](https://miguelelgallo.github.io/FastAPI-MCP/#demo) for English captions and chapter controls.

The editable timeline in `render.mjs` combines cropped Azure and Swagger screenshots with an animated replay of the actual client output and selected lines from the deployment log. The setup commands are instructional. The code exchange is illustrated to keep account, callback and bearer information off screen. Azure identifiers are masked or shortened. Stock figures are fictional. The GitHub Actions scene describes an optional Azure workflow.

## Rebuild on macOS

Use Node.js 24 or later, npm and an FFmpeg build with libx264. Run from this directory. The reference render uses Avenir Next and Menlo. The renderer falls back to system fonts on other platforms, so check the layout there.

```bash
npm ci
export TMPDIR="$(mktemp -d)"
node render.mjs --proof
node render.mjs
```

The first command after setting TMPDIR writes one JPEG per chapter into that scratch folder. The final command writes the H.264/AAC movie, cover image and WebVTT track to `../docs/assets/`. The project shares redacted captures with `../docs/assets/entra/`. Keep both folders together.

## Source and timing

* The two English narration tracks were generated with OpenAI Sound. The edit uses clean speech without background music.
* `source/timings.json` holds the spoken script and cue times in the two original recordings. The cut list joins them and adjusts subtitle times.
* Scene starts are seconds on the finished timeline. Update the chapter buttons in `docs/index.md` if you change the cut.
* Always inspect the crop and transcript before replacing a capture. Exclude account menus, URLs with codes, actual tokens and deployment identifiers.
