const TPS=20;
const $=id=>document.getElementById(id);
const seconds=t=>(t/TPS).toFixed(2);
const clamp=(value,low,high)=>Math.min(high,Math.max(low,value));
const causes=["","飞镖","挥砍","踢落","雪球"];
const actionText={
  THROW:"投掷蓄势",RELEASE:"回旋镖出手",TURN:"回旋镖折返",CATCH:"接住回旋镖",
  DROP:"撞墙落地",CLASH:"碰撞落地",PICK:"拾起回旋镖",RECALL:"引导召回",
  CANCEL:"中断召回",CALL:"回旋镖飞回",SLASH:"准备挥砍",KICK:"准备踢击",
  BLOCK:"格挡飞镖",DASH:"冲刺起步",STOP:"冲刺结束",KICKHIT:"踢中对手",
};
const faultsText={
  timeout:"超时",invalid:"非法输出",crash:"进程退出",lost:"失联",killed:"累计超时终止",
  flood:"输出过量",spawn:"启动失败",cleanup:"收尾故障",
};
const roster=new Map(Object.entries({
  astra:"Astra",doubao:"豆包",sol:"Sol",deepseek:"DeepSeek",kimi:"Kimi",
  hydrogen:"Hydrogen",carbon:"Carbon",
  fable:"Fable",opus:"Opus",mimo:"MiMo",qwen:"Qwen",grok:"Grok",glm:"GLM",
}));
const nameText=name=>roster.get(name.toLowerCase())||name;
function assertReplay(ok,reason="回放格式不完整") {
  if(!ok) throw Error(reason);
}

function parseReplay(text) {
  const lines=text.replace(/^\uFEFF/,"").split(/\r?\n/);
  assertReplay(lines[0]?.trim()==="DART-REPLAY 2","请选择 DART-REPLAY 2 格式的回放");
  const g={cfg:Object.create(null),players:[],frames:[],events:[],faults:[],waves:[],snow:[],mud:[]};
  for(let i=1;i<lines.length;i++){
    const line=lines[i].trim();
    if(!line||line.startsWith("A ")) continue;
    if(line.startsWith("S ")){
      const parts=line.split("|"), t=+parts[0].trim().slice(2), n=g.n;
      assertReplay(t===g.frames.length && parts.length>=2*n+2,"缺少连续的 S 状态或人数不符");
      const nums=k=>parts[k].trim().split(/\s+/).map(Number);
      const actors=[],darts=[];
      let living=0;
      for(let j=0;j<n;j++){
        const actor=nums(1+j), dart=nums(n+1+j);
        // The global spectator view never reads or filters on the visibility mask.
        actor[14]=0;
        assertReplay(actor.length>=18&&dart.length>=7&&actor.every(Number.isFinite)&&dart.every(Number.isFinite));
        actors.push(actor); darts.push(dart); living+=actor[0];
      }
      const [fallen,warn]=nums(2*n+1);
      const snow=parts[2*n+2]?.includes("SNOW") ? nums(2*n+2).slice(1) : [];
      g.frames.push({actors,darts,living,fallen,warn,snow});
      continue;
    }
    const [tag,...args]=line.split(/\s+/);
    switch(tag){
      case "CFG":
        for(const pair of args){
          const [key,val]=pair.split("=");
          g.cfg[key]=Number(val);
        }
        break;
      case "SEED": g.seed=args[0]; break;
      case "MODE": g.mode=+args[0]; break;
      case "MAPNAME": g.map=args.join(" "); break;
      case "MAP": {
        g.w=+args[0]; g.h=+(args[1]??args[0]); g.cell=+(args[2]??1000);
        assertReplay(g.w>0&&g.h>0&&g.cell>0&&g.w*g.h<=2000000&&Number.isFinite(g.cell),"地图尺寸异常");
        g.tiles=lines.slice(i+1,i+1+g.h).map(s=>s.trim()).join("");
        assertReplay(g.tiles.length===g.w*g.h&&/^[0-3]+$/.test(g.tiles),"找不到地形");
        i+=g.h;
        break;
      }
      case "WAVE": case "COLLAPSE":
        g.waveMap=Array.from(lines.slice(i+1,i+1+g.h).map(s=>s.trim()).join(""),c=>parseInt(c,36));
        i+=g.h;
        break;
      case "WAVES": g.waves=args.slice(1).map(Number);break;
      case "SNOWBALL": g.snow.push(args.map(Number)); break;
      case "MUD": g.mud.push(args.map(Number)); break;
      case "PLAYERS": g.n=+args[0]; break;
      case "PLAYER": {
        const [seat,team,name]=args;
        assertReplay(+seat>=0&&+seat<g.n&&name);
        g.players[+seat]={seat:+seat,team:+team,name};
        break;
      }
      case "E": {
        const [step,type,a,b,c,d]=args;
        // Events resolve between S t and S (t+1), never at the start of S t.
        g.events.push({t:+step+1,type,a:+a,b:+b,c:+c,d:+d});
        break;
      }
      case "F": {
        const [step,seat,type,...note]=args;
        g.faults.push({t:+step,seat:+seat,type,note:note.join(" ")});
        break;
      }
      case "END": {
        const [t,winner,digest,reason]=args;
        Object.assign(g,{end:+t,winner:+winner,digest,reason});
        break;
      }
    }
  }
  assertReplay(g.mode===3&&g.n>=2,"本查看器适用于 1 对 N 歼灭回放（MODE 3）");
  assertReplay(g.tiles&&g.players.filter(Boolean).length===g.n&&g.frames.length===g.end+1,"缺少地图、座位或终局记录");
  const teams=[...new Set(g.players.map(p=>p.team))];
  const unique=teams.filter(team=>g.players.filter(p=>p.team===team).length===1);
  assertReplay(teams.length===2&&unique.length,"需要一名单人选手对阵一个克隆队");
  const side=g.cfg.SOLO_SIDE??unique[0];
  assertReplay(unique.includes(side),"SOLO_SIDE 与队伍人数不符");
  g.hero=g.players.find(p=>p.team===side).seat;
  g.solo=nameText(g.players[g.hero].name);
  const opposition=new Set(g.players.filter(p=>p.team!==side).map(p=>p.name));
  g.foe=opposition.size===1 ? nameText([...opposition][0]) : "克隆队";
  g.verdict=g.winner<0?"平局":g.winner===side?"主角获胜":"对手获胜";
  g.waveMap??=Array(g.w*g.h).fill(NaN);
  if(!g.waves.length){
    for(const e of g.events) if(e.type==="COLLAPSE") g.waves[e.a]=e.t;
  }
  indexEvents(g);
  return g;
}

function indexEvents(g) {
  const hero=g.hero;
  const byTime=Array.from({length:g.frames.length},()=>[]);
  const logs={death:[],action:[],fault:[]};
  g.byTime=byTime;
  g.logs=logs;
  for(const e of g.events){
    if(byTime[e.t]) byTime[e.t].push(e);
  }
  let kills=0,friendly=0,falls=0;
  for(const [t,frame] of g.frames.entries()){
    for(const e of byTime[t]){
      const {type,a,b,c}=e;
      if(type==="DEATH"){
        const self=a===hero;
        const cls=self?"red":c===hero?"mint":c>=0?"amber":"";
        const action=causes[b]||"出局";
        if(!self){
          if(c===hero) kills++;
          else if(c>=0) friendly++;
          else { falls++; if(b!==3) g.other=true; }
        }
        const hit=byTime[t].find(v=>v.type==="HIT"&&v.a===c&&v.b===a);
        const manner=b===1&&hit ? ({1:"去程",2:"回程",6:"召回"}[hit.c]||"飞镖") : action;
        const label=self?"主角出局":c===hero?"主角击杀":c>=0?"对方友伤":b===3?"跌落":"环境出局";
        const detail=self?(c>=0?"#"+c+" · "+manner:b===3?"跌落":"环境") :
          c<0?"#"+a+" · "+(b===3?"落入虚空":action) :
          c===hero?manner+" · #"+a:"#"+c+" → #"+a+" · "+manner;
        const item={t,label,detail,cls,tip:"第 "+(t-1)+" 步结算 · "+label+" "+detail};
        logs.death.push(item);
        if(self||c===hero) logs.action.push(item);
      } else if(a===hero && Object.hasOwn(actionText,type)){
        let detail=actionText[type];
        if(["KICKHIT","BLOCK","CLASH"].includes(type)) detail+=" #"+b;
        if(type==="CATCH") detail+=" · 命中 "+b;
        logs.action.push({t,label:"主角",detail,cls:"mint"});
      }
    }
    frame.alive=frame.living-frame.actors[hero][0];
    frame.counts=[kills,friendly,falls];
  }
  g.faultTotals=[0,0];
  g.timeouts=[0,0];
  const groups=new Map();
  for(const f of g.faults){
    const side=Number(f.seat!==hero),key=[f.t,side,f.type].join("-");
    g.faultTotals[side]++;
    if(f.type==="timeout") g.timeouts[side]++;
    if(!groups.has(key)) groups.set(key,{t:f.t,side,type:f.type,list:[]});
    groups.get(key).list.push("#"+f.seat+" "+f.note);
  }
  for(const f of groups.values()){
    const count=f.list.length;
    logs.fault.push({t:f.t,label:f.side?"对手":"主角",cls:f.side?"red":"mint",
      detail:(faultsText[f.type]||f.type)+" × "+count+(count===1?" · "+f.list[0].split(" ")[0]:""),
      tip:"第 "+f.t+" 步 · "+f.type+"\n"+f.list.join("\n")});
  }
}
