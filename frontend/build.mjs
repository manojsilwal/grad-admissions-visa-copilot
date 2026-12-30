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
<html lang="en" data-theme="light">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="color-scheme" content="light dark" />
  <title>Grad &amp; Visa Copilot</title>
  <style>
    :root {
      --bg: var(--color-background-primary, #f4f5fb);
      --surface: var(--color-background-secondary, #ffffff);
      --surface2: var(--color-background-tertiary, #eef0fa);
      --text: var(--color-text-primary, #151833);
      --muted: var(--color-text-secondary, #6a7096);
      --border: var(--color-border-primary, #e3e6f3);
      --brand: #5b5bf0; --brand2: #8b5cf6; --brand-soft: #ecebff;
      --ok: var(--color-text-success, #0f9d58); --ok-soft: var(--color-background-success, #dcf6e8);
      --warn: var(--color-text-warning, #c26a00); --warn-soft: var(--color-background-warning, #fff0d6);
      --bad: var(--color-text-danger, #d6322f); --bad-soft: var(--color-background-danger, #ffe3e2);
      --info: var(--color-text-info, #0a84c6); --info-soft: var(--color-background-info, #dff2fd);
      --shadow: 0 1px 2px rgba(21,24,51,.05), 0 6px 18px rgba(21,24,51,.06);
      --radius: 16px;
      --font: var(--font-sans, Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif);
    }
    html[data-theme="dark"] {
      --bg: var(--color-background-primary, #0d0f1f);
      --surface: var(--color-background-secondary, #161a31);
      --surface2: var(--color-background-tertiary, #1e2342);
      --text: var(--color-text-primary, #eef0ff);
      --muted: var(--color-text-secondary, #9aa1cc);
      --border: var(--color-border-primary, #2a3058);
      --brand: #8083ff; --brand2: #a78bfa; --brand-soft: #25285a;
      --ok: var(--color-text-success, #3ddc97); --ok-soft: var(--color-background-success, #12362a);
      --warn: var(--color-text-warning, #ffb454); --warn-soft: var(--color-background-warning, #3b2c12);
      --bad: var(--color-text-danger, #ff7b78); --bad-soft: var(--color-background-danger, #3d1c1d);
      --info: var(--color-text-info, #5cc8ff); --info-soft: var(--color-background-info, #11303f);
      --shadow: 0 1px 2px rgba(0,0,0,.3), 0 6px 18px rgba(0,0,0,.28);
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; }
    body { background: var(--bg); color: var(--text); font-family: var(--font); font-size: 13.5px; line-height: 1.45; -webkit-font-smoothing: antialiased; padding: 12px; }
    button { font-family: inherit; cursor: pointer; }
    h1, h2, h3, p { margin: 0; }
    .ic { width: 16px; height: 16px; flex: none; }
    .ic.lg { width: 22px; height: 22px; } .ic.sm { width: 13px; height: 13px; }
    .shell { max-width: 980px; margin: 0 auto; }
    .top { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 10px 14px; background: var(--surface); border: 1px solid var(--border); border-radius: 14px; box-shadow: var(--shadow); margin-bottom: 10px; }
    .logo-mark { width: 32px; height: 32px; border-radius: 10px; display: grid; place-items: center; color: #fff; background: linear-gradient(135deg, var(--brand), var(--brand2)); flex: none; }
    .brand-title { font-weight: 800; font-size: 14px; letter-spacing: -.01em; line-height: 1.15; }
    .sub { color: var(--muted); font-size: 11.5px; }
    .spacer { flex: 1; }
    .nav { display: flex; gap: 4px; overflow-x: auto; padding: 4px 0 8px; margin-bottom: 4px; -webkit-overflow-scrolling: touch; }
    .nav button { display: inline-flex; align-items: center; gap: 6px; padding: 7px 11px; border: 1px solid var(--border); border-radius: 99px; background: var(--surface); color: var(--muted); font-weight: 600; font-size: 12px; white-space: nowrap; flex: none; }
    .nav button:hover { border-color: var(--brand); color: var(--text); }
    .nav button.on { background: var(--brand-soft); border-color: var(--brand); color: var(--brand); }
    .nav .count { font-size: 10px; font-weight: 700; background: var(--surface2); color: var(--muted); border-radius: 99px; padding: 1px 6px; }
    .nav .count.alert { background: var(--bad-soft); color: var(--bad); }

    .card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 15px; box-shadow: var(--shadow); }
    .card + .card { margin-top: 12px; }
    .card h2 { font-size: 14px; font-weight: 800; letter-spacing: -.01em; }
    .card-h { display: flex; align-items: center; gap: 8px; margin-bottom: 11px; flex-wrap: wrap; }
    .card-h .ic { color: var(--brand); }
    .grid { display: grid; gap: 12px; } .grid > .card { margin: 0 !important; display: flex; flex-direction: column; }
    .g2 { grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); }
    .mt { margin-top: 12px; }
    .row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .between { justify-content: space-between; }
    .muted { color: var(--muted); } .small { font-size: 11.5px; }

    .btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; border: 0; border-radius: 10px; padding: 7px 13px; font-weight: 700; font-size: 12px; color: #fff; background: linear-gradient(135deg, var(--brand), var(--brand2)); white-space: nowrap; }
    .btn:hover { filter: brightness(1.07); } .btn:disabled { opacity: .55; cursor: not-allowed; }
    .btn.ghost { background: var(--surface2); color: var(--text); }
    .btn.ok { background: var(--ok); }
    html[data-theme="dark"] .btn.ok, html[data-theme="dark"] .check.done { color: #072217; }
    .btn.sm { padding: 5px 10px; font-size: 11.5px; border-radius: 9px; }
    .btn.danger { background: var(--bad-soft); color: var(--bad); }

    .pill { display: inline-flex; align-items: center; gap: 4px; border-radius: 99px; padding: 2px 9px; font-size: 10.5px; font-weight: 700; background: var(--surface2); color: var(--muted); white-space: nowrap; }
    .pill.ok { background: var(--ok-soft); color: var(--ok); } .pill.warn { background: var(--warn-soft); color: var(--warn); }
    .pill.bad { background: var(--bad-soft); color: var(--bad); } .pill.info { background: var(--info-soft); color: var(--info); }
    .pill.brand { background: var(--brand-soft); color: var(--brand); }

    input, select, textarea { width: 100%; font: inherit; color: var(--text); background: var(--surface2); border: 1.5px solid transparent; border-radius: 10px; padding: 8px 11px; outline: none; }
    input:focus, select:focus, textarea:focus { border-color: var(--brand); background: var(--surface); }
    textarea { min-height: 110px; resize: vertical; }
    label.f { display: grid; gap: 5px; font-size: 11.5px; font-weight: 700; color: var(--muted); }
    .fgrid { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); align-items: start; }
    .chips { display: flex; flex-wrap: wrap; gap: 6px; }
    .chip { border: 1.5px solid var(--border); background: var(--surface); color: var(--text); border-radius: 99px; padding: 5px 11px; font-size: 11.5px; font-weight: 600; display: inline-flex; align-items: center; gap: 5px; }
    .chip:hover { border-color: var(--brand); } .chip.on { background: var(--brand-soft); border-color: var(--brand); color: var(--brand); }
    .empty { text-align: center; color: var(--muted); padding: 18px 8px; font-size: 12.5px; }
    details.add { margin-top: 12px; background: var(--surface2); border-radius: 12px; padding: 3px 12px; }
    details.add summary { cursor: pointer; list-style: none; font-weight: 700; padding: 8px 0; display: flex; gap: 6px; align-items: center; color: var(--brand); font-size: 12.5px; }
    details.add summary::-webkit-details-marker { display: none; }
    details.add form { padding-bottom: 12px; display: grid; gap: 10px; }
    .bar { height: 7px; border-radius: 99px; background: var(--surface2); overflow: hidden; }
    .bar > i { display: block; height: 100%; border-radius: 99px; background: linear-gradient(90deg, var(--brand), var(--brand2)); }

    .hero { border: 0; color: #fff; padding: 18px; display: grid; grid-template-columns: 1fr auto; gap: 16px; align-items: center; background: radial-gradient(900px 260px at 90% -20%, rgba(255,255,255,.25), transparent), linear-gradient(135deg, #4f46e5, #8b5cf6 60%, #ec4899); }
    .hero h2 { font-size: 19px; font-weight: 800; letter-spacing: -.02em; } .hero p { opacity: .92; margin-top: 3px; font-size: 12.5px; }
    .hero .pill { background: rgba(255,255,255,.2); color: #fff; }
    .hero .btn { background: #fff; color: #4f46e5; } .hero .btn.ghost { background: rgba(255,255,255,.2); color: #fff; }
    .ring { position: relative; width: 92px; height: 92px; flex: none; } .ring svg { transform: rotate(-90deg); }
    .ring .num { position: absolute; inset: 0; display: grid; place-items: center; text-align: center; font-weight: 800; font-size: 20px; line-height: 1; }
    .ring small { display: block; font-size: 8.5px; font-weight: 700; opacity: .88; margin-top: 2px; text-transform: uppercase; letter-spacing: .04em; }

    .kpis { display: grid; gap: 9px; grid-template-columns: repeat(auto-fit, minmax(125px, 1fr)); margin: 12px 0; align-items: stretch; }
    .kpis > .card { margin: 0 !important; height: 100%; }
    .kpi { display: flex; gap: 10px; align-items: center; cursor: pointer; padding: 11px 12px; }
    .kpi:hover { border-color: var(--brand); }
    .kpi .badge { width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center; background: var(--brand-soft); color: var(--brand); flex: none; }
    .kpi.warn .badge { background: var(--warn-soft); color: var(--warn); } .kpi.ok .badge { background: var(--ok-soft); color: var(--ok); } .kpi.info .badge { background: var(--info-soft); color: var(--info); }
    .kpi .v { font-size: 18px; font-weight: 800; line-height: 1.1; } .kpi .l { color: var(--muted); font-size: 11px; font-weight: 600; }

    .item { display: flex; gap: 10px; align-items: center; padding: 9px 11px; border-radius: 12px; background: var(--surface2); }
    .item + .item { margin-top: 7px; } .item .grow { flex: 1; min-width: 0; } .item .t { font-weight: 700; font-size: 12.5px; } .item .s { color: var(--muted); font-size: 11.5px; }
    .check { width: 20px; height: 20px; border-radius: 6px; border: 2px solid var(--border); background: var(--surface); display: grid; place-items: center; color: #fff; padding: 0; flex: none; }
    .check.done { background: var(--ok); border-color: var(--ok); }
    .ico { width: 32px; height: 32px; border-radius: 10px; display: grid; place-items: center; background: var(--brand-soft); color: var(--brand); flex: none; }
    .days { text-align: center; min-width: 52px; padding: 5px 6px; border-radius: 10px; background: var(--info-soft); color: var(--info); font-weight: 800; font-size: 12.5px; line-height: 1.1; }
    .days small { display: block; font-size: 8.5px; text-transform: uppercase; opacity: .85; }
    .days.warn { background: var(--warn-soft); color: var(--warn); } .days.bad { background: var(--bad-soft); color: var(--bad); }
    .prompt { display: flex; align-items: center; gap: 8px; width: 100%; border: 1.5px dashed var(--border); background: transparent; color: var(--text); text-align: left; border-radius: 11px; padding: 8px 11px; font-size: 12px; font-weight: 600; }
    .prompt:hover { border-color: var(--brand); background: var(--brand-soft); } .prompt + .prompt { margin-top: 6px; }

    .seasons { display: grid; gap: 9px; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); }
    .season { border-radius: 13px; padding: 11px; border: 1.5px solid var(--border); background: var(--surface); }
    .season.rec { border-color: var(--brand); box-shadow: 0 0 0 2px var(--brand-soft); } .season.closed { opacity: .55; }
    .season .tt { font-weight: 800; font-size: 13.5px; margin: 4px 0 2px; }
    .schools { display: grid; gap: 11px; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); align-items: stretch; }
    .schools > .card { margin: 0 !important; height: 100%; display: flex; flex-direction: column; gap: 8px; }
    .school .nm { font-weight: 800; font-size: 13.5px; }
    .steps { display: flex; gap: 0; } .steps .st { flex: 1; text-align: center; font-size: 9px; font-weight: 700; color: var(--muted); }
    .steps .st i { display: block; height: 5px; border-radius: 99px; background: var(--surface2); margin: 0 2px 3px; }
    .steps .st.done i { background: var(--brand); } .steps .st.now { color: var(--brand); } .steps .st.now i { background: linear-gradient(90deg, var(--brand), var(--brand2)); }

    .split { display: grid; gap: 12px; grid-template-columns: minmax(210px, 270px) minmax(0, 1fr); align-items: start; }
    .dl { display: grid; gap: 6px; } .dl button { text-align: left; border: 1.5px solid var(--border); background: var(--surface); border-radius: 11px; padding: 9px 11px; color: var(--text); }
    .dl button.on { border-color: var(--brand); background: var(--brand-soft); }
    .gate { display: flex; align-items: center; gap: 8px; padding: 8px 11px; border-radius: 11px; background: var(--ok-soft); color: var(--ok); font-weight: 700; font-size: 11.5px; margin-bottom: 10px; }

    .seg { display: inline-flex; background: var(--surface); border: 1px solid var(--border); border-radius: 9px; padding: 2px; gap: 2px; flex: none; }
    .seg button { border: 0; background: transparent; border-radius: 7px; padding: 3px 7px; font-size: 10.5px; font-weight: 700; color: var(--muted); }
    .seg button.on.missing { background: var(--bad-soft); color: var(--bad); } .seg button.on.in_progress { background: var(--warn-soft); color: var(--warn); }
    .seg button.on.ready, .seg button.on.submitted { background: var(--ok-soft); color: var(--ok); } .seg button.on.not_applicable { background: var(--surface2); color: var(--text); }
    .board { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); }
    .col { background: var(--surface2); border-radius: 14px; padding: 10px; }
    .col h3 { font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); margin: 0 2px 8px; display: flex; justify-content: space-between; }
    .tcard { background: var(--surface); border-radius: 11px; padding: 10px; border: 1px solid var(--border); } .tcard + .tcard { margin-top: 7px; }
    .pdot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; margin-right: 5px; } .pdot.high { background: var(--bad); } .pdot.medium { background: var(--warn); } .pdot.low { background: var(--info); }

    .prog { display: flex; gap: 6px; margin-bottom: 14px; }
    .prog .pstep { flex: 1; text-align: center; font-size: 10px; font-weight: 700; color: var(--muted); }
    .prog .pstep i { display: grid; place-items: center; width: 24px; height: 24px; border-radius: 50%; margin: 0 auto 3px; background: var(--surface2); font-style: normal; font-size: 11px; }
    .prog .pstep.now i { background: linear-gradient(135deg, var(--brand), var(--brand2)); color: #fff; } .prog .pstep.now { color: var(--brand); } .prog .pstep.done i { background: var(--ok); color: #fff; }
    .choices { display: grid; gap: 9px; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); }
    .choice { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; text-align: left; border: 2px solid var(--border); background: var(--surface); border-radius: 14px; padding: 12px; color: var(--text); position: relative; }
    .choice:hover { border-color: var(--brand); } .choice.sel { border-color: var(--brand); background: var(--brand-soft); }
    .choice .t { font-weight: 800; font-size: 13px; } .choice .s { color: var(--muted); font-size: 11px; }
    .sec { margin-top: 14px; } .sec > .lab { font-size: 11px; font-weight: 800; color: var(--muted); text-transform: uppercase; letter-spacing: .05em; margin-bottom: 6px; }
    .wiz-foot { display: flex; justify-content: space-between; margin-top: 18px; gap: 8px; }
    .tiles { display: grid; gap: 8px; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); }
    .tile { display: flex; flex-direction: column; gap: 6px; padding: 10px 12px; border-radius: 12px; background: var(--surface2); min-width: 0; }
    .tile-head { display: flex; align-items: center; gap: 8px; } .tile .seg { width: 100%; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
    .sumgrid { display: grid; gap: 8px; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); }
    .sumtile { background: var(--surface2); border-radius: 12px; padding: 10px 12px; position: relative; }
    .sumtile .k { font-size: 10px; font-weight: 800; color: var(--muted); text-transform: uppercase; display: flex; gap: 5px; align-items: center; }
    .sumtile .v { font-weight: 800; font-size: 13px; margin-top: 3px; } .sumtile .ed { position: absolute; top: 6px; right: 6px; }

    .qcard { background: linear-gradient(135deg, var(--brand-soft), var(--surface)); border: 1px solid var(--border); border-radius: 15px; padding: 16px; }
    .qcard .q { font-size: 16px; font-weight: 800; margin: 7px 0; }
    .timer { position: relative; width: 96px; height: 96px; flex: none; } .timer svg { transform: rotate(-90deg); }
    .timer .tn { position: absolute; inset: 0; display: grid; place-items: center; font-size: 24px; font-weight: 800; }
    .stars { display: flex; gap: 5px; } .stars button { width: 32px; height: 32px; border-radius: 9px; border: 1.5px solid var(--border); background: var(--surface); font-weight: 800; color: var(--muted); }
    .stars button.on { background: var(--brand); border-color: var(--brand); color: #fff; }
    .scoredots { display: inline-flex; gap: 3px; } .scoredots i { width: 7px; height: 7px; border-radius: 50%; background: var(--surface); border: 1px solid var(--border); } .scoredots i.on { background: var(--brand); border-color: var(--brand); }

    .tl { position: relative; padding-left: 22px; } .tl::before { content: ""; position: absolute; left: 7px; top: 4px; bottom: 4px; width: 2px; background: var(--border); }
    .tl .ev { position: relative; padding: 0 0 12px; } .tl .ev .pt { position: absolute; left: -22px; top: 2px; width: 16px; height: 16px; border-radius: 50%; display: grid; place-items: center; background: var(--surface); border: 2px solid var(--border); }
    .tl .ev .pt.gemini { border-color: var(--brand2); color: var(--brand2); } .tl .ev .pt.web { border-color: var(--info); color: var(--info); }

    .toast { display: none; margin-bottom: 10px; padding: 8px 12px; border-radius: 10px; font-size: 12px; font-weight: 700; background: var(--brand-soft); color: var(--brand); border: 1px solid var(--border); }
    .toast.show { display: block; } .toast.ok { background: var(--ok-soft); color: var(--ok); } .toast.error { background: var(--bad-soft); color: var(--bad); }
    .warn-note { display: flex; align-items: center; gap: 7px; padding: 8px 11px; border-radius: 10px; background: var(--warn-soft); color: var(--warn); font-size: 11.5px; font-weight: 600; margin-bottom: 10px; }
    .doc-bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
    .doc-shell { display: grid; grid-template-columns: 205px minmax(0, 1fr); gap: 12px; align-items: start; }
    .doc-rail { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 10px 8px; box-shadow: var(--shadow); }
    .doc-rail-label { font-size: 9.5px; font-weight: 800; letter-spacing: .07em; color: var(--muted); text-transform: uppercase; padding: 5px 8px 4px; }
    .doc-rail-sep { height: 1px; background: var(--border); margin: 8px 6px; }
    .doc-nav { display: flex; align-items: center; gap: 6px; width: 100%; border: 0; background: transparent; color: var(--muted); border-radius: 8px; padding: 6px 8px; font-size: 11.5px; font-weight: 600; text-align: left; }
    .doc-nav:hover { background: var(--surface2); color: var(--text); }
    .doc-nav.on { background: var(--brand-soft); color: var(--text); box-shadow: inset 3px 0 0 var(--brand); }
    .doc-nav .lbl { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .doc-nav .cnt { font-size: 10px; font-weight: 700; color: var(--muted); }
    .doc-nav .cnt.done { color: var(--ok); }
    .doc-main { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; box-shadow: var(--shadow); overflow: hidden; min-width: 0; }
    .doc-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; flex-wrap: wrap; padding: 14px 16px 11px; border-bottom: 1px solid var(--border); }
    .doc-row { display: flex; align-items: center; gap: 11px; padding: 11px 16px; border-bottom: 1px solid var(--border); }
    .doc-row:last-child { border-bottom: 0; }
    .doc-dot { width: 7px; height: 7px; border-radius: 50%; flex: none; background: var(--muted); }
    .doc-dot.required { background: var(--bad); } .doc-dot.conditional { background: var(--warn); } .doc-dot.optional { background: var(--info); } .doc-dot.is-ready { background: var(--ok); }
    .doc-row-body { flex: 1; min-width: 0; }
    .doc-row-title { font-weight: 700; font-size: 12.5px; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
    .doc-row-sub { color: var(--muted); font-size: 11px; margin-top: 2px; }
    select.status-sel { width: auto; min-width: 92px; border-radius: 99px; padding: 4px 10px; font-size: 11px; font-weight: 700; border: 1px solid var(--border); background: var(--surface2); color: var(--text); }
    select.status-sel.missing { background: var(--bad-soft); color: var(--bad); border-color: transparent; }
    select.status-sel.in_progress { background: var(--warn-soft); color: var(--warn); border-color: transparent; }
    select.status-sel.ready, select.status-sel.submitted { background: var(--ok-soft); color: var(--ok); border-color: transparent; }
    .cmp-wrap { overflow-x: auto; }
    table.cmp { width: 100%; border-collapse: collapse; font-size: 11.5px; }
    table.cmp th { text-align: left; padding: 9px 11px; font-size: 10px; font-weight: 800; text-transform: uppercase; color: var(--muted); border-bottom: 1px solid var(--border); }
    table.cmp td { padding: 9px 11px; border-bottom: 1px solid var(--border); }
    table.cmp tr.cmp-row { cursor: pointer; } table.cmp tr.cmp-row:hover { background: var(--surface2); }
    .vp-mini { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; border-left: 4px solid var(--brand); }
    .vp-ring { position: relative; width: 54px; height: 54px; flex: none; } .vp-ring svg { transform: rotate(-90deg); display: block; }
    .vp-ring .num { position: absolute; inset: 0; display: grid; place-items: center; font-weight: 800; font-size: 13.5px; }
    .vp-bars { display: grid; gap: 6px; margin-top: 8px; }
    .vp-frow { display: grid; gap: 2px; font-size: 11px; }
    .vp-fhead { display: flex; justify-content: space-between; gap: 6px; }
    .vp-fbar { height: 6px; border-radius: 99px; background: var(--surface2); overflow: hidden; }
    .vp-fbar > i { display: block; height: 100%; border-radius: 99px; }
    .vp-fbar > i.ok { background: var(--ok); } .vp-fbar > i.warn { background: var(--warn); } .vp-fbar > i.bad { background: var(--bad); }
    .fin-mini { display: grid; gap: 7px; grid-template-columns: repeat(auto-fit, minmax(105px, 1fr)); margin-top: 10px; }
    .fin-tile { background: var(--surface2); border-radius: 10px; padding: 7px 9px; }
    .fin-tile .k { font-size: 9.5px; font-weight: 700; text-transform: uppercase; color: var(--muted); }
    .fin-tile .v { font-size: 14px; font-weight: 800; margin-top: 1px; }
    .fin-tile .v.ok { color: var(--ok); } .fin-tile .v.bad { color: var(--bad); }
    .sch-seg { display: inline-flex; background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 2px; gap: 2px; overflow-x: auto; max-width: 100%; }
    .sch-seg button { border: 0; background: transparent; color: var(--muted); border-radius: 7px; padding: 5px 9px; font-size: 11px; font-weight: 700; white-space: nowrap; }
    .sch-seg button.on { background: var(--brand-soft); color: var(--brand); }
    .sch-tbl-card { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; overflow: hidden; box-shadow: var(--shadow); }
    .sch-row { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-bottom: 1px solid var(--border); flex-wrap: wrap; }
    .sch-row:last-child { border-bottom: 0; }
    .sch-doc-track { width: 92px; height: 5px; border-radius: 99px; background: var(--surface2); overflow: hidden; }
    .sch-doc-track > i { display: block; height: 100%; border-radius: 99px; background: var(--brand); }
    .sch-doc-track > i.ok { background: var(--ok); } .sch-doc-track > i.warn { background: var(--warn); }
    .sch-bars { display: inline-flex; gap: 3px; }
    .sch-bars button { border: 0; padding: 0; width: 14px; height: 4px; border-radius: 99px; background: var(--surface2); cursor: pointer; }
    .sch-bars button.done { background: var(--brand); opacity: .55; } .sch-bars button.now { background: var(--brand); }
    @media (max-width: 680px) { .hero { grid-template-columns: 1fr; } .ring { margin: 0 auto; } .split { grid-template-columns: 1fr; } .doc-shell { grid-template-columns: 1fr; } .doc-rail { display: flex; overflow-x: auto; gap: 4px; } .doc-rail-label, .doc-rail-sep { display: none; } .doc-nav { width: auto; flex: none; } }
  </style>
</head>
<body>
  <div id="app"></div>
  <script>${bundledJs}</script>
</body>
</html>
`;

fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, html, "utf-8");
console.log(`Built ${outPath} (${Buffer.byteLength(html, "utf-8")} bytes)`);
