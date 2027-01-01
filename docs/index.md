---
title: Stockroom · FastAPI and MCP on Azure
hide:
  - navigation
  - toc
---

<div class="lab-hero" markdown="1">
<div class="lab-intro" markdown="1">

<p class="lab-kicker">FastAPI · Microsoft Entra ID · Azure</p>

# One sign-in for REST and MCP

How many notebooks are on the shelf? Ask a REST endpoint and a Model Context Protocol (MCP) tool with the same access token. Switch client profiles to see who can plan a restock.

[Deploy the sample](tutorial/first-run.md){ .lab-cta }
[Watch the full tutorial](tutorial/walkthrough.md){ .lab-secondary }

</div>
<fieldset class="lab-sample">
  <legend class="lab-sr">Preview the permissions of each profile using sample data</legend>
  <div class="lab-case"><strong>Field notebook</strong><span>NB-01</span></div>
  <input id="lab-reader" type="radio" name="lab-view" checked>
  <label for="lab-reader">Reader</label>
  <input id="lab-planner" type="radio" name="lab-view">
  <label for="lab-planner">Planner</label>
  <div class="lab-shelf" aria-hidden="true">
    <i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i>
    <i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i>
  </div>
  <div class="lab-outcome" aria-live="polite">
    <span><strong>14</strong> in stock</span>
    <span class="lab-deny">Plan restricted</span>
    <span class="lab-allow">Add 6 to reach 20</span>
  </div>
  <small>Interactive example · No sign-in or orders</small>
</fieldset>
</div>

## Watch the short demo { #demo }

<div class="lab-film">
  <video id="walkthrough" controls playsinline preload="metadata" width="1920" height="1080" poster="assets/demo.jpg" aria-label="Deploy and test Stockroom with Microsoft Entra ID">
    <source src="assets/demo.mp4" type="video/mp4">
    <track src="assets/demo.vtt" kind="captions" label="English" srclang="en">
  </video>
  <div class="lab-chapters" aria-label="Video chapters">
    <strong>English overview · 2 min 33 s</strong>
    <button type="button" data-start="0"><span>00:00</span> What you’ll build</button>
    <button type="button" data-start="18"><span>00:18</span> Set up the environment</button>
    <button type="button" data-start="36"><span>00:36</span> Inspect Entra registrations</button>
    <button type="button" data-start="76"><span>01:16</span> Deploy with azd up</button>
    <button type="button" data-start="86"><span>01:26</span> Start the client and sign in</button>
    <button type="button" data-start="106"><span>01:46</span> Inspect the verified claims</button>
    <button type="button" data-start="127.5"><span>02:07</span> Compare Reader and Planner</button>
    <button type="button" data-start="144.5"><span>02:24</span> Automate with GitHub Actions</button>
  </div>
</div>

[Watch the step-by-step video](tutorial/walkthrough.md) · [Open the short MP4](assets/demo.mp4) · [Check the Entra screens](how-to/portal.md) · [See the sign-in flow](explanation/authentication.md)

## What would you like to do?

<div class="lab-links" markdown="1">
<div markdown="1">

### [Deploy and sign in](tutorial/first-run.md)

Create the free App Service plan, sign in as Reader and repeat as Planner. Compare both responses.

</div>
<div markdown="1">

### [Inspect a token safely](how-to/inspect.md)

Read the claims that the API verified. Check which permissions the client received without copying a bearer token.

</div>
<div markdown="1">

### [Look up a request](reference/interfaces.md)

Find the REST paths, MCP tools, sample catalog, response fields and permissions for each operation.

</div>
<div markdown="1">

### [Understand the two profiles](explanation/authorization.md)

Follow one user through two clients and see why a successful sign-in can still produce a 403.

</div>
</div>

Already running the lab? [Troubleshoot a request](how-to/troubleshoot.md) or [check costs and remove the resources](how-to/cleanup.md).
