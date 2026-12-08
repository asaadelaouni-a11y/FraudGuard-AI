"use strict";
const $ = id => document.getElementById(id);
const fmt = (v,d=0) => typeof v === "number" && Number.isFinite(v) ? new Intl.NumberFormat("fr-FR",{maximumFractionDigits:d}).format(v) : "—";
const put=(id,v)=>{$(id).textContent=v??"—";};
let rows=[], busy=false, latest={};
function renderRows(){
 const selected=$("filter").value, filtered=rows.filter(r=>!selected||r.decision===selected), body=$("rows");body.replaceChildren();
 for(const r of filtered){const tr=document.createElement("tr");const date=new Date(r.created_at);const values=[String(r.request_id||"").slice(0,8),Number.isNaN(date.valueOf())?"—":date.toLocaleString("fr-FR"),fmt(r.amount,2),fmt(r.risk_score*100,2)+" %",r.decision,r.alert_created?"Oui":"Non",fmt(r.decision_latency_ms,2)+" ms"];
 values.forEach((v,i)=>{const td=document.createElement("td");td.textContent=v;if(i===4){const span=document.createElement("span");span.textContent=v;span.className="decision "+(v==="APPROVED"?"green":v==="BLOCKED"?"red":"amber");td.replaceChildren(span);}tr.appendChild(td);});body.appendChild(tr);}
 if(!filtered.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=7;td.textContent="Aucune transaction à afficher.";tr.appendChild(td);body.appendChild(tr);}
 put("table-count",`${filtered.length} affichée(s) sur ${rows.length} transaction(s) récentes (maximum 100).`);
}
function width(id,n,d){$(id).style.width=(d>0?Math.max(0,Math.min(100,n/d*100)):0)+"%";}
function render(d){
 const s=d.statistics;if(s){put("total",fmt(s.total_transactions));for(const k of ["approved","blocked","held"]){put(k,fmt(s[k]));width("bar-"+k,s[k],s.total_transactions);}put("amount",fmt(s.total_amount,2));put("latency",fmt(s.average_decision_latency_ms,2)+" ms");}
 const b=d.budget;if(b){put("budget",fmt(b.alerts_today)+" / "+fmt(b.daily_budget));put("used",fmt(b.alerts_today));put("remaining",fmt(b.remaining_alerts));width("budget-bar",b.alerts_today,b.daily_budget);}
 if(Array.isArray(d.transactions)){rows=d.transactions;renderRows();}
 const m=d.model;if(m){put("algorithm",m.algorithm);put("version",m.version);put("threshold",fmt(m.threshold,6));}
 if(d.health)put("database",d.health.database||"—");
}
async function refresh(){if(busy)return;busy=true;try{const response=await fetch("/data/",{cache:"no-store",credentials:"same-origin"});if(response.redirected){location.assign(response.url);return;}const payload=await response.json();latest={...latest,...payload.data};render(latest);const errors=payload.errors||[];const healthy=errors.length===0&&payload.data.health?.status==="healthy";put("status",healthy?"● Système opérationnel":"● Service dégradé");$("status").className="pill "+(healthy?"ok":"bad");$("notice").hidden=healthy;$("notice").textContent="Données partielles ou anciennes. Services à vérifier : "+(errors.join(", ")||"health");put("updated","Dernier contrôle : "+new Date().toLocaleTimeString("fr-FR"));}catch(e){put("status","● Connexion indisponible");$("status").className="pill bad";$("notice").hidden=false;$("notice").textContent="Connexion impossible. Les dernières données affichées peuvent être anciennes.";}finally{busy=false;}}
$("filter").addEventListener("change",renderRows);$("refresh").addEventListener("click",refresh);refresh();setInterval(refresh,5000);
