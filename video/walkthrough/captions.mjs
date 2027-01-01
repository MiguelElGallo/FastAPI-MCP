/** Build the English sidecar from the spoken script and five edited 90-second parts. */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const local = (path) => fileURLToPath(new URL(path, import.meta.url));
const takes = JSON.parse(readFileSync(local("cues.json"), "utf8"));
const takeLength = 90;
const maxWidth = 42;

// The voice script spells out acronyms and punctuation for the narrator.
// Write commands and identifiers the way viewers see them in the terminal.
function written(text) {
  return text
    .replaceAll("Fast A P I", "FastAPI")
    .replaceAll("Python three point twelve", "Python 3.12")
    .replaceAll("U V sync with the frozen flag", "uv sync --frozen")
    .replaceAll("A Z D", "azd")
    .replaceAll("A Z login", "az login")
    .replaceAll("with account show", "with az account show")
    .replaceAll("M C P", "MCP")
    .replaceAll("A P I", "API")
    .replaceAll("I D", "ID")
    .replaceAll("Inventory dot ", "Inventory.")
    .replaceAll("Azure dot YAML", "azure.yaml")
    .replaceAll("the API directory", "the api directory")
    .replaceAll("F one", "F1")
    .replaceAll("four oh one", "401")
    .replaceAll("four oh three", "403")
    .replaceAll("P K C E", "PKCE")
    .replaceAll("the sign in function", "the sign_in function")
    .replaceAll("After sign in", "After sign-in")
    .replaceAll("a signed in user", "a signed-in user")
    .replaceAll("short lived", "short-lived")
    .replaceAll("local host", "localhost")
    .replaceAll("command line tools", "command-line tools")
    .replaceAll("Microsoft authentication library", "Microsoft Authentication Library")
    .replaceAll("two minutes and thirty eight seconds", "2 minutes and 38 seconds")
    .replaceAll("fourteen notebooks", "14 notebooks")
    .replaceAll("target of twenty", "target of 20")
    .replaceAll("six more", "6 more")
    .replaceAll("propose six", "propose 6")
    .replaceAll("'", "’");
}

// Each key is the take number followed by the two-digit source row.
// The text starts a new caption at the pause near the indicated second.
// Internal sentence breaks need explicit anchors because the supplied
// start and end times are for whole narration rows.
const breaks = {
  101: ["yet get", 3.35],
  104: ["Copy the", 19.79],
  105: ["Run uv", 27.85],
  107: ["Sign in", 38.52],
  109: ["and keep", 50.48],
  111: ["then look", 62.64],
  113: ["Pass your", 75.16],
  114: ["The environment", 80.71],
  201: ["Pass the", 3.31],
  202: ["then registers", 8.68],
  204: ["In Microsoft", 19.95],
  205: ["Match the", 26.68],
  207: ["The application", 37.94, "when the client", 42.61],
  208: ["Inventory.Read", 46.88],
  210: ["Reader gets", 56.28, "Planner gets", 58.40],
  212: ["with the grants", 66.65],
  213: ["The redirect", 76.26],
  215: ["without a client", 87.31],
  301: ["The service", 3.90],
  303: ["F1,", 14.71],
  305: ["Expect a", 26.64],
  306: ["Stop if", 31.29],
  307: ["Here’s the", 38.00],
  310: ["App Service", 56.80],
  311: ["This run", 63.45],
  313: ["and request", 74.60, "We get", 76.70],
  314: ["That returns", 82.41],
  401: ["It starts", 3.41, "then sends", 6.25],
  402: ["It names", 11.90],
  405: ["and both", 26.73],
  406: ["the client stops", 31.71],
  407: ["It creates", 38.81, "with the Reader", 41.79],
  410: ["The library", 57.40],
  413: ["and issues", 75.23],
  414: ["and sends", 80.03],
  501: ["The verifier", 1.34],
  502: ["Stockroom also", 8.86],
  504: ["The client", 21.08, "version,", 23.66],
  506: ["matches the profile", 32.80],
  507: ["Look at", 40.26],
  508: ["A direct", 43.77],
  509: ["Our token", 49.64],
  510: ["This time", 57.10],
  512: ["No order", 69.61],
  513: ["To remove", 75.89],
};

function pauses(take) {
  const name = local(`audio/${String(take).padStart(2, "0")}.flac`);
  const filters = "silencedetect=n=-40dB:d=0.15,ametadata=mode=print:file=-";
  const output = execFileSync("ffmpeg", [
    "-v", "error", "-i", name, "-af", filters, "-f", "null", "-",
  ], { encoding: "utf8" });
  const starts = [...output.matchAll(/silence_start=([\d.]+)/g)].map((match) => Number(match[1]));
  const ends = [...output.matchAll(/silence_end=([\d.]+)/g)].map((match) => Number(match[1]));
  // The last pause can continue until EOF, so it has no silence_end metadata.
  assert.equal(starts[0], 0);
  assert(starts.at(-1) > takeLength - 2 && starts.at(-1) < takeLength);
  return starts.map((start, i) => ({ start, end: ends[i] ?? takeLength }));
}

function nearest(silence, time) {
  const distance = ({ start, end }) => Math.max(start - time, time - end, 0);
  const pause = silence.reduce((a, b) => distance(a) <= distance(b) ? a : b);
  assert(distance(pause) < 0.25, `No pause near ${time}s`);
  return pause;
}

function segments({ start, end, text }, key, silence) {
  let left = nearest(silence, start);
  let rest = written(text);
  const parts = [];
  const cuts = breaks[key] ?? [];
  for (let i = 0; i < cuts.length; i += 2) {
    const index = rest.indexOf(cuts[i]);
    assert(index > 0, `Check caption split for ${key}`);
    const right = nearest(silence, cuts[i + 1]);
    parts.push({ start: left.end, end: right.start, text: rest.slice(0, index).trim() });
    rest = rest.slice(index);
    left = right;
  }
  parts.push({ start: left.end, end: nearest(silence, end).start, text: rest });
  return parts;
}

// Preserve names and phrases that a character-count wrap would break apart.
const secondLines = {
  112: "if that group",
  310: "and starts the worker",
  403: "the protected resource",
  404: "metadata address",
  408: "with Inventory.Read",
  409: "now opens",
  410: "with PKCE",
  413: "against the challenge",
  506: "the verified summary",
  508: "also fails",
  510: "both scopes",
};

function wrap(text, key) {
  if (text.length <= maxWidth) return text;
  const phrase = secondLines[key];
  if (phrase && text.includes(phrase)) return text.replace(" " + phrase, "\n" + phrase);
  const options = [];
  for (const space of text.matchAll(/ /g)) {
    const first = text.slice(0, space.index);
    const second = text.slice(space.index + 1);
    if (Math.max(first.length, second.length) > maxWidth) continue;
    let score = Math.abs(first.length - second.length);
    if (first.endsWith(",")) score -= 20;
    if (/^(and|for|from|when|with|while|then|before|using|without|to|in|on|as) /.test(second)) score -= 12;
    if (/ (the|a|an|and|to|of|your|its|azd|Microsoft|Inventory|App)$/.test(first)) score += 20;
    options.push({ score, caption: first + "\n" + second });
  }
  assert(options.length, `Split narration row ${key} at another pause`);
  return options.sort((a, b) => a.score - b.score)[0].caption;
}

function stamp(seconds) {
  return new Date(Math.round(seconds * 1000)).toISOString().slice(11, 23);
}

assert.equal(takes.length, 5);
const cues = [];
for (const [i, take] of takes.entries()) {
  const silence = pauses(i + 1);
  for (const [j, row] of take.entries()) {
    const key = (i + 1) * 100 + j + 1;
    for (const part of segments(row, key, silence)) {
      const offset = i * takeLength;
      cues.push({ key, start: part.start + offset, end: part.end + offset, text: wrap(part.text, key) });
    }
  }
}

const lines = ["WEBVTT", ""];
for (const [i, cue] of cues.entries()) {
  // Leave the caption visible briefly into the pause, with space for the next cue.
  const start = cue.start - 0.08;
  const end = Math.min(cue.end + 0.45, (cues[i + 1]?.start ?? takes.length * takeLength) - 0.14);
  assert(cue.text.split("\n").every((line) => line.length <= maxWidth), `Long line at ${cue.key}`);
  assert(end - start >= 1 && end - start <= 7, `Check duration at ${cue.key}`);
  assert(cue.text.length / (end - start) <= 19, `Check reading speed at ${cue.key}`);
  const timing = stamp(start) + " --> " + stamp(end);
  if (process.argv.includes("--check")) {
    console.log(cue.key, timing, (cue.text.length / (end - start)).toFixed(1), cue.text.replaceAll("\n", " | "));
  }
  lines.push(timing, cue.text, "");
}
writeFileSync(local("../../docs/assets/walkthrough.vtt"), lines.join("\n"));
console.log(`Generated ${cues.length} English subtitles.`);
