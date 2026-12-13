const $ = (id) => document.getElementById(id);
let latestAssessment = null;
let chatHistory = [];

function toast(message){const el=$("toast");el.textContent=message;el.classList.add("show");setTimeout(()=>el.classList.remove("show"),3000)}
function showPage(id){
  document.querySelectorAll(".page").forEach(p=>p.classList.toggle("active-page",p.id===id));
  document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.target===id));
  const titles={overview:"Good decisions start with insight.",assessment:"Turn observations into property insight.",technicians:"Find real local service providers.",assistant:"Let's talk about your property."};
  $("page-title").textContent=titles[id]||"AALAYA";
  window.scrollTo({top:0,behavior:"smooth"});
}
document.querySelectorAll(".nav-item").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.target)));
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.go)));

async function checkHealth(){
  try{
    const r=await fetch("/api/health");const d=await r.json();
    if((d.ollama||d.cloud_ai)&&d.model_ready){$("ai-status").textContent=(d.cloud_ai?"Cloud AI ready · ":"Local AI ready · ")+d.model;$("overview-ai").textContent="Ready";$("overview-ai-note").textContent=d.cloud_ai?"Cloud generative AI connected":"Generative local model connected";$("chat-mode").textContent=(d.cloud_ai?"Cloud AI connected · ":"Local AI connected · ")+d.model;}
    else if(d.ollama){$("ai-status").textContent="Ollama found · model needed";$("overview-ai").textContent="Model needed";$("overview-ai-note").textContent="See setup guide to download model";$("chat-mode").textContent="Ollama is running; download the configured model.";}
    else{$("ai-status").textContent="Setup required · local model";$("overview-ai").textContent="Setup needed";$("overview-ai-note").textContent="Install Ollama for generative chat";$("chat-mode").textContent="Local AI not connected yet · setup guide explains how.";}
  }catch(e){$("ai-status").textContent="Backend unavailable";$("overview-ai").textContent="Offline";}
}
checkHealth();

function renderThoughts(items){
  $("thoughts").innerHTML=items.map(x=>`<div class="thought"><b>✧ ${escapeHtml(x.title)}</b><p>${escapeHtml(x.text)}</p></div>`).join("");
}
function escapeHtml(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}

$("assessment-form").addEventListener("submit",async e=>{
  e.preventDefault();const btn=e.submitter;btn.disabled=true;btn.textContent="Reading property signals…";
  const payload={city:$("city").value,age:$("age").value,floor:$("floor").value,material:$("material").value,issue:$("issue").value};
  try{
    const r=await fetch("/api/assess",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
    const d=await r.json();if(!r.ok)throw new Error(d.error||"Assessment failed");
    latestAssessment=d;
    $("overview-risk").textContent=d.risk_index+"/100";
    $("overview-weather").textContent=d.weather.humidity==null?"Unavailable":d.weather.humidity+"%";
    $("overview-weather-note").textContent=d.place.name+" · live humidity";
    renderReport(d);
    const thoughts=[
      {title:"What caught my attention",text:d.evidence[0]},
      {title:"What I would do next",text:d.recommendations[0]},
      {title:"A useful limitation",text:"This is a screening index, not a measured probability of failure. An on-site inspection is needed to confirm the cause."}
    ];
    if(d.weather.rain_next_3d!=null)thoughts.push({title:"Local weather context",text:`The forecast indicates ${Number(d.weather.rain_next_3d).toFixed(1)} mm of rain over three days. This is relevant context, not proof of a leak.`});
    renderThoughts(thoughts);showPage("assessment");toast("Assessment generated using available evidence.");
  }catch(err){toast(err.message)}
  finally{btn.disabled=false;btn.innerHTML='Analyse property signals <span>→</span>';}
});

function renderReport(d){
  const weather=d.weather;
  $("assessment-result").className="result-report";
  $("assessment-result").innerHTML=`
  <div class="risk-head"><div><div class="risk-label">SCREENING INDEX · NOT FAILURE PROBABILITY</div><div class="risk-number">${d.risk_index}<small style="font-size:14px;color:#9fb0c9"> / 100</small></div></div><span class="urgency">${escapeHtml(d.urgency)} attention</span></div>
  <div class="risk-bar"><div class="risk-fill" style="width:${d.risk_index}%"></div></div>
  <div class="report-block"><h4>${escapeHtml(d.category)} · ${escapeHtml(d.place.name)}</h4><p>Evidence confidence: <b>${escapeHtml(d.confidence)}</b>. Risk band: ${escapeHtml(d.risk_band)}.</p></div>
  <div class="report-block"><h4>Signals considered</h4><ul>${d.evidence.map(x=>`<li>${escapeHtml(x)}</li>`).join("")}</ul></div>
  <div class="report-block"><h4>Recommended next steps</h4><ul>${d.recommendations.map(x=>`<li>${escapeHtml(x)}</li>`).join("")}</ul></div>
  <div class="report-block"><h4>Live local context</h4><p>${weather.humidity==null?"Weather data unavailable.":`Humidity ${weather.humidity}% · Temperature ${weather.temperature}°C · 3-day forecast rain ${weather.rain_next_3d} mm · ${escapeHtml(weather.source)}.`}</p></div>
  <div class="data-notice"><b>Important</b><span>${escapeHtml(d.disclaimer)}</span></div>`;
}

$("technician-form").addEventListener("submit",async e=>{
  e.preventDefault();const btn=e.submitter;btn.disabled=true;btn.textContent="Searching live directory…";
  $("tech-results").innerHTML='<div class="empty-state"><b>Searching public map data…</b><p>Only returned directory entries will be displayed.</p></div>';
  try{
    const r=await fetch("/api/technicians",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({city:$("tech-city").value,trade:$("trade").value})});
    const d=await r.json();if(!r.ok)throw new Error(d.error||"Search failed");
    if(!d.results?.length){$("tech-results").innerHTML=`<div class="empty-state"><div class="empty-symbol">⌕</div><b>No matching named listings were returned.</b><p>${escapeHtml(d.message||"Try a nearby larger city or another trade. No providers have been invented.")}</p></div>`;return;}
    $("tech-results").innerHTML=d.results.map(x=>`<article class="tech-card"><h3>${escapeHtml(x.name)}</h3><p>Trade: ${escapeHtml(x.trade)}</p><p>${escapeHtml(x.address)}</p>${x.phone?`<p>Phone in map data: ${escapeHtml(x.phone)}</p>`:""}${x.website?`<p><a href="${escapeHtml(x.website)}" target="_blank" rel="noopener">Listed website ↗</a></p>`:""}<a href="${escapeHtml(x.map_url)}" target="_blank" rel="noopener">View original map entry ↗</a><br><span class="unverified">Not independently verified</span></article>`).join("");
    if(d.notice)toast("Showing "+d.results.length+" real map entries. Check verification notice.");
  }catch(err){$("tech-results").innerHTML=`<div class="empty-state"><b>Directory search unavailable</b><p>${escapeHtml(err.message)}</p></div>`}
  finally{btn.disabled=false;btn.textContent="Search providers →";}
});

function addMessage(role,text){
  const row=document.createElement("div");row.className="message "+role;
  const bubble=document.createElement("div");bubble.className="bubble";bubble.textContent=text;row.appendChild(bubble);
  $("chat-messages").appendChild(row);$("chat-messages").scrollTop=$("chat-messages").scrollHeight;
}
function offlineGuidance(text){
  const q=text.toLowerCase();
  const ctx=latestAssessment?`\n\nBased on your latest assessment for ${latestAssessment.place.name}: "${latestAssessment.category}" (${latestAssessment.urgency} attention, ${latestAssessment.risk_index}/100). Next step: ${latestAssessment.recommendations[0]}`:"";
  if(/damp|mould|mold|musty|fungus/.test(q))return "To address damp or mould: locate and stop the moisture source (roof, plumbing, or exterior seepage) first, improve cross-ventilation, and avoid dry-brushing suspected mould."+ctx;
  if(/leak|drip|seepage|water stain|ceiling/.test(q))return "For active leaks or water stains: place a container to protect flooring, keep clear of nearby electrical switches, and have a plumber or roofing specialist trace the source before repainting."+ctx;
  if(/crack|structural|beam|column|foundation/.test(q))return "For structural cracks: photograph them with a coin or ruler for scale, monitor whether they widen or doors begin sticking, and avoid filling active cracks before a licensed structural engineer inspects."+ctx;
  if(/electric|spark|burning|shock|short|socket/.test(q))return "For electrical concerns: switch off the affected circuit if safe to do so, do not touch exposed wiring, and hire a licensed electrician. If there is smoke or fire, evacuate and call emergency services."+ctx;
  if(/drain|block|clog|pipe/.test(q))return "For blocked drains: avoid mixing chemical drain cleaners, clear visible traps, and call a plumber if multiple fixtures back up together."+ctx;
  if(/monsoon|rain|storm|roof/.test(q))return "Before heavy rain: clear roof/terrace drains and gutters, inspect exterior wall cracks and window seals, and run a Risk assessment to check the 3-day Open-Meteo rainfall forecast."+ctx;
  if(/noise|vibrat|hvac|ac|cool|pump/.test(q))return "For equipment noise or vibration: note when it starts and whether it aligns with AC/pump cycles, check for loose mounts, and schedule an HVAC or mechanical inspection if it persists."+ctx;
  return "On-device property guidance (Ollama is not connected yet for open-ended AI chat):"+(ctx||" Run a Risk assessment or ask about leaks, damp/mould, cracks, electrical safety, drainage, HVAC, or monsoon prep.");
}
async function sendChat(text){
  if(!text.trim())return;
  addMessage("user",text);chatHistory.push({role:"user",content:text});
  const pending=document.createElement("div");pending.className="message assistant";pending.innerHTML='<div class="bubble">Thinking through the context…</div>';$("chat-messages").appendChild(pending);
  const context=latestAssessment?{location:latestAssessment.place.name,weather:latestAssessment.weather,assessment:{category:latestAssessment.category,risk_index:latestAssessment.risk_index,evidence:latestAssessment.evidence,recommendations:latestAssessment.recommendations,confidence:latestAssessment.confidence}}:{};
  try{
    const r=await fetch("/api/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({messages:chatHistory,context})});
    const d=await r.json();pending.remove();
    const reply=d.mode==="setup-needed"?offlineGuidance(text)+"\n\n[Note: Install Ollama & pull qwen2.5:3b for full generative chat.]":d.reply;
    addMessage("assistant",reply);chatHistory.push({role:"assistant",content:reply});
    if(d.mode==="setup-needed")$("chat-mode").textContent="On-device guidance · install Ollama for generative AI";
  }catch(e){pending.remove();addMessage("assistant",offlineGuidance(text));}
}
$("chat-form").addEventListener("submit",e=>{e.preventDefault();const input=$("chat-text");const v=input.value;input.value="";sendChat(v)});
document.querySelectorAll(".suggestion").forEach(b=>b.addEventListener("click",()=>sendChat(b.textContent)));
