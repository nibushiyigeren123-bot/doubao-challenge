const C={mint:"#48f3ce",red:"#ff806c",sand:"#ffbf68",white:"#ecf9ff",blue:"#80a6c7",ink:"#07111d"};
const TAU=Math.PI*2;
const mix=(a,b,p)=>a+(b-a)*p;
function surface(canvas){
  const w=canvas.clientWidth,h=canvas.clientHeight,ratio=Math.min(2,window.devicePixelRatio||1);
  if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(h*ratio)){
    canvas.width=Math.round(w*ratio); canvas.height=Math.round(h*ratio);
  }
  const ctx=canvas.getContext("2d");
  ctx.setTransform(ratio,0,0,ratio,0,0);
  return {ctx,w,h,ratio};
}
function ring(ctx,x,y,r,fill,stroke,width=1){
  ctx.beginPath(); ctx.arc(x,y,r,0,TAU);
  if(fill){ctx.fillStyle=fill;ctx.fill()}
  if(stroke){ctx.lineWidth=width;ctx.strokeStyle=stroke;ctx.stroke()}
}
function line(ctx,x,y,ax,ay,color,width=1){
  ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(ax,ay);
  ctx.lineWidth=width;ctx.strokeStyle=color;ctx.stroke();
}
function shape(ctx,points,color){
  ctx.beginPath();
  for(const [x,y] of points) ctx.lineTo(x,y);
  ctx.closePath();ctx.fillStyle=color;ctx.fill();
}
function rounded(ctx,x,y,w,h,r,color){
  ctx.beginPath(); ctx.roundRect(x,y,w,h,r);ctx.fillStyle=color;ctx.fill();
}
function orient(actor){
  return [1,3,5,7].includes(actor[6])&& (actor[8]||actor[9]) ?
    Math.atan2(actor[9],actor[8]) : actor[5]*Math.PI/18000;
}
function motion(actor,cfg){
  if(actor[6]===0) return actor[3]||actor[4]?"移动":"待机";
  if(actor[6]===7) return actor[7]>cfg.DASH_T+cfg.DASH_POST?"蓄力":actor[7]<=cfg.DASH_POST?"收势":"冲刺";
  return ["","投掷","出手","挥砍","收刀","起踢","收势","","硬直","召回","出局"][actor[6]]||"";
}
const dartState=["持镖","去程","回程","落地","引导","消失","召回中"];

class Arena {
  constructor(canvas){
    this.canvas=canvas;
    this.ground=document.createElement("canvas");
  }
  load(g){
    this.g=g;this.key=null;
  }
  prepare(fallen) {
    const {w,h,ratio,ctx}=surface(this.canvas),g=this.g;
    this.ctx=ctx;
    const key=[w,h,ratio,fallen].join(":");
    if(key===this.key) return;
    this.key=key;
    const top=w<580?30:43;
    const cell=Math.min((w-24)/g.w,(h-top-12)/g.h);
    this.w=w;this.h=h;
    this.s=cell/g.cell;
    this.dx=(w-cell*g.w)/2;
    this.dy=top+(h-top-cell*g.h)/2-3;
    this.r=Math.max(2.8,(g.cfg.BODY_R||400)*this.s);
    this.d=Math.max(2.4,(g.cfg.DART_R||320)*this.s);
    this.ground.width=this.canvas.width; this.ground.height=this.canvas.height;
    const c=this.ground.getContext("2d");
    c.setTransform(ratio,0,0,ratio,0,0);
    // Decorative depth contours sit behind the playable cells.
    const bathy=c.createRadialGradient(w*.5,h*.52,0,w*.5,h*.52,Math.max(w*.62,h*.65));
    bathy.addColorStop(0,"#132942");bathy.addColorStop(.52,"#091726");bathy.addColorStop(1,"#09121d");
    c.fillStyle=bathy;c.fillRect(0,0,w,h);
    c.save(); c.translate(w/2,h*.53);c.scale(1.33,1);
    c.lineWidth=.75;
    for(let r=16;r<w*.45+h*.46;r+=14){
      c.beginPath();
      for(let k=0;k<=180;k++){
        const a=k*TAU/180;
        const p=r*(1+.06*Math.sin(6*a+r*.002)+.05*Math.sin(3*a+r*.004)+.014*Math.cos(14*a));
        c.lineTo(p*Math.cos(a),p*Math.sin(a));
      }
      c.closePath();c.strokeStyle="#4b96c619";c.stroke();
    }
    c.restore();
    const tiles=g.tiles, path=new Path2D(),edge=new Path2D();
    const land=(x,y)=>{
      if(x<0||x>=g.w||y<0||y>=g.h) return false;
      const i=y*g.w+x;
      return tiles[i]!=="2"&&!(g.waveMap[i]<fallen);
    };
    c.save(); c.translate(this.dx,this.dy);
    this.warnings=[];
    const walls=[],grass=[];
    for(let j=0;j<g.h;j++){
      for(let i=0;i<g.w;i++){
        if(!land(i,j))continue;
        const x=i*cell,y=j*cell,k=j*g.w+i,wave=g.waveMap[k];
        path.rect(x,y,cell+.05,cell+.05);
        if(wave>=0){
          (this.warnings[wave]??=new Path2D()).rect(x,y,cell+.05,cell+.05);
        }
        if(tiles[k]==="1") walls.push([x,y]);
        if(tiles[k]==="3") grass.push([x,y]);
        if(!land(i-1,j)){edge.moveTo(x,y);edge.lineTo(x,y+cell)}
        if(!land(i+1,j)){edge.moveTo(x+cell,y);edge.lineTo(x+cell,y+cell)}
        if(!land(i,j-1)){edge.moveTo(x,y);edge.lineTo(x+cell,y)}
        if(!land(i,j+1)){edge.moveTo(x,y+cell);edge.lineTo(x+cell,y+cell)}
      }
    }
    c.lineJoin="round"; c.lineCap="round";
    c.save();c.translate(0,Math.min(6,cell*.4));
    c.fillStyle="#182e47"; c.fill(path); c.lineWidth=2;c.strokeStyle="#385879";c.stroke(edge);
    c.restore();
    const floor=c.createLinearGradient(0,0,g.w*cell,g.h*cell);
    floor.addColorStop(0,"#324c68");floor.addColorStop(.56,"#293e57");floor.addColorStop(1,"#263b53");
    c.fillStyle=floor;c.fill(path);
    c.save();c.clip(path);
    for(let x=0;x<=g.w;x++) line(c,x*cell,0,x*cell,g.h*cell,x%4?"#0d203534":"#0e223d55");
    for(let y=0;y<=g.h;y++) line(c,0,y*cell,g.w*cell,y*cell,y%4?"#0d203534":"#0e223d55");
    for(let x=0;x<=g.w;x+=4) for(let y=0;y<=g.h;y+=4) {
      line(c,x*cell-2,y*cell,x*cell+2,y*cell,"#94b3c84f");
      line(c,x*cell,y*cell-2,x*cell,y*cell+2,"#94b3c84f");
    }
    // A faint inner band separates traversable ground from the deep void.
    c.lineWidth=Math.max(3,cell*.65);c.strokeStyle="#75c1ff19";c.stroke(edge);
    c.lineWidth=1.6;c.strokeStyle="#7298ba";c.stroke(edge);
    for(const [x0,y0,x1,y1] of g.mud){
      c.fillStyle="#8658448c";
      c.fillRect(x0*1000*this.s,y0*1000*this.s,(x1-x0)*1000*this.s,(y1-y0)*1000*this.s);
    }
    for(const [x,y] of grass){
      c.fillStyle="#235760";c.fillRect(x,y,cell+.1,cell+.1);
      for(let n=1;n<4;n++){
        const a=x+cell*n*.22,b=y+cell*(.72+Math.cos(x+y*n)*.15);
        line(c,a,b,a+cell*.1,b-cell*.24,"#52a495",Math.max(.6,cell*.10));
      }
    }
    c.restore();
    for(const [x,y] of walls) rounded(c,x+.5,y+.4,cell-.8,cell+cell*.28,1.4,"#10263a");
    for(const [x,y] of walls){
      rounded(c,x+.5,y+.5,cell-1,cell-1,1.5,"#95abc2");
      line(c,x+2,y+1,x+cell-2,y+1,"#d6edff",1.5);
      line(c,x+1,y+cell-1,x+cell-1,y+cell-1,"#6081a0",2);
    }
    c.restore();
    const head=c.createLinearGradient(0,0,0,top*1.45);
    head.addColorStop(0,"#0b1421");head.addColorStop(1,"#0b142100");
    c.fillStyle=head;c.fillRect(0,0,w,top*1.45);
  }
  groundAt(frame,t){
    const c=this.ctx,g=this.g;
    c.drawImage(this.ground,0,0,this.w,this.h);
    if(this.warnings[frame.warn]){
      c.save(); c.translate(this.dx,this.dy);c.clip(this.warnings[frame.warn]);
      const alpha=.23+Math.sin(t*.45)*.08;
      c.globalAlpha=alpha;c.fillStyle=C.sand;c.fillRect(0,0,this.w,this.h);
      c.globalAlpha=.42; c.beginPath();
      for(let x=0;x<this.w+this.h;x+=12){
        c.moveTo(x,0);c.lineTo(x-this.h,this.h);
      }
      c.lineWidth=2;c.strokeStyle="#ffbb4e";c.stroke();c.restore();
    }
    for(let i=0;i<frame.snow.length;i+=3){
      if(frame.snow[i+2]===2)continue;
      const r=(g.snow[i/3]?.[2]||.5)*1000*this.s;
      ring(c,this.x(frame.snow[i]),this.y(frame.snow[i+1]),r,"#d8f3ffff","#9bd4ff",2);
    }
  }
  x(v){return v*this.s+this.dx}
  y(v){return v*this.s+this.dy}
  trail(kind,id,left,x,y,age,size,color){
    const c=this.ctx,g=this.g;
    c.save(); c.lineCap="round";
    for(let n=0;n<age&&n<=left;n++){
      const item=g.frames[left-n][kind][id];
      if(kind==="darts"&&![1,2,6].includes(item[0]))break;
      const a=this.x(item[1]),b=this.y(item[2]);
      if(a!==x||b!==y){
        const f=1-n/age;
        c.globalAlpha=f*.6;
        line(c,x,y,a,b,color,Math.max(.6,f*size));
      }
      x=a;y=b;
    }
    c.restore();
  }

  actor(i,a,xy,t){
    const {ctx:c,g,r}=this, [x,y]=xy,hero=i===g.hero;
    const color=hero?C.mint:C.red;
    c.save();c.translate(x,y);c.rotate(orient(a));
    if(a[6]===3||a[6]===5){
      const slash=a[6]===3, reach=g.cfg[slash?"SLASH_REACH":"KICK_REACH"]*this.s;
      const half=Math.acos((g.cfg[slash?"SLASH_COS":"KICK_COS"]||500)/1000);
      c.beginPath();c.moveTo(0,0);c.arc(0,0,reach,-half,half);c.closePath();
      c.fillStyle=color+"33";c.fill();c.strokeStyle=color;c.lineWidth=1;c.stroke();
    }
    if(a[6]===1||a[6]===7){
      shape(c,[[r,0],[r*3.3,-r*.25],[r*4.1,0],[r*3.3,r*.25]],color+"b9");
    }
    if(hero){
      const glow=c.createRadialGradient(0,0,0,0,0,r*4.5);
      glow.addColorStop(0,"#44f3d455");glow.addColorStop(1,"#44f3d400");
      ring(c,0,0,r*4.5,glow);
      ring(c,0,0,r*1.54,null,C.ink,3.5);
      ring(c,0,0,r*1.54,null,C.mint,1.8);
    }
    if(a[6]===8) ring(c,0,0,r*1.22,null,C.sand,1.6);
    if(a[6]===9) ring(c,0,0,r*(1.4+.25*Math.sin(t*.8)),null,color,1.6);
    ring(c,0,0,r,hero?C.mint:"#ec674f",C.ink,Math.max(1,r*.15));
    ring(c,0,0,r*.86,null,hero?"#d2fff6":"#ffb39c",Math.max(.7,r*.11));
    shape(c,[[r*.65,0],[-r*.4,r*.52],[-r*.18,0],[-r*.4,-r*.52]],hero?C.ink:"#fff1e4");
    if(hero) shape(c,[[r*2.28,0],[r*1.46,r*.45],[r*1.46,-r*.45]],C.mint);
    c.restore();
  }
  dart(i,a,x,y,t){
    const {ctx:c,d,g}=this,hero=i===g.hero;
    const color=hero?C.mint:"#ffac80";
    const onFloor=a[0]===3||a[0]===4;
    const z=d*(hero?1.25:1);
    c.save();c.translate(x,y);
    if(onFloor){
      c.globalAlpha=a[0]===4?.85+.15*Math.sin(t):.65;
      ring(c,0,0,z*1.3,C.ink,hero?C.mint:null,1);
    } else {
      ring(c,0,0,z*1.46,color+"36");
      ring(c,0,0,z,null,color,.8);
    }
    c.rotate(onFloor?-.6:t*.49+i);
    const points=[[-.8,-.96],[-.54,-1],[.53,-.26],[.68,0],[.53,.26],[-.54,1],[-.8,.96],[-.08,0]];
    c.scale(z,z);
    shape(c,points,onFloor?color:C.white);
    c.lineWidth=.15;c.strokeStyle=onFloor?C.ink:color;c.stroke();
    c.restore();
  }
  impacts(t){
    const {ctx:c,g,r}=this;
    const now=Math.floor(t);
    for(let step=Math.max(0,now-10);step<=now;step++){
      for(const {a,b,c:by,d,type} of g.byTime[step]){
        const life=t-step, hero=a===g.hero;
        const frame=g.frames[step];
        if(type==="DEATH"){
          const victim=frame.actors[a];
          const x=this.x(victim[1]),y=this.y(victim[2]),p=life/11;
          const col=hero?C.red:by===g.hero?C.mint:by>=0?C.sand:"#aac0d8";
          c.save(); c.translate(x,y);
          c.globalAlpha=1-p;
          ring(c,0,0,(1.1+p*1.7)*r,null,col,2*(1-p)+.35);
          c.lineCap="round";
          if(b===3){
            ring(c,0,0,r*(1-p),C.ink);
            for(const dy of [-.26,.32]){
              line(c,-r*.48,dy*r,0,(dy+.36)*r,col,1.8);
              line(c, r*.48,dy*r,0,(dy+.36)*r,col,1.8);
            }
          } else {
            for(let j=0;j<6;j++){
              c.rotate(TAU/6);
              line(c,r*(.35+p*1.8),0,r*(1.5+p*1.3),0,col,r*.2);
            }
          }
          if(by===g.hero){
            c.font="bold "+clamp(r*1.7,12,18)+"px Segoe UI";
            c.textAlign="center"; c.lineWidth=3;c.strokeStyle=C.ink;
            c.strokeText("+1",0,-r*(1.7+2.5*p));
            c.fillStyle=col;c.fillText("+1",0,-r*(1.7+2.5*p));
          }
          c.restore();
        }else if(["CLASH","BLOCK","KICKHIT","DROP"].includes(type)&&life<6){
          const point=type==="KICKHIT"?frame.actors[b].slice(1,3):type==="DROP"?[b,by]:[by,d];
          c.save();c.translate(this.x(point[0]),this.y(point[1]));
          c.globalAlpha=1-life/6;
          for(let j=0;j<5;j++){
            c.rotate(TAU/5);
            line(c,r*(.16+life*.23),0,r*(1.22+life*.22),0,C.sand,1.6);
          }
          c.restore();
        }else if(type==="SWING"&&life<5){
          const actor=g.frames[Math.max(0,step-1)].actors[a];
          if(!actor)continue;
          c.save();c.translate(this.x(actor[1]),this.y(actor[2]));c.rotate(orient(actor));
          c.globalAlpha=1-life/5;c.beginPath();
          c.arc(0,0,(g.cfg[b?"SLASH_REACH":"KICK_REACH"]||1500)*this.s*(.8+life*.06),-1,1);
          c.lineWidth=3;c.strokeStyle=hero?C.mint:C.red;c.stroke();c.restore();
        }
      }
    }
  }
  locator(x,y,alive,players,darts,frame){
    const {ctx:c,r,w,h}=this, d=Math.max(r*2.35,14);
    c.save();
    const size=this.w<540?10:12,ww=size*2+18,hh=size+8;
    const blocked=(cy)=>{
      if(cy-hh/2<34||cy+hh/2>h-4)return true;
      const overlap=([a,b])=>Math.abs(a-x)<ww/2+r*.93&&Math.abs(b-cy)<hh/2+r*.93;
      return players.some((pt,i)=>frame.actors[i][0]&&overlap(pt))||
        darts.some((pt,i)=>[1,2,6].includes(frame.darts[i][0])&&overlap(pt));
    };
    const top=!blocked(y-d-hh/2);
    if(!top&&blocked(y+d+hh/2)) {c.restore();return}
    const sy=top?y-d-hh:y+d;
    const sx=clamp(x-ww*.5,4,w-ww-4);
    c.translate(sx,clamp(sy,4,h-hh-3));
    const color=alive?C.mint:C.red;
    const nx=clamp(x-sx,5,ww-5);
    shape(c,[[nx-4,top?hh-1:1],[nx+4,top?hh-1:1],[nx,top?hh+4:-4]],color);
    rounded(c,0,0,ww,hh,4,color);
    c.fillStyle=C.ink;c.textAlign="center";c.textBaseline="middle";
    c.font="bold "+size+"px Microsoft YaHei, sans-serif";
    c.fillText(alive?"主角":"出局",ww/2,hh/2+.5);c.restore();
  }
  draw(t){
    const g=this.g;
    const n=Math.floor(t), frame=g.frames[n],next=g.frames[Math.min(g.end,n+1)],p=t-n;
    this.prepare(frame.fallen);
    this.groundAt(frame,t);
    const coords=(a,b)=>[this.x(mix(a[1],b[1],p)),this.y(mix(a[2],b[2],p))];
    const players=frame.actors.map((a,i)=>coords(a,next.actors[i]));
    const darts=frame.darts.map((a,i)=>coords(a,next.darts[i]));
    for(let i=0;i<g.n;i++){
      const a=frame.actors[i],d=frame.darts[i],hero=i===g.hero;
      const dash=a[6]===7||a[6]===8;
      if(a[0]&&(hero||dash)){
        this.trail("actors",i,n,...players[i],hero?11:4,this.r*(dash?1.2:.52),hero?C.mint:C.red);
      }
      if([1,2,6].includes(d[0])){
        this.trail("darts",i,n,...darts[i],hero?9:4,this.d*.85,hero?C.mint:"#ffac80");
      }
    }
    for(let i=0;i<g.n;i++){
      if([3,4].includes(frame.darts[i][0])) this.dart(i,frame.darts[i],...darts[i],t);
    }
    for(let i=0;i<g.n;i++){
      if(i!==g.hero&&frame.actors[i][0]) this.actor(i,frame.actors[i],players[i],t);
    }
    for(let i=0;i<g.n;i++){
      if([1,2,6].includes(frame.darts[i][0])) this.dart(i,frame.darts[i],...darts[i],t);
    }
    this.impacts(t);
    const hero=frame.actors[g.hero];
    if(hero[0]) this.actor(g.hero,hero,players[g.hero],t);
    this.locator(...players[g.hero],hero[0],players,darts,frame);
  }
}

