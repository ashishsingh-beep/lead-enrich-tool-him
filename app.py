#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║  WILDNET EDGE v6 — 12-INDUSTRY INTELLIGENCE ENGINE          ║
║  Apollo · Claude AI · Expandi LinkedIn · Apollo Sequences    ║
║                                                              ║
║  pip3 install flask requests openpyxl                        ║
║  python3 app.py                                              ║
║  http://localhost:5001                                       ║
╚══════════════════════════════════════════════════════════════╝
"""
import json, time, threading
from datetime import datetime
from flask import Flask, request, jsonify, send_file, Response
from agents import AGENTS
from workers.search_worker import search_worker
from workers.research_worker import research_worker
from workers.enrich_worker import enrich_worker, build_master
from workers.automation_workers import apollo_sequence_worker, expandi_linkedin_worker
from utils.excel_export import build_excel
from utils.geo_data import geo_to_json

app = Flask(__name__)

# ═══ GLOBAL STATE ═══
DATA = {"companies": [], "intelligence": [], "contacts": [],
        "outreach": [], "master": [], "config": {}, "agent": "wm"}
JOBS = {}
HISTORY_FILE = "wildnet_history.json"


# ═══ HISTORY ═══
def load_history():
    try:
        with open(HISTORY_FILE) as f: return json.load(f)
    except Exception: return []

def save_history(agent, master, intelligence, outreach):
    history = load_history()
    entry = {
        "id":        int(time.time() * 1000),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "agent":     agent,
        "agentName": AGENTS[agent]["name"],
        "agentIcon": AGENTS[agent]["icon"],
        "contacts":  len(master),
        "hot":       len([r for r in master if r.get("Tier") == "Hot"]),
        "warm":      len([r for r in master if r.get("Tier") == "Warm"]),
        "cold":      len([r for r in master if r.get("Tier") == "Cold"]),
        "withEmail": len([r for r in master if r.get("Email")]),
        "master":    master, "intelligence": intelligence, "outreach": outreach,
    }
    history.insert(0, entry)
    history = history[:50]
    try:
        with open(HISTORY_FILE, "w") as f: json.dump(history, f)
    except Exception as e:
        print(f"History save error: {e}")


# ═══ SSE HELPERS ═══
def job_emit(job_id, event_type, **kwargs):
    if job_id not in JOBS:
        JOBS[job_id] = {"events": [], "done": False, "result": None}
    JOBS[job_id]["events"].append({"type": event_type, **kwargs})

def job_done(job_id, result=None):
    if job_id not in JOBS:
        JOBS[job_id] = {"events": [], "done": False, "result": None}
    JOBS[job_id]["result"] = result
    JOBS[job_id]["done"]   = True

def sse_stream(job_id):
    idx, timeout, start, last_ping = 0, 1200, time.time(), time.time()
    while time.time() - start < timeout:
        job = JOBS.get(job_id)
        if not job: break
        while idx < len(job["events"]):
            yield f"data: {json.dumps(job['events'][idx])}\n\n"
            idx += 1
            last_ping = time.time()
        if job["done"]:
            yield f"data: {json.dumps({'type':'done','result':job['result']})}\n\n"
            break
        if time.time() - last_ping > 15:
            yield ": keepalive\n\n"
            last_ping = time.time()
        time.sleep(0.15)


# ═══ ROUTES ═══
@app.route("/")
def index():
    return HTML_PAGE

@app.route("/api/agents")
def api_agents():
    return jsonify({k: {
        "name": v["name"], "subtitle": v["subtitle"],
        "icon": v["icon"], "color": v["color"],
        "industries": v["industries"], "roles": v.get("roles",""),
        "sizeMin": v["sizeMin"], "sizeMax": v["sizeMax"],
        "techSignals": v["techSignals"],
    } for k, v in AGENTS.items()})

@app.route("/api/geo")
def api_geo():
    return jsonify(geo_to_json())

@app.route("/api/search", methods=["POST"])
def api_search():
    cfg    = request.json or {}
    job_id = f"search_{int(time.time()*1000)}"
    JOBS[job_id] = {"events": [], "done": False, "result": None}

    def run():
        companies = search_worker(job_id, cfg, job_emit, job_done, DATA)
        if companies:
            DATA["config"] = cfg
            research_worker(job_id, companies, cfg, job_emit, job_done, DATA)

    threading.Thread(target=run, daemon=True).start()
    return jsonify({"jobId": job_id})

@app.route("/api/enrich", methods=["POST"])
def api_enrich():
    body           = request.json or {}
    selected_names = body.get("selected", [])
    cfg            = DATA.get("config", {})
    job_id         = f"enrich_{int(time.time()*1000)}"
    JOBS[job_id]   = {"events": [], "done": False, "result": None}

    def run():
        enrich_worker(job_id, selected_names, cfg, job_emit, job_done, DATA, save_history)

    threading.Thread(target=run, daemon=True).start()
    return jsonify({"jobId": job_id})

@app.route("/api/apollo-sequence", methods=["POST"])
def api_apollo_sequence():
    body         = request.json or {}
    cfg          = {**DATA.get("config", {}), **body}
    job_id       = f"apolloseq_{int(time.time()*1000)}"
    JOBS[job_id] = {"events": [], "done": False, "result": None}

    def run():
        apollo_sequence_worker(job_id, cfg, DATA, job_emit, job_done)

    threading.Thread(target=run, daemon=True).start()
    return jsonify({"jobId": job_id})

@app.route("/api/expandi", methods=["POST"])
def api_expandi():
    body         = request.json or {}
    cfg          = {**DATA.get("config", {}), **body}
    job_id       = f"expandi_{int(time.time()*1000)}"
    JOBS[job_id] = {"events": [], "done": False, "result": None}

    def run():
        expandi_linkedin_worker(job_id, cfg, DATA, job_emit, job_done)

    threading.Thread(target=run, daemon=True).start()
    return jsonify({"jobId": job_id})

@app.route("/api/stream/<job_id>")
def api_stream(job_id):
    return Response(sse_stream(job_id), mimetype="text/event-stream",
                    headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})

@app.route("/api/excel")
def api_excel():
    master = DATA.get("master", [])
    if not master: return jsonify({"error": "No data"}), 400
    agent_name = AGENTS.get(DATA.get("agent","wm"), {}).get("name","Wildnet Edge")
    buf = build_excel(master, agent_name)
    return send_file(buf, as_attachment=True,
                     download_name=f"wildnet_{DATA.get('agent','export')}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.route("/api/history")
def api_history():
    return jsonify(load_history())

@app.route("/api/history/<int:run_id>/excel")
def api_history_excel(run_id):
    history = load_history()
    entry   = next((h for h in history if h["id"] == run_id), None)
    if not entry: return jsonify({"error":"Not found"}), 404
    buf = build_excel(entry["master"], entry.get("agentName","Wildnet Edge"))
    return send_file(buf, as_attachment=True,
                     download_name=f"wildnet_{entry.get('agent','run')}_{run_id}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.route("/api/intelligence")
def api_intelligence():
    return jsonify(DATA.get("intelligence", []))

@app.route("/api/contacts")
def api_contacts():
    return jsonify(DATA.get("contacts", []))


# ═══ FRONTEND ═══
HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Wildnet Edge v6</title>
<style>
  :root{--bg:#0d1117;--s:#161b22;--s2:#21262d;--bd:#30363d;--t:#e6edf3;--tm:#8b949e;--td:#484f58;--tb:#f0f6fc;--grn:#3fb950;--blu:#58a6ff;--org:#f0883e;--red:#f85149;--ylw:#d29922;--pur:#a371f7;--mono:monospace}
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:var(--bg);color:var(--t);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;font-size:13px;min-height:100vh}
  a{color:var(--blu);text-decoration:none}
  input,select,textarea{background:var(--s2);border:1px solid var(--bd);color:var(--t);padding:7px 10px;border-radius:5px;font-size:12px;width:100%;outline:none}
  input:focus,select:focus,textarea:focus{border-color:var(--blu)}
  button{cursor:pointer;border:none;border-radius:5px;font-size:12px;font-weight:600;padding:8px 16px;transition:.15s}
  .btn-grn{background:var(--grn);color:#000}.btn-grn:hover{opacity:.85}
  .btn-blu{background:var(--blu);color:#000}.btn-blu:hover{opacity:.85}
  .btn-org{background:var(--org);color:#000}.btn-org:hover{opacity:.85}
  .btn-pur{background:var(--pur);color:#000}.btn-pur:hover{opacity:.85}
  .btn-ghost{background:transparent;border:1px solid var(--bd);color:var(--tm)}.btn-ghost:hover{border-color:var(--t);color:var(--t)}
  .btn-red{background:var(--red);color:#fff}.btn-red:hover{opacity:.85}
  .card{background:var(--s);border:1px solid var(--bd);border-radius:8px;padding:16px}
  .label{font-size:10px;color:var(--td);text-transform:uppercase;letter-spacing:.06em;font-weight:600;margin-bottom:5px}
  .tag{display:inline-block;padding:2px 8px;border-radius:12px;font-size:10px;font-weight:700}
  .tier-h{background:rgba(248,81,73,.15);color:#f85149}
  .tier-w{background:rgba(210,153,34,.15);color:#d29922}
  .tier-c{background:rgba(88,166,255,.12);color:#58a6ff}
  /* Layout */
  #shell{display:flex;height:100vh;overflow:hidden}
  #sidebar{width:260px;min-width:260px;background:var(--s);border-right:1px solid var(--bd);display:flex;flex-direction:column;overflow:hidden}
  #main{flex:1;overflow-y:auto;display:flex;flex-direction:column}
  /* Sidebar */
  #sideHead{padding:16px;border-bottom:1px solid var(--bd)}
  #sideHead h1{font-size:15px;font-weight:800;color:var(--tb);letter-spacing:-.3px}
  #sideHead p{font-size:10px;color:var(--td);margin-top:2px}
  #navItems{flex:1;overflow-y:auto;padding:8px}
  .navItem{display:flex;align-items:center;gap:10px;padding:9px 10px;border-radius:6px;cursor:pointer;margin-bottom:2px;transition:.1s}
  .navItem:hover{background:var(--s2)}
  .navItem.active{background:var(--s2);border:1px solid var(--bd)}
  .navItem .ni{font-size:18px;flex:0 0 auto}
  .navItem .nt{font-size:12px;font-weight:600;color:var(--tb)}
  .navItem .ns{font-size:10px;color:var(--td)}
  #navBottom{padding:12px;border-top:1px solid var(--bd)}
  /* Tabs */
  #tabBar{display:flex;border-bottom:1px solid var(--bd);background:var(--s);padding:0 20px}
  .tab{padding:12px 16px;font-size:12px;font-weight:600;color:var(--td);cursor:pointer;border-bottom:2px solid transparent;transition:.1s}
  .tab.active{color:var(--t);border-bottom-color:var(--blu)}
  .tab:hover:not(.active){color:var(--tm)}
  .tabPane{display:none;flex:1;padding:20px;overflow-y:auto}
  .tabPane.active{display:flex;flex-direction:column;gap:16px}
  /* Grid helpers */
  .g2{display:grid;grid-template-columns:1fr 1fr;gap:12px}
  .g3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}
  /* Agent cards */
  #agentGrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px}
  .agCard{background:var(--s);border:2px solid var(--bd);border-radius:8px;padding:14px;cursor:pointer;transition:.15s}
  .agCard:hover{border-color:var(--bd);background:var(--s2)}
  .agCard.active{border-color:var(--grn)}
  .agCard .agIcon{font-size:24px;margin-bottom:6px}
  .agCard .agName{font-size:12px;font-weight:700;color:var(--tb)}
  .agCard .agSub{font-size:10px;color:var(--td);margin-top:2px}
  /* Geo picker */
  #geoPanel{background:var(--s);border:1px solid var(--bd);border-radius:8px;padding:16px}
  #geoRegions{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}
  .regionBtn{padding:5px 12px;border-radius:20px;font-size:11px;font-weight:600;background:var(--s2);border:1px solid var(--bd);color:var(--tm);cursor:pointer;transition:.1s}
  .regionBtn.active{background:var(--blu);color:#000;border-color:var(--blu)}
  #countryList{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}
  .countryBtn{padding:4px 10px;border-radius:16px;font-size:11px;background:var(--s2);border:1px solid var(--bd);color:var(--tm);cursor:pointer;transition:.1s}
  .countryBtn.active{background:var(--s2);border-color:var(--org);color:var(--org)}
  #cityGrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:6px;max-height:200px;overflow-y:auto}
  .cityCheck{display:flex;align-items:center;gap:7px;padding:5px 8px;border-radius:5px;cursor:pointer;transition:.1s}
  .cityCheck:hover{background:var(--s2)}
  .cityCheck input[type=checkbox]{width:14px;height:14px;accent-color:var(--grn);cursor:pointer}
  .cityCheck span{font-size:11px;color:var(--tm)}
  #selectedCities{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px;min-height:24px}
  .cityTag{display:flex;align-items:center;gap:4px;background:rgba(63,185,80,.1);border:1px solid rgba(63,185,80,.3);padding:3px 8px;border-radius:12px;font-size:10px;color:var(--grn)}
  .cityTag button{background:none;border:none;color:var(--grn);cursor:pointer;font-size:12px;padding:0;line-height:1}
  /* Log */
  #logBox{background:var(--bg);border:1px solid var(--bd);border-radius:6px;padding:12px;height:220px;overflow-y:auto;font-family:var(--mono);font-size:11px;line-height:1.6}
  /* Progress */
  #progressWrap{background:var(--s2);border-radius:4px;height:6px;overflow:hidden;margin:8px 0}
  #runBar{height:100%;background:var(--grn);width:0;transition:.3s}
  /* Results */
  .sv{font-size:22px;font-weight:800}
  .sl{font-size:9px;color:var(--td);text-transform:uppercase;letter-spacing:.06em}
  #resStats{display:flex;gap:10px;flex-wrap:wrap}
  .twrap{overflow-x:auto}
  table{width:100%;border-collapse:collapse}
  th,td{padding:8px 10px;text-align:left;border-bottom:1px solid var(--bd);font-size:12px}
  th{font-size:10px;text-transform:uppercase;letter-spacing:.06em;color:var(--td);font-weight:600;background:var(--s)}
  tr:hover td{background:var(--s2)}
  #resArea{display:flex;gap:16px;flex:1}
  #resTableWrap{flex:1;overflow:auto}
  #resDetail{display:none;width:400px;min-width:400px;overflow-y:auto;max-height:70vh}
  .msg-block{background:var(--bg);border:1px solid var(--bd);border-radius:6px;padding:12px;margin-bottom:10px;position:relative}
  .copy-btn{position:absolute;top:8px;right:8px;background:var(--s2);border:1px solid var(--bd);color:var(--tm);font-size:10px;padding:3px 8px;border-radius:4px;cursor:pointer}
  /* Intel cards */
  #intelGrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}
  .intelCard{background:var(--s);border:1px solid var(--bd);border-radius:8px;padding:14px;cursor:pointer;transition:.15s}
  .intelCard:hover{border-color:var(--tm)}
  .intelCard.selected{border-color:var(--grn);background:rgba(63,185,80,.04)}
  .intelCard .icHead{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:8px}
  .intelCard .icName{font-size:13px;font-weight:700;color:var(--tb)}
  .intelCard .icSeg{font-size:10px;color:var(--td);margin-top:2px}
  .score-bar{height:4px;border-radius:2px;background:var(--s2);margin:8px 0}
  .score-fill{height:100%;border-radius:2px}
  /* Automation panel */
  .auto-section{background:var(--s);border:1px solid var(--bd);border-radius:8px;padding:16px}
  .auto-section h3{font-size:13px;font-weight:700;color:var(--tb);margin-bottom:12px;display:flex;align-items:center;gap:8px}
  /* History */
  .histRun{background:var(--s);border:1px solid var(--bd);border-radius:8px;padding:14px;display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:10px}
  /* Funding checkboxes */
  .checkGrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:4px}
  .checkRow{display:flex;align-items:center;gap:6px;padding:4px;font-size:11px;color:var(--tm);cursor:pointer}
  .checkRow input{width:13px;height:13px;accent-color:var(--blu)}
</style>
</head>
<body>
<div id="shell">

<!-- ═══ SIDEBAR ═══ -->
<div id="sidebar">
  <div id="sideHead">
    <h1>⚡ Wildnet Edge</h1>
    <p>v6 · 12 Industries · AI + LinkedIn</p>
  </div>
  <div id="navItems">
    <div class="navItem active" onclick="showTab('configure')"><span class="ni">🎯</span><div><div class="nt">Configure</div><div class="ns">Agent + filters</div></div></div>
    <div class="navItem" onclick="showTab('intelligence')"><span class="ni">🧠</span><div><div class="nt">Intelligence</div><div class="ns">Company research</div></div></div>
    <div class="navItem" onclick="showTab('results')"><span class="ni">📊</span><div><div class="nt">Results</div><div class="ns">Contacts + outreach</div></div></div>
    <div class="navItem" onclick="showTab('automate')"><span class="ni">🚀</span><div><div class="nt">Automate</div><div class="ns">Apollo · Expandi</div></div></div>
    <div class="navItem" onclick="showTab('history')"><span class="ni">🕓</span><div><div class="nt">History</div><div class="ns">Past runs</div></div></div>
  </div>
  <div id="navBottom">
    <div style="font-size:10px;color:var(--td);margin-bottom:6px">Status</div>
    <div id="statusDot" style="display:flex;align-items:center;gap:6px;font-size:11px;color:var(--tm)">
      <span style="width:8px;height:8px;border-radius:50%;background:var(--td);display:inline-block" id="dotEl"></span>
      <span id="statusTxt">Ready</span>
    </div>
  </div>
</div>

<!-- ═══ MAIN ═══ -->
<div id="main">
<div id="tabBar">
  <div class="tab active" id="tab-configure" onclick="showTab('configure')">Configure</div>
  <div class="tab" id="tab-intelligence" onclick="showTab('intelligence')">Intelligence</div>
  <div class="tab" id="tab-results" onclick="showTab('results')">Results</div>
  <div class="tab" id="tab-automate" onclick="showTab('automate')">Automate</div>
  <div class="tab" id="tab-history" onclick="showTab('history')">History</div>
</div>

<!-- ═══ CONFIGURE TAB ═══ -->
<div class="tabPane active" id="pane-configure">

  <!-- Operational Mode -->
  <div class="card" style="border-color:var(--pur);background:rgba(163,113,247,0.05);margin-bottom:16px">
    <div class="label" style="color:var(--pur);margin-bottom:8px">🚀 Operational Mode</div>
    <select id="operationalMode" onchange="updateModeUI()" style="border-color:rgba(163,113,247,0.3);font-weight:600">
      <option value="leads">Only get Leads (Manual Flow)</option>
      <option value="all">All at once - Linkedin Messaging</option>
    </select>
    <div id="automatedFields" class="g2" style="display:none;margin-top:12px">
      <div><div class="label">LinkedIn Profile URL</div><input id="autoLinkedinUrl" placeholder="https://linkedin.com/in/..."></div>
      <div><div class="label">Campaign Name</div><input id="autoCampaignName" value="Wildnet Edge Campaign"></div>
    </div>
    <p id="modeDesc" style="font-size:10px;color:var(--td);margin-top:8px;line-height:1.4">
      <b>Manual Flow:</b> Search companies, then manually select and enrich in the Intelligence tab.
    </p>
  </div>

  <!-- Agent Selector -->
  <div>
    <div class="label">Select Industry Agent</div>
    <div id="agentGrid"></div>
  </div>

  <!-- API Keys -->
  <div class="card">
    <div class="label" style="margin-bottom:10px">API Keys</div>
    <div class="g2">
      <div><div class="label">Apollo API Key</div><input id="apolloKey" type="password" placeholder="Apollo API key"></div>
      <div><div class="label">Anthropic API Key</div><input id="claudeKey" type="password" placeholder="sk-ant-..."></div>
    </div>
  </div>

  <!-- Geography -->
  <div id="geoPanel">
    <div class="label" style="margin-bottom:10px">📍 Geography</div>
    <div class="label">Region</div>
    <div id="geoRegions"></div>
    <div class="label" style="margin-top:10px">Country</div>
    <div id="countryList"></div>
    <div class="label" style="margin-top:10px">Cities (multi-select)</div>
    <div id="cityGrid"></div>
    <div id="selectedCities" style="margin-top:8px"></div>
  </div>

  <!-- Search Params -->
  <div class="card">
    <div class="label" style="margin-bottom:10px">Search Parameters</div>
    <div class="g2" style="margin-bottom:12px">
      <div><div class="label">Industries (comma-separated)</div><textarea id="industries" rows="2" placeholder="e.g. fintech, wealth management, RIA"></textarea></div>
      <div><div class="label">Roles (comma-separated)</div><textarea id="roles" rows="2" placeholder="e.g. CTO, VP Engineering, CISO"></textarea></div>
    </div>
    <div class="g3" style="margin-bottom:12px">
      <div><div class="label">Min Employees</div><input id="sizeMin" type="number" value="100"></div>
      <div><div class="label">Max Employees</div><input id="sizeMax" type="number" value="5000"></div>
      <div><div class="label">Max Companies</div><input id="maxCo" type="number" value="10" min="1" max="50"></div>
    </div>
  </div>

  <!-- Advanced Filters -->
  <div class="card">
    <div class="label" style="margin-bottom:10px">🔬 Advanced Apollo Filters</div>
    <div class="g2" style="margin-bottom:12px">
      <div><div class="label">Exclude Keywords</div><input id="excludeKeywords" placeholder="e.g. staffing, recruiting, outsourcing"></div>
      <div><div class="label">Person Keywords</div><input id="personKeywords" placeholder="e.g. digital transformation, AI strategy"></div>
    </div>
    <div style="margin-bottom:12px">
      <div class="label">Tech Stack UIDs (Apollo tech filter)</div>
      <input id="techUids" placeholder="e.g. salesforce, hubspot, snowflake (Apollo technology slugs)">
    </div>
    <div class="g2" style="margin-bottom:12px">
      <div>
        <div class="label">Revenue Range</div>
        <select id="revenueRange">
          <option value="">Any revenue</option>
          <option value="1_1000000">Under $1M</option>
          <option value="1000000_10000000">$1M – $10M</option>
          <option value="10000000_50000000">$10M – $50M</option>
          <option value="50000000_200000000">$50M – $200M</option>
          <option value="200000000_1000000000">$200M – $1B</option>
          <option value="1000000000_max">$1B+</option>
        </select>
      </div>
      <div>
        <div class="label">Funding Stages</div>
        <div class="checkGrid" id="fundingStages">
          <label class="checkRow"><input type="checkbox" value="seed"> Seed</label>
          <label class="checkRow"><input type="checkbox" value="series_a"> Series A</label>
          <label class="checkRow"><input type="checkbox" value="series_b"> Series B</label>
          <label class="checkRow"><input type="checkbox" value="series_c"> Series C</label>
          <label class="checkRow"><input type="checkbox" value="series_d_plus"> Series D+</label>
          <label class="checkRow"><input type="checkbox" value="private_equity"> Private Equity</label>
          <label class="checkRow"><input type="checkbox" value="public"> Public</label>
          <label class="checkRow"><input type="checkbox" value="bootstrapped"> Bootstrapped</label>
        </div>
      </div>
    </div>
  </div>

  <!-- Run -->
  <div style="display:flex;gap:10px;align-items:center">
    <button id="runBtn" class="btn-grn" style="padding:12px 28px;font-size:13px" onclick="handleRun()">🔍 Search + Research</button>
    <div id="runStatus" style="color:var(--tm);font-size:12px"></div>
  </div>

  <!-- Log -->
  <div>
    <div class="label">Live Log</div>
    <div id="progressWrap"><div id="runBar"></div></div>
    <div style="display:flex;justify-content:space-between;font-size:10px;color:var(--td);margin-bottom:5px">
      <span id="runPct">0%</span><span id="runEta"></span>
    </div>
    <div id="logBox"><span style="color:var(--td)">Waiting to start...</span></div>
  </div>

</div>

<!-- ═══ INTELLIGENCE TAB ═══ -->
<div class="tabPane" id="pane-intelligence">
  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
    <div>
      <div style="font-size:15px;font-weight:700;color:var(--tb)">Company Intelligence</div>
      <div style="font-size:11px;color:var(--td);margin-top:2px">Click cards to select for enrichment</div>
    </div>
    <div style="display:flex;gap:8px">
      <button class="btn-ghost" onclick="selectAllIntel()">Select All</button>
      <button class="btn-ghost" onclick="selectHotWarm()">Hot + Warm Only</button>
      <button class="btn-grn" onclick="startEnrich()">Enrich Selected →</button>
    </div>
  </div>
  <div id="intelStats" style="display:flex;gap:10px;flex-wrap:wrap"></div>
  <div id="intelGrid"></div>
</div>

<!-- ═══ RESULTS TAB ═══ -->
<div class="tabPane" id="pane-results">
  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
    <div style="font-size:15px;font-weight:700;color:var(--tb)">Enriched Contacts + Outreach</div>
    <div style="display:flex;gap:8px">
      <button class="btn-ghost" onclick="filterResults('all')">All</button>
      <button class="btn-ghost" onclick="filterResults('Hot')">🔥 Hot</button>
      <button class="btn-ghost" onclick="filterResults('Warm')">🟡 Warm</button>
      <a href="/api/excel"><button class="btn-grn">⬇ Export Excel</button></a>
    </div>
  </div>
  <div id="resStats" style="display:flex;gap:10px;flex-wrap:wrap"></div>
  <div id="resArea">
    <div id="resTableWrap"></div>
    <div id="resDetail"></div>
  </div>
</div>

<!-- ═══ AUTOMATE TAB ═══ -->
<div class="tabPane" id="pane-automate">

  <div style="font-size:15px;font-weight:700;color:var(--tb);margin-bottom:4px">Automation</div>
  <div style="font-size:11px;color:var(--td);margin-bottom:4px">Push enriched contacts into Apollo email sequences and Expandi LinkedIn campaigns automatically.</div>

  <!-- Apollo Sequences -->
  <div class="auto-section">
    <h3>📨 Apollo Email Sequences</h3>
    <p style="font-size:11px;color:var(--td);margin-bottom:12px">Creates a new Apollo sequence and adds all enriched contacts with email. Requires Apollo Growth plan or higher.</p>
    <div class="g2" style="margin-bottom:12px">
      <div><div class="label">Sequence Name</div><input id="apolloSeqName" value="Wildnet Edge Outreach" placeholder="Sequence name in Apollo"></div>
      <div><div class="label">Apollo API Key (auto-filled from config)</div><input id="apolloKeyAuto" type="password" placeholder="Auto-filled from Configure tab"></div>
    </div>
    <div style="display:flex;gap:10px;align-items:center">
      <button class="btn-blu" onclick="startApolloSequence()">📨 Push to Apollo Sequences</button>
      <span id="apolloSeqStatus" style="font-size:11px;color:var(--td)"></span>
    </div>
  </div>

  <!-- Expandi LinkedIn -->
  <div class="auto-section">
    <h3>🔗 Expandi LinkedIn Automation</h3>
    <p style="font-size:11px;color:var(--td);margin-bottom:4px">Pushes Hot + Warm contacts with LinkedIn URLs into an Expandi campaign. Sends connection requests + personalized message sequences safely within LinkedIn limits.</p>
    <p style="font-size:10px;color:var(--td);margin-bottom:12px">Setup: <a href="https://expandi.io" target="_blank">expandi.io</a> → Connect LinkedIn → Settings → API → copy key below.</p>
    <div class="g2" style="margin-bottom:12px">
      <div><div class="label">Expandi API Key</div><input id="expandiKey" type="password" placeholder="Expandi API key from dashboard"></div>
      <div><div class="label">Campaign Name</div><input id="expandiCampaign" value="Wildnet Edge LinkedIn" placeholder="Campaign name"></div>
    </div>
    <div class="g2" style="margin-bottom:12px">
      <div>
        <div class="label">Campaign Type</div>
        <select id="expandiType">
          <option value="connector">Connector (Connect request + follow-ups)</option>
          <option value="message">Message (Direct message — 1st connections only)</option>
          <option value="inmail">InMail (LinkedIn Premium required)</option>
        </select>
      </div>
      <div><div class="label">Expandi Campaign ID (optional — leave blank to auto-create)</div><input id="expandiCampaignId" placeholder="e.g. camp_abc123"></div>
    </div>
    <div style="background:rgba(88,166,255,.08);border:1px solid rgba(88,166,255,.2);border-radius:6px;padding:12px;margin-bottom:12px;font-size:11px;color:var(--blu)">
      ℹ Expandi automatically respects LinkedIn daily limits (25–50 connection requests/day, 100–150 messages/day). Hot contacts get priority sequencing.
    </div>
    <div style="display:flex;gap:10px;align-items:center">
      <button class="btn-pur" onclick="startExpandi()">🔗 Launch LinkedIn Campaign</button>
      <span id="expandiStatus" style="font-size:11px;color:var(--td)"></span>
    </div>
  </div>

  <!-- Automation log -->
  <div>
    <div class="label">Automation Log</div>
    <div id="autoLogBox" style="background:var(--bg);border:1px solid var(--bd);border-radius:6px;padding:12px;height:180px;overflow-y:auto;font-family:var(--mono);font-size:11px;line-height:1.6">
      <span style="color:var(--td)">Run Search + Enrich first, then push to Apollo/Expandi...</span>
    </div>
  </div>

</div>

<!-- ═══ HISTORY TAB ═══ -->
<div class="tabPane" id="pane-history">
  <div style="display:flex;justify-content:space-between;align-items:center">
    <div style="font-size:15px;font-weight:700;color:var(--tb)">Run History</div>
    <button class="btn-ghost" onclick="loadHistory()">↺ Refresh</button>
  </div>
  <div id="historyList"></div>
</div>

</div><!-- /main -->
</div><!-- /shell -->

<script>
// ═══ STATE ═══
let selectedAgent = 'wm';
let agentsData    = {};
let geoData       = {};
let selectedCities = [];
let intelligence  = [];
let selectedIntel = new Set();
let master        = [];
let currentFilter = 'all';
let activeJobId   = null;

// ═══ INIT ═══
async function init() {
  const [aRes, gRes] = await Promise.all([fetch('/api/agents'), fetch('/api/geo')]);
  agentsData = await aRes.json();
  geoData    = await gRes.json();
  buildAgentGrid();
  buildGeo();
  loadHistory();
}

// ═══ AGENT GRID ═══
function buildAgentGrid() {
  const grid = document.getElementById('agentGrid');
  grid.innerHTML = Object.entries(agentsData).map(([k,v]) =>
    `<div class="agCard ${k===selectedAgent?'active':''}" id="ag_${k}" onclick="selectAgent('${k}')">
      <div class="agIcon">${v.icon}</div>
      <div class="agName">${v.name}</div>
      <div class="agSub">${v.subtitle}</div>
    </div>`
  ).join('');
  populateAgentFields(selectedAgent);
}

function selectAgent(key) {
  selectedAgent = key;
  document.querySelectorAll('.agCard').forEach(c => c.classList.remove('active'));
  document.getElementById('ag_'+key)?.classList.add('active');
  populateAgentFields(key);
}

function populateAgentFields(key) {
  const a = agentsData[key];
  if (!a) return;
  document.getElementById('industries').value = a.industries || '';
  document.getElementById('roles').value      = a.roles      || '';
  document.getElementById('sizeMin').value    = a.sizeMin    || 100;
  document.getElementById('sizeMax').value    = a.sizeMax    || 5000;
}

// ═══ GEO PICKER ═══
let activeRegion  = null;
let activeCountry = null;

function buildGeo() {
  const regions = Object.keys(geoData);
  document.getElementById('geoRegions').innerHTML = regions.map(r =>
    `<div class="regionBtn" id="reg_${r.replace(/\s/g,'_')}" onclick="selectRegion('${r}')">${r}</div>`
  ).join('');
}

function selectRegion(region) {
  activeRegion  = region;
  activeCountry = null;
  document.querySelectorAll('.regionBtn').forEach(b => b.classList.remove('active'));
  document.getElementById('reg_'+region.replace(/\s/g,'_'))?.classList.add('active');
  const countries = Object.keys(geoData[region] || {});
  document.getElementById('countryList').innerHTML = countries.map(c =>
    `<div class="countryBtn" id="cty_${c.replace(/\s/g,'_')}" onclick="selectCountry('${region}','${c}')">${c}</div>`
  ).join('');
  document.getElementById('cityGrid').innerHTML = '';
}

function selectCountry(region, country) {
  activeCountry = country;
  document.querySelectorAll('.countryBtn').forEach(b => b.classList.remove('active'));
  document.getElementById('cty_'+country.replace(/\s/g,'_'))?.classList.add('active');
  const cities = geoData[region][country] || [];
  document.getElementById('cityGrid').innerHTML = cities.map(city => {
    const checked = selectedCities.includes(city) ? 'checked' : '';
    const label   = city.split(',')[0];
    return `<label class="cityCheck"><input type="checkbox" value="${city}" ${checked} onchange="toggleCity('${city}')"><span>${label}</span></label>`;
  }).join('');
}

function toggleCity(city) {
  if (selectedCities.includes(city)) {
    selectedCities = selectedCities.filter(c => c !== city);
  } else {
    selectedCities.push(city);
  }
  renderSelectedCities();
}

function renderSelectedCities() {
  document.getElementById('selectedCities').innerHTML = selectedCities.map(c =>
    `<div class="cityTag">${c.split(',')[0]} <button onclick="removeCity('${c}')">×</button></div>`
  ).join('');
}

function removeCity(city) {
  selectedCities = selectedCities.filter(c => c !== city);
  renderSelectedCities();
  // Uncheck checkbox if visible
  document.querySelectorAll('#cityGrid input[type=checkbox]').forEach(cb => {
    if (cb.value === city) cb.checked = false;
  });
}

// ═══ MODE HANDLING ═══
function updateModeUI() {
  const mode = document.getElementById('operationalMode').value;
  const btn  = document.getElementById('runBtn');
  const desc = document.getElementById('modeDesc');
  const autoFields = document.getElementById('automatedFields');
  if (mode === 'all') {
    btn.textContent = '🚀 Start Automated Pipeline';
    btn.className   = 'btn-pur';
    desc.innerHTML  = '<b>Fully Automated:</b> Searches, researches, enriches Hot/Warm leads, and lands on results automatically.';
    autoFields.style.display = 'grid';
  } else {
    btn.textContent = '🔍 Search + Research';
    btn.className   = 'btn-grn';
    desc.innerHTML  = '<b>Manual Flow:</b> Search companies, then manually select and enrich in the Intelligence tab.';
    autoFields.style.display = 'none';
  }
}

function handleRun() {
  const mode = document.getElementById('operationalMode').value;
  if (mode === 'all') {
    addLog('Starting Automated Pipeline (All at once)...', 'warn');
    startSearch();
  } else {
    startSearch();
  }
}

// ═══ SEARCH + RESEARCH ═══
async function startSearch() {
  const apolloKey = document.getElementById('apolloKey').value.trim();
  const claudeKey = document.getElementById('claudeKey').value.trim();
  if (!apolloKey || !claudeKey) { alert('Both Apollo and Anthropic API keys are required.'); return; }

  const fundingStages = [...document.querySelectorAll('#fundingStages input:checked')].map(i => i.value);
  const locations     = selectedCities.length ? selectedCities : ['United States'];

  const cfg = {
    agent:           selectedAgent,
    apolloKey,
    claudeKey,
    industries:      document.getElementById('industries').value,
    roles:           document.getElementById('roles').value,
    sizeMin:         parseInt(document.getElementById('sizeMin').value) || 100,
    sizeMax:         parseInt(document.getElementById('sizeMax').value) || 5000,
    maxCompanies:    parseInt(document.getElementById('maxCo').value)   || 10,
    locations,
    excludeKeywords: document.getElementById('excludeKeywords').value.trim(),
    personKeywords:  document.getElementById('personKeywords').value.trim(),
    techUids:        document.getElementById('techUids').value.trim(),
    revenueRange:    document.getElementById('revenueRange').value,
    fundingStages,
    autoLinkedinUrl:  document.getElementById('autoLinkedinUrl').value.trim(),
    autoCampaignName: document.getElementById('autoCampaignName').value.trim(),
    operationalMode:  document.getElementById('operationalMode').value
  };

  clearLog();
  setProgress(5);
  setStatus('running', 'Searching Apollo...');

  try {
    const res  = await fetch('/api/search', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(cfg)});
    const data = await res.json();
    activeJobId = data.jobId;
    streamJob(data.jobId, 'search');
  } catch(e) {
    addLog('Request failed: '+e.message, 'err');
    setStatus('idle', 'Error');
  }
}

// ═══ ENRICH ═══
async function startEnrich() {
  if (selectedIntel.size === 0) { alert('Select at least one company to enrich.'); return; }
  const selected = [...selectedIntel];

  clearLog();
  setProgress(5);
  setStatus('running', 'Enriching contacts...');
  showTab('configure');

  try {
    const res  = await fetch('/api/enrich', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({selected})});
    const data = await res.json();
    streamJob(data.jobId, 'enrich');
  } catch(e) {
    addLog('Enrich failed: '+e.message, 'err');
  }
}

// ═══ APOLLO SEQUENCE ═══
async function startApolloSequence() {
  const apolloKey = document.getElementById('apolloKey').value || document.getElementById('apolloKeyAuto').value;
  const seqName   = document.getElementById('apolloSeqName').value.trim();
  if (!apolloKey) { alert('Apollo API key required.'); return; }
  document.getElementById('apolloSeqStatus').textContent = 'Pushing...';
  document.getElementById('autoLogBox').innerHTML = '';

  try {
    const res  = await fetch('/api/apollo-sequence', {method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({apolloKey, apolloSequenceName: seqName})});
    const data = await res.json();
    streamJobToLog(data.jobId, 'autoLogBox', 'apolloSeqStatus');
  } catch(e) {
    document.getElementById('apolloSeqStatus').textContent = 'Error: '+e.message;
  }
}

// ═══ EXPANDI ═══
async function startExpandi() {
  const expandiKey        = document.getElementById('expandiKey').value.trim();
  const expandiCampaign   = document.getElementById('expandiCampaign').value.trim();
  const expandiType       = document.getElementById('expandiType').value;
  const expandiCampaignId = document.getElementById('expandiCampaignId').value.trim();
  if (!expandiKey) { alert('Expandi API key required.'); return; }

  document.getElementById('expandiStatus').textContent = 'Launching...';
  document.getElementById('autoLogBox').innerHTML = '';

  try {
    const res  = await fetch('/api/expandi', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({expandiKey, expandiCampaignName: expandiCampaign,
        expandiCampaignType: expandiType, expandiCampaignId})});
    const data = await res.json();
    streamJobToLog(data.jobId, 'autoLogBox', 'expandiStatus');
  } catch(e) {
    document.getElementById('expandiStatus').textContent = 'Error: '+e.message;
  }
}

// ═══ SSE STREAM ═══
function streamJob(jobId, phase) {
  const src = new EventSource('/api/stream/'+jobId);
  src.onmessage = e => {
    const msg = JSON.parse(e.data);
    if (msg.type === 'log') {
      addLog(msg.msg, msg.level);
      advanceProgress(phase);
    }
    if (msg.type === 'done') {
      src.close();
      setStatus('idle', 'Done');
      setProgress(100);
      if (phase === 'search' && msg.result?.intelligence) {
        intelligence    = msg.result.intelligence;
        selectedIntel   = new Set();
        buildIntelGrid();
        
        const mode = document.getElementById('operationalMode').value;
        if (mode === 'all') {
          addLog('Automated Mode: Selecting Hot & Warm leads...', 'ok');
          intelligence.forEach((co, i) => {
            if (co.tier === 'Hot' || co.tier === 'Warm') {
              selectedIntel.add(co.companyName);
            }
          });
          if (selectedIntel.size > 0) {
            addLog(`Found ${selectedIntel.size} leads to enrich. Starting Enrichment...`, 'ok');
            startEnrich();
          } else {
            addLog('No Hot or Warm leads found. Pipeline stopping.', 'warn');
            showTab('intelligence');
          }
        } else {
          showTab('intelligence');
        }
      }
      if (phase === 'enrich' && msg.result?.master) {
        master = msg.result.master;
        buildResults();
        showTab('results');
        if (document.getElementById('operationalMode').value === 'all') {
          addLog('Automated Pipeline Complete!', 'ok');
        }
      }
    }
  };
  src.onerror = () => { src.close(); setStatus('idle','Stream error'); };
}

function streamJobToLog(jobId, logBoxId, statusId) {
  const src = new EventSource('/api/stream/'+jobId);
  src.onmessage = e => {
    const msg = JSON.parse(e.data);
    if (msg.type === 'log') addAutoLog(logBoxId, msg.msg, msg.level);
    if (msg.type === 'done') {
      src.close();
      const statusEl = document.getElementById(statusId);
      if (statusEl) statusEl.textContent = '✅ Done';
    }
  };
  src.onerror = () => { src.close(); };
}

let progressVal = 0;
function advanceProgress(phase) {
  const max = phase === 'search' ? 80 : 95;
  if (progressVal < max) { progressVal = Math.min(progressVal + 3, max); setProgress(progressVal); }
}
function setProgress(pct) {
  progressVal = pct;
  document.getElementById('runBar').style.width  = pct+'%';
  document.getElementById('runPct').textContent  = pct+'%';
}

// ═══ INTEL GRID ═══
function buildIntelGrid() {
  const hot  = intelligence.filter(c => c.tier==='Hot').length;
  const warm = intelligence.filter(c => c.tier==='Warm').length;
  const cold = intelligence.length - hot - warm;
  document.getElementById('intelStats').innerHTML = [
    {l:'Total', v:intelligence.length, c:'var(--tb)'},
    {l:'Hot 🔥', v:hot,  c:'#f85149'},
    {l:'Warm 🟡', v:warm, c:'#d29922'},
    {l:'Cold 🔵', v:cold, c:'#58a6ff'},
  ].map(s => `<div class="card" style="min-width:80px;text-align:center"><div class="sv" style="color:${s.c}">${s.v}</div><div class="sl">${s.l}</div></div>`).join('');

  document.getElementById('intelGrid').innerHTML = intelligence.map((co,i) => {
    const scoreColor = co.tier==='Hot'?'#f85149':co.tier==='Warm'?'#d29922':'#58a6ff';
    return `<div class="intelCard" id="ic_${i}" onclick="toggleIntel('${co.companyName}',${i})">
      <div class="icHead">
        <div><div class="icName">${co.companyName}</div><div class="icSeg">${co.industrySegment||''}</div></div>
        <span class="tag tier-${co.tier==='Hot'?'h':co.tier==='Warm'?'w':'c'}">${co.tier}</span>
      </div>
      <div class="score-bar"><div class="score-fill" style="width:${co.companyScore||0}%;background:${scoreColor}"></div></div>
      <div style="font-size:10px;color:var(--td);margin-bottom:8px">Score: ${co.companyScore||0}/100</div>
      ${co.buyingTriggers ? `<div style="font-size:10px;color:var(--ylw);margin-bottom:4px">⚡ ${co.buyingTriggers.substring(0,80)}...</div>` : ''}
      ${co.recentNews     ? `<div style="font-size:10px;color:var(--td)">📰 ${co.recentNews.substring(0,80)}...</div>` : ''}
    </div>`;
  }).join('');
}

function toggleIntel(name, idx) {
  if (selectedIntel.has(name)) {
    selectedIntel.delete(name);
    document.getElementById('ic_'+idx)?.classList.remove('selected');
  } else {
    selectedIntel.add(name);
    document.getElementById('ic_'+idx)?.classList.add('selected');
  }
}
function selectAllIntel() {
  intelligence.forEach((co,i) => { selectedIntel.add(co.companyName); document.getElementById('ic_'+i)?.classList.add('selected'); });
}
function selectHotWarm() {
  intelligence.forEach((co,i) => {
    if (co.tier==='Hot'||co.tier==='Warm') { selectedIntel.add(co.companyName); document.getElementById('ic_'+i)?.classList.add('selected'); }
  });
}

// ═══ RESULTS ═══
function buildResults() {
  const rows = currentFilter==='all' ? master : master.filter(r => r.Tier===currentFilter);
  const we   = master.filter(r => r.Email).length;
  document.getElementById('resStats').innerHTML = [
    {l:'Contacts',  v:master.length, c:'var(--tb)'},
    {l:'With Email',v:we,            c:'var(--grn)'},
    {l:'Hot 🔥',    v:master.filter(r=>r.Tier==='Hot').length,  c:'#f85149'},
    {l:'Warm 🟡',   v:master.filter(r=>r.Tier==='Warm').length, c:'#d29922'},
  ].map(s=>`<div class="card" style="min-width:90px;text-align:center"><div class="sv" style="color:${s.c}">${s.v}</div><div class="sl">${s.l}</div></div>`).join('');

  let h = `<div class="twrap"><table><thead><tr><th>Name</th><th>Email</th><th>Title</th><th>Company</th><th>Tier</th><th>Score</th></tr></thead><tbody>`;
  rows.forEach((r,i) => {
    h += `<tr onclick="showDetail(${master.indexOf(r)})" style="cursor:pointer">
      <td style="color:var(--tb);font-weight:600;white-space:nowrap">${r.Name}</td>
      <td style="color:var(--tm);font-size:11px">${r.Email||'—'}</td>
      <td style="font-size:11px;max-width:140px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${r.Title}</td>
      <td style="white-space:nowrap">${r.Company}</td>
      <td><span class="tag tier-${tc(r.Tier)}">${r.Tier}</span></td>
      <td style="font-family:var(--mono);font-weight:700;color:${tcol(r.Tier)}">${r.Score}</td>
    </tr>`;
  });
  h += '</tbody></table></div>';
  document.getElementById('resTableWrap').innerHTML = h;
  document.getElementById('resDetail').style.display = 'none';
  document.getElementById('resTableWrap').style.flex  = '1';
}

function filterResults(f) { currentFilter=f; buildResults(); }

function showDetail(i) {
  const r  = master[i];
  const dp = document.getElementById('resDetail');
  dp.style.display = 'block';
  document.getElementById('resTableWrap').style.flex = '0 0 50%';

  const field = (label, val, color='var(--t)') => val
    ? `<div style="margin-bottom:10px"><div style="font-size:9px;color:var(--td);text-transform:uppercase;letter-spacing:.06em;font-weight:600;margin-bottom:3px">${label}</div><div style="font-size:12px;color:${color};line-height:1.5">${val}</div></div>` : '';

  const msgBlock = (label, subj, body, color='#f0883e') => body
    ? `<div class="msg-block"><button class="copy-btn" onclick="copyText(this,'${escJs(body)}')">Copy</button>
       <div style="font-size:9px;color:${color};text-transform:uppercase;font-weight:700;margin-bottom:5px">${label}</div>
       ${subj ? `<div style="font-size:12px;font-weight:600;color:var(--tb);margin-bottom:4px">Sub: ${subj}</div>` : ''}
       <div style="font-size:12px;color:var(--t);line-height:1.6;white-space:pre-wrap">${body}</div></div>` : '';

  dp.innerHTML = `<div style="background:var(--s);border:1px solid var(--bd);border-radius:6px;padding:16px">
    <div style="display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:12px">
      <div>
        <h3 style="font-size:15px;font-weight:700;color:var(--tb)">${r.Name}</h3>
        <div style="color:var(--tm);font-size:12px">${r.Title} · ${r.Company}</div>
        ${r.Email ? `<div style="color:var(--grn);font-size:12px;margin-top:2px">${r.Email}</div>` : ''}
        ${r.LinkedIn ? `<a href="${r.LinkedIn}" target="_blank" style="color:var(--blu);font-size:11px">LinkedIn →</a>` : ''}
      </div>
      <div style="text-align:right">
        <span class="tag tier-${tc(r.Tier)}">${r.Tier}</span>
        <div style="font-family:var(--mono);font-size:20px;font-weight:700;color:${tcol(r.Tier)};margin-top:3px">${r.Score}/100</div>
      </div>
    </div>
    ${field('Industry Segment', r.IndustrySegment, 'var(--blu)')}
    ${field('Tech Stack', r.TechStack, 'var(--tm)')}
    ${field('Buying Triggers', r.BuyingTriggers, 'var(--ylw)')}
    ${field('Recent News', r.RecentNews, 'var(--tm)')}
    ${field('Pain Point 1', r['Pain Point 1'])} ${field('Wildnet Offering', r['Offering 1'], 'var(--grn)')}
    ${field('Pain Point 2', r['Pain Point 2'])} ${field('Offering 2', r['Offering 2'], 'var(--grn)')}
    ${field('Suggested Hook', r['Suggested Hook'], 'var(--org)')}
    ${field('Score Reasoning', r['Score Reasoning'], 'var(--td)')}
    <div style="border-top:1px solid var(--bd);padding-top:12px;margin-top:8px">
      <div style="font-size:9px;color:var(--org);text-transform:uppercase;font-weight:700;margin-bottom:10px">Email Sequences</div>
      ${msgBlock('Email 1', r.email1Subject, r.email1Body)}
      ${msgBlock('Follow-Up 1', r.followUp1Subject, r.followUp1Body)}
      ${msgBlock('Follow-Up 2', r.followUp2Subject, r.followUp2Body)}
    </div>
    ${r.linkedinConnect||r.linkedinMsg1 ? `
    <div style="border-top:1px solid var(--bd);padding-top:12px;margin-top:4px">
      <div style="font-size:9px;color:var(--blu);text-transform:uppercase;font-weight:700;margin-bottom:10px">LinkedIn Sequences</div>
      ${msgBlock('Connect Note', '', r.linkedinConnect, 'var(--blu)')}
      ${msgBlock('Message 1', '', r.linkedinMsg1, 'var(--blu)')}
      ${msgBlock('Follow-Up', '', r.linkedinFollowUp, 'var(--blu)')}
    </div>` : ''}
  </div>`;
}

// ═══ HISTORY ═══
async function loadHistory() {
  const res  = await fetch('/api/history');
  const runs = await res.json();
  const el   = document.getElementById('historyList');
  if (!runs.length) { el.innerHTML = '<div style="color:var(--td);padding:20px">No runs yet.</div>'; return; }
  el.innerHTML = runs.map(r => `
    <div class="histRun">
      <div style="font-size:22px">${r.agentIcon||'📊'}</div>
      <div style="flex:1;min-width:140px">
        <div style="font-weight:700;color:var(--tb);font-size:13px">${r.agentName}</div>
        <div style="color:var(--td);font-size:10px;margin-top:2px">${r.timestamp}</div>
      </div>
      <div style="display:flex;gap:12px;flex-wrap:wrap">
        <div style="text-align:center"><div style="font-size:16px;font-weight:700;color:var(--tb)">${r.contacts}</div><div style="font-size:9px;color:var(--td)">CONTACTS</div></div>
        <div style="text-align:center"><div style="font-size:16px;font-weight:700;color:var(--grn)">${r.withEmail}</div><div style="font-size:9px;color:var(--td)">EMAILS</div></div>
        <div style="text-align:center"><div style="font-size:16px;font-weight:700;color:#f85149">${r.hot}</div><div style="font-size:9px;color:var(--td)">HOT</div></div>
        <div style="text-align:center"><div style="font-size:16px;font-weight:700;color:#d29922">${r.warm}</div><div style="font-size:9px;color:var(--td)">WARM</div></div>
      </div>
      <a href="/api/history/${r.id}/excel"><button class="btn-grn" style="padding:7px 14px;font-size:11px">⬇ Excel</button></a>
    </div>`).join('');
}

// ═══ HELPERS ═══
function showTab(name) {
  document.querySelectorAll('.tabPane').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.navItem').forEach(n => n.classList.remove('active'));
  document.getElementById('pane-'+name)?.classList.add('active');
  document.getElementById('tab-'+name)?.classList.add('active');
  const navMap = {configure:0,intelligence:1,results:2,automate:3,history:4};
  document.querySelectorAll('.navItem')[navMap[name]]?.classList.add('active');
}

function tc(t)   { return t==='Hot'?'h':t==='Warm'?'w':'c'; }
function tcol(t) { return t==='Hot'?'#f85149':t==='Warm'?'#d29922':'#58a6ff'; }

function setStatus(state, txt) {
  const dot = document.getElementById('dotEl');
  dot.style.background = state==='running'?'var(--grn)':state==='err'?'var(--red)':'var(--td)';
  document.getElementById('statusTxt').textContent = txt;
}

function clearLog() {
  progressVal = 0;
  document.getElementById('logBox').innerHTML = '';
  document.getElementById('runBar').style.width = '0%';
  document.getElementById('runPct').textContent = '0%';
}

function addLog(msg, level) {
  const d = document.getElementById('logBox');
  const c = level==='err'?'var(--red)':level==='ok'?'var(--grn)':level==='warn'?'var(--ylw)':'var(--tm)';
  const ts = new Date().toLocaleTimeString();
  d.innerHTML += `<div style="color:${c};padding:1px 0"><span style="color:var(--td)">[${ts}]</span> ${msg}</div>`;
  d.scrollTop = d.scrollHeight;
}

function addAutoLog(boxId, msg, level) {
  const d = document.getElementById(boxId);
  const c = level==='err'?'var(--red)':level==='ok'?'var(--grn)':level==='warn'?'var(--ylw)':'var(--tm)';
  const ts = new Date().toLocaleTimeString();
  d.innerHTML += `<div style="color:${c};padding:1px 0"><span style="color:var(--td)">[${ts}]</span> ${msg}</div>`;
  d.scrollTop = d.scrollHeight;
}

function escJs(s) { return s.replace(/\\/g,'\\\\').replace(/'/g,"\\'").replace(/\n/g,'\\n'); }
function copyText(btn, text) {
  navigator.clipboard.writeText(text).then(() => {
    const orig = btn.textContent; btn.textContent = 'Copied!'; btn.style.color = 'var(--grn)';
    setTimeout(() => { btn.textContent = orig; btn.style.color = ''; }, 1500);
  });
}

init();
</script>
</body></html>"""


if __name__ == "__main__":
    print("\n" + "▓"*62)
    print("  WILDNET EDGE v6 — 12-Industry Intelligence Engine")
    print("  Apollo · Claude AI · Expandi LinkedIn · Apollo Sequences")
    print()
    print("  http://localhost:5001")
    print("▓"*62 + "\n")
    app.run(host="0.0.0.0", port=5001, debug=False, threaded=True)
