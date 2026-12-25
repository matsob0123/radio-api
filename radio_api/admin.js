"use strict";
const $=id=>document.getElementById(id);
let catalog={title:"matsob0123 Radio",stations:[],feeds:[]},token="",etag="",dirty=false,edit=-1,diagnostics={},tab="stations",searchResults=[];
const status=(t,error=false)=>{$("status").textContent=t;$("status").classList.toggle("error",error)};
const action=(text,handler,cls="ghost")=>{const b=document.createElement("button");b.type="button";b.textContent=text;b.className=cls;b.onclick=handler;return b};
const el=(tag,text)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e};
function safeUrl(v){try{const u=new URL(v);return ["http:","https:"].includes(u.protocol)&&!u.username&&!u.password}catch{return false}}
async function api(path,opts={}){
 const res=await fetch(path,{...opts,headers:{"Authorization":"Bearer "+token,...opts.headers},cache:"no-store"});
 let data;try{data=await res.json()}catch{throw Error("Nieprawidłowa odpowiedź serwera: "+res.status)}
 if(!res.ok)throw Error(data.error||"HTTP "+res.status);
 return {data,etag:res.headers.get("ETag")};
}
function mark(){dirty=true;render();status("Niezapisane zmiany. Zapisz katalog, aby trafiły do radia.")}
function render(){
 $("stat-stations").textContent=catalog.stations.length;
 $("stat-favorites").textContent=catalog.stations.filter(s=>s.favorite).length;
 $("stat-feeds").textContent=catalog.feeds.length;
 $("stat-episodes").textContent=(diagnostics.episodes||0)+catalog.stations.filter(s=>s.kind==="episode").length;
 const folders=[...new Set(catalog.stations.map(s=>s.group||"Favorites"))].sort(),old=$("folder").value;
 $("folder").replaceChildren(new Option("Wszystkie",""),...folders.map(g=>new Option(g,g)));if(folders.includes(old))$("folder").value=old;
 renderStations();renderFeeds();renderResults();
 $("json").value=JSON.stringify(catalog,null,2);$("catalog-title").value=catalog.title;
 $("save").disabled=!dirty;
}
function renderStations(){
 const filter=$("filter").value.toLowerCase(),folder=$("folder").value,view=$("view").value,list=$("station-list");
 list.replaceChildren();let visible=0;
 catalog.stations.forEach((s,i)=>{
  if(filter&&!((s.name+" "+s.url).toLowerCase().includes(filter)))return;
  if(folder&&(s.group||"Favorites")!==folder)return;
  if(view==="favorites"&&!s.favorite)return;
  if(view&&view!=="favorites"&&(s.kind||"radio")!==view)return;
  visible++;
  const tr=el("tr"),fav=el("td"),name=el("td"),actions=el("td");actions.className="row-actions";
  const star=action(s.favorite?"★":"☆",()=>{s.favorite=!s.favorite;mark()},"star");star.setAttribute("aria-label",s.favorite?"Usuń z ulubionych":"Dodaj do ulubionych");fav.append(star);
  name.append(el("strong",s.name),el("small",s.url));
  actions.append(action("Edytuj",()=>openEditor(i)),action("Usuń",()=>{if(confirm("Usunąć "+s.name+"?")){catalog.stations.splice(i,1);mark()}},"danger"));
  tr.append(fav,name,el("td",s.group||"Favorites"),el("td",(s.codec||"MP3")+" / "+(s.bitrate??128)),actions);list.append(tr);
 });
 $("station-empty").hidden=!!visible;
}
function renderFeeds(){
 const list=$("feed-list");list.replaceChildren();
 catalog.feeds.forEach((f,i)=>{
  const t=el("tr"),name=el("td"),st=diagnostics.feed_status?.[f.id],buttons=el("td");name.append(el("strong",f.name),el("small",f.url));
  buttons.append(action("Usuń",()=>{if(confirm("Usunąć kanał "+f.name+"?")){catalog.feeds.splice(i,1);mark()}},"danger"));
  t.append(name,el("td",String(f.limit||30)),el("td",st?.status==="ok"?st.episodes+" odc.":" "+(st?.status==="error"?"Błąd pobierania":"Oczekuje")),buttons);list.append(t);
 });
}
function renderResults(){
 const list=$("results");list.replaceChildren();
 for(const s of searchResults){
  const card=el("article");card.className="result";card.append(el("h3",s.name),el("p",[s.country,s.codec,s.bitrate+" kb/s"].filter(Boolean).join(" · ")));
  const exists=catalog.stations.some(x=>x.id===s.id||x.url===s.url);
  const add=action(exists?"W katalogu":"+ Dodaj",()=>{catalog.stations.push({...s,favorite:true});mark()},"");add.disabled=exists;card.append(add);list.append(card);
 }
}
function openEditor(i){
 edit=i;const s=catalog.stations[i]||{};
 $("editor-title").textContent=i<0?"Dodaj stację":"Edytuj stację";
 for(const [id,key,def] of [["name","name",""],["url","url",""],["group","group","Favorites"],["kind","kind","radio"],["codec","codec","MP3"],["bitrate","bitrate",128],["language","language","pol"],["station-country","country","Poland"],["logo","logo",""],["description","description",""]])
  $(id).value=s[key]??def;
 if(!$("codec").value){$("codec").append(new Option(s.codec,s.codec));$("codec").value=s.codec}
 $("favorite").checked=!!s.favorite;$("station-dialog").showModal();
}
$("station-form").onsubmit=e=>{
 e.preventDefault();if(!safeUrl($("url").value)||($("logo").value&&!safeUrl($("logo").value))){status("Adresy muszą używać HTTP lub HTTPS.",true);return}
 const s={...(catalog.stations[edit]||{}),name:$("name").value.trim(),url:$("url").value.trim(),group:$("group").value.trim(),kind:$("kind").value,codec:$("codec").value,bitrate:Number($("bitrate").value),language:$("language").value,country:$("station-country").value,logo:$("logo").value,description:$("description").value,favorite:$("favorite").checked};
 if(!s.name)return;if(edit<0)catalog.stations.push(s);else catalog.stations[edit]=s;$("station-dialog").close();mark();
};
$("new-station").onclick=()=>openEditor(-1);$("cancel-station").onclick=()=>$("station-dialog").close();
for(const id of ["filter","folder","view"])$(id).oninput=renderStations;
async function load(){const r=await api("/api/catalog");catalog=r.data;catalog.feeds??=[];etag=r.etag;dirty=false;render();status("Katalog załadowany.")}
async function diagnose(){
 try{diagnostics=(await api("/api/diagnostics")).data;const dl=$("diagnostic-list");dl.replaceChildren();for(const [k,v] of Object.entries(diagnostics)){if(k==="feeds"||k==="feed_status")continue;dl.append(el("dt",k.replaceAll("_"," ")),el("dd",typeof v==="boolean"?(v?"Tak":"Nie"):typeof v==="object"?JSON.stringify(v):String(v)))}
 renderFeeds();$("stat-episodes").textContent=(diagnostics.episodes||0)+catalog.stations.filter(s=>s.kind==="episode").length;
 }catch(e){status(e.message,true)}
}
$("login-form").onsubmit=async e=>{e.preventDefault();token=$("token").value;try{await load();$("token").value="";$("login").hidden=true;$("workspace").hidden=false;await diagnose()}catch(e){token="";status(e.message,true)}};
$("reload").onclick=async()=>{if(dirty&&!confirm("Odrzucić niezapisane zmiany?"))return;try{await load();await diagnose()}catch(e){status(e.message,true)}};
$("logout").onclick=()=>{if(dirty&&!confirm("Wylogować i odrzucić niezapisane zmiany?"))return;token="";etag="";catalog={title:"matsob0123 Radio",stations:[],feeds:[]};dirty=false;searchResults=[];diagnostics={};$("workspace").hidden=true;$("login").hidden=false;render();status("Wylogowano.")};
$("save").onclick=async()=>{try{const r=await api("/api/catalog",{method:"PUT",headers:{"Content-Type":"application/json","If-Match":etag},body:JSON.stringify(catalog)});catalog=r.data;etag=r.etag;dirty=false;render();status("Zapisano katalog.");await diagnose()}catch(e){status(e.message,true)}};
$("search-form").onsubmit=async e=>{e.preventDefault();$("results").textContent="Wyszukiwanie…";try{searchResults=(await api("/api/search?"+new URLSearchParams({name:$("query").value,country:$("country").value,tag:$("tag").value}))).data;renderResults();if(!searchResults.length)$("results").textContent="Brak wyników."}catch(e){$("results").textContent=e.message}};
$("feed-form").onsubmit=e=>{e.preventDefault();if(!safeUrl($("feed-url").value)){status("Nieprawidłowy URL kanału.",true);return}catalog.feeds.push({name:$("feed-name").value,url:$("feed-url").value,limit:Number($("feed-limit").value)});$("feed-name").value="";$("feed-url").value="";mark()};
$("refresh-feeds").onclick=async()=>{if(dirty){status("Najpierw zapisz zmiany.",true);return}try{await api("/api/feeds/refresh",{method:"POST"});status("Zlecono odświeżenie. Sprawdź stan po chwili.");setTimeout(diagnose,3000)}catch(e){status(e.message,true)}};
function download(name,data){const a=el("a");const link=URL.createObjectURL(new Blob([data],{type:"application/json"}));a.href=link;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(link),1000)}
$("export").onclick=()=>download("stations.json",JSON.stringify(catalog,null,2));
$("previous").onclick=async()=>{try{const r=await api("/api/backup");download("stations.backup.json",JSON.stringify(r.data,null,2))}catch(e){status(e.message,true)}};
$("import-m3u").onclick=async()=>{const f=$("m3u-file").files[0];if(!f||f.size>2097152){status("Wybierz plik do 2 MiB.",true);return}try{const r=await api("/api/import/m3u",{method:"POST",headers:{"Content-Type":"text/plain"},body:await f.text()});let count=0;for(const s of r.data){if(!catalog.stations.some(x=>x.id===s.id||x.url===s.url)){catalog.stations.push(s);count++}}mark();status("Dodano "+count+" stacji do katalogu roboczego.")}catch(e){status(e.message,true)}};
function replaceCatalog(raw){if(!raw||!Array.isArray(raw.stations)||raw.stations.some(x=>!x||typeof x.name!=="string"||!safeUrl(x.url))|| (raw.feeds!==undefined&&!Array.isArray(raw.feeds)))throw Error("Nieprawidłowa struktura JSON.");if(!confirm("Zastąpić katalog roboczy?"))return;catalog=raw;catalog.feeds??=[];mark()}
$("import-json").onclick=async()=>{try{const f=$("json-file").files[0];if(!f||f.size>2097152)throw Error("Wybierz plik do 2 MiB.");replaceCatalog(JSON.parse(await f.text()))}catch(e){status(e.message,true)}};
$("apply-json").onclick=()=>{try{replaceCatalog(JSON.parse($("json").value))}catch(e){status(e.message,true)}};
$("catalog-title").onchange=()=>{catalog.title=$("catalog-title").value;mark()};
$("check").onclick=diagnose;
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{tab=b.dataset.tab;for(const btn of document.querySelectorAll("[data-tab]")){btn.classList.toggle("active",btn===b);$(btn.dataset.tab).hidden=btn!==b}if(tab==="podcasts"||tab==="diagnostics")diagnose()});
$("theme").onclick=()=>{const root=document.documentElement;root.dataset.theme=root.dataset.theme==="dark"?"light":"dark";try{localStorage.setItem("matsob0123-theme",root.dataset.theme)}catch{}};
try{document.documentElement.dataset.theme=localStorage.getItem("matsob0123-theme")||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light")}catch{}
window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue=""}});
fetch("/health").then(r=>r.json()).then(d=>{$("health").textContent="Online · v"+d.version;$("health").classList.add("ok")}).catch(()=>{$("health").textContent="Offline";$("health").classList.add("error")});
render();

let debugRows=[],debugBusy=false;
function renderDebug(){const q=$("debug-filter").value.toLowerCase(),list=$("debug-list");list.replaceChildren();for(const r of debugRows.filter(r=>JSON.stringify(r).toLowerCase().includes(q))){const tr=el("tr");for(const v of [r.time,r.event,[r.peer,r.forwarded].filter(Boolean).join(" / "),[r.host,r.agent].filter(Boolean).join(" / "),[r.method,r.path,r.status,r.http].filter(Boolean).join(" "),[r.tls,r.cipher,r.reason,r.port].filter(Boolean).join(" ")])tr.append(el("td",v??""));list.append(tr)}}
async function refreshDebug(){if(!token||tab!=="debug"||debugBusy)return;debugBusy=true;const session=token;try{const d=(await api("/api/debug")).data;if(token!==session||tab!=="debug")return;debugRows=d.events;$("debug-status").textContent="Log: "+d.log_level+" · Zdarzenia: "+debugRows.length+" / "+d.limit;renderDebug()}catch(e){$("debug-status").textContent=e.message}finally{debugBusy=false}}
$("debug-refresh").onclick=refreshDebug;$("debug-filter").oninput=renderDebug;$("debug-export").onclick=()=>download("radio-debug.json",JSON.stringify(debugRows,null,2));
document.querySelector('[data-tab="debug"]').addEventListener("click",refreshDebug);
$("logout").addEventListener("click",()=>{if(!token){debugRows=[];renderDebug()}});
setInterval(refreshDebug,3000);
