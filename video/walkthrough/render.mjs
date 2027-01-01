/** Stockroom long cut. Cues use absolute seconds. The age variable measures time within each 18-second step. */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { spawn, execFileSync } from "node:child_process";
import { once } from "node:events";
import { createCanvas, loadImage } from "@napi-rs/canvas";

process.chdir(fileURLToPath(new URL(".", import.meta.url)));
const scratch = fs.mkdtempSync(path.join(process.env.TMPDIR, "stockroom-film-"));
const out = "../../docs/assets/walkthrough";
const fps = 25,
  total = 450,
  width = 1920,
  height = 1080;
const canvas = createCanvas(width, height),
  c = canvas.getContext("2d");
const images = {};
for (const dir of ["../source", "../../docs/assets/entra", "portal", "terminal"]) {
  for (const name of fs.readdirSync(dir).filter((f) => /\.(jpg|png)$/.test(f))) {
    const key = (dir === "terminal" ? "term/" : dir === "../source" ? "old/" : "") + name.split(".")[0];
    images[key] = await loadImage(path.join(dir, name));
  }
}
const ink = "#f3fbff",
  muted = "#c1d9e3",
  mint = "#65edca",
  blue = "#89cdff",
  amber = "#ffce7e";
const bg = "#061826",
  frame = "#081f2d",
  panel = "#103145",
  edge = "#24506a",
  dark = "#062330";
const ease = (t) => 1 - (1 - Math.max(0, Math.min(1, t))) ** 3;
let step, time, age, clipAge;
function rect(x, y, w, h, fill, r = 0, stroke = 0) {
  c.beginPath();
  c.roundRect(x, y, w, h, r);
  if (stroke) {
    c.lineWidth = stroke;
    c.strokeStyle = fill;
    c.stroke();
  } else {
    c.fillStyle = fill;
    c.fill();
  }
}
function text(s, x, y, size, color = ink, weight = 500, mono = false, max = 1760, align = "left") {
  c.font = weight + " " + size + "px " + (mono ? '"Menlo",monospace' : '"Avenir Next","Arial",sans-serif');
  c.textAlign = align;
  c.fillStyle = color;
  c.textBaseline = "middle";
  if (c.measureText(s).width > max * 1.07 && process.argv.includes("--proof")) console.warn("Tight text", step, s);
  c.fillText(s, x, y, max);
}
function mono(s, x, y, size = 32, color = mint, max = 1740) {
  text(s, x, y, size, color, 500, true, max);
}
function mark(x, y) {
  rect(x, y, 56, 56, "#047871", 13);
  for (const off of [12, 23, 34]) {
    c.save();
    c.translate(x + off, y + 13);
    if (off === 34) c.rotate(-0.23);
    rect(0, 0, 8, 30, off === 34 ? blue : ink, 1);
    rect(1, 6, 6, 3, dark);
    c.restore();
  }
}
function image(key, x, y, w, crop = null, r = 12) {
  const im = images[key];
  if (!im) throw Error(key);
  const [sx, sy, sw, sh] = crop ?? [0, 0, im.width, im.height],
    h = (w * sh) / sw;
  if (y + h > 1020 || x + w > 1920) throw Error("Oversize " + key + " " + [x, y, w, h]);
  c.save();
  c.beginPath();
  c.roundRect(x, y, w, h, r);
  c.clip();
  c.drawImage(im, sx, sy, sw, sh, x, y, w, h);
  c.restore();
}
function spotlight(x, y, w, h) {
  const p = ease(clipAge / 0.42);
  rect(x, y, w, h, "#046ce911", 8);
  rect(x, y, w, h, "#0064d4", 8, 5);
  c.save();
  c.globalAlpha = 0.7 * (1 - p);
  rect(x - 9 * p, y - 9 * p, w + 18 * p, h + 18 * p, "#0071ec", 10, 3);
  c.restore();
}
function label(title, detail, x, y, width = 670, color = mint) {
  mono(title, x, y, 25, color, width);
  text(detail, x, y + 55, 37, ink, 550, false, width);
}
function command(lines, y = 596, x = 100, w = 1720) {
  lines.forEach((s, i) => {
    const u = Math.max(0, Math.min(1, (clipAge - 0.12 * i) / 0.75));
    if (!s.startsWith("  ")) mono("$", x, y + i * 72, 34, mint);
    mono(s.slice(0, Math.max(1, Math.ceil(s.length * u))), x + 52, y + i * 72, 34, ink, w - 56);
  });
}
function note(s) {
  rect(74, 930, 1772, 2, edge);
  rect(78, 973, 13, 13, mint, 4);
  text(s, 116, 981, 33, muted, 500, false, 1700);
}
function h(s) {
  text(s, 74, 164, 54, ink, 600, false, 1775);
}
function cmd(s) {
  mono("$", 76, 165, 40);
  mono(s, 132, 165, 38, ink, 1700);
}
function head() {
  rect(0, 0, width, height, bg);
  const gradient = c.createLinearGradient(0, 0, width, 0);
  gradient.addColorStop(0, "#0d3a44");
  gradient.addColorStop(1, "#0a2643");
  rect(0, 0, width, 94, gradient);
  mark(74, 19);
  text("Stockroom", 148, 48, 36, ink, 600);
  const chapter = Math.floor(step / 5);
  const labels = ["Project setup", "Microsoft Entra ID", "Azure deployment", "The Python client", "Token validation"];
  for (let i = 0; i < 5; i++) {
    const x = 440 + i * 284;
    text(labels[i], x, 49, 26, i === chapter ? mint : "#a7c3d3", i === chapter ? 650 : 500, false, 266);
    rect(x, 89, 253, 5, edge);
    if (i <= chapter) rect(x, 89, i < chapter ? 253 : (253 * (time % 90)) / 90, 5, mint);
  }
  rect(0, 1073, 1920, 7, panel);
  rect(0, 1073, (1920 * time) / total, 7, mint);
}
// The terminal footage consists of actual xterm.js screens. Crop only empty margins.
// Focus ranges count visible rows from zero, including the shell prompt.
const wide = new Set(["policy", "redirect", "protect", "signin", "send", "client-check", "authorize"]);
const medium = new Set(["identity", "match", "verification", "claims"]);
function terminal(key, rows, cols, highlight, count = 1, color = mint, area = [72, 229, 1776, 663]) {
  const [x, y, w, h] = area,
    [ox, oy, pitch, dy] = wide.has(key)
      ? [49.5, 101, 14.45, 31]
      : medium.has(key)
        ? [75, 47, 16.86, 37]
        : [74, 44, 19.26, 42];
  const sw = Math.min(1920 - ox + 16, pitch * cols + 32),
    sh = rows * dy + (key === "reader" && rows === 4 ? 13 : 26);
  const scale = Math.min((w - 52) / sw, (h - 32) / sh, 1.52);
  const details = {
    signin:
      highlight === 1
        ? "msal.PublicClientApplication"
        : highlight === 2
          ? "app.acquire_token_interactive(…)"
          : 'token = result.get("access_token")',
    send: highlight === 2 ? "Authorization: Bearer <access-token>" : "StreamableHttpTransport(…, auth=token, …)",
    authorize: "Planner client ID   +   Inventory.Plan",
    "client-check": "resource  ·  authorization_servers  ·  scopes_supported",
  };
  const left = x + 27,
    top = y + (h - sh * scale) / 2 - (details[key] ? 72 : 0);
  rect(x, y, w, h, frame, 18);
  rect(x, y, w, h, edge, 18, 2);
  image("term/" + key, left, top, sw * scale, [ox - 16, oy - 13, sw, sh], 0);
  if (highlight === null) return;
  const y0 = top + (13 + dy * highlight) * scale,
    dh = dy * count * scale;
  rect(x + 15, y0, w - 30, dh, color + "14", 5);
  rect(x + 14, y0, 6, dh, color, 3);
  rect(x + 18, y0 + dh - 2, (w - 41) * ease(clipAge / 0.5), 2, color + "72");
  if (details[key]) {
    rect(x + 53, y + h - 155, w - 106, 2, edge);
    mono(details[key], x + 54, y + h - 83, 39, blue, w - 110);
  }
}
function shelf(proposed) {
  for (let i = 0; i < 20; i++) {
    const x = 110 + (i % 10) * 69,
      y = 382 + Math.floor(i / 10) * 184;
    rect(x, y, 53, 156, "#346174", 6, 2);
    if (i < 14 || proposed) {
      const p = ease((age - (i < 14 ? i * 0.05 : 4.7 + (i - 14) * 0.12)) / 0.37);
      c.save();
      c.globalAlpha = p;
      c.translate(x, y - 38 * (1 - p));
      rect(0, 0, 53, 156, i < 14 ? mint : blue, 5);
      rect(9, 0, 3, 156, "#195358");
      rect(17, 26, 29, 8, bg);
      rect(17, 40, 25, 4, bg);
      rect(19, 123, 20, 6, bg);
      c.restore();
    }
  }
  for (const y of [545, 729]) rect(95, y, 716, 8, "#7096a7", 3);
}
function intro() {
  text("One sign-in for REST and MCP", 80, 201, 77, ink, 650);
  mono("FastAPI    /    Microsoft Entra ID    /    Azure", 85, 285, 32, blue);
  shelf(age > 4.7);
  text("14", 940, 441, 115, mint, 600);
  text("notebooks on hand", 1149, 453, 49);
  if (age > 4.7) {
    text("+6", 936, 625, 112, blue, 600);
    text("to reach 20", 1149, 638, 49);
  }
  text("NB-01     Field notebook", 107, 814, 36, muted);
  note("Stockroom     /     One signed-in user, two client profiles and a read-only catalog.");
}
function pkce() {
  h("Authorization code flow with PKCE");
  const stops = [275, 959, 1645],
    actors = ["Python + MSAL", "Browser", "Microsoft Entra"];
  stops.forEach((x, i) => {
    rect(x - 192, 250, 384, 82, panel, 15);
    text(actors[i], x, 292, 35, ink, 600, false, 368, "center");
    rect(x - 1, 332, 2, 524, edge);
  });
  const lines = [
    [0, 0, 1, "Open sign-in with a challenge"],
    [3.9, 1, 2, "Authorize the request"],
    [7.6, 2, 1, "Return the code and state"],
    [9.8, 1, 0, "Redirect to localhost"],
    [12.4, 0, 2, "Check state, then send the code and verifier"],
    [16.2, 2, 0, "Issue the access token"],
  ];
  for (const [i, [start, a, b, label]] of lines.entries()) {
    if (age < start) continue;
    const k = stops[a],
      dest = stops[b],
      y = 417 + i * 83,
      dir = Math.sign(dest - k);
    const end = k + (dest - k) * ease((age - start) / 0.62),
      color = dir === 1 ? mint : blue;
    text(label, (k + dest) / 2, y - 31, 29, ink, 500, false, Math.abs(dest - k) - 50, "center");
    rect(Math.min(k, end), y, Math.abs(end - k), 4, color);
    c.beginPath();
    c.moveTo(end - 17 * dir, y - 10);
    c.lineTo(end, y + 2);
    c.lineTo(end - 17 * dir, y + 14);
    c.strokeStyle = color;
    c.lineWidth = 4;
    c.stroke();
  }
  note("Illustrated exchange     /     The verifier stays with the client until the token request.");
}
function end() {
  h("Finish the lab or plan the next release");
  label("01   AFTER REVIEWING THE RESOURCE GROUP", "Delete the Azure deployment", 105, 274, 1500);
  command(["azd down"], 422);
  label("02   KEEP THE LOCAL REGISTRATION RECORD", "Remove the three Entra registrations", 105, 557, 1500, blue);
  if (age > 9.6) command(['uv run python scripts/identity.py delete --subscription "$SUB"'], 699);
  if (age > 12.5) text("For automated releases, use GitHub Actions with OpenID Connect.", 104, 839, 41, mint, 600);
  note("miguelelgallo.github.io/FastAPI-MCP/     /     Tutorial, diagrams and cleanup guide");
}
// Each cue changes the active screen or a focus region in the live capture.
const reel = [];
function cue(t, paint) {
  reel.push([t, paint]);
}
function screen(at, title, key, rows, cols, focus, noteText, howMany = 1, col = mint) {
  cue(at, () => {
    if (title.startsWith("$ ")) cmd(title.slice(2));
    else h(title);
    terminal(key, rows, cols, focus, howMany, col);
    note(noteText);
  });
}

cue(0, intro);
screen(
  9.4,
  "One API with two entry points",
  "protect",
  15,
  106,
  7,
  "app.mcp(auth=…) protects the MCP transport. The REST routes have their own dependencies.",
);
screen(
  14,
  "One API with two entry points",
  "protect",
  15,
  106,
  12,
  "Both clients can read stock. Only Planner can preview a restock.",
  2,
);
cue(18, () => {
  h("Clone the project");
  image("clone", 102, 264, 756, [11, 2, 407, 256]);
  label("GITHUB   /   CODE   /   HTTPS", "MiguelElGallo/FastAPI-MCP", 977, 342, 840);
  label("01   COPY", "Copy the repository URL.", 977, 527);
  label("02   OPEN A TERMINAL", "Run git clone, then change directory.", 977, 696, 841, blue);
  spotlight(758, 581, 64, 76);
  note("git clone https://github.com/MiguelElGallo/FastAPI-MCP.git");
});
cue(23.3, () => {
  h("Open the working directory");
  command(["git clone https://github.com/MiguelElGallo/FastAPI-MCP.git", "cd FastAPI-MCP", "uv sync --frozen"], 399);
  note("Run the remaining commands from the root of the repository.");
});
screen(
  27.5,
  "$ uv sync --frozen",
  "sync",
  12,
  47,
  1,
  "The lock file fixes the dependency versions for the service, client, tests and docs.",
  3,
);
screen(
  36,
  "Check both Azure command line tools",
  "versions",
  13,
  82,
  6,
  "Azure CLI manages the directory setup. Azure Developer CLI manages deployment.",
  4,
);
cue(39.2, () => {
  h("Sign in to the same directory twice");
  label("AZURE CLI", "The setup script uses this session for Microsoft Graph.", 100, 298, 1650);
  command(["az login"], 443);
  if (age > 6.8) {
    label("AZURE DEVELOPER CLI", "Use the same account to deploy the web app.", 100, 597, 1650, blue);
    command(["azd auth login"], 747);
  }
  note("Choose your subscription in the browser or CLI. Keep authentication details off screen.");
});
cue(54, () => {
  h("Choose a subscription explicitly");
  command(
    [
      "SUB='<subscription-id>'",
      'az account show --subscription "$SUB" --query "{name:name,state:state}" -o table',
      'az group exists --name rg-stockroom27 --subscription "$SUB"',
    ],
    393,
  );
  note('Replace the placeholder with your own subscription ID. Keep the quotes around "$SUB".');
});
screen(
  62.1,
  "Check the name, status and group",
  "sub",
  6,
  35,
  3,
  "The subscription is enabled. Its display name is masked for this recording.",
);
screen(
  65.8,
  "Use an unused group for a new lab",
  "sub",
  6,
  35,
  4,
  "This group exists because the lab is live. For a fresh deployment, choose a name that returns false.",
  1,
  amber,
);
screen(
  72,
  '$ azd env new stockroom27 --subscription "$SUB" --location swedencentral',
  "envnew",
  6,
  53,
  1,
  "The environment is local. This command does not create an App Service plan.",
);
screen(
  80.6,
  "$ azd env list",
  "env",
  6,
  49,
  2,
  "The group name comes from the environment name. Here it will be rg-stockroom27.",
);
screen(
  84.5,
  "$ azd env get-value AZURE_LOCATION",
  "env",
  6,
  49,
  3,
  "Confirm the default environment and location before writing to the directory.",
  2,
);
screen(
  90,
  '$ uv run python scripts/identity.py setup --subscription "$SUB"',
  "identity",
  12,
  96,
  2,
  "The script compares the selected azd environment with the subscription and tenant.",
  3,
);
screen(
  96.8,
  "Register one API and two desktop clients",
  "identity",
  12,
  96,
  8,
  "Only the three dedicated registrations are configured. The script creates no client secret.",
  3,
);
screen(
  102.5,
  "Keep the identity record for cleanup",
  "identity",
  12,
  96,
  5,
  "Keep .azure/ private and preserve the local record until both cleanup steps finish.",
);

function registrations(which) {
  h("Microsoft Entra ID   /   App registrations");
  image("apps", 80, 259, 1070, [0, 175, 510, 277]);
  const [x, y, w, ht] = [
    [5, 4, 125, 43],
    [10, 56, 443, 32],
    [30, 166, 200, 30],
  ][which];
  spotlight(80 + (x * 1070) / 510, 259 + (y * 1070) / 510, (w * 1070) / 510, (ht * 1070) / 510);
  label("DIRECTORY", "All applications", 1232, 329, 550, which === 0 ? mint : blue);
  label("SEARCH", "Stockroom", 1232, 497, 550, which === 1 ? mint : blue);
  label("SELECT", "Stockroom stockroom27 api", 1232, 661, 555, which === 2 ? mint : blue);
  note("Look for the same environment name on the API, Reader and Planner registrations.");
}
cue(108, () => registrations(0));
cue(113.8, () => registrations(1));
cue(120.7, () => registrations(2));
cue(126, () => {
  h("API   /   Expose an API");
  image("expose", 92, 238, 1724);
  if (age < 2.8) spotlight(96, 796, 339, 45);
  else spotlight(458, 387, 674, 62);
  note("Application ID URI     /     api://<API-client-ID>     /     Identifiers are masked throughout.");
});
cue(133.9, () => {
  h("Two delegated permissions");
  image("states", 139, 274, 1642);
  spotlight(155, age < 14 ? 380 : 462, 1501, 81);
  label("Inventory.Read", "Look up notebooks in stock.", 150, 700, 745);
  label("Inventory.Plan", "Calculate the shortfall.", 1007, 700, 720, blue);
  note("The full scope requested by the client looks like api://<API-client-ID>/Inventory.Read.");
});
cue(144, () => {
  h("API   /   Authorized client applications");
  for (const [i, name] of ["reader", "planner"].entries()) {
    const x = 88 + i * 910;
    text(i ? "Planner" : "Reader", x, 327, 49, i ? blue : mint, 600);
    image(name + "-grants", x, 403, 833);
    text(i ? "Inventory.Read  +  Inventory.Plan" : "Inventory.Read", x, 647, 37, ink, 550);
    if ((age < 4.4 ? 0 : 1) === i) rect(x - 9, 392, 851, 165, i ? blue : mint, 12, 4);
  }
  note("Open each client ID on the API registration. The checked boxes show the preauthorized scopes.");
});
cue(150.15, () => {
  h("Client   /   API permissions");
  image("old/reader", 111, 237, 1690, [0, 0, 1312, 514]);
  spotlight(117, 736, 341, 54);
  note("Switch to the desktop registration and select API permissions under Manage.");
});
cue(154.5, () => {
  h("Compare the delegated permissions");
  mono("READER", 135, 245, 26);
  image("reader-perms", 136, 270, 1572);
  mono("PLANNER", 135, 591, 26, blue);
  image("planner-perms", 136, 616, 1572);
  note("The client requests and the API preauthorizations should agree.");
});
cue(162, () => {
  h("Planner   /   Authentication");
  image("old/redirect", 196, 215, 1528);
  if (age < 2.7) spotlight(199, 559, 301, 43);
  else spotlight(523, 464, 232, 46);
  note("Check the redirect URI configuration for both desktop clients.");
});
cue(167.3, () => {
  h("Check the desktop redirect URI");
  image("loopback", 99, 276, 1720);
  spotlight(1081, 443, 322, 83);
  label("PLATFORM", "Mobile and desktop applications", 108, 677, 857);
  label("LOOPBACK", "http://localhost", 1071, 677, 701, blue);
  note("MSAL opens a temporary port on the same machine as the browser.");
});
screen(
  174,
  "Register the localhost redirect",
  "redirect",
  16,
  122,
  8,
  "The script also sets the delegated permissions requested by each desktop client.",
  2,
);

screen(
  180,
  "Follow the service definition in azure.yaml",
  "azure",
  11,
  46,
  6,
  "The Python service in ./api is packaged for App Service.",
  4,
);
screen(
  187.8,
  "Follow the infrastructure path",
  "azure",
  11,
  46,
  2,
  "The main template creates the group and calls the web module in infra/web.bicep.",
  3,
);
screen(
  191.4,
  "Check the Linux plan before deploying",
  "bicep",
  15,
  66,
  5,
  "F1 uses shared compute. This template has no paid fallback.",
  5,
);
cue(198, () => {
  h("Check capacity and optional charges");
  command(
    [
      "az appservice list-locations --sku F1 --linux-workers-enabled \\",
      '  --subscription "$SUB" -o table',
      "az security pricing show --name AppServices \\",
      '  --subscription "$SUB" --query pricingTier',
    ],
    358,
  );
  note("Check regional quota and policies too. Look for Free when checking Defender for App Service.");
});
screen(
  203.3,
  "$ azd provision --preview",
  "preview",
  15,
  74,
  1,
  "Preview the Bicep changes with the Entra settings already in the environment.",
  2,
);
screen(
  207.2,
  "$ azd provision --preview",
  "preview",
  15,
  74,
  9,
  "First deployment     /     One dedicated group, one App Service plan, one web app.",
  3,
);
screen(
  216,
  "$ azd up",
  "up-start",
  16,
  65,
  1,
  "First deployment log     /     Repeated lines and portal links are omitted.",
  2,
);
screen(222.2, "$ azd up", "up-start", 16, 65, 4, "Packaging runs alongside deployment planning and validation.", 6);
screen(
  228.3,
  "$ azd up",
  "up-start",
  16,
  65,
  12,
  "Check that all three resources finish before you inspect the app.",
  3,
);
screen(
  234,
  "Upload the package and start the worker",
  "up-finish",
  16,
  91,
  4,
  "App Service builds the Python environment and starts Uvicorn.",
  4,
);
screen(
  240,
  "Read the endpoint and elapsed time",
  "up-finish",
  16,
  91,
  9,
  "First deployment     /     2 min 38 s total. Startup and build times vary.",
  4,
);
cue(246.5, () => {
  h("Verify the running App Service");
  image("old/region", 113, 343, 855);
  image("old/sku", 1063, 343, 706);
  label("REGION", "Sweden Central", 118, 750, 740);
  label("APP SERVICE PLAN", "F1   /   Linux", 1067, 750, 670, blue);
  note("The free tier is intended for learning. Expect cold starts and a daily CPU quota.");
});
cue(252, () => {
  h("Read the HTTPS endpoint from azd");
  command(
    [
      'ORIGIN="$(azd env get-value FASTAPI_PUBLIC_URL)"',
      'curl -fsS "$ORIGIN/health"',
      'curl -i "$ORIGIN/api/stock/NB-01"',
    ],
    385,
  );
  note("The health route is public. A stock request needs a bearer token.");
});
screen(
  257,
  '$ curl -fsS "$ORIGIN/health"',
  "health",
  6,
  43,
  1,
  "The worker is responding. This route does not require an access token.",
);
screen(
  260.4,
  '$ curl -i "$ORIGIN/api/stock/NB-01"',
  "health",
  6,
  43,
  2,
  "Selected response headers and body     /     401 means credentials are required.",
  3,
  amber,
);
screen(
  270,
  "$ uv run python -m client --profile reader",
  "reader",
  4,
  64,
  1,
  "This is a registered desktop application. Use an account in the demo tenant.",
);
screen(
  274,
  "$ uv run python -m client --profile reader",
  "reader",
  4,
  64,
  2,
  "After checking /health the client sends POST /mcp without an access token.",
);
screen(
  279.6,
  "POST /mcp    ·    Read the bearer challenge",
  "challenge",
  5,
  81,
  1,
  "The challenge advertises the minimum permission, Inventory.Read.",
  2,
  amber,
);
screen(
  283.5,
  "POST /mcp    ·    Find the metadata URL",
  "challenge",
  5,
  81,
  3,
  "The client checks this URL against the configured server before fetching metadata.",
);
screen(
  288,
  "GET /.well-known/oauth-protected-resource/mcp",
  "metadata",
  15,
  56,
  2,
  "The resource must be the configured HTTPS origin followed by /mcp.",
);
screen(
  292.6,
  "Confirm the tenant and supported permissions",
  "metadata",
  15,
  56,
  3,
  "Check the tenant-specific v2 authority. Both scopes are advertised here.",
  7,
);
screen(
  299.8,
  "Stop if the server advertises a different resource",
  "client-check",
  10,
  109,
  3,
  "These checks happen before the browser opens. The client also disables HTTP redirects.",
  4,
);
screen(
  306,
  "Create the public client in sign_in()",
  "signin",
  9,
  125,
  1,
  "The application ID identifies the desktop registration. The authority identifies the tenant.",
);
screen(
  313.6,
  "Request a delegated access token",
  "signin",
  9,
  125,
  2,
  "MSAL requests api://<API-client-ID>/Inventory.Read for the Reader profile.",
);
cue(318.5, () => {
  h("Sign in with Microsoft Entra ID");
  image("choose", 99, 339, 941);
  label("BROWSER", "Choose an account in this tenant.", 1110, 345, 690);
  label("PYTHON", "MSAL waits on localhost.", 1110, 536, 690, blue);
  text("Your browser may reuse an active session.", 107, 773, 43, ink, 550);
  note("Account chooser from a separate interactive run. The list of accounts is cropped out.");
});
cue(324, pkce);
screen(
  342,
  "Use the access token from the MSAL result",
  "signin",
  9,
  125,
  4,
  "The access token authorizes requests to this API. Keep it in memory.",
  2,
);
screen(
  348.1,
  "Send the token to the session endpoint",
  "send",
  10,
  119,
  2,
  "The API verifies the bearer credential before returning a masked summary.",
  3,
);
screen(
  354.3,
  "Reuse the same token for MCP",
  "send",
  10,
  119,
  6,
  "One token per profile works here because both entry points belong to the same API.",
  3,
);

screen(
  360,
  "Verify the token on the server",
  "verification",
  13,
  96,
  3,
  "StockroomVerifier extends AzureJWTVerifier. Entra public keys are used to verify the signature.",
  4,
);
screen(
  367,
  "Check the audience, tenant and calling client",
  "claims",
  15,
  102,
  2,
  "The tenant is tid, the API audience is aud and the authorized client is azp.",
  3,
);
screen(
  372,
  "Require a delegated user and read access",
  "claims",
  15,
  102,
  5,
  "Check the user, expiry and delegated scopes. App-only tokens cannot stand in for the user.",
  6,
);
screen(
  378,
  "GET /api/session    ·    Inspect a verified summary",
  "session",
  14,
  68,
  3,
  "Diagnostic Reader run     /     IDs are masked further here. No bearer token is displayed.",
  2,
);
screen(
  382.8,
  "GET /api/session    ·    Read only selected fields",
  "session",
  14,
  68,
  6,
  "Check ver, scp and expires_in. The remaining lifetime changes with every run.",
  6,
);
screen(
  387.3,
  "Compare the summary with the selected profile",
  "match",
  14,
  102,
  1,
  "The client checks consistency. The server validates the signature and the full identifiers.",
  4,
);
screen(
  391,
  "Compare the summary with the selected profile",
  "match",
  14,
  102,
  7,
  "The client expects version 2.0, the right scopes and a positive lifetime.",
  4,
);
screen(
  396,
  "$ uv run python -m client --profile reader",
  "reader",
  12,
  82,
  7,
  "Both interfaces agree on 14 field notebooks. The catalog and prompt are readable.",
);
screen(
  400.3,
  "Reader can discover only get_stock",
  "reader",
  12,
  82,
  5,
  "The tool list follows the delegated permissions on this request.",
  2,
);
screen(
  404.3,
  "Try plan_restock by name",
  "reader",
  12,
  82,
  9,
  "The direct call is denied. REST returns 403 because Reader lacks permission.",
  1,
  amber,
);
screen(
  410.6,
  "Require both the client ID and the scope",
  "authorize",
  5,
  122,
  3,
  "The Planner registration and Inventory.Plan are both required.",
);
screen(
  414,
  "$ uv run python -m client --profile planner",
  "planner",
  12,
  83,
  4,
  "Sign in with the same account. Planner requests a new access token.",
  2,
);
screen(
  419,
  "Look for both scopes and both tools",
  "planner",
  12,
  83,
  5,
  "The planning tool is now available. Profiles identify clients, not job roles.",
  2,
);
screen(
  424,
  "Preview six more notebooks",
  "planner",
  12,
  83,
  9,
  "20 needed   −   14 on hand   =   6 proposed. The inventory never changes.",
  2,
);
screen(
  432,
  "$ uv run pytest -q tests/test_server.py",
  "tests",
  4,
  92,
  2,
  "These 25 local server tests include invalid signatures, incorrect claims and direct tool calls.",
);
cue(436.5, end);
reel.sort((a, b) => a[0] - b[0]);
function paint(t) {
  time = t;
  step = Math.floor(t / 18);
  age = t - step * 18;
  const [cut, draw] = reel.findLast(([at]) => at <= t);
  clipAge = t - cut;
  head();
  draw();
}
paint(7.5);
fs.writeFileSync(out + ".jpg", canvas.toBuffer("image/jpeg", 96));
if (process.argv.includes("--proof")) {
  const dir = process.env.TMPDIR + "/proof";
  fs.mkdirSync(dir, { recursive: true });
  const checkpoints = [
    ...new Set([...reel.map(([t]) => t + 1.6), 4, 23, 43, 51, 60, 129, 140, 167, 331, 341, 446, 449]),
  ].sort((a, b) => a - b);
  for (const [i, t] of checkpoints.entries()) {
    paint(t);
    fs.writeFileSync(dir + "/" + String(i).padStart(3, "0") + "-" + t + ".jpg", canvas.toBuffer("image/jpeg", 89));
  }
  console.log("Checked", checkpoints.length, "states");
  process.exit();
}
// Normalize the five edited takes separately before limiting the full track.
const master = path.join(scratch, "narration.wav");
const parts = [1, 2, 3, 4, 5];
const stages = parts
  .map((n, i) => "[" + i + ":a]loudnorm=I=-16:LRA=8:TP=-2,aresample=48000,apad,atrim=duration=90[a" + n + "]")
  .join(";");
execFileSync("ffmpeg", [
  "-v",
  "error",
  ...parts.flatMap((n) => ["-i", "audio/0" + n + ".flac"]),
  "-filter_complex",
  stages + ";[a1][a2][a3][a4][a5]concat=n=5:v=0:a=1,loudnorm=I=-15:LRA=8:TP=-2",
  "-ar",
  "48000",
  master,
]);
// Embed chapters so a downloaded MP4 can be navigated without the website.
const html = fs.readFileSync("../../docs/tutorial/walkthrough.md", "utf8");
const chapters = [...html.matchAll(/data-start="(\d+)"><span>[^<]+<\/span> ([^<]+)<\/button>/g)];
if (chapters.length !== 13) throw Error("Check the chapter list in the tutorial.");
const metadata = path.join(scratch, "index.ffmeta");
fs.writeFileSync(
  metadata,
  ";FFMETADATA1\ntitle=Stockroom | FastAPI, MCP and Microsoft Entra ID\n" +
    chapters
      .map(
        (m, i) =>
          "[CHAPTER]\nTIMEBASE=1/1000\nSTART=" +
          Number(m[1]) * 1000 +
          "\nEND=" +
          (chapters[i + 1]?.[1] ?? total) * 1000 +
          "\ntitle=" +
          m[2] +
          "\n",
      )
      .join(""),
);
const ff = spawn(
  "ffmpeg",
  [
    "-v",
    "error",
    "-y",
    "-f",
    "rawvideo",
    "-pix_fmt",
    "rgba",
    "-s",
    "1920x1080",
    "-r",
    String(fps),
    "-i",
    "pipe:0",
    "-i",
    master,
    "-i",
    metadata,
    "-i",
    out + ".vtt",
    "-map",
    "0:v",
    "-map",
    "1:a",
    "-map",
    "3:s",
    "-map_metadata",
    "2",
    "-map_chapters",
    "2",
    "-metadata:s:s:0",
    "language=eng",
    "-metadata:s:a:0",
    "language=eng",
    "-c:s",
    "mov_text",
    "-disposition:s:0",
    "0",
    "-c:v",
    "libx264",
    "-threads",
    "6",
    "-preset",
    "veryfast",
    "-crf",
    "16",
    "-g",
    "75",
    "-vf",
    "scale=out_color_matrix=bt709,format=yuv420p",
    "-colorspace",
    "bt709",
    "-color_primaries",
    "bt709",
    "-color_trc",
    "bt709",
    "-c:a",
    "aac",
    "-b:a",
    "144k",
    "-movflags",
    "+faststart",
    out + ".mp4",
  ],
  { stdio: ["pipe", "inherit", "inherit"] },
);
for (let i = 0; i < total * fps; i++) {
  if (i % (fps * 30) === 0) console.log(i / fps, "seconds");
  paint(i / fps);
  if (!ff.stdin.write(canvas.data())) await once(ff.stdin, "drain");
}
ff.stdin.end();
const [status] = await once(ff, "close");
process.exitCode = status;
