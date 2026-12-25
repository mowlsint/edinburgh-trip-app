"use strict";
const $=id=>document.getElementById(id);
const NS="http://www.w3.org/2000/svg";
const STORAGE="edinburgh-print-selection-v1";
const state={config:null,master:null,items:[],eligible:[],selected:new Set(),mapsReady:false,printOK:false};
const categoryOrder='ABCDEFGHIJKLMNOP';
function node(tag,attrs={},text){
  const n=document.createElement(tag);
  for(const [k,v] of Object.entries(attrs)) if(k==="class")n.className=v;else n.setAttribute(k,v);
  if(text!==undefined)n.textContent=text; return n;
}
function svg(tag,attrs={},text){
  const n=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);
  if(text!==undefined)n.textContent=text;return n;
}
function world(lat,lon){return [(lon+180)/360*16384,(1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2*16384];}
function mapPoint(p,c){const [x,y]=world(p.lat,p.lon),[x0,y0,x1,y1]=c.bounds;return {x:(x-x0)/(x1-x0)*c.width,y:(y-y0)/(y1-y0)*c.height};}
function inside(pt,c){return pt.x>=0&&pt.y>=0&&pt.x<c.width&&pt.y<c.height;}
function gridRef(pos,c){const p=mapPoint(pos,c);if(!inside(p,c))return null;return String.fromCharCode(65+Math.min(c.cols-1,Math.floor(p.x/c.width*c.cols)))+(1+Math.min(c.rows-1,Math.floor(p.y/c.height*c.rows)));}
function mapRefs(p){return state.config.maps.map(c=>{const ref=gridRef(p,c);return ref?(c.id==="U"?"Ü":c.id)+" "+ref:null;}).filter(Boolean);}
function sortCode(a,b){return categoryOrder.indexOf(a.code[0])-categoryOrder.indexOf(b.code[0]) || Number(a.code.slice(1))-Number(b.code.slice(1));}
function category(code){return state.config.categories.find(c=>c.letter===code[0]);}
function current(){return state.eligible.filter(p=>state.selected.has(p.id)).sort(sortCode);}
function status(p){return ({closed_for_trip:"Am Reisetermin geschlossen",seasonal_check:"Winteröffnung prüfen",reopening_check:"Wiedereröffnung prüfen",unconfirmed:"Öffnung unbestätigt",tide_check:"Gezeiten prüfen"}[p.trip_availability] || (p.review_status==="uncertain"?"Öffnung unbestätigt":""));}
function abbrev(s,max=130){s=String(s||"").replace(/\s+/g," ").trim();if(s.length<=max)return s;const cut=s.slice(0,max-1);return cut.slice(0,Math.max(cut.lastIndexOf(" "),max-12))+"…";}
function shortAddress(p){return (p.address||"").replace(/,?\s*Edinburgh\s*(EH\d{1,2}\s*\d[A-Z]{2})?\s*$/i,"").trim()||p.address||"Adresse online prüfen";}
function price(p){return p.breakfast_price || p.entry_or_experience_price || p.price_level || "";}
function selectedSnapshot(){try{localStorage.setItem(STORAGE,JSON.stringify([...state.selected]));}catch(e){}}
function updateStatus(){
  const cur=current(),approx=cur.filter(p=>p.quality==="approximate").length;
  $("selectionStatus").textContent=cur.length+" / "+state.config.max_selection+" ausgewählt · "+approx+" ungefähr";
  $("frontCount").textContent=cur.length+" Orte · "+approx+" ungefähr";
  $("backCount").textContent=cur.length+" Orte";
  $("outsideStatus").textContent=(state.items.length-state.eligible.length)+" Orte liegen außerhalb der drei Kartenausschnitte; sie bleiben in der Online-App verfügbar.";
}
function renderSelector(){
  if(!state.config)return;
  const root=$("selectorList"),search=$("searchBox").value.toLocaleLowerCase("de").trim();
  const prior=new Set([...root.querySelectorAll("details[open]")].map(d=>d.dataset.cat));
  root.replaceChildren();
  for(const cat of state.config.categories){
    const members=state.eligible.filter(p=>p.code[0]===cat.letter),shown=members.filter(p=>!search||[p.code,p.name,p.address,cat.label,...(p.tags||[])].join(" ").toLowerCase().includes(search));
    if(!shown.length)continue;
    const det=node("details");det.dataset.cat=cat.letter;det.open=Boolean(search)||prior.has(cat.letter);
    const summary=node("summary",{},cat.letter+" · "+cat.label+" ("+members.filter(p=>state.selected.has(p.id)).length+"/"+members.length+")");det.append(summary);
    for(const p of shown){
      const label=node("label",{class:"choice"});const checkbox=node("input",{type:"checkbox"});checkbox.checked=state.selected.has(p.id);
      checkbox.disabled=!checkbox.checked&&state.selected.size>=state.config.max_selection;
      checkbox.addEventListener("change",()=>{if(checkbox.checked){if(state.selected.size<state.config.max_selection)state.selected.add(p.id);}else state.selected.delete(p.id);selectedSnapshot();renderAll();});
      const code=node("strong",{},p.code);code.style.color=cat.color;
      label.append(checkbox,code,node("span",{},p.name));
      if(p.quality==="approximate"||status(p))label.append(node("small",{},[p.quality==="approximate"?"Lage ungefähr":"",status(p)].filter(Boolean).join(" · ")));
      det.append(label);
    }root.append(det);
  }
  if(!root.childElementCount)root.append(node("p",{},"Keine Treffer."));
}
function overlaps(a,b){return a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y;}
function drawMap(c){
  const layer=$("map-"+c.id).querySelector(".map-overlay");layer.setAttribute("viewBox","0 0 "+c.width+" "+c.height);layer.setAttribute("preserveAspectRatio","none");layer.replaceChildren();
  const cur=current();
  const allPoints=cur.map(p=>({p,pt:mapPoint(p,c)})).filter(a=>inside(a.pt,c));
  const hotel={id:"hotel",code:"H0",name:"Dorstan House",quality:state.config.hotel.quality,...state.config.hotel};
  const hp=mapPoint(hotel,c);if(inside(hp,c))allPoints.unshift({p:hotel,pt:hp});
  // On the walking overview, avoid repeating large badges for places already
  // labelled in an enlarged map. The actual geographic anchors stay visible.
  // The hotel is deliberately labelled on every map that contains it.
  const detailMaps=state.config.maps.filter(d=>d.id!=="U");
  const overviewOnlyDot=a=>c.id==="U"&&a.p.code!=="H0"&&detailMaps.some(d=>inside(mapPoint(a.p,d),d));
  const smallPoints=allPoints.filter(overviewOnlyDot);
  const points=allPoints.filter(a=>!overviewOnlyDot(a));
  const detailDots=svg("g",{"aria-label":"Orte mit Kennung in den Detailkarten"});
  for(const {p,pt} of smallPoints){
    const col=category(p.code).color,approx=p.quality==="approximate";
    const dot=svg("circle",{cx:pt.x,cy:pt.y,r:approx?2.05:1.75,fill:approx?"#fff":col,stroke:approx?col:"#fff","stroke-width":approx?".8":".55","data-overview-dot":p.code,"data-id":p.id});
    dot.append(svg("title",{},p.code+" "+p.name+" (Kennung in D1/D2)"+(approx?" · Lage ungefähr":"")));
    detailDots.append(dot);
  }
  // Detail frames on overview: thin distinctive outline, not blocking street names.
  if(c.id==="U"){
    for(const d of state.config.maps.filter(d=>d.id!=="U")){
      const [x0,y0,x1,y1]=d.bounds,[a,b,e,f]=c.bounds;
      const x=(x0-a)/(e-a)*c.width,y=(y0-b)/(f-b)*c.height,w=(x1-x0)/(e-a)*c.width,h=(y1-y0)/(f-b)*c.height;
      layer.append(svg("rect",{x,y,width:w,height:h,fill:"none",stroke:"#386e78","stroke-width":"1.55","stroke-dasharray":"7 4",opacity:".83"}));
      const xx=Math.max(15,Math.min(c.width-30,d.id==="D2"?x+w-30:x+8)),yy=Math.max(18,Math.min(c.height-16,d.id==="D2"?y+h-12:y+18));
      layer.append(svg("text",{x:xx,y:yy,fill:"#315964","font-family":"Arial,sans-serif","font-weight":"bold","font-size":"13",stroke:"#fff","stroke-width":"3","paint-order":"stroke"},d.id));
    }
  }
  // Protected north arrow and scale bar rectangles.
  const protectedBoxes=[{x:c.width-50,y:4,w:46,h:51},{x:7,y:c.height-36,w:c.scale_px+24,h:30}];
  const taken=[...protectedBoxes];
  const lines=svg("g",{"stroke-linecap":"round"}),dots=svg("g"),labels=svg("g");
  // Densest clusters first so crowded points get room for labels. H0 always first.
  const dens=a=>points.reduce((s,b)=>s+(Math.hypot(a.pt.x-b.pt.x,a.pt.y-b.pt.y)<48?1:0),0);
  points.sort((a,b)=>(a.p.code==="H0"?-1:b.p.code==="H0"?1:dens(b)-dens(a))||sortCode(a.p,b.p));
  const arranged=[];
  for(const {p,pt} of points){
    const compact=c.id==="U"&&p.code!=="H0";
    const w=p.code==="H0"?33:compact?Math.max(23,12+p.code.length*4.8):Math.max(28,16+p.code.length*5.4),h=compact?15:19;
    const font=compact?10.7:13;
    let best=null,bestCost=Infinity;
    // actual point always unchanged; displace the label only.
    for(const radius of [10,17,26,38,53,70,90,120,155,205,260,330]){
      for(let deg=0;deg<360;deg+=30){
        const r=deg*Math.PI/180;const box={x:pt.x+Math.cos(r)*radius-w/2,y:pt.y+Math.sin(r)*radius-h/2,w,h};
        if(box.x<13||box.y<15||box.x+w>c.width-13||box.y+h>c.height-15||taken.some(a=>overlaps(box,a)))continue;
        // Don't position a label over any true location or over a leader endpoint.
        if(allPoints.some(q=>q.p.id!==p.id&&overlaps(box,{x:q.pt.x-3,y:q.pt.y-3,w:6,h:6})))continue;
        const cx=box.x+w/2,cy=box.y+h/2;
        let crossing=0;
        for(const a of arranged){
          // Favor short leaders and avoiding already placed label rectangles.
          const mx=(cx+pt.x)/2,my=(cy+pt.y)/2;
          if(mx>a.box.x&&mx<a.box.x+a.box.w&&my>a.box.y&&my<a.box.y+a.box.h)crossing+=10;
        }
        const cost=radius+crossing+(deg===0||deg===180?0:1);
        if(cost<bestCost){best=box;bestCost=cost;}
      }
      if(best&&radius>bestCost+10)break;
    }
    // A dense cluster may need a distant empty label slot. Never overlap labels.
    if(!best){
      for(let y=16;y<c.height-h-15&&!best;y+=h+2)for(let x=14;x<c.width-w-13;x+=w+2){
        const b={x,y,w,h};if(!taken.some(a=>overlaps(b,a))&&!allPoints.some(q=>overlaps(b,{x:q.pt.x-3,y:q.pt.y-3,w:6,h:6}))){best=b;break;}
      }
    }
    if(!best)throw new Error("Keine freie Kennung für "+p.code+" auf "+c.id+". Bitte Auswahl verkleinern.");
    const cat=p.code==="H0"?{color:"#173f43"}:category(p.code),col=cat.color;
    taken.push({x:best.x-1,y:best.y-1,w:best.w+2,h:best.h+2});arranged.push({box:best,pt});
    const ax=Math.max(best.x,Math.min(best.x+best.w,pt.x)),ay=Math.max(best.y,Math.min(best.y+best.h,pt.y));
    lines.append(svg("line",{x1:pt.x,y1:pt.y,x2:ax,y2:ay,stroke:"#fff","stroke-width":"2.8"}),svg("line",{x1:pt.x,y1:pt.y,x2:ax,y2:ay,stroke:col,"stroke-width":"1.2"}));
    dots.append(svg("circle",{cx:pt.x,cy:pt.y,r:p.code==="H0"?4.4:compact?2.5:2.9,fill:p.quality==="approximate"?"#fff":col,stroke:p.quality==="approximate"?col:"#fff","stroke-width":"1.5"}));
    const g=svg("g",{"data-code":p.code,"data-id":p.id});g.append(svg("title",{},p.code+" "+p.name+(p.quality==="approximate"?" (ungefähre Lage)":"")));
    g.append(svg("rect",{x:best.x,y:best.y,width:best.w,height:best.h,rx:3.1,fill:p.code==="H0"?"#173f43":"#fffef7",stroke:col,"stroke-width":p.code==="H0"?1.8:compact?1.2:1.55,"stroke-dasharray":p.quality==="approximate"?"3 2":"none"}));
    g.append(svg("text",{x:best.x+best.w/2,y:best.y+best.h/2+0.5,"font-family":"Arial,sans-serif","font-size":font,"font-weight":"bold","text-anchor":"middle","dominant-baseline":"central",fill:p.code==="H0"?"#fff":"#1d2c31"},p.code));labels.append(g);
  }
  layer.append(detailDots,lines,dots,labels);
  const nx=c.width-26,ny=18;
  layer.append(svg("rect",{x:nx-17,y:4,width:34,height:46,rx:3,fill:"#fffef7",opacity:".94",stroke:"#687c7e","stroke-width":".7"}),
    svg("text",{x:nx,y:15,"font-family":"Arial,sans-serif","font-size":"12","font-weight":"bold","text-anchor":"middle",fill:"#172d35"},"N"),
    svg("path",{d:"M"+nx+","+(ny+1)+" L"+(nx-8)+","+(ny+24)+" L"+nx+","+(ny+18)+" L"+(nx+8)+","+(ny+24)+" Z",fill:"#233d43"}));
  const x=12,y=c.height-17,s=c.scale_px;
  layer.append(svg("rect",{x:x-5,y:y-17,width:s+22,height:29,rx:2,fill:"#fffef7",opacity:".96",stroke:"#78898a","stroke-width":".7"}),
    svg("rect",{x,y,width:s/2,height:4,fill:"#253b41"}),svg("rect",{x:x+s/2,y,width:s/2,height:4,fill:"#fff",stroke:"#253b41","stroke-width":"1"}),
    svg("text",{x,y:y-4,"font-family":"Arial,sans-serif","font-size":"10",fill:"#172d35"},"0"),
    svg("text",{x:x+s,y:y-4,"font-family":"Arial,sans-serif","font-size":"10","text-anchor":"end",fill:"#172d35"},c.scale_m+" m"));
  return points.map(x=>x.p.code);
}
function compactHours(p){
  let h=String(p.hours_snapshot||"Zeiten online prüfen").replace(/Täglich/gi,"tägl.").replace(/Erwachsene/gi,"Erw.").replace(/letzter Einlass/gi,"Einlass").replace(/Vor[- ]Ort[- ]Zeiten prüfen/gi,"vor Ort prüfen").replace(/vor Besuch prüfen/gi,"prüfen").replace(/Betreiberseite/gi,"Website").replace(/Uhr/g,"").trim();
  // Avoid cutting through a time range: for verbose information retain an
  // explicit instruction to consult the online entry rather than invent hours.
  if(h.length>77){
    const first=h.split(/;| · /)[0].trim();
    h=first.length<=58 ? first+"; Details online" : "Zeiten / Details online prüfen";
  }
  return h;
}
function directoryEntry(p){
  const e=node("article",{class:"entry","data-code":p.code});
  const t=node("div",{class:"entry-title"}),badge=node("span",{class:"entry-code"},p.code);
  badge.style.color=category(p.code).color;t.append(badge,node("span",{class:"entry-name"},p.name));e.append(t);
  const refs=mapRefs(p); // lead with the enlarged map bearing the actual badge
  const best=refs.filter(r=>r.startsWith("D")).slice(0,1);
  const ref=best.concat(refs.filter(r=>r.startsWith("Ü"))).join(" · ");
  const where=node("div",{class:"entry-line entry-where"});
  where.append(node("strong",{class:"entry-ref"},ref+(p.quality==="approximate"?" ○":"")+" · "),document.createTextNode(abbrev(shortAddress(p),80)));e.append(where);
  const h=compactHours(p),pr=abbrev(price(p),38);
  e.append(node("div",{class:"entry-line entry-hours"},[h,pr].filter(Boolean).join(" · ")));
  const flags=[status(p),p.primary_category==="pub"&&p.code[0]!=="A"?"Pub":"",p.food_available&&p.primary_category==="pub"?"Essen":"",p.tags?.includes("live_music")&&p.code[0]!=="F"?"Live-Musik":"",p.tags?.includes("near_hotel")?"B&B–City":""].filter(Boolean);
  if(flags.length)e.append(node("div",{class:"entry-line"+(status(p)?" entry-alert":"")},abbrev(flags.join(" · "),75)));
  return e;
}
function drawDirectory(){
  const list=current(),root=$("directoryPanels");root.replaceChildren();
  // Measure entries at the actual print column width, then balance their heights
  // across all sixteen columns while preserving the ordered category index.
  const measure=node("div",{class:"entry-col measure-col"});document.body.append(measure);
  const entries=list.map(p=>{const el=directoryEntry(p);measure.append(el);return {p,el,h:el.getBoundingClientRect().height+3.4};});
  const bins=Array.from({length:16},()=>[]);
  const caps=Array.from({length:16},(_,i)=>(i<4||i>=12)?286:358);
  const sum=entries.reduce((a,b)=>a+b.h,0);
  const fill=sum/caps.reduce((a,b)=>a+b,0);
  // Dynamic programming balances the actual measured height across the four
  // unequal fold rows. It avoids putting the short last row over capacity.
  const dp=Array.from({length:17},()=>Array(entries.length+1).fill(Infinity));
  const prev=Array.from({length:17},()=>Array(entries.length+1).fill(-1));
  dp[0][0]=0;
  for(let bin=0;bin<16;bin++)for(let start=0;start<=entries.length;start++){
    if(!Number.isFinite(dp[bin][start]))continue;
    let h=0;
    for(let end=start;end<=entries.length;end++){
      if(end>start)h+=entries[end-1].h;
      const over=Math.max(0,h-caps[bin]);
      if(over>130)break;
      const score=dp[bin][start]+Math.pow(h/caps[bin]-fill,2)+over*over*10;
      if(score<dp[bin+1][end]){dp[bin+1][end]=score;prev[bin+1][end]=start;}
    }
  }
  let end=entries.length;
  for(let bin=15;bin>=0;bin--){
    const start=prev[bin+1][end];
    if(start<0){bins[bin]=[];continue;}
    bins[bin]=entries.slice(start,end);end=start;
  }
  // In pathological overlong selections, retain every entry and let the
  // layout guard explicitly prevent a clipped print rather than losing data.
  if(end>0)bins[0]=entries.slice(0,end).concat(bins[0]);
  measure.remove();
  for(let i=0;i<8;i++){
    const pair=bins.slice(2*i,2*i+2),items=pair.flat(),panel=node("section",{class:"directory-panel"});
    const range=items.length?items[0].p.code+"–"+items[items.length-1].p.code:"Notizen";
    const cats=[...new Set(items.map(x=>x.p.code[0]))].map(l=>category(l).label).join(" · ");
    const heading=node("div",{class:"panel-heading"});heading.append(node("span",{},range),node("span",{},abbrev(cats,62)));panel.append(heading);
    const cols=node("div",{class:"panel-cols"});
    for(const group of pair){const col=node("div",{class:"entry-col"});for(const item of group)col.append(item.el);cols.append(col);}
    if(!items.length)panel.append(node("p",{class:"empty-panel"},"Platz für eigene Notizen."));
    panel.append(cols);root.append(panel);
  }
}
function drawLegend(){
  const root=$("frontLegend");root.replaceChildren();
  for(const c of state.config.categories){const item=node("div",{class:"legend-item"}),badge=node("span",{class:"legend-code"},c.letter);badge.style.color=c.color;item.append(badge,node("span",{},c.label));root.append(item);}
}
function checkLayout(){
  const bad=[...document.querySelectorAll(".directory-panel,.entry-col,.half")].filter(e=>e.scrollHeight>e.clientHeight+3||e.scrollWidth>e.clientWidth+3);
  if(bad.length){$("loadStatus").textContent="Einige Inhalte sind zu lang. Bitte weniger Orte wählen; der Druck ist gesperrt."; $("loadStatus").className="error";return false;}return true;
}
function renderAll(){
  updateStatus();renderSelector();drawDirectory();
  try{
    const drawn=new Set(state.config.maps.flatMap(drawMap));
    if(current().some(p=>!drawn.has(p.code)))throw Error("Mindestens eine Kennung fehlt auf der Karte.");
    if(!state.mapsReady){$("printBtn").disabled=true;return;}
    state.printOK=checkLayout();
    if(state.printOK){$("loadStatus").textContent="Druckansicht bereit · "+current().length+" Orte · 2 A3-Seiten."; $("loadStatus").className="";}
    $("printBtn").disabled=!state.printOK||!current().length;
  }catch(e){state.printOK=false;$("printBtn").disabled=true;$("loadStatus").textContent=e.message;$("loadStatus").className="error";}
}
async function loadAsset(c){
  const img=$("map-"+c.id).querySelector(".base-map");
  // Assets are local SVG vectors; no external tile server required when printing.
  img.src=c.asset;await img.decode();
}
async function init(){
  const [m,c]=await Promise.all([fetch("data/edinburgh_master_v1_2.json").then(r=>{if(!r.ok)throw Error("POI-Daten fehlen.");return r.json();}),fetch("data/print-guide.json").then(r=>{if(!r.ok)throw Error("Druckdaten fehlen.");return r.json();})]);
  state.master=m;state.config=c;
  state.items=m.pois.filter(p=>c.registry[p.id]&&c.positions[p.id]).map(p=>({...p,...c.positions[p.id],code:c.registry[p.id]}));
  state.eligible=state.items.filter(p=>c.maps.some(a=>gridRef(p,a))).sort(sortCode);
  let desired=c.default_ids;
  try{const saved=localStorage.getItem(STORAGE);if(saved){const val=JSON.parse(saved);if(Array.isArray(val))desired=val;}}catch(e){}
  state.selected=new Set(desired.filter(id=>state.eligible.some(p=>p.id===id)).slice(0,c.max_selection));
  drawLegend();renderAll();await Promise.all(c.maps.map(loadAsset));await document.fonts.ready;
  state.mapsReady=true;renderAll();
}
$("searchBox").addEventListener("input",renderSelector);
$("resetBtn").addEventListener("click",()=>{if(!state.config)return;state.selected=new Set(state.config.default_ids);selectedSnapshot();renderAll();});
$("clearBtn").addEventListener("click",()=>{if(!state.config)return;state.selected.clear();selectedSnapshot();renderAll();});
$("printBtn").addEventListener("click",()=>{if(state.mapsReady&&state.printOK&&current().length)window.print();});
window.addEventListener("beforeprint",()=>{if(state.mapsReady)renderAll();});
init().catch(e=>{$("loadStatus").className="error";$("loadStatus").textContent="Druckansicht konnte nicht vollständig geladen werden: "+e.message;$("printBtn").disabled=true;console.error(e);});
