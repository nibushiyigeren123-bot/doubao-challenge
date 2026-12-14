const $=id=>document.getElementById(id);
const fields=["all","caldera","rim"];
const titles={all:"双图总榜",caldera:"火山口",rim:"环火台"};
const entries=board.entries;
const num=value=>Number(value).toLocaleString("en-US",{maximumFractionDigits:0});
const percent=v=>(v*100).toFixed(1)+"%";
const episode=e=>e.ep===11?"第 11 集 · 个人版":"第 12 集 · 团队版";
const accent={all:"var(--mint)",caldera:"var(--hot)",rim:"var(--cool)"};
const el=(name,text,cls)=>{
  const element=document.createElement(name);
  if(text!==undefined)element.textContent=text;
  if(cls)element.className=cls;
  return element;
};
let selected="all";
let comparing=false;
const hasControls=entries.some(e=>e.caldera.control||e.rim.control);
const metrics=[
  {key:"kills",name:"击杀",direction:1,order:"击杀增加最多"},
  {key:"timeouts",name:"超时次数",direction:-1,order:"超时减少最多"},
  {key:"retired",name:"停机数",direction:-1,order:"停机减少最多"},
];
function revision(stages){
  if(!stages.every(v=>v.control))return null;
  return Object.fromEntries(metrics.map(({key})=>{
    const before=stages.reduce((n,v)=>n+v.control.results.solo[key],0);
    const after=stages.reduce((n,v)=>n+v.results.solo[key],0);
    return [key,{before,after,change:after-before}];
  }));
}
const totals={};
function collect(e,field){
  const stages=field==="all"?[e.caldera,e.rim]:[e[field]];
  const sum=fn=>stages.reduce((s,k)=>s+fn(k),0);
  const stat=key=>sum(k=>k.results[key]);
  const role=(side,key)=>sum(k=>k.results[side][key]);
  const games=sum(k=>k.games), kills=role("solo","kills"), wins=stat("wins");
  return {e,stages,games,kills,wins,rate:wins/games,average:kills/games,role,stat,revision:revision(stages),
    caldera:field==="all"?e.caldera.results.solo.kills:stat("left"),
    rim:field==="all"?e.rim.results.solo.kills:stat("right"),
    losses:stat("losses"),draws:stat("draws"),
    best:Math.max(...stages.map(k=>k.results.best)),
    solo:role("solo","timeouts"),enemy:role("enemy","timeouts"),
    stopped:role("solo","retired"),enemyStopped:role("enemy","retired"),
    clean:role("solo","fault_games")===0,both:stat("clean_games")===games,
    limited:sum(k=>k.limited),telemetry:sum(k=>k.telemetry_games)};
}
function init(){
  $("trial").hidden=!board.preview;
  if(board.preview) document.title="试赛检查 · "+document.title;
  for(const field of fields){
    const ordered=entries.map(e=>collect(e,field)).sort((a,b)=>b.kills-a.kills);
    ordered.forEach((s,i)=>{s.rank=i>0&&ordered[i-1].kills===s.kills?ordered[i-1].rank:i+1});
    totals[field]=ordered;
    const leaders=ordered.filter(v=>v.rank===1);
    const winner=leaders[0];
    const b=document.querySelector('[data-field="'+field+'"]');
    const name=el("div");
    if(leaders.length===1){
      name.append(el("b",winner.e.name),el("small",episode(winner.e)));
    }else{
      name.append(el("b",leaders.length+" 份程序并列第一"),el("small","见下方名次"));
    }
    b.querySelector(".best").append(el("strong",num(winner.kills)),el("small","击杀 · "+(leaders.length===1?"第一名":"并列第一")),name);
    b.title="查看"+titles[field]+"，击杀第一为 "+leaders.map(s=>s.e.name+" "+episode(s.e)).join("、");
    b.onclick=()=>selectField(field);
  }
  const personal=entries.filter(e=>e.ep===11).length;
  const games=totals.all.reduce((sum,s)=>sum+s.games,0);
  $("meta").textContent=personal+" 份个人版　"+(entries.length-personal)+" 份团队版　共 "+num(games)+" 局";
  if(hasControls){
    $("modes").hidden=false;
    const before=entries.reduce((n,e)=>n+(e.caldera.control?.games||0)+(e.rim.control?.games||0),0);
    const label=board.preview?"修后":"正赛";
    $("meta").textContent=personal+" 份个人版　"+(entries.length-personal)+" 份团队版　"+label+" "+num(games)+" 局 · 对照 "+num(before)+" 局";
    $("official").textContent=label;
    $("official").onclick=()=>setComparison(false);
    $("compare").onclick=()=>setComparison(true);
    for(const m of metrics){
      const o=new Option(m.order,"delta-"+m.key);
      o.hidden=true;$("order").append(o);
    }
  }
  for(const id of ["version","result","order","issues"]) $(id).onchange=render;
  $("search").oninput=$("minimum").oninput=render;
  $("reset").onclick=()=>{
    for(const id of ["search","version","result","issues","minimum"]) $(id).value="";
    setComparison(false);selectField("all");
  };
  $("info").onclick=()=>{
    $("title").textContent="计分与赛制";
    $("inside").replaceChildren($("description").content.cloneNode(true));
    $("inside").querySelector(".controlHelp").hidden=!hasControls;
    showDialog();
  };
  $("details").onclick=e=>{
    const box=$("details").getBoundingClientRect();
    if(e.target===$("details")&&(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom))$("details").close();
  };
  for(const th of document.querySelectorAll("th[data-sort]")){
    th.querySelector("button").onclick=()=>{$("order").value=th.dataset.sort;render()};
  }
  selectField("all");
}

function setComparison(enabled){
  comparing=enabled&&hasControls;
  $("official").setAttribute("aria-pressed",String(!comparing));
  $("compare").setAttribute("aria-pressed",String(comparing));
  $("comparison").hidden=$("compareNote").hidden=!comparing;
  $("ranking").hidden=comparing;
  for(const opt of $("order").options){
    if(opt.value.startsWith("delta-"))opt.hidden=!comparing;
  }
  selectField(selected);
}
function selectField(field){
  selected=field;
  $("order").value="kills";
  for(const b of document.querySelectorAll("#leaders button"))b.setAttribute("aria-pressed",String(field===b.dataset.field));
  $("scope").textContent=field==="all"?"双图总榜":titles[field]+"击杀榜";
  $("ranking").style.setProperty("--accent",accent[field]);
  $("comparison").style.setProperty("--accent",accent[field]);
  const games=[...new Set(totals[field].map(s=>s.games))];
  const count=games.length===1?"每份 "+games[0]+" 局":"按各自实际局数统计";
  $("schedule").textContent=count+(board.preview?" · 试赛样本":" · 种子 1 至 32，左右换边");
  if(comparing){
    const group=games.length===1?"每份修前、修后各 "+games[0]+" 局":"按各自实际局数对照";
    $("schedule").textContent=group+(board.preview?" · 同种子换边 · 试赛样本":" · 同种子 1 至 32，左右换边");
  }
  const labels=field==="all"?["火山口","环火台"]:["左侧击杀","右侧击杀"];
  for(const [i,key] of ["caldera","rim"].entries()){
    document.querySelector('th[data-sort="'+key+'"] button').textContent=labels[i];
    document.querySelector('#order option[value="'+key+'"]').textContent=labels[i]+(field==="all"?"击杀":"")+"优先";
  }
  render();
}
function allowed(s){
  const word=$("search").value.trim().toLowerCase();
  if(word&&!(s.e.name+" "+s.e.key+" "+episode(s.e)).toLowerCase().includes(word))return false;
  if($("version").value&&s.e.ep!==Number($("version").value))return false;
  if(Number($("minimum").value)>s.best)return false;
  const result=$("result").value;
  if(result&&!({won:s.wins>s.losses,lost:s.wins<s.losses,same:s.wins===s.losses,
    none:!s.wins,perfect:s.wins===s.games})[result])return false;
  const issues=$("issues").value;
  if(issues&&!({safe:!s.solo,late:s.solo,stop:s.stopped,clean:s.clean,other:s.enemy,all:s.both})[issues])return false;
  return true;
}
function jumps(e,which,verbose=false){
  const actions=el("div",undefined,"jump");
  for(const field of fields.slice(1)){
    if(which!=="all"&&field!==which)continue;
    const stage=e[field];
    if(!stage.replay)continue;
    const a=el("a",verbose?titles[field]+" · "+stage.clones+" 人":String(stage.clones),"replay "+field);
    a.href=stage.replay;a.target="_blank";a.rel="noopener";
    a.title=e.name+" · "+episode(e)+" · "+titles[field]+"代表局回放";
    a.setAttribute("aria-label",a.title);
    actions.appendChild(a);
  }
  if(!actions.childElementCount) actions.appendChild(el("span","—","muted"));
  return actions;
}
function render(){
  const board=totals[selected],sort=$("order").value;
  const metric=metrics.find(m=>sort==="delta-"+m.key);
  const value=s=>metric?(s.revision?s.revision[metric.key].change*metric.direction:-Infinity):s[sort];
  const filtered=board.filter(allowed).sort((a,b)=>value(b)-value(a));
  const maximum=Math.max(1,...board.flatMap(v=>[v.caldera,v.rim]));
  for(const th of document.querySelectorAll("th[data-sort]")){
    if(th.dataset.sort===sort)th.setAttribute("aria-sort","descending");
    else th.removeAttribute("aria-sort");
  }
  $("shown").textContent="显示 "+filtered.length+" / "+board.length+" 份";
  $("empty").hidden=!!filtered.length;
  const rows=filtered.map(s=>{
    const r=el("tr");
    r.dataset.key=s.e.key;
    if(s.rank<=3)r.className="topRank";
    r.append(el("td",s.rank,"rank"));
    const player=el("td",undefined,"player");
    const b=el("button",s.e.name,"name");
    b.append(el("span",s.e.ep===11?"11 · 个人版":"12 · 团队版","version v"+s.e.ep));
    b.title="查看 "+s.e.name+" "+episode(s.e)+" 的详细数据";
    player.appendChild(b);r.append(player);
    r.onclick=event=>{if(!event.target.closest("a"))detail(s.e)};
    if(comparing){
      for(const metric of metrics){
        const cell=el("td",undefined,"metric");
        cell.append(changeLine(s,metric));r.append(cell);
      }
      const open=el("td",undefined,"openPair");
      open.appendChild(el("button",s.revision?"查看对照 ›":"查看详情 ›"));
      r.append(open);
      return r;
    }
    r.append(el("td",num(s.kills),"total"));
    for(const field of ["caldera","rim"]){
      const cell=el("td",num(s[field]),"split "+field);
      const bar=el("span",undefined,"bar"),paint=el("i");
      paint.style.width=100*s[field]/maximum+"%";
      bar.appendChild(paint);cell.appendChild(bar);r.append(cell);
    }
    r.append(el("td",s.average.toFixed(2),"average"),el("td",num(s.best),"peak"),
      el("td",num(s.wins),"wins"),el("td",percent(s.rate),"rate"));
    for(const [key,cls] of [["solo","fault"],["stopped","retired"],["enemy","fault"],["enemyStopped","retired"]]){
      const cell=el("td",num(s[key]),cls+((key==="solo"||key==="stopped")&&s[key]?" warning":""));
      cell.title=(key.startsWith("enemy")?"豆包队":"参赛选手")+(cls==="fault"?"超时次数":"异常停机数");
      r.append(cell);
    }
    const play=el("td",undefined,"play");
    play.appendChild(jumps(s.e,selected));r.appendChild(play);
    return r;
  });
  $(comparing?"comparisonBody":"body").replaceChildren(...rows);
}
function changeLine(s,metric){
  if(!s.revision)return el("span","—","muted");
  const {before,after,change}=s.revision[metric.key];
  const delta=change>0?"+"+num(change):change<0?"−"+num(-change):"0";
  const color=change===0?"same":change*metric.direction>0?"better":"worse";
  const line=el("span",undefined,"changeLine");
  line.title=metric.name+" · 修前 "+num(before)+" · 修后 "+num(after)+" · 变化 "+delta;
  line.append(el("span",num(before),"before"),el("span","→","arrow"),el("b",num(after),"after"),el("em",delta,color));
  return line;
}
function controlPanel(e,stats){
  const box=el("details",undefined,"controlPanel");
  box.open=comparing;
  box.appendChild(el("summary","修复前后 · 指标与同场回放"));
  const grid=el("table",undefined,"controlGrid");
  const heading=grid.createTHead().insertRow();
  heading.append(el("th","修前 → 修后"),...metrics.map(m=>el("th",m.name)));
  const body=grid.createTBody();
  fields.forEach((field,i)=>{
    const statsRow=stats[i];
    if(!statsRow.revision)return;
    const row=body.insertRow();
    row.append(el("td",(i===0?"双图":titles[field])+" · 各 "+statsRow.games+" 局"));
    for(const m of metrics)row.insertCell().appendChild(changeLine(statsRow,m));
  });
  box.append(grid);
  for(const field of fields.slice(1)){
    const stage=e[field];
    if(!stage.control?.replay||!stage.paired_replay)continue;
    const linkRow=el("div",undefined,"pairLinks");
    linkRow.append(el("b",titles[field]+" · 1 对 "+stage.clones));
    for(const [url,label] of [[stage.control.replay,"修前"],[stage.paired_replay,"修后"]]){
      const a=el("a",label+"回放","replay "+field);
      a.href=url;a.target="_blank";a.rel="noopener";a.title=e.name+" "+episode(e)+" · "+titles[field]+" · "+label;
      linkRow.append(a);
    }
    box.append(linkRow);
  }
  box.append(el("p","两组使用相同种子和换边安排。对照回放选取每张图上修前超时最多的一局，与修后同种子、同侧的一局配对。此类样本偏向极端情况。两次运行的负载和计时波动也可能影响结果。","detailNote"));
  return box;
}
function showDialog(){
  $("details").showModal();
  $("details").scrollTop=0;
}
function detail(e){
  $("title").textContent=e.name;
  const stats=fields.map(field=>totals[field].find(s=>s.e===e));
  const intro=el("div",undefined,"versionLine");
  intro.append(el("span",episode(e),"version v"+e.ep),el("small","双图总榜第 "+stats[0].rank+" 名"));
  const table=el("table",undefined,"detailTable");
  const head=table.createTHead().insertRow();
  head.append(el("th","统计项"));
  for(const field of fields){
    const h=el("th",field==="all"?"双图合计":titles[field]);
    h.dataset.field=field;head.appendChild(h);
  }
  const body=table.createTBody();
  const row=(title,fn)=>{
    const tr=body.insertRow();tr.append(el("td",title));
    for(const s of stats){
      const val=fn(s);
      tr.append(el("td",typeof val==="number"?num(val):val));
    }
  };
  const section=label=>{
    const tr=body.insertRow();tr.className="section";
    const td=tr.insertCell();td.colSpan=4;td.textContent=label;
  };
  row("击杀名次",s=>s.rank);
  row("总击杀",s=>s.kills);
  row("场均击杀",s=>s.average.toFixed(2));
  row("单局最高",s=>s.best);
  row("胜 / 平 / 负",s=>[s.wins,s.draws,s.losses].join(" / "));
  row("胜率",s=>percent(s.rate));
  row("对局数",s=>s.games);
  row("平均局长",s=>(s.stat("steps")/s.games/20).toFixed(1)+" 秒");
  section("选手击杀来源");
  row("左侧 / 右侧",s=>[s.stat("left"),s.stat("right")].join(" / "));
  for(const [key,label] of [["k_dart","飞镖"],["k_slash","挥砍"],["k_fall","踢落"]])row(label,s=>s.role("solo",key));
  section("其余对手去向");
  row("对手友伤",s=>s.stat("friendly"));
  row("无归属跌落",s=>s.stat("falls"));
  row("终局仍存活",s=>s.stat("alive"));
  for(const side of ["solo","enemy"]){
    section(side==="solo"?"选手运行记录":"原版豆包队运行记录");
    for(const [key,label] of [["timeouts","超时次数"],["fault_games","故障局数"],["retired","异常停机数"],["invalid","非法输出次数"]]){
      row(label,s=>s.role(side,key));
    }
    row("单步峰值",s=>Math.max(...s.stages.map(k=>k.results[side].peak_ms)).toFixed(2)+" ms");
    if(side==="solo"){
      row("限时保护次数",s=>s.telemetry?num(s.limited):"无日志");
      row("计时日志局数",s=>s.telemetry+" / "+s.games);
    }
  }
  section("双方均无故障的对局");
  row("无故障局数",s=>s.stat("clean_games"));
  row("其中选手击杀",s=>s.stat("clean_games")?s.stat("clean_kills"):"—");
  const note=el("p","停机按异常退出的程序数统计，豆包队同一局可能停机多次。保护次数只统计已收到计时日志的对局，与裁判超时分别记录。","detailNote");
  $("inside").replaceChildren(intro);
  if(hasControls)$("inside").append(el("h3",board.preview?"修后代表局":"正赛单局最高击杀回放"));
  $("inside").append(jumps(e,"all",true));
  if(e.caldera.control||e.rim.control)$("inside").append(controlPanel(e,stats));
  $("inside").append(table,note);
  showDialog();
}
init();
