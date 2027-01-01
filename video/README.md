# Rebuild the Stockroom videos

## Step-by-step tutorial · 7 minutes 30 seconds

[Watch the extended cut](https://miguelelgallo.github.io/FastAPI-MCP/tutorial/walkthrough/) or open the [chaptered MP4](../docs/assets/walkthrough.mp4). The short demo has its own independent timeline below.

Run these commands from `video/` on macOS with Node.js 24, npm and FFmpeg with libx264. The cut uses Avenir Next and Menlo. Recheck all proofs if those fonts change.

```bash
npm ci
export TMPDIR="$(mktemp -d)"
node walkthrough/captions.mjs --check
node walkthrough/render.mjs --proof
node walkthrough/render.mjs
```

The proof pass writes JPEGs under `$TMPDIR/proof/`. The final pass writes a poster and a 1920 × 1080 MP4 with AAC narration, 13 chapter markers and an optional English subtitle track. Keep the WebVTT sidecar for the web player. The render reads the chapter buttons from [the tutorial](../docs/tutorial/walkthrough.md). Rebuild captions before rendering after any audio edit.

### Editing and evidence

- `walkthrough/render.mjs` defines the cuts and focus areas in seconds. Five sections each contain five 18-second steps.
- `walkthrough/audio/` contains five edited 90-second English voice tracks generated with OpenAI Sound. `cues.json` holds the script. `captions.mjs` aligns the text to pauses and restores written commands and identifiers.
- `walkthrough/portal/`, `source/` and `../docs/assets/entra/` contain real, cropped UI captures. We opened the authorized scopes for both clients without changing any grants. A separate diagnostic sign-in requested account selection so we could show the browser prompt. Normal runs can reuse an existing session.
- `walkthrough/terminal/` contains screenshots from a Bash pseudo-terminal displayed in xterm.js. The Python excerpts come from this repository. Screens headed by a command show the command to run. The `cat` lines display recorded output, including the first successful preview and deployment. The log filenames are editorial and do not need to exist on your machine.
- We repeated local setup and checked the existing group after deployment, so the group check in the film returns true. Start a new environment only after checking that its group is unused.
- The session response comes from a separate Reader run. Remaining token lifetimes vary. IDs have an additional mask. The private code exchange is illustrated. The cleanup commands are instructions, and the GitHub Actions release path is optional.

## Short demo · 2 minutes 33 seconds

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
