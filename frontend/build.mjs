import { build } from "esbuild";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const outPath = path.resolve(__dirname, "..", "web", "mcp_app.html");

const result = await build({
  entryPoints: [path.join(__dirname, "src", "mcp_app.js")],
  bundle: true,
  minify: true,
  format: "iife",
  platform: "browser",
  target: ["es2020"],
  write: false,
});

const bundledJs = result.outputFiles[0].text.replace(/<\/script/gi, "<\\/script");

const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Grad &amp; Visa Command Center</title>
  <style>
    :root {
      --bg: var(--color-background-primary, #f6f8fb);
      --surface: var(--color-background-secondary, #ffffff);
      --surface-alt: var(--color-background-tertiary, #f1f5f9);
      --text: var(--color-text-primary, #17212b);
      --muted: var(--color-text-secondary, #5d6b7a);
      --border: var(--color-border-primary, #dde3ec);
      --accent: var(--color-text-info, #1d4ed8);
      --accent-bg: var(--color-background-info, #eff6ff);
      --ok: var(--color-text-success, #15803d);
      --ok-bg: var(--color-background-success, #dcfce7);
      --warn: var(--color-text-warning, #b45309);
      --warn-bg: var(--color-background-warning, #fef3c7);
      --bad: var(--color-text-danger, #b91c1c);
      --bad-bg: var(--color-background-danger, #fee2e2);
      --font: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 12px;
      font-family: var(--font);
      background: var(--bg);
      color: var(--text);
      font-size: 13px;
      line-height: 1.45;
    }
    .app-shell { max-width: 980px; margin: 0 auto; }
    .topbar {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 8px; margin-bottom: 10px;
      padding: 10px 12px; background: var(--surface);
      border: 1px solid var(--border); border-radius: 10px;
    }
    .title-wrap h1 { margin: 0; font-size: 15px; font-weight: 700; }
    .title-wrap .sub { font-size: 11px; color: var(--muted); }
    .actions { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
    .tabs {
      display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 10px;
      border-bottom: 1px solid var(--border); padding-bottom: 6px;
    }
    .tab {
      background: transparent; color: var(--muted); border: 1px solid transparent;
      border-radius: 7px; padding: 5px 10px; font-size: 12px; font-weight: 600;
      cursor: pointer; font-family: inherit;
    }
    .tab:hover { background: var(--surface-alt); color: var(--text); }
    .tab.active { background: var(--accent-bg); color: var(--accent); border-color: var(--border); }
    .btn {
      background: var(--accent); color: #fff; border: 1px solid transparent;
      border-radius: 7px; padding: 5px 10px; font-size: 12px; font-weight: 600;
      cursor: pointer; font-family: inherit;
    }
    .btn:disabled { opacity: 0.55; cursor: not-allowed; }
    .btn-ghost { background: var(--surface); color: var(--text); border: 1px solid var(--border); }
    .btn-ok { background: var(--ok); color: #fff; }
    .btn-warn { background: var(--warn-bg); color: var(--warn); border: 1px solid var(--warn); }
    .toast {
      margin-bottom: 10px; padding: 8px 11px; border-radius: 8px;
      background: var(--accent-bg); color: var(--text); border: 1px solid var(--border);
      font-size: 12px; display: none;
    }
    .toast.show { display: block; }
    .toast.error { background: var(--bad-bg); color: var(--bad); border-color: var(--bad); }
    .toast.ok { background: var(--ok-bg); color: var(--ok); border-color: var(--ok); }
    .banner {
      margin-bottom: 10px; padding: 9px 12px; border-radius: 8px;
      background: var(--warn-bg); color: var(--warn); border: 1px solid var(--border);
      font-size: 12px;
    }
    .kpis {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
      gap: 8px; margin-bottom: 10px;
    }
    .kpi {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 9px; padding: 10px 11px;
    }
    .kpi .label { font-size: 10px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }
    .kpi .val { font-size: 19px; font-weight: 700; margin-top: 2px; }
    .card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 10px; padding: 12px; margin-bottom: 10px;
    }
    .card h2 { margin: 0 0 8px; font-size: 13px; font-weight: 700; }
    .card h3 { margin: 0 0 6px; font-size: 12px; font-weight: 700; color: var(--muted); }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 10px; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    th, td {
      text-align: left; padding: 6px 6px; border-bottom: 1px solid var(--border);
      vertical-align: top;
    }
    th { color: var(--muted); font-weight: 600; font-size: 11px; }
    .pill {
      display: inline-block; padding: 2px 7px; border-radius: 999px;
      font-size: 10px; font-weight: 700; text-transform: lowercase;
      background: var(--surface-alt); color: var(--text); border: 1px solid var(--border);
      white-space: nowrap;
    }
    .pill.approved, .pill.ready, .pill.done, .pill.positive, .pill.submitted { background: var(--ok-bg); color: var(--ok); }
    .pill.draft, .pill.in_progress, .pill.action_required, .pill.priority_cutoff_alert, .pill.medium { background: var(--warn-bg); color: var(--warn); }
    .pill.missing, .pill.blocked, .pill.negative, .pill.high { background: var(--bad-bg); color: var(--bad); }
    .form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 7px; margin-bottom: 8px; }
    input, select, textarea {
      width: 100%; padding: 6px 8px; font-size: 12px; font-family: inherit;
      background: var(--bg); color: var(--text);
      border: 1px solid var(--border); border-radius: 6px;
    }
    textarea { min-height: 76px; resize: vertical; }
    .item-card {
      border: 1px solid var(--border); border-radius: 8px; padding: 10px;
      margin-bottom: 8px; background: var(--bg);
    }
    .item-head {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 6px; margin-bottom: 6px;
    }
    .muted { color: var(--muted); font-size: 11px; }
    .row-actions { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 6px; }
    .empty { color: var(--muted); font-size: 12px; padding: 8px 0; }
    pre.draft-body {
      white-space: pre-wrap; margin: 6px 0; padding: 8px;
      background: var(--surface); border: 1px solid var(--border); border-radius: 6px;
      font-family: inherit; font-size: 12px;
    }
    .phase-bars { display: flex; flex-wrap: wrap; gap: 8px; }
    .phase-chip {
      flex: 1 1 100px; padding: 8px; border: 1px solid var(--border);
      border-radius: 8px; background: var(--bg);
    }
    .phase-chip .pname { font-size: 11px; color: var(--muted); text-transform: uppercase; }
    .phase-chip .pcount { font-size: 17px; font-weight: 700; }
  </style>
</head>
<body>
  <div class="app-shell">
    <div class="topbar">
      <div class="title-wrap">
        <h1>Grad &amp; Visa Command Center</h1>
        <div class="sub" id="statusSub">Connecting to host...</div>
      </div>
      <div class="actions">
        <button type="button" class="btn btn-ghost" id="btnQuickstart">Load Quickstart</button>
        <button type="button" class="btn btn-ghost" id="btnRefresh">Refresh</button>
      </div>
    </div>

    <div class="tabs" id="tabBar"></div>
    <div class="toast" id="toastBox"></div>
    <div id="viewRoot"><div class="card"><p class="empty">Waiting for workspace data...</p></div></div>
  </div>
  <script>${bundledJs}</script>
</body>
</html>
`;

fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, html, "utf-8");
console.log(`Built ${outPath} (${Buffer.byteLength(html, "utf-8")} bytes)`);
