"""Standalone RouteLab presentation for the recorded movement review."""

from __future__ import annotations

import json

from .viewer_assets import GEIST_WOFF2, ICON_PATHS, LICENSE_NOTICES


def render_viewer(payload: dict) -> str:
    data = json.dumps(payload, allow_nan=False).replace("</", "<\\/")
    return (HTML.replace("__CSS__", CSS.replace("__GEIST__", GEIST_WOFF2))
            .replace("__LICENSE__", LICENSE_NOTICES).replace("__ICONS__", json.dumps(ICON_PATHS))
            .replace("__JS__", JS).replace("__PAYLOAD__", data))


HTML = r'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="referrer" content="no-referrer">
  <title>RouteLab | Combine to NFL</title>
  <link rel="icon" href="data:image/svg+xml,%3Csvg%20xmlns%3D'http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg'%20viewBox%3D'0%200%2038%2038'%20fill%3D'none'%20stroke%3D'%231266f5'%20stroke-width%3D'3.8'%20stroke-linejoin%3D'round'%20stroke-linecap%3D'round'%3E%3Cpath%20d%3D'M8%2024l4-4h11L34%209M24%209h10v10'%2F%3E%3Ccircle%20cx%3D'6'%20cy%3D'27'%20r%3D'4'%2F%3E%3C%2Fsvg%3E">
  <!-- __LICENSE__ -->
  <style>__CSS__</style>
</head>
<body>
<a href="#overview" class="skip">Skip to player overview</a>
<header class="topbar">
  <div class="shell bar">
    <a class="brand" href="#overview">
      <svg width="38" height="27" viewBox="0 0 38 27" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">
        <path d="M8 18l4-4h11L34 3M24 3h10v10"/><circle cx="6" cy="21" r="4"/>
      </svg>RouteLab
    </a>
    <nav aria-label="Dashboard sections">
      <a href="#overview" aria-current="location">Overview</a>
      <a href="#comparison">Route Comparison</a>
      <a href="#methodology">Methodology</a>
    </nav>
    <div class="utilities">
      <span class="frequency"><svg viewBox="0 0 24 24" class="icon" aria-hidden="true"><path d="M1 13h5l2-7 4 14 3-17 3 10h5"/></svg>10 Hz tracking</span>
      <button id="theme" class="icon-button" type="button" aria-label="Use dark theme" title="Use dark theme">
        <svg class="icon moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.6 14a9 9 0 0 1-10.7-11 9 9 0 1 0 10.7 11Z"/></svg>
        <svg class="icon sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg>
      </button>
    </div>
  </div>
</header>
<main class="shell">
  <section id="overview" class="surface profile" aria-labelledby="player-name">
    <div class="identity">
      <div class="avatar" aria-hidden="true"><span id="initials"></span><img id="portrait" alt="" hidden></div>
      <div class="profile-text">
        <div class="player-field" title="Change receiver">
          <h1 id="player-name"></h1><span data-icon="chevron-down"></span>
          <select id="player" aria-label="Change receiver"></select>
        </div>
        <p id="profile-meta"></p><p id="draft-year"></p>
      </div>
    </div>
    <div id="stats" class="kpis"></div>
  </section>

  <section id="comparison" aria-labelledby="comparison-title">
    <div class="workspace-header">
      <h2 id="comparison-title">Route comparison</h2>
      <div class="legend" aria-label="Chart legend">
        <span><i class="window-key"></i>0–0.5 s window</span><span><i id="throw-key" class="throw-key"></i><span id="throw-label">Throw</span></span>
        <span><i class="raw-key"></i>Recorded position</span><span><i class="frame-key"></i>Current frame</span>
      </div>
      <div class="segments" role="group" aria-label="Chart layout">
        <button id="split" type="button" aria-pressed="true"><span>Side by side</span><span class="narrow-label">Split</span></button>
        <button id="overlay" type="button" aria-pressed="false">Overlay</button>
      </div>
    </div>
    <div class="charts" id="split-view">
      <div class="field-head combine-head">
        <h3><i class="dot combine"></i>Combine</h3>
        <div class="select-field"><label class="sr-only" for="trial">Combine attempt</label>
          <select id="trial"></select><span data-icon="chevron-down"></span>
        </div>
      </div>
      <div class="field-head nfl-head">
        <h3><i class="dot nfl"></i>NFL game</h3>
        <div class="select-field"><label class="sr-only" for="route">NFL route</label>
          <select id="route"></select><span data-icon="chevron-down"></span>
        </div>
      </div>
      <div class="field" id="combineplot"></div>
      <div class="field" id="nflplot"></div>
      <div class="field" id="overlay-view" hidden><div id="overlayplot"></div></div>
      <div class="summary" id="combine-summary"></div>
      <div class="summary" id="nfl-summary"></div>
    </div>
    <div class="surface transport" role="group" aria-label="Synchronized playback controls">
      <div class="transport-buttons">
        <button id="restart" class="icon-button" type="button" aria-label="Restart playback" title="Restart playback" data-icon="rotate-ccw"></button>
        <button id="prev-frame" class="icon-button" type="button" aria-label="Previous frame" title="Previous frame">
          <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4v16"/><path d="M19 5 9 12l10 7Z" fill="currentColor"/></svg>
        </button>
        <button id="play" class="icon-button primary" type="button" aria-label="Play" title="Play" data-icon="play"></button>
        <button id="next-frame" class="icon-button" type="button" aria-label="Next frame" title="Next frame">
          <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M19 4v16"/><path d="m5 5 10 7-10 7Z" fill="currentColor"/></svg>
        </button>
      </div>
      <div class="timeline">
        <span>−1.0 s</span>
        <div class="slider">
          <label class="sr-only" for="time">Time from detected turn midpoint</label>
          <input type="range" id="time" min="-10" max="10" value="0" step="1">
          <output id="clock" for="time">0.0 s</output>
        </div>
        <span>+1.0 s</span>
      </div>
      <div class="select-field rate-field"><label class="sr-only" for="rate">Playback speed</label>
        <select id="rate"><option value=".25">0.25×</option><option value=".5">0.5×</option><option value="1" selected>1×</option><option value="2">2×</option></select>
        <span data-icon="chevron-down"></span>
      </div>
    </div>
    <div id="frame-status" role="status" class="status" hidden></div>
  </section>
  <div class="analysis-grid">
    <section class="surface speed-card" aria-labelledby="speed-title">
      <h2 id="speed-title">Speed through the turn</h2>
      <div id="speedplot" role="group" aria-label="Click or drag the speed trace to scrub. Use the playback slider for keyboard control."></div>
      <div class="live-speeds"><span><i class="combine"></i>Combine <strong id="combine-speed"></strong></span>
        <span><i class="nfl"></i>NFL <strong id="nfl-speed"></strong></span></div>
    </section>
    <section class="surface comparison-table" aria-labelledby="performance-title">
      <h2 id="performance-title">Performance comparison</h2>
      <table>
        <thead><tr><th scope="col">Metric</th><th scope="col">Combine</th><th scope="col">NFL</th><th scope="col"><abbr title="NFL minus Combine">Δ</abbr></th></tr></thead>
        <tbody id="metrics"></tbody>
      </table>
      <p class="table-note">Δ uses unrounded NFL minus Combine values. A dash means unavailable or inapplicable.</p>
    </section>
    <section class="surface evidence" aria-labelledby="observation-title">
      <h2 id="observation-title">What the data shows</h2>
      <ul id="observations"></ul>
      <p class="context-note" id="route-context" hidden></p>
      <p class="context-note" id="route-events" hidden></p>
    </section>
    <section class="surface evidence boundary" aria-labelledby="limits-title">
      <h2 id="limits-title">Evidence limits</h2>
      <p id="sample-note"></p>
      <p>These selected tracks show movement and timing. Individual grades, training effects and coverage assignments require other evidence.</p>
      <p id="route-flag" class="flag" hidden>Initial turn toward the field interior. Confirm the assigned route on film.</p>
    </section>
  </div>
  <section id="methodology" class="methods" aria-labelledby="method-title">
    <h2 id="method-title">Methodology</h2>
    <div class="surface">
    <details><summary>Movement and coordinate alignment</summary>
      <p>Both charts center the detected turn at (0, 0) and use the same yard scale. At the Combine, forward follows the initial stem. In the NFL, it follows the offense’s downfield direction. Positive lateral distance follows the detected turn, even when the receiver turns toward the field interior.</p>
      <p>The five-frame quadratic smoother and sustained-turn detector are the same as in the study. Lateral progress is the change perpendicular to the forward axis over the five frames after the midpoint. Raw dots show the original recorded positions in those local coordinates. The speed trace uses recorded sensor speed. Click a position or drag across the speed chart to move both tracks. Each step covers 0.1 seconds.</p>
    </details>
    <details><summary>Throw timing, incomplete windows and sample coverage</summary>
      <p>Timing requires a completed, incomplete or intercepted pass and one forward-pass marker after the snap through the first terminal event. Sacks and scrambles can still supply movement. The release marker shows the receiver’s position at the throw when that frame is in view. The NFL can supply nearest-defender separation even when release timing is unavailable.</p>
      <p>Missing frames stay missing. A route that ends before +0.5 seconds can have a visible partial window without a complete progress measurement. The reported sample tracks selected receivers. Combine speed-outs in this study were left-side drills, and same-session repeats provide a limited view of repeatability.</p>
    </details>
    <details><summary>Default example and sources</summary>
      <p>The default receiver is closest to the median Combine metric among receivers with two attempts and at least 20 complete NFL movement routes. Ties use player ID. That minimum selects the opening example. Team refers to the selected NFL play.</p>
      <p>Tracking and measurements come from the NFL Big Data Bowl 2027 files. Portrait links come from verified matches to the nflverse players release and are served by NFL.com when online. Open this local tracking viewer within the authorized competition workflow.</p>
    </details>
    </div>
  </section>
  <footer><span>RouteLab</span><span>NFL Big Data Bowl 2027 · 10 Hz tracking</span></footer>
</main>
<script id="study-data" type="application/json">__PAYLOAD__</script>
<script>const ICONS = __ICONS__;
__JS__</script>
</body>
</html>
'''


CSS = r'''
@font-face { font-family: Geist; src: url(data:font/woff2;base64,__GEIST__) format("woff2"); font-weight: 100 900; font-display: swap; }
:root {
  color-scheme: light;
  --page:#f2f5fa; --surface:#fff; --ink:#0c172a; --text:#233046; --muted:#536379;
  --line:#d8dfe9; --rule:#e3e8f0; --control:#bdc8d7; --hover:#f3f7fd; --track:#d1dbea;
  --accent:#075bec; --pressed:#0048c4; --focus:#2971ff; --wash:#eef5ff;
  --blue:#1266f5; --orange:#d26008; --window:#ffdb19; --teal:#009896; --field:#0e3a28;
  --warn:#85530a; --shade:#ffdb191f; --axis:#cdd7e4;
  --gap:18px; --pad:20px; --r:7px; --field-pad:16px;
  font: 14px/1.48 Geist,system-ui,sans-serif; font-synthesis:none;
  font-variant-numeric:tabular-nums; -webkit-font-smoothing:antialiased;
}
:root[data-theme=dark] {
  color-scheme:dark; --page:#0c111a; --surface:#141c28; --ink:#f3f6fd; --text:#d9e1f0;
  --muted:#a9b8cf; --line:#2b384b; --rule:#273243; --control:#415269; --hover:#202d41;
  --track:#43566d; --accent:#8abaff; --focus:#94bfff; --wash:#142d4e; --blue:#67aaff;
  --orange:#ff9944; --teal:#3fdfd0; --axis:#3d4b5f; --warn:#ffcf77; --shade:#f7cd1817;
}
* {box-sizing:border-box}
html {scroll-padding-top:84px}
body {margin:0;background:var(--page);color:var(--ink)}
h1,h2,h3,p,ul {margin:0}
h1,h2,h3,.brand {font-weight:670;line-height:1.22;letter-spacing:-.032em}
h1 {font-size:clamp(24px,2.12vw,30px);overflow-wrap:anywhere}
h2 {font-size:20px}
h3 {font-size:18px;display:flex;align-items:center;gap:10px;white-space:nowrap;letter-spacing:-.023em}
a {text-decoration:none;color:inherit}
button,select,input {color:inherit;font:inherit}
button,select,summary {cursor:pointer;touch-action:manipulation}
button,select,.player-field,summary,a,tbody tr {transition:background-color .14s,color .14s,border-color .14s}
button {padding:0;border:0;background:none;display:inline-flex;align-items:center;justify-content:center;border-radius:5px}
button:hover {background:var(--hover);color:var(--accent)}
:disabled {cursor:default}
button:disabled {opacity:.36;pointer-events:none}
:focus-visible {outline:2px solid var(--focus);outline-offset:3px}
[hidden] {display:none!important}
.sr-only,.skip:not(:focus) {position:absolute;width:1px;height:1px;clip-path:inset(50%);overflow:hidden;white-space:nowrap}
.skip:focus {position:fixed;z-index:11;background:var(--surface);padding:8px;top:8px;left:8px}
.icon {width:18px;height:18px;display:block;fill:none;stroke:currentColor;stroke-width:1.85;stroke-linecap:round;stroke-linejoin:round;flex:none}
.icon-button {width:36px;height:36px}
.shell {width:min(calc(100% - 7.4vw),1344px);margin-inline:auto}
.topbar {position:sticky;top:0;z-index:10;background:var(--surface);border-bottom:1px solid var(--line)}
.bar,.brand,nav,.utilities,.frequency,.identity,.player-field,.workspace-header,.legend,.legend span,.field-head,.transport-buttons,.timeline,.live-speeds,.live-speeds span,footer {display:flex;align-items:center}
.bar {height:66px;gap:clamp(32px,4.6vw,74px)}
.brand {font-size:23px;gap:10px;font-weight:720}
.brand svg,.frequency svg {color:var(--accent)}
nav {height:100%;gap:32px}
nav a {height:100%;display:flex;align-items:center;border-bottom:3px solid transparent;padding:3px 3px 0;white-space:nowrap;font-size:15px;font-weight:500;color:var(--text)}
nav a:hover,nav a[aria-current] {color:var(--accent)}
nav a[aria-current] {border-color:var(--accent)}
.utilities {margin-left:auto;gap:22px}
.frequency {gap:9px;border-right:1px solid var(--control);padding-right:22px;font-size:14px;color:var(--text);font-weight:500}
.frequency svg {width:22px;height:22px}
#theme {border:1px solid var(--control);color:var(--text)}
#theme:hover {color:var(--accent);border-color:currentColor}
[data-theme=dark] .moon,[data-theme=light] .sun {display:none}
main {padding-block:25px 0}
.surface {border:1px solid var(--line);background:var(--surface);border-radius:var(--r);min-width:0}
.profile {display:grid;grid-template-columns:40% 60%;align-items:center;padding:17px var(--pad)}
.identity {gap:20px;min-width:0;padding-right:14px}
.avatar {display:grid;place-items:center;position:relative;isolation:isolate;width:104px;aspect-ratio:1;flex:none;overflow:hidden;border-radius:5px;background:#c3cad3;color:#283852;font-size:28px;font-weight:670;letter-spacing:-.04em}
.avatar img {position:absolute;width:100%;height:100%;object-fit:cover;object-position:50% top;background:#c3cad3}
.profile-text {min-width:0}
.player-field {width:fit-content;max-width:100%;gap:8px;position:relative;border-radius:4px;margin-bottom:6px}
.player-field select {position:absolute;inset:0;width:100%;height:100%;opacity:0}
.player-field:hover {color:var(--accent)}
.player-field:has(:focus-visible) {outline:2px solid var(--focus);outline-offset:4px}
.player-field .icon {width:21px;height:21px;stroke-width:2.2}
#profile-meta,#draft-year {color:var(--text);font-weight:460;font-size:15px}
#draft-year {color:var(--muted);margin-top:1px;font-size:14px}
.kpis,.summary {display:grid}
.kpis {grid-template-columns:.98fr 1.15fr .92fr .95fr}
.kpi {border-left:1px solid var(--line);padding:5px 4px 5px clamp(15px,2.15vw,34px);min-width:0}
.kpi-label {display:flex;align-items:center;gap:4px;color:var(--text);font-weight:510;white-space:nowrap}
.kpi strong {display:block;font-weight:635;line-height:1.18;letter-spacing:-.04em;font-size:clamp(26px,2.26vw,34px);margin-top:12px}
.unit {font-size:.78em;letter-spacing:-.02em;font-weight:550}
.tip {vertical-align:middle;width:20px;height:21px;color:var(--muted);flex:none}
.tip .icon {width:15px;height:15px}
.tip[aria-expanded=true] {color:var(--accent)}
.tooltip,.readout {position:fixed;z-index:22;pointer-events:none;width:max-content;max-width:min(262px,calc(100vw - 20px));padding:9px 12px;background:#111d31;border:1px solid #405069;color:#fff;white-space:normal;text-align:left;font-size:13px;line-height:1.5;font-weight:440;letter-spacing:0;border-radius:5px;box-shadow:0 3px 12px #07122920}
.workspace-header {margin:26px 0 16px;gap:clamp(18px,2.9vw,40px)}
.workspace-header h2 {margin-right:auto;font-size:clamp(22px,1.92vw,27px)}
.legend {gap:clamp(14px,1.7vw,25px);font-size:13px;font-weight:470;color:var(--text);white-space:nowrap}
.legend span {gap:9px}
.legend i,.dot {display:inline-block;flex:none}
.window-key {width:28px;height:5px;background:#ffd400;border:1px solid #c3960044;border-radius:2px}
.throw-key.offscreen {background:none;border:2px solid var(--teal)}
.throw-key {background:var(--teal);width:11px;height:11px;transform:rotate(45deg);border-radius:1px}
.raw-key {background:var(--text);width:7px;height:7px;border-radius:50%}
.frame-key {border:1.5px solid currentColor;border-radius:50%;width:14px;height:14px}
.segments {display:flex;align-items:stretch}
.narrow-label {display:none}
.segments button {font-weight:540;background:var(--surface);padding:0 18px;height:38px;border:1px solid var(--control);border-radius:5px 0 0 5px;white-space:nowrap}
.segments button+button {margin-left:-1px;border-radius:0 5px 5px 0}
.segments button[aria-pressed=true],.primary {color:white;background:#095df2;border-color:#095df2;z-index:1}
.segments button[aria-pressed=false]:hover {background:var(--wash)}
.primary:hover {background:var(--pressed);color:white}
.charts {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:var(--gap);grid-template-areas:"c-head n-head" "c-plot n-plot" "c-stats n-stats"}
.charts.overlaid {grid-template-areas:"c-head n-head" "both both" "c-stats n-stats";column-gap:0}
.combine-head {grid-area:c-head}
.nfl-head {grid-area:n-head}
#combineplot {grid-area:c-plot}
#nflplot {grid-area:n-plot}
#overlay-view {grid-area:both}
#combine-summary {grid-area:c-stats}
#nfl-summary {grid-area:n-stats}
.field-head,.summary,.field {min-width:0;border:1px solid var(--line);background:var(--surface);padding-inline:var(--field-pad)}
.field-head {border-radius:var(--r) var(--r) 0 0;border-bottom:none;justify-content:space-between;padding-block:14px;gap:10px}
.dot {width:13px;height:13px;border-radius:50%}
.combine {background:var(--blue)}
.dot.nfl {background:#f77711}
.select-field {position:relative;min-width:0}
.select-field select {appearance:none;display:block;width:100%;height:36px;border:1px solid var(--control);background:var(--surface);padding:0 35px 0 13px;border-radius:5px;text-overflow:ellipsis;font-size:14px;font-weight:460}
.select-field .icon {width:17px;height:17px;position:absolute;right:10px;top:50%;transform:translateY(-50%);pointer-events:none}
select:hover:not(:disabled) {border-color:var(--accent);background:var(--hover)}
select:disabled {color:var(--muted);background:var(--page);opacity:1}
.field-head .select-field {width:clamp(215px,22vw,325px);max-width:68%}
.field>.plot,.field>#overlayplot {border-radius:3px;overflow:hidden}
.field {border-block:none;height:clamp(340px,28vw,390px)}
#overlayplot {height:100%}
.field .plot {height:100%;background:var(--field);touch-action:pan-y}
.plot {display:block;width:100%;user-select:none;overflow:visible;font:inherit}
.plot text {font-size:12px;fill:var(--muted);font-weight:460}
.field text {fill:#daeae1;font-size:12px}
.field .mid-label {font-size:13px;font-weight:530;fill:#fff}
.field .axis-title {font-size:11px;fill:#c8ded3;font-weight:520}
.field .no-track {font-size:15px;fill:white}
.summary {grid-template-columns:repeat(3,minmax(0,1fr));border-top:none;border-radius:0 0 var(--r) var(--r);padding-block:18px 19px}
.summary div {padding-inline:clamp(12px,2.3vw,33px) 4px;border-left:1px solid var(--line)}
.summary div:first-child {padding-left:10px;border-left:none}
.summary span {font-weight:470;color:var(--text)}
.summary strong {display:block;font-size:22px;font-weight:620;line-height:1.24;letter-spacing:-.026em;margin-top:5px}
.overlaid .combine-head,.overlaid #combine-summary {border-right:0;border-top-right-radius:0;border-bottom-right-radius:0}
.overlaid .nfl-head,.overlaid #nfl-summary {border-left-color:transparent;border-top-left-radius:0;border-bottom-left-radius:0}
.overlaid #nfl-summary {position:relative}
.overlaid #nfl-summary::before {position:absolute;inset:18px auto 18px 0;width:1px;background:var(--line);content:""}
.transport {margin-block:var(--gap);padding:16px var(--pad);display:grid;align-items:center;grid-template-columns:auto 1fr auto;gap:32px}
.transport-buttons {gap:8px}
.transport-buttons .icon {width:19px;height:19px;stroke-width:2}
#play {width:46px}
#play .icon {fill:currentColor;stroke-width:1}
.timeline {gap:14px;font-size:13px;color:var(--text);font-weight:530;white-space:nowrap;min-width:0;padding-bottom:7px}
.slider {position:relative;flex:1;min-width:0}
#time {appearance:none;width:100%;display:block;background:none;height:28px;cursor:pointer;margin:0;touch-action:pan-y}
#time::-webkit-slider-runnable-track {height:5px;border-radius:3px;background:linear-gradient(to right,#1366fc var(--played),var(--track) var(--played))}
#time::-moz-range-track {height:5px;border-radius:3px;background:var(--track)}
#time::-moz-range-progress {background:#1366fc;height:5px}
#time::-webkit-slider-thumb {appearance:none;width:17px;height:17px;margin-top:-6px;background:var(--surface);border:2px solid #1366fc;border-radius:50%}
#time::-moz-range-thumb {background:var(--surface);border:2px solid #1366fc;border-radius:50%;width:14px;height:14px}
#time:hover::-webkit-slider-thumb {box-shadow:0 0 0 4px #1366fc20}
#clock {position:absolute;left:50%;top:23px;transform:translateX(-50%);font-size:12px;color:var(--ink);pointer-events:none}
.rate-field {width:78px}
.status {color:var(--warn);font-size:13px;margin:-7px 0 12px}
.analysis-grid {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--gap)}
.analysis-grid>.surface {padding:var(--pad)}
.speed-card {display:flex;flex-direction:column}
#speedplot {flex:1;min-height:204px;position:relative;cursor:crosshair;touch-action:pan-y;margin:12px 0}
#speedplot .plot {height:100%;position:absolute;inset:0}
.live-speeds {justify-content:center;gap:24px;font-size:13px}
.live-speeds span {gap:6px;color:var(--text)}
.live-speeds i {width:24px;height:3px}
.live-speeds .nfl {background:none;border-top:3px dashed var(--orange)}
.live-speeds strong {font-weight:590;color:var(--ink)}
table {width:100%;border-collapse:collapse;margin:16px 0 12px;font-size:14px;text-align:right;white-space:nowrap}
td,th {padding:10px 9px;border-bottom:1px solid var(--rule);font-weight:460}
th:first-child {text-align:left}
tbody th {font-weight:510}
.metric-name {display:inline-flex;align-items:center;gap:3px;vertical-align:middle}
thead th {background:var(--page);font-size:13px;font-weight:590}
tbody tr:hover {background:var(--hover)}
abbr {text-decoration:none}
td:last-child {font-weight:580}
td.unavailable {color:var(--muted);font-weight:400}
.table-note {font-size:12px;color:var(--muted)}
.evidence h2 {margin-bottom:10px}
.evidence p,.evidence ul {font-size:14px;line-height:1.6;color:var(--text);list-style:none;padding:0}
.evidence li+li,.evidence p+p {margin-top:5px}
.evidence .context-note {font-size:13px;color:var(--muted);margin-top:9px}
.evidence .flag {padding-left:12px;margin-top:12px;border-left:2px solid #edb43a;color:var(--warn)}
.methods {margin-top:26px}
.methods h2 {margin-bottom:13px;font-size:22px}
details+details {border-top:1px solid var(--line)}
summary {list-style:none;padding:14px var(--pad);font-weight:540;display:flex;align-items:center;justify-content:space-between;gap:12px}
summary::-webkit-details-marker {display:none}
summary::after {width:8px;height:8px;border:solid currentColor;border-width:0 1.6px 1.6px 0;content:"";transform:rotate(45deg);flex:none;margin-right:3px;transition:transform .15s}
details[open] summary::after {transform:rotate(225deg)}
summary:hover,details[open] summary {color:var(--accent)}
details p {color:var(--text);max-width:94ch;margin:0 var(--pad) 14px;line-height:1.7}
details p:last-child {margin-bottom:22px}
footer {justify-content:space-between;gap:15px;padding:22px 2px;color:var(--muted);font-size:13px}
footer span:last-child {text-align:right}
footer span:first-child {font-weight:650;letter-spacing:-.02em;font-size:16px;color:var(--ink)}
@media (prefers-reduced-motion:reduce){* {transition:none!important}}

@media(max-width:1200px){
  :root {--pad:16px;--gap:14px;--field-pad:13px}
  .shell{width:calc(100% - 48px)}
  .bar {height:60px}
  .identity{gap:15px}
  .profile{grid-template-columns:39% 61%}
  .avatar{width:92px}
  .kpi-label{font-size:13px;gap:2px}
  .kpi{padding-left:15px}
  #profile-meta,#draft-year{font-size:14px}
  .workspace-header{gap:22px;margin:24px 0 14px}
  .legend{font-size:12px;gap:16px}
  .segments button{padding-inline:15px}
  .field-head{padding-block:12px}
  .summary{padding-block:15px;font-size:13px}
  .summary div{padding-left:18px}
  .summary strong{font-size:21px}
  table{font-size:13px}
  td,th{padding:9px 5px}
}
@media(max-width:1020px){
  .shell {width:calc(100% - 34px)}
  .bar{gap:26px}
  nav{gap:17px}
  nav a{font-size:14px}
  .utilities{gap:14px}
  .frequency{font-size:13px;padding-right:14px}
  .brand{font-size:21px;gap:7px}
  .brand svg{width:31px}
  .profile{grid-template-columns:37% 63%;padding:14px}
  .avatar{width:76px}
  .identity{gap:12px}
  .kpi{padding-left:11px}
  .kpi-label{font-size:12px;white-space:normal}
  .kpi strong{font-size:25px;margin-top:8px}
  #profile-meta,#draft-year{font-size:13px}
  .workspace-header{flex-wrap:wrap;gap:12px}
  .legend{order:3;width:100%;font-size:13px;gap:22px}
  h3{font-size:16px;gap:7px}
  .dot{width:11px;height:11px}
  .field-head .select-field{width:60%;max-width:215px}
  .select-field select{font-size:13px;padding:0 26px 0 9px}
  .select-field .icon{right:7px}
  .summary div,.summary div:first-child{padding-inline:11px 2px}
  .summary div:first-child{padding-left:2px}
  .summary strong{font-size:19px}
  .summary span{font-size:12px}
  .transport{gap:18px}
  .transport-buttons{gap:4px}
  .analysis-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  .speed-card,.comparison-table{grid-column:1/-1}
  table{font-size:14px}
  #speedplot{min-height:175px}
}
@media (min-width:961px) and (max-width:1020px){
  .workspace-header{flex-wrap:nowrap;gap:18px}
  .legend{order:0;width:auto;font-size:12px;gap:14px}
  .legend span{gap:7px}
  .workspace-header h2{white-space:nowrap}
  .segments button{padding-inline:13px}
  .analysis-grid>.surface{padding:14px}
  .speed-card,.comparison-table{grid-column:auto}
  table{font-size:13px}
  .profile{grid-template-columns:38% 62%}
  .avatar{width:92px}
  .kpi-label{font-size:13px}
  .kpi strong{font-size:27px}
  .summary span{font-size:13px}
  .summary strong{font-size:21px}
  h3{font-size:18px}
}
@media (min-width:961px) and (max-height:960px){
  main{padding-top:18px}
  .bar{height:56px}
  .profile{padding-block:13px}
  .avatar{width:86px}
  .workspace-header{margin:20px 0 12px}
  .field-head{padding-block:11px}
  .field{height:clamp(276px,calc(100vh - 500px),380px)}
  .summary{padding-block:13px}
  .transport{padding-block:12px;margin-block:14px}
}
@media (min-width:961px) and (max-height:785px){
  main{padding-top:13px}
  .profile{padding-block:10px}
  .avatar{width:76px}
  .kpi strong{font-size:27px;margin-top:6px}
  .workspace-header{margin:15px 0 10px}
  .summary{padding-block:10px}
  .summary strong{font-size:20px}
  .field{height:clamp(255px,calc(100vh - 470px),315px)}
  .transport{margin-block:11px}
}
@media (min-width:701px) and (max-width:900px){
  .profile{grid-template-columns:1fr;padding:14px 18px}
  .avatar{width:68px}
  .identity{gap:16px}
  .kpis{margin-top:14px;padding-top:13px;border-top:1px solid var(--rule)}
  .kpi{padding:1px 0 1px 19px}
  .kpi:first-child{border:none;padding-left:0}
  .kpi-label{font-size:13px}
  .kpi strong{font-size:23px;margin-top:4px}
  .summary div,.summary div:first-child{padding-left:9px}
  .summary div:first-child{padding-left:0}
  .field{--field-pad:10px}
  .field-head .select-field{width:62%}
  .summary span{font-size:11.5px}
  .field-head{padding-inline:10px}
  .field{height:282px}
  .frequency{display:none}
}
@media(max-width:700px){
  :root{--gap:12px;--pad:15px;--field-pad:12px}
  .shell{width:calc(100% - 26px)}
  html{scroll-padding-top:104px}
  .bar{display:grid;grid-template-columns:1fr auto;height:auto;gap:0;padding-top:10px}
  nav{grid-row:2;grid-column:1/-1;justify-content:space-between;gap:0;height:43px;margin-top:3px}
  nav a{font-size:13px;padding-inline:1px}
  #theme {width:33px;height:33px}
  .frequency{font-size:12px}
  main{padding-top:14px}
  .profile{display:block}
  .avatar{width:70px}
  .player-field{margin-bottom:3px}
  .identity{padding:0;gap:14px}
  h1{font-size:22px}
  .kpis{grid-template-columns:repeat(2,minmax(0,1fr));border-top:1px solid var(--rule);margin-top:14px;padding-top:12px;row-gap:13px}
  .kpi{padding:0 0 0 16px}
  .kpi:nth-child(odd){padding-left:0;border:none}
  .kpi strong{font-size:22px;margin-top:3px}
  .kpi-label{font-size:13px;gap:4px}
  .workspace-header{margin:20px 0 11px;gap:12px 6px}
  .workspace-header h2{font-size:19px}
  #split span:first-child{display:none}
  .narrow-label{display:inline}
  .segments button{font-size:13px;padding-inline:13px;height:36px}
  .legend{display:grid;grid-template-columns:repeat(2,auto);gap:6px 15px;justify-content:start;font-size:12px}
  .legend span{gap:8px}
  .window-key{width:18px}
  .throw-key{margin-inline:2px}
  .raw-key{margin-inline:5px}
  .frame-key{margin-inline:1px}
  .charts{grid-template-columns:minmax(0,1fr);grid-template-areas:"c-head" "c-plot" "c-stats" "n-head" "n-plot" "n-stats"}
  .charts.overlaid{grid-template-areas:"c-head" "n-head" "both" "c-stats" "n-stats"}
  .nfl-head{margin-top:var(--gap)}
  .field-head{gap:7px;padding-block:11px}
  .field-head .select-field{width:60%}
  .field{height:clamp(235px,61vw,313px)}
  .summary{padding-block:13px}
  .overlaid .combine-head{border-top-right-radius:var(--r);border-right:1px solid var(--line)}
  .overlaid .nfl-head{border-radius:0;margin-top:0;padding-top:0;border-left-color:var(--line)}
  .overlaid #combine-summary,.overlaid #nfl-summary{border-inline:1px solid var(--line)}
  .overlaid #combine-summary{border-radius:0}
  .overlaid #nfl-summary{border-bottom-left-radius:var(--r)}
  .overlaid #nfl-summary::before{display:none}
  .overlaid .summary::before{grid-column:1/-1;content:"Combine";font-weight:640;margin:0 0 8px;border-left:3px solid var(--blue);padding-left:7px}
  .overlaid #nfl-summary::before{display:block;position:static;width:auto;background:none;content:"NFL game";border-color:var(--orange)}
  .transport{grid-template-columns:1fr auto;gap:4px 10px;padding:10px 13px 18px}
  .timeline{grid-column:1/-1;grid-row:2;padding:0;gap:8px;font-size:12px}
  .transport-buttons{gap:8px}
  .transport-buttons button{min-width:37px}
  .rate-field{width:72px}
  .analysis-grid{grid-template-columns:minmax(0,1fr)}
  .live-speeds{font-size:12px;gap:17px}
  .live-speeds i{width:16px}
  .speed-card h2,.comparison-table h2,.evidence h2{font-size:18px}
  .evidence ul,.evidence p,details p{font-size:13px}
  table{font-size:12.5px;white-space:normal}
  th,td,thead th{padding:9px 4px}
  thead th{font-size:12px}
  tbody th{font-weight:490}
  td {white-space:nowrap}
  .comparison-table .tip{width:17px;height:17px}
  .comparison-table .tip .icon{width:13px;height:13px}
  .methods h2{font-size:20px}
  .methods{margin-top:21px}
  summary{font-size:13px}
  footer{font-size:12px}
}
@media(max-width:388px){
  :root{--pad:11px;--field-pad:9px}
  .shell{width:calc(100% - 20px)}
  nav a{font-size:12px}
  .frequency{font-size:11px;gap:4px;padding-right:8px}
  .utilities{gap:8px}
  .kpis{grid-template-columns:.9fr 1.1fr}
  .kpi{padding-left:9px}
  .kpi-label{font-size:12px;gap:2px}
  .summary span{font-size:11px}
  .field-head .select-field{width:100%;max-width:70%}
  .field-head select{padding-inline:6px 21px}
  .field-head .select-field .icon{right:4px}
  .field-head h3{gap:5px}
  .summary strong{font-size:17px}
  .summary div{padding-left:6px}
  .workspace-header h2{font-size:17px}
  .segments button{font-size:12px;padding:0 9px}
  h3{font-size:15px}
  .legend{gap:6px 12px;font-size:11.5px}
  .select-field select{font-size:12px}
  .live-speeds{font-size:11px;gap:10px}
  table,thead th{font-size:11.5px}
  th,td,thead th{padding-inline:2px}
  .metric-name{gap:1px}
  footer{font-size:11px;gap:10px}
  footer span:first-child{font-size:14px}
}
'''


JS = r'''
'use strict';

const data = JSON.parse(document.getElementById('study-data').textContent);
const byId = id => document.getElementById(id);
const svgNS = 'http://www.w3.org/2000/svg';
const colors = { combine: '#2280ff', nfl: '#ff8a1c', window: '#ffdc12', throw: '#1ce2cb' };
const labels = { combine: 'Combine', nfl: 'NFL' };
const midpoint = 0;
const displayStart = -1;
const displayEnd = 1;
let person;
let records;
let layout = 'split';
let timer = null;
let charts = [];
let speedChart;

function el(tag, text, className) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function svgNode(tag, attributes = {}, text) {
  const element = document.createElementNS(svgNS, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  if (text != null) element.textContent = text;
  return element;
}

function icon(name) {
  const element = svgNode('svg', {
    viewBox: '0 0 24 24', class: 'icon', 'aria-hidden': 'true', fill: 'none',
    stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round',
  });
  element.innerHTML = ICONS[name];
  return element;
}

document.querySelectorAll('[data-icon]').forEach(node => node.append(icon(node.dataset.icon)));

const valid = Number.isFinite;
function format(value, digits, unit) {
  return valid(value) ? value.toFixed(digits) + (unit === '°' ? '' : ' ') + unit : '—';
}

function signed(value, digits, unit) {
  const rounded = Number(value.toFixed(digits));
  const prefix = rounded > 0 ? '+' : rounded < 0 ? '−' : '';
  return prefix + format(Math.abs(value), digits, unit);
}

const timeText = value => signed(value, 1, 's');
const delta = (a, b) => valid(a) && valid(b) ? b - a : null;
const frameAt = (record, time) => record?.points.find(point => Math.abs(point[0] - time) < 0.001);
const eventName = name => ({
  ball_snap: 'Snap', pass_forward: 'Throw', pass_arrived: 'Pass arrival',
  pass_outcome_caught: 'Catch', qb_sack: 'Sack',
})[name] || name.replaceAll('_', ' ');
const nameForDrill = label => label.replace(/SPEED_OUT_(?:ROUTE_)?LEFT/, 'Left speed-out');
const timeNow = () => Number(byId('time').value) / 10;

function options(id, entries, emptyLabel) {
  const select = byId(id);
  select.replaceChildren(...entries.map(([value, label]) => new Option(label, value)));
  select.disabled = !entries.length;
  if (select.disabled) select.add(new Option(emptyLabel, ''));
}


const root = document.documentElement;
const themes = ['light', 'dark'];
function applyTheme(name) {
  root.dataset.theme = themes.includes(name) ? name : 'light';
  const action = root.dataset.theme === 'light' ? 'Use dark theme' : 'Use light theme';
  byId('theme').setAttribute('aria-label', action);
  byId('theme').title = action;
}
let preference;
try { preference = localStorage.getItem('routelab:theme'); } catch {}
applyTheme(preference);
byId('theme').onclick = () => {
  applyTheme(root.dataset.theme === 'light' ? 'dark' : 'light');
  try { localStorage.setItem('routelab:theme', root.dataset.theme); } catch {}
};

const teamNames = {
  ARI:'Arizona Cardinals', ATL:'Atlanta Falcons', BAL:'Baltimore Ravens', BUF:'Buffalo Bills',
  CAR:'Carolina Panthers', CHI:'Chicago Bears', CIN:'Cincinnati Bengals', CLE:'Cleveland Browns',
  DAL:'Dallas Cowboys', DEN:'Denver Broncos', DET:'Detroit Lions', GB:'Green Bay Packers',
  HOU:'Houston Texans', IND:'Indianapolis Colts', JAX:'Jacksonville Jaguars', KC:'Kansas City Chiefs',
  LV:'Las Vegas Raiders', LAC:'Los Angeles Chargers', LAR:'Los Angeles Rams', MIA:'Miami Dolphins',
  MIN:'Minnesota Vikings', NE:'New England Patriots', NO:'New Orleans Saints', NYG:'New York Giants',
  NYJ:'New York Jets', PHI:'Philadelphia Eagles', PIT:'Pittsburgh Steelers', SF:'San Francisco 49ers',
  SEA:'Seattle Seahawks', TB:'Tampa Bay Buccaneers', TEN:'Tennessee Titans', WAS:'Washington Commanders'
};

function placeNote(box, left, top, lower) {
  box.hidden = false;
  box.style.left = Math.max(8, Math.min(innerWidth - box.offsetWidth - 8, left - box.offsetWidth / 2)) + 'px';
  box.style.top = (top - box.offsetHeight > 14 ? top - box.offsetHeight - 8 : lower + 8) + 'px';
}

let closeTip = () => {};
function tooltip(label, explanation, id) {
  const button = el('button', null, 'tip');
  button.type = 'button';
  button.setAttribute('aria-label', 'About ' + label);
  button.setAttribute('aria-describedby', id);
  const content = el('span', explanation, 'tooltip');
  content.id = id;
  content.setAttribute('role', 'tooltip');
  button.append(icon('info'), content);
  let pinned = false;
  const close = () => {
    content.hidden = true;
    pinned = false;
    button.setAttribute('aria-expanded','false');
  };
  close();
  function show() {
    closeTip();
    const r = button.getBoundingClientRect();
    placeNote(content, r.left + r.width/2, r.top, r.bottom);
    button.setAttribute('aria-expanded','true');
    closeTip = close;
  }
  button.onpointerenter = e => { if (e.pointerType === 'mouse') show(); };
  button.onpointerleave = () => { if (!pinned) close(); };
  button.onfocus = () => { if(button.matches(':focus-visible')) show(); };
  button.onclick = () => { if (pinned) close(); else { show(); pinned = true; } };
  button.onblur = close;
  return button;
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeTip(); });
document.addEventListener('pointerdown', e => { if (!e.target.closest('.tip')) closeTip(); });
window.addEventListener('scroll', () => closeTip(), { passive:true });
window.addEventListener('resize', () => closeTip());

function updateProfile() {
  byId('player-name').textContent = person.name;
  byId('draft-year').textContent = person.draft_year + ' Combine';
  byId('initials').textContent = person.name.trim().split(/\s+/).slice(0, 2).map(word => word[0]).join('');
  const portrait = byId('portrait');
  portrait.hidden = true;
  portrait.onload = () => { portrait.hidden = false; };
  portrait.onerror = () => { portrait.hidden = true; };
  if (person.portrait_url) portrait.src = person.portrait_url;
  else portrait.removeAttribute('src');

  const stats = [
    ['40-yard dash', valid(person.forty) ? person.forty.toFixed(2) : '—',
      'Combine 40-yard dash time in seconds. A dash means the time is missing.'],
    ['Combine attempts', person.combine_attempts, 'Recorded speed-outs with a detected turn. ' +
      (person.attempt_range === null ? 'No repeat comparison is available.' : 'Lateral progress varied by ' + format(person.attempt_range, 2, 'yd') + ' across attempts.')],
    ['NFL routes', person.movement_routes, 'OUT routes with a complete half-second measurement. Including partial windows, the selector covers ' + person.games + (person.games === 1 ? ' game.' : ' games.')],
    ['Timed routes', person.timed_routes, 'Routes with separation and verified release timing. ' + person.anticipatory + ' before the turn, ' + person.early + ' from 0 to +0.5 s inclusive and ' + person.later + ' later.'],
  ];
  byId('stats').replaceChildren(...stats.map(([label, value, explanation], i) => {
    const card = el('div', null, 'kpi');
    const title = el('div', label, 'kpi-label');
    title.append(tooltip(label, explanation, 'kpi-help-' + i));
    const figure = el('strong', value);
    if (i === 0 && valid(person.forty)) figure.append(el('span', ' s', 'unit'));
    card.append(title, figure);
    return card;
  }));
}


function outline(svg, dots, xIndex, yIndex, x, y, color, width, extra = {}) {
  if (!dots.length) return;
  const drawing = dots.map((p, i) => (i ? 'L' : 'M') + x(p[xIndex]) + ' ' + y(p[yIndex])).join(' ');
  svg.append(svgNode('path', {
    d: drawing, fill: 'none', stroke: color, 'stroke-width': width,
    'stroke-linejoin': 'round', 'stroke-linecap': 'round', ...extra,
  }));
}

// The plot uses actual screen pixels so labels and markers stay legible on small screens.
// In each trace index 2 is along the reference axis and index 1 is lateral.
function sharedField() {
  const points = Object.values(records).flatMap(record => record?.points || []);
  const field = byId(layout === 'overlay' ? 'overlay-view' : 'combineplot');
  const outer = byId('split-view');
  const css = getComputedStyle(field);
  const inset = parseFloat(css.paddingLeft) + parseFloat(css.paddingRight) + 2;
  const width = field.getBoundingClientRect().width - inset;
  const height = field.getBoundingClientRect().height;
  const singleWidth = matchMedia('(max-width:700px)').matches ? width :
    (outer.getBoundingClientRect().width - parseFloat(getComputedStyle(outer).getPropertyValue('--gap'))) / 2 - inset;
  const compact = singleWidth < 460;
  const left = compact ? 37 : 45, right = width - 15, top = 16, bottom = height - (compact ? 37 : 42);
  const extent = (i, raw) => {
    const values = points.flatMap(p => [p[i], p[raw]]);
    return [Math.min(-1, ...values), Math.max(1, ...values)];
  };
  const [xmin, xmax] = extent(2,4), [ymin, ymax] = extent(1,3);
  const unit = Math.max(1, Math.min((singleWidth - left - 44) / (xmax - xmin), (bottom - top - 26) / (ymax - ymin)));
  const x0 = (left + right) / 2 - (xmin + xmax) * unit / 2;
  const y0 = (top + bottom) / 2 + (ymin + ymax) * unit / 2;
  return { width, height, left, right, top, bottom, unit, x0, y0, compact,
           x: n => x0 + unit * n, y: n => y0 - unit * n };
}

const readout = el('div', null, 'readout');
readout.hidden = true;
document.body.append(readout);
function hideReadout() { readout.hidden = true; }
window.addEventListener('scroll',hideReadout,{passive:true});
function setFrame(step) {
  pause();
  byId('time').value = Math.max(-10,Math.min(10,step));
  updateTime();
}

function fieldChart(id, sources, scale) {
  const {width, height, left, right, top, bottom, unit, x0, y0, compact, x, y} = scale;
  const svg = svgNode('svg', { viewBox:'0 0 ' + width + ' ' + height, class:'plot', role:'img',
    'aria-label':sources.map(s => labels[s]).join(' and ') + ' paths. Horizontal yards along stem or downfield, vertical yards in the turn direction. Midpoint at zero.',
    'data-yard-scale':unit, 'data-origin-x':x0, 'data-origin-y':y0 });
  const line = (x1,y1,x2,y2,stroke,attrs={}) => svg.append(svgNode('line',{x1,y1,x2,y2,stroke,...attrs}));
  const text = (tx,ty,label,attrs={}) => svg.append(svgNode('text',{x:tx,y:ty,'text-anchor':'middle',...attrs},label));
  const bg = svgNode('g');
  svg.append(bg);
  const every = unit >= 40 ? 1 : unit >= 19 ? 2 : 4;
  const minor = '#d8ffed26', major = '#eaffef66';
  const edge = '#e7fee6ae';
  const leftYard = Math.floor(-x0/unit), rightYard = Math.ceil((width - x0)/unit);
  for(let n=leftYard; n<=rightYard; n++) {
    const u = x(n);
    if (n%4 === 0) bg.append(svgNode('rect',{x:u,y:0,width:2*unit,height,fill:'#44935c',opacity:.12}));
    if (u < left - 5 || u > right + 6) continue;
    if(n !== 0) line(u,top,u,bottom,n%2 === 0 ? major : minor);
    for(let j=0;j<4;j++) {
      const hash = u + unit*j/4;
      if(hash > right + 5 || unit < 21 && j%2) continue;
      const len = j === 0 ? 9 : 5;
      line(hash,top-4,hash,top-4+len,edge);
      line(hash,bottom+4-len,hash,bottom+4,edge);
    }
    if (n%every === 0 && u < width-11) text(u,bottom+18,n);
  }
  for(let n=Math.ceil((y0-bottom)/unit);n<=(y0-top)/unit;n++) {
    const v = y(n);
    if(n !== 0) line(left-5,v,right+5,v,'#d6ffe810');
    if(n%every === 0) text(left-10,v+4,n,{'text-anchor':'end'});
  }
  line(x0,top,x0,bottom,'#edfff59c',{'stroke-dasharray':'4 5'});
  line(left-5,y0,right+5,y0,'#edfff587',{'stroke-dasharray':'4 5'});
  text((left+right)/2,height-6,'Along stem / downfield (yd)',{class:'axis-title'});
  text(0,0,'Lateral (yd)',{class:'axis-title',transform:'translate(12 '+ ((top+bottom)/2) +') rotate(-90)'});
  const active = sources.filter(source => records[source]);
  const knockout = {'paint-order':'stroke',stroke:'#103724','stroke-width':4,'stroke-linejoin':'round'};
  if(!active.length) text(width/2,height/2,'No eligible NFL route',{...knockout,class:'no-track'});
  const samples = [];
  for(const source of active) {
    const points = records[source].points;
    const dashed = source === 'nfl' && active.length > 1;
    const window = points.filter(p => p[0] >= midpoint && p[0] <= .500001);
    outline(svg,points,2,1,x,y,colors[source],compact ? 4 : 5,dashed ? {'stroke-dasharray':'10 5'} : {});
    if(window.length > 1) outline(svg,window,2,1,x,y,colors.window,compact ? 4.5 : 5.5,
      dashed ? {'stroke-dasharray':'7 5'} : {});
    for(const p of points) {
      svg.append(svgNode('circle',{cx:x(p[4]),cy:y(p[3]),r:compact ? 2.25 : 2.9,
        fill:'#fff',stroke:'#12372780','stroke-width':.5}));
      samples.push({source,p,u:x(p[4]),v:y(p[3])});
    }
  }
  if (active.length) {
    const side = x0 >= (compact ? 133 : 151) ? -1 : 1;
    const tx = x0 + side*(compact ? 22 : 30), ty = y0-25;
    line(x0,y0,tx,ty,'#ffffffc2');
    text(tx+4*side,ty+2,'45° midpoint',{...knockout,class:'mid-label','text-anchor':side<0?'end':'start'});
    svg.append(svgNode('circle',{cx:x0,cy:y0,r:4.7,fill:'#fff',stroke:colors[active[0]],'stroke-width':2}));
  }
  const markers = active.map((source,i) => {
    const marker = svgNode('circle',{class:'current-frame','data-source':source,
      r:active.length>1 && i===0?10.5:6.5,fill:colors[source],
      stroke:'#fff','stroke-width':2.3});
    svg.append(marker);
    return [source,marker];
  });
  const release = active.includes('nfl') && records.nfl.events.find(event => event.label==='pass_forward');
  const throwFrame = release ? frameAt(records.nfl,release.t) : null;
  if(throwFrame) {
    const diamond = svgNode('rect',{x:-5,y:-5,width:10,height:10,class:'throw-marker',
      transform:'translate('+x(throwFrame[2])+' '+y(throwFrame[1])+') rotate(45)',
      fill:colors.throw,stroke:'#fff','stroke-width':1.2});
    diamond.append(svgNode('title',{},'Ball released at '+timeText(release.t)));
    svg.append(diamond);
  }
  function nearest(event) {
    const rect=svg.getBoundingClientRect();
    let result=null, best=18;
    for (const sample of samples) {
      const distance=Math.hypot(event.clientX-rect.left-sample.u,event.clientY-rect.top-sample.v);
      if(distance<best){ best=distance; result=sample; }
    }
    return result;
  }
  svg.onpointermove = e => {
    const match = nearest(e);
    svg.style.cursor=match?'pointer':'';
    if(!match || e.pointerType==='touch') return hideReadout();
    readout.textContent = labels[match.source]+' · '+timeText(match.p[0])+' · '+format(match.p[5],2,'yd/s');
    placeNote(readout,e.clientX,e.clientY-7,e.clientY+7);
  };
  svg.onpointerleave=hideReadout;
  svg.onclick = e => {const hit=nearest(e); if(hit) setFrame(Math.round(hit.p[0]*10));};
  byId(id).replaceChildren(svg);
  return {markers,x,y};
}


function drawSpeedChart() {
  const width = Math.max(240, Math.round(byId('speedplot').clientWidth));
  const height = Math.max(160, byId('speedplot').clientHeight);
  const left = 39, right = width - 16, top = 9, bottom = height - 40;
  const realSpeeds = Object.values(records).flatMap(record => record?.points.map(p => p[5]) || []);
  const largest = Math.max(8, ...realSpeeds);
  const step = largest > 14 ? 4 : 2;
  const maxSpeed = Math.ceil(largest / step) * step;
  const x = t => left + (right - left) * (t - displayStart) / (displayEnd - displayStart);
  const y = speed => bottom - (bottom - top) * speed / maxSpeed;
  const svg = svgNode('svg', { viewBox: '0 0 ' + width + ' ' + height, class: 'plot', role: 'img',
    'aria-label': 'Combine and game sensor speeds on common axes. Yards per second against time from the turn midpoint.' });
  svg.append(
    svgNode('rect', { x: x(0), y: top, width: x(.5) - x(0), height: bottom - top, fill: 'var(--shade)' }),
  );
  for (let v = 0; v <= maxSpeed; v += step) {
    svg.append(svgNode('line', { x1: left, x2: right, y1: y(v), y2: y(v), stroke: 'var(--axis)' }),
      svgNode('text', { x: left - 7, y: y(v) + 4, 'text-anchor': 'end' }, v));
  }
  for (const t of [-1, -.5, 0, .5, 1]) {
    svg.append(svgNode('line', { x1: x(t), x2: x(t), y1: top, y2: bottom, stroke: t === 0 ? 'var(--muted)' : 'var(--axis)',
      'stroke-dasharray': t === 0 ? '4 4' : 'none' }),
    svgNode('text', { x: x(t), y: bottom + 17, 'text-anchor': 'middle' }, signed(t, 1, 's').replace(' s', '')));
  }
  svg.append(
    svgNode('text', { x: (left + right) / 2, y: height - 2, 'text-anchor': 'middle', class: 'axis-title' }, 'Time from midpoint (s)'),
    svgNode('text', { transform: 'translate(12 ' + ((top + bottom) / 2) + ') rotate(-90)', 'text-anchor': 'middle', class: 'axis-title' }, 'Speed (yd/s)'),
  );

  for (const [source, record] of Object.entries(records)) {
    if (record) outline(svg, record.points, 0, 5, x, y, 'var(--' + (source === 'nfl' ? 'orange' : 'blue') + ')', 2.7,
      source === 'nfl' ? { 'stroke-dasharray': '10 4' } : {});
  }
  const throwEvent = records.nfl?.events.find(event => event.label === 'pass_forward');
  if (throwEvent && frameAt(records.nfl,throwEvent.t)) {
    svg.append(svgNode('rect', { x: -3.3, y: -3.3, width: 6.6, height: 6.6, class: 'throw-marker', fill: 'var(--teal)',
      transform: 'translate(' + x(throwEvent.t) + ' ' + (top + 5) + ') rotate(45)' }));
  }
  const cursor = svgNode('line', { y1: top, y2: bottom, stroke: 'var(--ink)', 'stroke-width': 1.4, 'stroke-dasharray':'4 3', opacity: .8 });
  const markers = Object.keys(records).map(source => [source, svgNode('circle', {
    r: 4.8, class:'current-frame', 'data-source':source,
    fill:'var(--' + (source === 'nfl' ? 'orange' : 'blue') + ')', stroke:'var(--surface)', 'stroke-width':1.8,
  })]);
  svg.append(cursor, ...markers.map(([, marker]) => marker));
  // Map a pointer to the same 10 Hz indices as the keyboard-accessible transport.
  function inspect(e, seek) {
    const rect = svg.getBoundingClientRect();
    const ratio = ((e.clientX - rect.left) * width / rect.width - left) / (right - left);
    const t = Math.round(10 * (displayStart + Math.min(1,Math.max(0,ratio)) * (displayEnd - displayStart))) / 10;
    if (seek) setFrame(Math.round(t * 10));
    const speeds = Object.entries(records).map(([source, record]) =>
      labels[source] + ' ' + format(frameAt(record,t)?.[5], 2, 'yd/s'));
    readout.textContent = [timeText(t), ...speeds].join(' · ');
    placeNote(readout,e.clientX,e.clientY-8,e.clientY+8);
  }
  svg.onpointerdown = e => {
    if (e.button !== 0 || !e.isPrimary) return;
    svg.setPointerCapture(e.pointerId);
    inspect(e, true);
  };
  svg.onpointermove = e => {
    if (e.isPrimary) inspect(e, svg.hasPointerCapture(e.pointerId));
  };
  svg.onpointerleave = svg.onpointercancel = hideReadout;
  svg.onpointerup = e => { if (e.pointerType !== 'mouse') hideReadout(); };
  byId('speedplot').replaceChildren(svg);
  speedChart = { cursor, markers, x, y };
}

function updateTime() {
  const t = timeNow();
  const percent = (t - displayStart) / (displayEnd - displayStart) * 100;
  byId('time').style.setProperty('--played', percent + '%');
  byId('clock').style.left = 'calc(' + percent + '% - ' + (t * 9) + 'px)';
  byId('clock').textContent = timeText(t);
  byId('time').setAttribute('aria-valuetext', timeText(t));
  const frames = Object.fromEntries(Object.entries(records).map(([source, record]) => [source, frameAt(record, t)]));
  const position = (marker, x, y) => {
    marker.setAttribute('cx', x);
    marker.setAttribute('cy', y);
  };
  for (const chart of charts) {
    for (const [source, marker] of chart.markers) {
      const frame = frames[source];
      marker.style.visibility = frame ? 'visible' : 'hidden';
      if (frame) position(marker, chart.x(frame[2]), chart.y(frame[1]));
    }
  }
  if (speedChart) {
    const x = speedChart.x(t);
    speedChart.cursor.setAttribute('x1', x);
    speedChart.cursor.setAttribute('x2', x);
    for (const [source, marker] of speedChart.markers) {
      const frame = frames[source];
      marker.style.visibility = frame ? 'visible' : 'hidden';
      if (frame) position(marker, x, speedChart.y(frame[5]));
      byId(source + '-speed').textContent = format(frame?.[5], 2, 'yd/s');
    }
  }
  const missing = Object.keys(records).filter(source => records[source] && !frames[source]).map(source => labels[source]);
  byId('frame-status').hidden = !missing.length;
  byId('frame-status').textContent = 'No recorded ' + missing.join(' or ') + ' frame at ' + timeText(t) + '.';
}
'''


JS += r'''
const metrics = [
  ['Lateral progress', 'progress', 2, 'yd', 'Displacement in the detected turn direction from the midpoint to +0.5 seconds. A complete window is required.'],
  ['Entry speed', 'entry_speed', 2, 'yd/s', 'Mean recorded speed at 0.4, 0.3 and 0.2 seconds before the detected midpoint.'],
  ['Turn angle', 'turn_angle', 1, '°', 'Angle between the reference axis and the measured outgoing heading.'],
  ['Separation at throw', 'separation', 2, 'yd', 'Supplied nearest-defender separation at pass release. NFL plays only.'],
  ['Throw timing', 'throw_lag', 1, 's', 'Time of pass release relative to the detected turn. A negative value means the ball was thrown before it.'],
];

function updateTable() {
  const { combine, nfl } = records;
  byId('metrics').replaceChildren(...metrics.map(([label, key, digits, unit, description], index) => {
    const row = el('tr');
    const cell = el('th');
    cell.scope = 'row';
    const name = el('span', null, 'metric-name');
    name.append(el('span', label), tooltip(label, description, 'metric-help-' + index));
    cell.append(name);
    const change = delta(combine?.[key], nfl?.[key]);
    const nflText = key === 'throw_lag' && valid(nfl?.[key]) ? timeText(nfl[key]) : format(nfl?.[key], digits, unit);
    const values = [format(combine?.[key], digits, unit), nflText, change === null ? '—' : signed(change, digits, unit)];
    row.append(cell, ...values.map(value => el('td', value, value === '—' ? 'unavailable' : '')));
    return row;
  }));
}

function updateObservations() {
  const { combine, nfl } = records;
  const observations = [];
  const change = delta(combine?.progress, nfl?.progress);
  if (change === null) {
    observations.push(nfl ? 'At least one selected track lacks a complete half-second window.' : 'No eligible NFL route is available for this receiver.');
  } else {
    const rounded = Number(change.toFixed(2));
    observations.push(rounded === 0
      ? 'The difference in lateral progress rounds to zero at two decimal places.'
      : 'The receiver gained ' + format(Math.abs(change), 2, 'yd') + (change > 0 ? ' more' : ' less') + ' laterally on the NFL route' +
        ' in the measured half-second (' + format(nfl.progress, 2, 'yd') + ' versus ' + format(combine.progress, 2, 'yd') + ').');
  }
  if (valid(nfl?.throw_lag)) {
    const timing = nfl.throw_lag < 0 ? ' before the turn' : ' after the turn';
    observations.push('The quarterback released the ball ' +
      (nfl.throw_lag === 0 ? 'at the detected midpoint.' : format(Math.abs(nfl.throw_lag), 1, 's') + timing + '.') +
      (valid(nfl.separation) ? ' Separation at release was ' + format(nfl.separation, 2, 'yd') + '.' : ''));
    observations.push(nfl.throw_lag <= 0
      ? 'The ball was out by the midpoint. Review the approach and cushion for the gap at release.'
      : nfl.throw_lag < 0.5
        ? 'Only the first ' + format(nfl.throw_lag, 1, 's') + ' of the half-second window had elapsed at release.'
        : 'The half-second elapsed by release. Check on film whether the same defender stayed closest.');
  } else if (nfl?.pass_result === 'S' || nfl?.pass_result === 'R') {
    observations.push('The play ended in a ' + (nfl.pass_result === 'S' ? 'sack' : 'scramble') + '. No pass release is shown.');
  } else if (valid(nfl?.separation)) {
    observations.push('The NFL supplied a separation measurement, but the forward-pass timestamp could not be verified.');
  }
  const sample = person.combine_attempts === 1
    ? 'Only one Combine attempt is available for this receiver.'
    : 'Both Combine attempts come from the same session.';
  byId('sample-note').textContent = sample + (nfl ? ' This view compares one attempt with one NFL play.' : ' No eligible game comparison is available.');
  byId('observations').replaceChildren(...observations.map(text => el('li', text)));
  const words = [nfl?.coverage, nfl?.role].filter(value => value && !/^(nan|none|unknown)$/i.test(value));
  if (valid(nfl?.throw_lag) && typeof nfl.targeted === 'boolean') words.push(nfl.targeted ? 'Targeted' : 'Untargeted');
  byId('route-context').hidden = !words.length;
  byId('route-context').textContent = words.map(word => word.replaceAll('_', ' ').replace(/^([A-Z])([A-Z ]{3,})$/, (_,initial,rest) => initial + rest.toLowerCase())).join(' · ');
  byId('route-events').hidden = !nfl?.events.length;
  byId('route-events').textContent = (nfl?.events || []).map(event => eventName(event.label) + ' ' + timeText(event.t)).join(' · ');
  byId('route-flag').hidden = !nfl?.interior_turn_flag;
}

function updateCharts() {
  hideReadout();
  const overlay = layout === 'overlay';
  byId('split-view').classList.toggle('overlaid',overlay);
  byId('overlay-view').hidden = !overlay;
  byId('combineplot').hidden = byId('nflplot').hidden = overlay;
  const field = sharedField();
  if (overlay) {
    byId('combineplot').replaceChildren();
    byId('nflplot').replaceChildren();
    charts = [fieldChart('overlayplot', ['combine', 'nfl'], field)];
  } else {
    byId('overlayplot').replaceChildren();
    charts = [fieldChart('combineplot', ['combine'], field), fieldChart('nflplot', ['nfl'], field)];
  }
  updateTime();
}

function selectionChanged() {
  closeTip();
  const current = (id, entries) => byId(id).value === '' ? null : entries[Number(byId(id).value)];
  records = { combine: current('trial', person.trials), nfl: current('route', person.routes) };
  const { combine, nfl } = records;
  const position = person.position === 'WR' ? 'Wide receiver' : person.position;
  byId('profile-meta').textContent = [position,teamNames[nfl?.team] || nfl?.team].filter(Boolean).join(' · ');
  byId('trial').title = combine ? nameForDrill(combine.label) : 'No recorded attempt';
  byId('route').title = nfl ? nfl.label + ' · ' + nfl.season + ' season' : 'No eligible NFL route';
  const lag = nfl?.throw_lag;
  const offscreen = valid(lag) && !frameAt(nfl,lag);
  byId('throw-label').textContent = offscreen ? 'Throw off chart' : valid(lag) ? 'Throw' : 'No timed throw';
  byId('throw-key').hidden = !valid(lag);
  byId('throw-key').classList.toggle('offscreen',offscreen);
  byId('throw-label').title = valid(lag) ? 'Release at ' + timeText(lag) + ' from the midpoint' : 'No verified release time';
  for (const [source, record] of Object.entries(records)) {
    const cells = metrics.slice(0,3).map(([label,key,digits,unit]) => {
      const item = el('div');
      const value = record?.[key];
      const number = el('strong', format(value,digits,unit));
      if(record && !valid(value) && key === 'progress') item.title = 'Incomplete progress window';
      item.append(el('span', label),number);
      return item;
    });
    byId(source + '-summary').replaceChildren(...cells);
  }
  updateTable();
  updateObservations();
  drawSpeedChart();
  updateCharts();
}

function playerChanged() {
  pause();
  person = data.players.find(player => player.nfl_id === Number(byId('player').value));
  options('trial', person.trials.map((p, i) => [i, nameForDrill(p.label)]), 'No recorded attempt');
  options('route', person.routes.map((p, i) => [i,
    p.label.split(' · ').pop() + ' · Play ' + p.play_id + ' · ' + p.season]), 'No eligible NFL route');
  updateProfile();
  selectionChanged();
}

function setPlaybackButton(playing) {
  const button = byId('play');
  const label = playing ? 'Pause' : 'Play';
  button.setAttribute('aria-label', label);
  button.title = label;
  button.replaceChildren(icon(playing ? 'pause' : 'play'));
}

function pause() {
  if (timer !== null) clearInterval(timer);
  timer = null;
  setPlaybackButton(false);
}

function start() {
  const slider = byId('time');
  if (Number(slider.value) === Number(slider.max)) {
    slider.value = slider.min;
    updateTime();
  }
  setPlaybackButton(true);
  timer = setInterval(() => {
    slider.stepUp();
    updateTime();
    if (slider.value === slider.max) pause();
  }, 100 / Number(byId('rate').value));
}

byId('play').onclick = () => timer === null ? start() : pause();
byId('restart').onclick = () => {
  byId('time').value = byId('time').min;
  updateTime();
};
byId('rate').onchange = () => {
  if (timer !== null) {
    pause();
    start();
  }
};
byId('time').oninput = () => { pause(); updateTime(); };
byId('prev-frame').onclick = () => setFrame(Number(byId('time').value)-1);
byId('next-frame').onclick = () => setFrame(Number(byId('time').value)+1);
byId('trial').onchange = selectionChanged;
byId('route').onchange = selectionChanged;
byId('player').onchange = playerChanged;

for (const mode of ['split', 'overlay']) {
  byId(mode).onclick = () => {
    layout = mode;
    for (const name of ['split', 'overlay']) byId(name).setAttribute('aria-pressed', String(name === mode));
    updateCharts();
  };
}

function selectSection() {
  const selected = location.hash || '#overview';
  for (const link of document.querySelectorAll('nav a')) {
    if (link.getAttribute('href') === selected) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  }
}
window.addEventListener('hashchange', selectSection);
selectSection();
options('player', data.players.map(p => [p.nfl_id, p.name + ' · ' + p.draft_year]), 'No receivers');
byId('player').value = data.default_player_id;
playerChanged();
const resize = new ResizeObserver(() => {
  drawSpeedChart();
  updateCharts();
});
resize.observe(byId('speedplot'));
resize.observe(byId('split-view'));
'''
