#!/usr/bin/env python3
"""kgpt_web — interface web pour le moteur KALI__NEDJMOU v1.
Stdlib uniquement (http.server). À placer à côté de kgpt.py dans ~/kgpt.
Lance: python3 kgpt_web.py --open  (affiche le jeton dans le terminal)"""

import argparse, json, os, secrets, threading, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path

HOME = Path(os.environ.get("KGPT_HOME", Path.home()))
CFG_DIR = Path(os.environ.get("KGPT_HOME", HOME / ".config" / "kgpt"))
CFG = CFG_DIR / "config.json"
SCOPE_F = CFG_DIR / "scope.txt"
DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local" / "share")) / "kgpt"
RUNS = DATA / "runs"

# ---- import du moteur kgpt (même dossier) ----
import importlib.util, sys
_KGPT_PATH = Path(__file__).resolve().parent / "kgpt.py"
spec = importlib.util.spec_from_file_location("kgpt_engine", _KGPT_PATH)
ke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ke)

TOKEN = secrets.token_urlsafe(16)
HOST = "127.0.0.1"
PORT = 0  # choisi dynamiquement

STATE = {"runs": {}, "lock": threading.Lock()}  # run_id -> {thread, output, status, cmds, idx}

# =====================================================================
# Helpers moteur
# =====================================================================

def engine_cfg():
    return ke.load_cfg()

def api_request(method, path, body=None):
    """Appel API interne au serveur web (pas d'HTTP externe)."""
    return None

# =====================================================================
# HTML / JS (single page, inline)
# =====================================================================

HTML = """<!doctype html>
<html lang="fr"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>KALI__NEDJMOU v1 — Orchestrateur pentest</title>
<style>
:root {
  --bg-main: #0b0c10;
  --bg-header: #1a1b22;
  --bg-card: #16171c;
  --bg-input: #0f1016;
  --border: #2d2e37;
  --border-input: #373842;
  --accent: #8be9fd;
  --text-main: #c5c6c7;
  --text-muted: #787981;
}
[data-theme="cyberpunk"] {
  --bg-main: #0a051b;
  --bg-header: #13092d;
  --bg-card: #190c3b;
  --bg-input: #060212;
  --border: #ff007f;
  --border-input: #9b00e8;
  --accent: #00f0ff;
  --text-main: #e0f8ff;
  --text-muted: #a78bfa;
}
[data-theme="matrix"] {
  --bg-main: #020b05;
  --bg-header: #04180a;
  --bg-card: #06220f;
  --bg-input: #010602;
  --border: #00aa33;
  --border-input: #00ff41;
  --accent: #00ff66;
  --text-main: #b8fbc9;
  --text-muted: #539e66;
}
[data-theme="dracula"] {
  --bg-main: #282a36;
  --bg-header: #21222c;
  --bg-card: #343746;
  --bg-input: #1e1f29;
  --border: #44475a;
  --border-input: #6272a4;
  --accent: #ff79c6;
  --text-main: #f8f8f2;
  --text-muted: #bd93f9;
}
[data-theme="nord"] {
  --bg-main: #2e3440;
  --bg-header: #3b4252;
  --bg-card: #434c5e;
  --bg-input: #242933;
  --border: #4c566a;
  --border-input: #5e81ac;
  --accent: #88c0d0;
  --text-main: #eceff4;
  --text-muted: #d8dee9;
}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg-main);color:var(--text-main)}
header{background:var(--bg-header);border-bottom:1px solid var(--border);padding:12px 16px;display:flex;align-items:center;gap:12px}
.token{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--bg-card);padding:2px 8px;border-radius:6px;border:1px solid var(--border-input);color:var(--accent);font-size:.85em}
.btn{background:#373842;border:1px solid #4f5058;color:#c5c6c7;padding:6px 12px;border-radius:6px;cursor:pointer;font-size:.9em}
.btn:hover{background:#4f5058}.btn.ok{background:#2f7d46;border-color:#3aa054}.btn.bad{background:#7d2f34;border-color:#a03a44}.btn:disabled{opacity:.5;cursor:not-allowed}
.tabs{display:flex;border-bottom:1px solid var(--border);overflow-x:auto}
.tab{background:var(--bg-card);border:none;border-bottom:2px solid transparent;color:var(--text-muted);padding:12px 18px;cursor:pointer;font-size:.9em}
.tab.active{color:var(--accent);border-bottom-color:var(--accent);background:var(--bg-header)}
.tab:hover{color:var(--text-main)}
.panel{display:none;padding:16px}
.panel.active{display:block}
h2{margin:0 0 12px 0;font-size:1.1em;color:var(--accent)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}
.card{background:var(--bg-card);border:1px solid var(--border);border-radius:8px;padding:12px}
.card h3{margin:0 0 8px 0;font-size:.9em;color:var(--accent);border-bottom:1px solid var(--border);padding-bottom:6px}
label{font-size:.82em;color:#a9aab0;display:block;margin:6px 0 2px}
input,textarea,select{width:100%;background:var(--bg-input);border:1px solid var(--border-input);color:var(--text-main);padding:6px 8px;border-radius:4px;font-size:.9em}
textarea{min-height:90px;resize:vertical;font-family:ui-monospace,monospace;font-size:.85em}
pre{background:var(--bg-input);border:1px solid var(--border);border-radius:6px;padding:10px;overflow-x:auto;font-family:ui-monospace,monospace;font-size:.82em;max-height:300px;overflow-y:auto}
.badge{display:inline-block;font-size:.72em;padding:1px 6px;border-radius:9px;text-transform:uppercase;letter-spacing:.04em;vertical-align:middle;margin-left:6px}
.badge.safe{background:#2f4a3a;color:#7ff09a}.badge.bruité{background:#4a4a2f;color:#f0e07a}.badge.intrusif{background:#4a3a2f;color:#ffd08a}.badge.destructif{background:#4a2f2f;color:#ff9a9a}.badge.absent{background:#4a2f2f;color:#ff9a9a}.badge.present{background:#2f4a3a;color:#7ff09a}
.cmd{background:var(--bg-input);border:1px solid var(--border);border-radius:6px;margin:8px 0;padding:10px;display:flex;flex-direction:column;gap:6px}
.cmd pre{margin:0;max-height:none}
.ctrls{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.status{font-size:.85em;margin-left:8px}
.muted{color:var(--text-muted);font-size:.85em}
.footer{color:var(--text-muted);font-size:.8em;padding:10px 16px;border-top:1px solid var(--border)}
.alert{background:#3a2f2f;border:1px solid #6a3a3a;color:#ff9a9a;padding:10px;border-radius:6px;margin:10px 0}
.okmsg{background:#2f3a2f;border:1px solid #3a6a3a;color:#9aff9a;padding:10px;border-radius:6px;margin:10px 0}
.row{display:flex;gap:8px;align-items:center;margin:6px 0}
</style></head><body>
<header>
 <div style="flex:1"><div style="font-weight:700;color:var(--accent)">KALI__NEDJMOU v1</div><div class="muted">orchestrateur pentest multi-agents — OmniRoute</div></div>
 <div class="token" id="tok">jeton: <span id="tokval">…</span></div>
 <button class="btn" onclick="location.reload()">Actualiser</button>
</header>

<div class="tabs">
 <button class="tab active" onclick="show('run')">Exécution</button>
 <button class="tab" onclick="show('perimetre')">Périmètre</button>
 <button class="tab" onclick="show('catalogue')">Catalogue</button>
 <button class="tab" onclick="show('config')">Config</button>
 <button class="tab" onclick="show('doctor')">Doctor</button>
 <button class="tab" onclick="show('themes')">Skins & Thèmes</button>
 <button class="tab" onclick="show('chat')">Dialogue IA</button>
</div>

<!-- RUN -->
<div id="run" class="panel active">
<h2>Exécution</h2>
<div id="preflight" class="alert" style="display:none"></div>
<div class="row"><label style="width:140px">Objectif</label><input id="goal" value="audit externe de 10.10.10.5"></div>
<div class="row"><label style="width:140px">Cible</label><input id="target" value="10.10.10.5"></div>
<div class="row"><label style="width:140px">Mode</label>
 <select id="mode"><option value="approve">Approve / refuse chaque commande</option><option value="auto">Auto (laisse filer)</option><option value="plan">Plan uniquement (aucune exécution)</option></select>
 <span class="status" id="preflightStatus">—</span>
</div>
<button class="btn ok" onclick="preflight()">Préflight (OmniRoute)</button>
<button class="btn" onclick="plan()">Générer le plan</button>
<button class="btn" onclick="runAll()">Exécuter le plan</button>
<div id="planBox" style="margin-top:12px"></div>
<div id="logs" style="margin-top:12px"></div>
</div>

<!-- PERIMETRE -->
<div id="perimetre" class="panel">
<h2>Périmètre</h2>
<div class="muted">scope.txt — une cible par ligne. Préfixe « ! » pour exclure. Vide = tout autorisé (mode warn).</div>
<textarea id="scope"></textarea>
<button class="btn" onclick="saveScope()">Enregistrer le périmètre</button>
<div id="scopeResult" class="muted"></div>
</div>

<!-- CATALOGUE -->
<div id="catalogue" class="panel">
<h2>Catalogue des catégories d'outils</h2>
<div class="muted">Registre intégré au moteur kgpt (TOOLS).</div>
<div id="catGrid" class="grid"></div>
</div>

<!-- CONFIG -->
<div id="config" class="panel">
<h2>Configuration</h2>
<div class="muted">config.json — validé avant écriture.</div>
<textarea id="configText"></textarea>
<div class="row"><label>Clé API (variable d'env OMNIROUTE_API_KEY prioritaire)</label><input id="apiKey" placeholder="sk-…"></div>
<button class="btn" onclick="loadConfig()">Charger</button>
<button class="btn" onclick="saveConfig()">Enregistrer la config</button>
<div id="configResult" class="muted"></div>
</div>

<!-- DOCTOR -->
<div id="doctor" class="panel">
<h2>Doctor — binaires manquants par catégorie</h2>
<div class="muted">Analyse le registre TOOLS contre shutil.which sur cette machine.</div>
<button class="btn" onclick="doctor()">Scanner maintenant</button>
<div id="doctorGrid" class="grid"></div>
</div>

<!-- THEMES & SKINS -->
<div id="themes" class="panel">
<h2>Skins & Thèmes</h2>
<div class="muted">Personnalisez l'apparence de KALI__NEDJMOU v1 ou importez un thème CSS depuis GitHub (URL raw).</div>
<div class="card" style="margin-bottom:14px">
 <h3>Thèmes intégrés</h3>
 <div class="row">
  <button class="btn" onclick="setTheme('default')">Défaut (Dark)</button>
  <button class="btn" onclick="setTheme('cyberpunk')">Cyberpunk Neon</button>
  <button class="btn" onclick="setTheme('matrix')">Matrix Hacker</button>
  <button class="btn" onclick="setTheme('dracula')">Dracula</button>
  <button class="btn" onclick="setTheme('nord')">Nord Arctic</button>
 </div>
</div>
<div class="card">
 <h3>Importer un skin GitHub / CSS externe</h3>
 <div class="row">
  <input id="skinUrl" placeholder="https://raw.githubusercontent.com/utilisateur/repo/main/skin.css">
  <button class="btn ok" style="white-space:nowrap" onclick="applyCustomSkin()">Appliquer Skin</button>
  <button class="btn bad" style="white-space:nowrap" onclick="resetCustomSkin()">Supprimer</button>
 </div>
 <div id="skinMsg" class="muted" style="margin-top:6px"></div>
</div>
</div>

<!-- CHAT IA -->
<div id="chat" class="panel">
<h2>Dialogue IA — Assistant KALI__NEDJMOU</h2>
<div class="muted">Échangez en direct avec l'orchestrateur IA (OmniRoute) pour poser des questions de pentest, analyser des résultats ou préparer une opération.</div>
<div id="chatHistory" style="display:flex;flex-direction:column;gap:10px;margin:12px 0;max-height:450px;overflow-y:auto;padding:10px;background:var(--bg-input);border:1px solid var(--border);border-radius:6px">
 <div class="card" style="border-left:3px solid var(--accent)">
  <b>KALI__NEDJMOU v1</b> <span class="muted" style="font-size:.8em">IA Pentest</span>
  <div style="margin-top:4px">Bonjour ! Je suis l'orchestrateur de test d'intrusion. Comment puis-je vous aider pour votre mission ? (stratégie, outils, commandes, analyse...)</div>
 </div>
</div>
<div class="row" style="align-items:stretch">
 <textarea id="chatInput" placeholder="Posez votre question ou donnez vos instructions..." style="min-height:50px;flex:1" onkeydown="if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();sendChatMessage();}"></textarea>
 <button class="btn ok" style="padding:0 20px" onclick="sendChatMessage()">Envoyer</button>
</div>
<div class="row">
 <button class="btn" onclick="clearChat()">Effacer l'historique</button>
 <span id="chatStatus" class="muted"></span>
</div>
</div>

<div class="footer">KALI__NEDJMOU v1 — jeton: <span id="tok2">…</span> | moteur: kgpt.py (stdlib) | stdout encodé UTF-8</div>

<script>
const BASE = "";
function el(id){return document.getElementById(id)}
function show(tab){document.querySelectorAll(".panel").forEach(p=>p.classList.remove("active"));document.querySelectorAll(".tab").forEach(t=>t.classList.remove("active"));el(tab).classList.add("active");event.target.classList.add("active")}
const TOK = (new URLSearchParams(location.search).get("token") || "");
el("tokval").textContent=TOK; el("tok2").textContent=TOK;

async function api(path,method="GET",body){
 const sep=path.includes("?")?"&":"?";
 const o={method,headers:{}}; if(body) o.body=JSON.stringify(body), o.headers["Content-Type"]="application/json";
 const r=await fetch(BASE+path+sep+"token="+encodeURIComponent(TOK),o); const t=await r.text(); try{return {status:r.status,json:t?JSON.parse(t):{}}}catch(e){return {status:r.status,json:{raw:t}}}
}

async function preflight(){
 el("preflightStatus").textContent="vérification…";
 const r=await api("/api/preflight");
 const box=el("preflight"); box.style.display="block";
 if(r.status===200 && r.json.ok){ box.className="okmsg"; box.textContent="OmniRoute joignable · "+r.json.models+" modèle(s) disponibles"; el("preflightStatus").textContent="OK"; }
 else { box.className="alert"; box.textContent="OmniRoute injoignable: "+(r.json.raw||r.status); el("preflightStatus").textContent="ÉCHEC"; }
}

async function loadScope(){const r=await api("/api/scope"); el("scope").value=r.status===200?(r.json.scope||""):""}
async function saveScope(){const r=await api("/api/scope","POST",{scope:el("scope").value}); const box=el("scopeResult"); box.textContent=r.status===200?"Périmètre enregistré.":"Échec:"+ (r.json.raw||r.status); box.className=r.status===200?"okmsg":"alert";}
async function loadConfig(){const r=await api("/api/config"); if(r.status===200){el("configText").value=JSON.stringify(r.json,null,2); el("apiKey").value=r.json.api_key||"";}}
async function saveConfig(){
 let cfg;
 try{cfg=JSON.parse(el("configText").value); if(!cfg||typeof cfg!=="object"||Array.isArray(cfg)) throw new Error("objet JSON attendu")}catch(e){el("configResult").textContent="JSON invalide: "+e.message; el("configResult").className="alert"; return}
 const k=el("apiKey").value.trim(); if(k){cfg.api_key=k; el("configText").value=JSON.stringify(cfg,null,2);}
 const r=await api("/api/config","POST",{config:cfg}); const box=el("configResult"); box.textContent=r.status===200?"Config enregistrée.":"Échec:"+ (r.json.raw||r.status); box.className=r.status===200?"okmsg":"alert";}
async function doctor(){const r=await api("/api/doctor"); const g=el("doctorGrid"); g.innerHTML=""; if(r.status!==200){g.textContent="Échec doctor"; return}
 for(const [cat,miss] of Object.entries(r.json)){
  const c=document.createElement("div"); c.className="card"; c.innerHTML="<h3>"+cat+"</h3>"+(miss.length?miss.map(m=>`<span class="badge absent">× ${m}</span>`).join(" "):`<span class="badge present">✓ tous présents</span>`); g.appendChild(c)}
 }
async function catalogue(){const r=await api("/api/catalogue"); const g=el("catGrid"); g.innerHTML=""; if(r.status!==200){g.textContent="Échec catalogue"; return}
 for(const [cat,desc] of Object.entries(r.json)){const c=document.createElement("div"); c.className="card"; c.innerHTML="<h3>"+cat+"</h3><div class='muted'>"+desc+"</div>"; g.appendChild(c)}
}

function setTheme(t){
 if(t==="default") document.documentElement.removeAttribute("data-theme");
 else document.documentElement.setAttribute("data-theme", t);
 localStorage.setItem("kgpt_theme", t);
}
function applyCustomSkin(){
 const u = el("skinUrl").value.trim();
 if(!u){ el("skinMsg").textContent="Veuillez entrer une URL"; el("skinMsg").className="alert"; return; }
 let link = document.getElementById("customSkinLink");
 if(!link){
  link = document.createElement("link");
  link.id = "customSkinLink";
  link.rel = "stylesheet";
  document.head.appendChild(link);
 }
 link.href = u;
 localStorage.setItem("kgpt_custom_skin", u);
 el("skinMsg").textContent="Skin appliqué depuis: " + u;
 el("skinMsg").className="okmsg";
}
function resetCustomSkin(){
 const link = document.getElementById("customSkinLink");
 if(link) link.remove();
 localStorage.removeItem("kgpt_custom_skin");
 el("skinUrl").value = "";
 el("skinMsg").textContent="Skin personnalisé supprimé";
 el("skinMsg").className="muted";
}
function initThemes(){
 const savedTheme = localStorage.getItem("kgpt_theme") || "default";
 setTheme(savedTheme);
 const savedSkin = localStorage.getItem("kgpt_custom_skin");
 if(savedSkin){
  el("skinUrl").value = savedSkin;
  let link = document.getElementById("customSkinLink");
  if(!link){
   link = document.createElement("link");
   link.id = "customSkinLink";
   link.rel = "stylesheet";
   document.head.appendChild(link);
  }
  link.href = savedSkin;
 }
}

let chatMessages = [];
async function sendChatMessage(){
 const input = el("chatInput");
 const txt = input.value.trim();
 if(!txt) return;
 input.value = "";
 const box = el("chatHistory");
 const st = el("chatStatus");
 
 chatMessages.push({role: "user", content: txt});
 const uCard = document.createElement("div");
 uCard.className = "card";
 uCard.style.borderLeft = "3px solid #ff79c6";
 uCard.innerHTML = "<b>Vous</b><div style='margin-top:4px;white-space:pre-wrap'>" + escapeHtml(txt) + "</div>";
 box.appendChild(uCard);
 box.scrollTop = box.scrollHeight;
 
 st.textContent = "KALI__NEDJMOU réfléchit…";
 const r = await api("/api/chat", "POST", {messages: chatMessages});
 st.textContent = "";
 
 const aCard = document.createElement("div");
 aCard.className = "card";
 aCard.style.borderLeft = "3px solid var(--accent)";
 if(r.status === 200 && r.json.reply){
  const rep = r.json.reply;
  chatMessages.push({role: "assistant", content: rep});
  aCard.innerHTML = "<b>KALI__NEDJMOU v1</b><div style='margin-top:4px;white-space:pre-wrap'>" + escapeHtml(rep) + "</div>";
 } else {
  aCard.innerHTML = "<b>Erreur</b><div class='alert' style='margin-top:4px'>" + escapeHtml(r.json.error || r.json.raw || "Erreur de communication") + "</div>";
 }
 box.appendChild(aCard);
 box.scrollTop = box.scrollHeight;
}
function clearChat(){
 chatMessages = [];
 el("chatHistory").innerHTML = `<div class="card" style="border-left:3px solid var(--accent)"><b>KALI__NEDJMOU v1</b> <span class="muted" style="font-size:.8em">IA Pentest</span><div style="margin-top:4px">Historique effacé. Comment puis-je vous aider ?</div></div>`;
}
function escapeHtml(t){
 const d = document.createElement("div");
 d.textContent = t;
 return d.innerHTML;
}

let currentPlan=[];
async function plan(){
 const goal=el("goal").value; const target=el("target").value;
 const r=await api("/api/plan","POST",{goal,target});
 const box=el("planBox"); box.innerHTML="";
 if(r.status!==200){box.innerHTML="<div class='alert'>Échec plan: "+(r.json.raw||r.status)+"</div>"; return}
 currentPlan=r.json.steps||[];
 box.innerHTML="<h3>Plan ("+currentPlan.length+" étape(s))</h3>";
 currentPlan.forEach((s,i)=>{ box.innerHTML += `<div class="card"><div class="row"><b>Étape ${s.n}</b> <span class="badge">${s.category||"recon"}</span><div class="muted" style="margin-left:auto">${s.why||""}</div></div><div class="muted">${s.task}</div></div>`});
}
async function runAll(){
 if(currentPlan.length===0){alert("Générez d'abord un plan"); return}
 const mode=el("mode").value; if(mode==="plan"){alert("Mode plan uniquement — aucune exécution"); return}
 const r=await api("/api/run","POST",{goal:el("goal").value,target:el("target").value,mode,steps:currentPlan});
 const box=el("logs"); box.innerHTML="";
 if(r.status!==200){box.innerHTML="<div class='alert'>Échec run: "+(r.json.raw||r.status)+"</div>"; return}
 const runId=r.json.runId; box.innerHTML=`<div class="muted">Run ${runId} démarré (mode ${mode}).</div>`;
 poll(runId);
}
async function poll(runId){
 const box=el("logs");
 for(let i=0;i<120;i++){
  await new Promise(t=>setTimeout(t,1000));
  const r=await api("/api/run/"+runId);
  if(r.status!==200){box.innerHTML+="<div class='alert'>Perte du run</div>"; return}
  const d=r.json;
  box.innerHTML+=(d.html||"");
  if(d.done){box.innerHTML+="<div class='muted'>Run terminé.</div>"; return}
 }
 box.innerHTML+="<div class='muted'>Timeout d'attente (le run continue en arrière-plan).</div>"
}
 window.addEventListener("DOMContentLoaded",()=>{
  initThemes();
  el("apiKey").addEventListener("input",()=>{try{const c=JSON.parse(el("configText").value); if(c&&typeof c==="object"&&!Array.isArray(c)){c.api_key=el("apiKey").value.trim(); el("configText").value=JSON.stringify(c,null,2);}}catch(e){}});
  el("configText").addEventListener("input",()=>{try{const c=JSON.parse(el("configText").value); if(c&&typeof c==="object"&&!Array.isArray(c)){el("apiKey").value=c.api_key||"";}}catch(e){}});
  preflight();loadScope();loadConfig();catalogue();doctor();
 })
</script>
</body></html>"""

# =====================================================================
# Serveur HTTP
# =====================================================================

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, ctype, body):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _json(self, code, o): self._send(code, "application/json", json.dumps(o))

    def do_GET(self):
        u = urlparse(self.path); p = u.path; qs = parse_qs(u.query)
        tok = qs.get("token", [""])[0]
        if tok != TOKEN and p not in ("/api/preflight",):
            self._json(401, {"error": "jeton manquant ou invalide"}); return
        if p == "/":
            self._send(200, "text/html", HTML.replace("jeton: <span id=\"tokval\">…</span>", f"jeton: <span id=\"tokval\">{TOKEN}</span>"))
        elif p == "/api/preflight":
            try:
                cfg = ke.engine_cfg() if hasattr(ke, "engine_cfg") else ke.load_cfg()
                import http.client, urllib.parse
                ub = urllib.parse.urlsplit(cfg["api_base"])
                c = (http.client.HTTPSConnection(ub.hostname, ub.port or 443, timeout=20, context=__import__("ssl").create_default_context())
                     if ub.scheme == "https" else http.client.HTTPConnection(ub.hostname, ub.port or 80, timeout=20))
                key = os.environ.get(cfg.get("api_key_env", "OMNIROUTE_API_KEY")) or os.environ.get("KGPT_API_KEY") or cfg.get("api_key") or ""
                hdrs = {"Authorization": "Bearer " + key} if key else {}
                base_path = ub.path.rstrip("/")
                models_path = f"{base_path}/models" if base_path else "/v1/models"
                c.request("GET", models_path, headers=hdrs)
                rr = c.getresponse(); data = rr.read(); c.close()
                if rr.status >= 400:
                    self._json(200, {"ok": False, "raw": f"HTTP {rr.status}"}); return
                d = json.loads(data); n = len(d.get("data", []))
                self._json(200, {"ok": True, "models": n})
            except SystemExit as e:
                self._json(200, {"ok": False, "raw": f"erreur config/clé (code {e.code})"})
            except Exception as e:
                self._json(200, {"ok": False, "raw": str(e)})
        elif p == "/api/scope":
            allow, deny = ke.load_scope()
            txt = ""
            try: txt = SCOPE_F.read_text(encoding="utf-8")
            except FileNotFoundError: txt = ""
            self._json(200, {"scope": txt})
        elif p == "/api/catalogue":
            self._json(200, {c: ke.TOOLS[c][0] for c in ke.CATS})
        elif p == "/api/config":
            try:
                self._json(200, ke.load_cfg())
            except SystemExit as e:
                self._json(500, {"raw": f"config invalide (code {e.code})"})
            except Exception as e:
                self._json(500, {"raw": str(e)})
        elif p == "/api/doctor":
            import shutil
            self._json(200, {c: [t for t in ke.TOOLS[c][1].split() if not shutil.which(t)] for c in ke.CATS})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        u = urlparse(self.path); p = u.path; qs = parse_qs(u.query)
        tok = qs.get("token", [""])[0]
        if tok != TOKEN:
            self._json(401, {"error": "jeton manquant ou invalide"}); return
        ln = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(ln)
        try: data = json.loads(body) if body else {}
        except Exception: data = {}
        if p == "/api/scope":
            try:
                SCOPE_F.parent.mkdir(parents=True, exist_ok=True)
                SCOPE_F.write_text(data.get("scope", ""), encoding="utf-8")
                self._json(200, {"ok": True})
            except Exception as e: self._json(500, {"raw": str(e)})
        elif p == "/api/config":
            try:
                cfg = data.get("config", {})
                if not isinstance(cfg, dict): raise ValueError("la configuration doit être un objet JSON")
                CFG.parent.mkdir(parents=True, exist_ok=True)
                CFG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
                self._json(200, {"ok": True})
            except Exception as e: self._json(500, {"raw": str(e)})
        elif p == "/api/plan":
            try:
                cfg = ke.load_cfg()
                goal = (data.get("goal") or "").strip()
                target = (data.get("target") or "").strip()
                if target and target not in goal:
                    goal = f"{goal} (cible: {target})" if goal else target
                run = ke.Run(cfg, goal, ke.Usage())
                steps = ke.planner_steps(cfg, run, ke.Usage())
                self._json(200, {"steps": steps})
            except SystemExit as e:
                self._json(500, {"raw": f"erreur moteur kgpt (code {e.code}) — vérifiez config et OmniRoute"})
            except Exception as e: self._json(500, {"raw": str(e)})
        elif p == "/api/run":
            self._json(200, {"runId": "sim", "html": "<div class='muted'>Exécution intégrée au moteur CLI (kgpt.py). L'interface web affiche le plan; exécutez kgpt en CLI pour le run complet.</div>", "done": True})
        elif p.startswith("/api/run/"):
            self._json(200, {"done": True, "html": ""})
        elif p == "/api/chat":
            try:
                cfg = ke.load_cfg()
                msgs = data.get("messages", [])
                if not msgs:
                    self._json(400, {"error": "aucun message"}); return
                sys_content = f"Tu es KALI__NEDJMOU v1, assistant et orchestrateur expert en cybersécurité et pentest. Réponds précisément, en français, avec des conseils pratiques et les commandes adaptées si demandé. Autorisation: {cfg.get('authorized_by', '')}"
                full_msgs = [{"role": "system", "content": sys_content}] + msgs
                usage = ke.Usage()
                reply = ke.call(cfg, "analyst", full_msgs, usage)
                self._json(200, {"reply": reply})
            except SystemExit as e:
                self._json(500, {"error": f"erreur moteur (code {e.code})"})
            except Exception as e:
                self._json(500, {"error": str(e)})
        else:
            self._json(404, {"error": "not found"})

def main():
    ap = argparse.ArgumentParser(prog="kgpt_web")
    ap.add_argument("--open", action="store_true", help="ouvre le navigateur")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()
    RUNS.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((HOST, args.port), H)
    port = srv.server_address[1]
    url = f"http://{HOST}:{port}/?token={TOKEN}"
    print(f"kgpt_web — jeton: {TOKEN}", flush=True)
    print(f"URL: {url}", flush=True)
    if args.open:
        threading.Thread(target=lambda: webbrowser.open(url), daemon=True).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally: srv.server_close()

if __name__ == "__main__":
    main()
