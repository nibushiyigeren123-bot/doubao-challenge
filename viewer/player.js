const arena=new Arena($("arena"));
let game=null, position=0, index=-1, playing=false, lastTime=0, currentCategory="death";
let loaded=0, previousFrame=-1, lastActive=-2, rows=[], scrollAt=0;
const setText=(id,value)=>{
  const e=$(id),text=String(value);
  if(e.textContent!==text) e.textContent=text;
};

function listGames(){
  $("matches").replaceChildren(...games.map((g,i)=>{
    const label=String(i+1).padStart(2,"0")+"   "+g.title;
    const option=new Option(label,i);option.title=g.title;
    return option;
  }));
  $("matches").disabled=!games.length;
  $("matches").value=String(index);
  $("prev").disabled=index<=0;
  $("next").disabled=index>=games.length-1;
}
function hint(message){
  $("hint").hidden=!message;
  setText("hint",message||"");
}
async function loadGame(id){
  const chosen=games[id],ticket=++loaded;
  if(!chosen)return;
  pause();
  hint("正在读取回放…");
  try{
    let body;
    if(chosen.file) body=await chosen.file.text();
    else{
      if(typeof DecompressionStream==="undefined") throw Error("请使用新版 Edge 或 Chrome 打开，或直接导入 TXT");
      const bytes=Uint8Array.from(atob(chosen.gzip),ch=>ch.charCodeAt(0));
      const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
      body=await new Response(stream).text();
    }
    if(ticket!==loaded)return;
    const g=parseReplay(body);
    game=g;index=id;position=0;
    arena.load(g);
    listGames();
    $("matches").title=chosen.title;
    setText("matchName",chosen.title);
    document.title=chosen.title+" · 克隆挑战";
    $("scrub").max=String(g.end);
    setText("map",g.map==="caldera"?"火山口":g.map==="rim"?"环火台":g.map);
    setText("seed","种子 "+g.seed);
    setText("seat","主角 #"+g.hero);
    setText("solo",g.solo);setText("clones",g.foe);
    $("solo").title="主角 #"+g.hero+" · "+g.players[g.hero].name;
    $("clones").title="克隆队 · "+(g.n-1)+" 人";
    setText("duration",seconds(g.end));setText("digest",g.digest);
    setText("index","场次 "+(id+1)+" / "+games.length);
    setText("otherLabel",g.other?"环境出局":"无归属跌落");
    for(const [k,key] of ["soloErr","foeErr"].entries()){
      setText(key,g.faultTotals[k]);
      $(key).classList.toggle("amber",g.faultTotals[k]>0);
    }
    const verdict=g.verdict+(g.reason==="limit"?" · 步数上限":"");
    setText("final",verdict);
    $("final").className=g.winner<0?"":g.winner===g.players[g.hero].team?"mint":"red";
    selectCategory("death");
    previousFrame=-1;
    hint("");render();
  }catch(error){
    if(ticket!==loaded)return;
    hint("读取失败 · "+error.message);
    $("matches").value=String(index);
  }
}
function importFiles(files){
  if(!files.length)return;
  const first=games.length;
  for(const file of files) games.push({title:file.name.replace(/\.[^.]+$/,""),file});
  listGames();loadGame(first);
}

function selectCategory(category){
  if(!game)return;
  currentCategory=category;lastActive=-2;scrollAt=0;
  for(const btn of document.querySelectorAll("[data-category]")){
    btn.setAttribute("aria-pressed",String(category===btn.dataset.category));
  }
  const dest=$("events");
  dest.replaceChildren();
  if(category==="fault"){
    const p=document.createElement("p");
    p.textContent="全场超时 · 主角 "+game.timeouts[0]+" 次，对手 "+game.timeouts[1]+" 次";
    dest.appendChild(p);
  }
  rows=game.logs[category].map(row=>{
    const button=document.createElement("button");
    button.title=row.tip||"第 "+(row.t-1)+" 步结算 · "+row.detail;
    for(const [tag,value] of [["time",seconds(row.t)+"s"],["em",row.label],["span",row.detail]]){
      const el=document.createElement(tag);
      if(tag==="em")el.className=row.cls;
      el.textContent=value;
      button.appendChild(el);
    }
    button.onclick=()=>{pause();seek(row.t)};
    dest.appendChild(button);
    return button;
  });
  if(!rows.length){
    const p=document.createElement("p");
    p.textContent=category==="fault"?"本场双方均无故障":"本场无对应事件";
    dest.appendChild(p);
  }
  dest.scrollTop=0;updateLog();
}
function updateLog(){
  const logs=game.logs[currentCategory];
  let i=logs.findLastIndex(e=>e.t<=position);
  if(i===lastActive)return;
  const start=lastActive===-2?0:Math.max(0,Math.min(lastActive,i));
  const end=lastActive===-2?rows.length:Math.max(lastActive,i)+1;
  for(let k=start;k<end;k++)rows[k].classList.toggle("future",k>i);
  for(const k of [lastActive,i]){
    if(k<0)continue;
    for(let j=k;j>=0&&logs[j].t===logs[k].t;j--)rows[j].classList.toggle("active",k===i);
  }
  lastActive=i;
  const box=$("events");
  if(performance.now()>scrollAt){
    if(i<=0)box.scrollTop=0;
    else{
      const y=rows[i].getBoundingClientRect().top-box.getBoundingClientRect().top;
      if(y<0||y+40>box.clientHeight)box.scrollTop+=y-35*Math.floor(box.clientHeight*.36/35)-6;
    }
  }
}

function chart(){
  const {ctx:c,w,h}=surface($("chart")),g=game;
  const x=t=>4+(w-8)*t/Math.max(1,g.end),y=a=>h-5-(h-10)*a/(g.n-1);
  c.clearRect(0,0,w,h);
  c.setLineDash([3,4]);
  for(const level of [0,.5,1])line(c,1,y(level*(g.n-1)),w-1,y(level*(g.n-1)),"#344559");
  c.setLineDash([]);
  const path=new Path2D();path.moveTo(x(0),y(g.frames[0].alive));
  for(let t=1;t<=g.end;t++){
    if(g.frames[t].alive!==g.frames[t-1].alive){
      path.lineTo(x(t),y(g.frames[t-1].alive));
      path.lineTo(x(t),y(g.frames[t].alive));
    }
  }
  path.lineTo(x(g.end),y(g.frames[g.end].alive));
  c.lineWidth=1.6;c.strokeStyle="#e48375";c.stroke(path);
  const fill=c.createLinearGradient(0,0,0,h);
  fill.addColorStop(0,"#ff766c57");fill.addColorStop(1,"#ff806c06");
  path.lineTo(w-4,h-4);path.lineTo(4,h-4);path.closePath();
  c.fillStyle=fill;c.fill(path);
  const cursor=x(position);
  line(c,cursor,1,cursor,h-1,"#ebf9ffab");
  ring(c,cursor,y(g.frames[Math.floor(position)].alive),3,C.white,C.ink);
}
function progress(){
  const {ctx:c,w,h}=surface($("progress")),g=game;
  c.clearRect(0,0,w,h);
  const x=t=>7+(w-14)*t/Math.max(1,g.end),y=h*.5;
  c.lineCap="round";line(c,7,y,w-7,y,"#354459",4);
  if(position>0)line(c,7,y,x(position),y,C.mint,4);
  for(const e of g.logs.death){
    if(e.cls==="mint"||e.cls==="red"){
      const k=x(e.t);
      shape(c,[[k-3,2],[k+3,2],[k,6]],C[e.cls]);
    }
  }
  for(const e of g.logs.fault){
    line(c,x(e.t),h-6,x(e.t),h-3,C.sand,2);
  }
  ring(c,x(position),y,6,C.mint,"#143f42",1.5);
}
function render(){
  if(!game)return;
  arena.draw(position);
  const t=Math.floor(position),g=game;
  if(previousFrame!==t){
    previousFrame=t;
    const f=g.frames[t],a=f.actors[g.hero],d=f.darts[g.hero];
    $("scrub").value=String(t);
    $("scrub").setAttribute("aria-valuetext",seconds(t)+" 秒，第 "+t+" 步");
    setText("one",a[0]);setText("alive",f.alive);
    setText("remaining",f.alive+" / "+(g.n-1));
    ["kills","friendly","falls"].forEach((key,i)=>setText(key,f.counts[i]));
    setText("step","第 "+t+" 步");
    setText("status",!a[0]?"主角出局":"主角 · "+motion(a,g.cfg)+" / "+dartState[d[0]]);
    $("final").hidden=t!==g.end;
    const wave=g.waves[f.warn];
    const warn=f.warn>=0&&Number.isFinite(wave);
    setText("wave",warn ? "第 "+(f.warn+1)+" 波塌陷 · "+seconds(wave-t)+" s" :
      g.waves.length ? "已塌陷 "+f.fallen+" / "+g.waves.length : "无塌陷");
    $("collapse").classList.toggle("warn",warn);
    updateLog();
  }
  setText("elapsed",seconds(position)); chart();progress();
}
function seek(t){
  if(!game)return;
  position=clamp(t,0,game.end);
  lastTime=performance.now();
  hint("");render();
}
let request;
function tick(now){
  if(!playing)return;
  const dt=Math.max(0,(now-lastTime)/1000);
  lastTime=now;
  position=Math.min(game.end,position+dt*TPS*Number($("speed").value));
  render();
  if(position>=game.end) pause();
  else request=requestAnimationFrame(tick);
}
function pause(){
  playing=false;
  cancelAnimationFrame(request);
  $("play").querySelector("use").setAttribute("href","#playIcon");
  $("play").setAttribute("aria-label","播放");
}
function toggle(){
  if(game&&!$("hint").hidden)hint("");
  if(!game||playing){pause();return}
  if(position>=game.end)seek(0);
  playing=true; lastTime=performance.now();
  $("play").querySelector("use").setAttribute("href","#pauseIcon");
  $("play").setAttribute("aria-label","暂停");
  request=requestAnimationFrame(tick);
}
function step(delta){
  pause();
  seek(Math.floor(position)+delta);
}
$("play").onclick=$("arena").onclick=toggle;
$("restart").onclick=()=>{pause();seek(0)};
$("back").onclick=()=>step(-1);
$("forward").onclick=()=>step(1);
$("scrub").oninput=event=>{pause();seek(+event.target.value)};
$("chart").onclick=event=>{
  if(!game)return;
  pause(); seek(Math.round((event.offsetX-4)/($("chart").clientWidth-8)*game.end));
};
$("chart").onpointermove=event=>{
  if(!game)return;
  const t=clamp(Math.round((event.offsetX-4)/($("chart").clientWidth-8)*game.end),0,game.end);
  $("chart").title=seconds(t)+" 秒 · 对手存活 "+game.frames[t].alive+" 人";
};
$("prev").onclick=()=>loadGame(index-1);
$("next").onclick=()=>loadGame(index+1);
$("matches").onchange=event=>loadGame(+event.target.value);
$("load").onclick=()=>$("files").click();
$("help").onclick=()=>{pause();$("guide").showModal()};
$("files").onchange=event=>{importFiles(event.target.files);event.target.value=""};
$("events").onwheel=$("events").ontouchstart=()=>{scrollAt=performance.now()+2500};
for(const btn of document.querySelectorAll("[data-category]")){
  btn.onclick=()=>selectCategory(btn.dataset.category);
}
$("faults").onclick=()=>selectCategory("fault");
window.ondragover=event=>{event.preventDefault();$("drop").hidden=false};
window.ondragleave=event=>{if(!event.relatedTarget)$("drop").hidden=true};
window.ondrop=event=>{event.preventDefault();$("drop").hidden=true;importFiles(event.dataTransfer.files)};
window.onkeydown=event=>{
  if(!game||$("guide").open||event.altKey||event.ctrlKey||event.metaKey||event.target.tagName==="SELECT")return;
  switch(event.code){
    case "Space": if(!event.repeat)toggle();break;
    case "Home": pause();seek(0);break;
    case "End": pause();seek(game.end);break;
    case "ArrowLeft": step(event.shiftKey?-TPS:-1);break;
    case "ArrowRight": step(event.shiftKey?TPS:1);break;
    default:return;
  }
  event.preventDefault();
};
document.onvisibilitychange=()=>{if(document.hidden)pause()};
new ResizeObserver(()=>render()).observe($("stage"));
function matchFromHash(){
  const n=Number(location.hash.slice(1));
  return Number.isInteger(n)&&n>0&&n<=games.length?n-1:0;
}
window.onhashchange=()=>{if(games.length)loadGame(matchFromHash())};
pause();listGames();
if(games.length) loadGame(matchFromHash());
else hint("导入或拖入本地 TXT 回放");

