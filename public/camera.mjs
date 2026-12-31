// Procedural, anonymous synthetic traffic; not a recording or computer-vision output.
const palette=['#d8d7ce','#747b86','#5d787c','#cdc2a9','#4a687d','#af8c70'];
const canvasState=new WeakMap();
function poly(ctx,points,fill){ctx.fillStyle=fill;ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fill()}
function project(z,lane,W,H){const p=z*z;return {x:W*.5+(lane-.5)*(W*.91*p+W*.08),y:H*.22+p*H*.91,s:.14+p*.95}}
export function renderCamera(canvas,camera,t,paused=false,incident=false){
 const ctx=canvas.getContext('2d');const W=canvas.width,H=canvas.height;if(!ctx)return;
 let st=canvasState.get(canvas);if(!st){st={base:t,time:0,last:t};canvasState.set(canvas,st)}st.time+=paused?0:Math.min(.08,(t-st.last)/1000);st.last=t;
 const grad=ctx.createLinearGradient(0,0,0,H);grad.addColorStop(0,'#8498a0');grad.addColorStop(.25,'#bfc9c2');grad.addColorStop(.26,'#555f4c');grad.addColorStop(1,'#263b2c');ctx.fillStyle=grad;ctx.fillRect(0,0,W,H);
 // roadside vegetation, distant structures and barriers
 for(let i=0;i<24;i++){let x=((i*47+camera.id.length*7)%W);let h=14+(i*17)%30;ctx.fillStyle=i%2?'#334f3b':'#485d43';ctx.beginPath();ctx.ellipse(x,H*.25-h*.3,h*.6,h,0,0,Math.PI*2);ctx.fill()}
 poly(ctx,[[W*.448,H*.22],[W*.552,H*.22],[W*.99,H],[W*.01,H]],'#42474b');poly(ctx,[[W*.433,H*.23],[W*.448,H*.22],[W*.01,H],[0,H]],'#a2a5a2');poly(ctx,[[W*.552,H*.22],[W*.567,H*.23],[W,H],[W*.99,H]],'#a2a5a2');
 ctx.strokeStyle='#d5dbcd';ctx.lineWidth=1.7;for(const lane of [0,1]){const a=project(0,lane,W,H),b=project(.96,lane,W,H);ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke()}
 for(const lane of [.25,.5,.75])for(let i=0;i<10;i++){let z=i/10,p=project(z,lane,W,H),q=project(z+.05,lane,W,H);ctx.strokeStyle=lane===.5?'#d5c797':'#d8d8d0';ctx.lineWidth=1.1+z;ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);ctx.stroke()}
 // camera perspective vehicles, track bounding boxes and speed labels
 const vehicles=[];for(let i=0;i<13;i++){let lane=(i%4+.5)/4;let kmh=63+((i*19+camera.id.charCodeAt(0)*3)%64);let f=(st.time*(.067+kmh/1600)+i*.137)%1;let z=lane<.5?f:1-f;if(incident&&i<2)z=.68+i*.025;vehicles.push({z,lane,kmh,i})}
 vehicles.sort((a,b)=>a.z-b.z);for(const v of vehicles){let p=project(v.z,v.lane,W,H);if(p.y>H-2)continue;let w=18*p.s,h=33*p.s,x=p.x-w/2,y=p.y-h;ctx.fillStyle='#10192166';ctx.fillRect(x+3,y+4,w,h);poly(ctx,[[x,y+4],[x+w*.12,y],[x+w*.88,y],[x+w,y+4],[x+w,y+h],[x,y+h]],palette[v.i%palette.length]);ctx.fillStyle='#334651';ctx.fillRect(x+w*.14,y+h*.2,w*.72,h*.26);ctx.fillStyle='#15191a';ctx.fillRect(x-1,y+h*.65,3*p.s,6*p.s);ctx.fillRect(x+w-1,y+h*.65,3*p.s,6*p.s);ctx.fillStyle='#d64f54';ctx.fillRect(x+1,y+h-3,w*.25,2);ctx.fillRect(x+w*.72,y+h-3,w*.25,2);
 if(v.z>.25){const over=v.kmh>camera.limit,col=over?'#ff657a':'#22ecc1';ctx.strokeStyle=col;ctx.lineWidth=1;ctx.strokeRect(x-3,y-3,w+6,h+5);ctx.font='8px monospace';const label=incident&&v.i<2?'STOPPED':v.kmh+' km/h';ctx.fillStyle='#071823df';ctx.fillRect(x-3,y-13,ctx.measureText(label).width+5,10);ctx.fillStyle=col;ctx.fillText(label,x,y-5);}
 }
 ctx.fillStyle='#001c211e';for(let i=0;i<H;i+=3)ctx.fillRect(0,i,W,1);
 if(incident){ctx.strokeStyle='#ff667c';ctx.lineWidth=2;ctx.strokeRect(W*.34,H*.52,W*.32,H*.30);ctx.fillStyle='#7b1c2de8';ctx.fillRect(W*.34,H*.52-16,W*.32,16);ctx.font='9px monospace';ctx.fillStyle='#fff';ctx.fillText('SIMULATED COLLISION',W*.35,H*.52-5)}
}
