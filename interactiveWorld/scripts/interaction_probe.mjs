// V21 interaction reachability: is there a push that makes one body move another?
// Tries each dynamic body (nearest pairs first, at most 6) pushed toward its nearest neighbour at
// 1x, 2x and 4x the V20 push speed; stops at the first push that moves another body by > .25 span.
//   node scripts/interaction_probe.mjs world.json vendor/cannon-es.mjs
import fs from 'node:fs';import path from 'node:path';import {pathToFileURL} from 'node:url';
import {AutomaticWorld} from '../viewer/rigid_world.mjs';
const [worldFile,vendorFile]=process.argv.slice(2);const cfg=JSON.parse(fs.readFileSync(worldFile)),C=await import(pathToFileURL(path.resolve(vendorFile)));
const run=(s,t)=>{for(let i=0;i<Math.round(t/s.dt);i++)s.step();};const span=o=>Math.max(...o.size);
const dyn=cfg.objects.map((o,i)=>({o,i})).filter(x=>x.o.mass>0);const out={dynamic:dyn.length,joints:(cfg.joints||[]).length};
if((cfg.joints||[]).length){out.reachable=true;out.how='pendulum release';console.log(JSON.stringify(out));process.exit(0);}
if(dyn.length<2){out.reachable=null;console.log(JSON.stringify(out));process.exit(0);}
const base=new AutomaticWorld(C,cfg);run(base,1);const q0=base.bodies.map(b=>b.position.clone());
const pairs=dyn.map(x=>{const n=dyn.filter(y=>y.i!==x.i).map(y=>({y,d:q0[x.i].distanceTo(q0[y.i])-span(x.o)/2-span(y.o)/2})).sort((a,b)=>a.d-b.d)[0];return {x,n:n.y,gap:Math.max(0,n.d)};}).sort((a,b)=>a.gap-b.gap).slice(0,6);
out.nearest_gap_m=pairs[0].gap;out.nearest_gap_rel=pairs[0].gap/Math.min(span(pairs[0].x.o),span(pairs[0].n.o));out.tries=0;
for(const sc of [1,2,4])for(const {x,n} of pairs){
  const s=new AutomaticWorld(C,cfg);run(s,1);const P=s.bodies[x.i].position,Q=s.bodies[n.i].position;out.tries++;
  s.push(x.i,[Q.x-P.x,Q.y-P.y],sc*Math.max(.6,Math.min(3,2.5*Math.sqrt(9.81*span(x.o)))));run(s,6);
  const moved=dyn.filter(y=>y.i!==x.i&&s.bodies[y.i].position.distanceTo(q0[y.i])>.25*span(y.o));
  if(moved.length){out.reachable=true;out.how=`${x.o.label} -> ${moved.map(y=>y.o.label).join(', ')} at x${sc}`;out.scale=sc;console.log(JSON.stringify(out));process.exit(0);}}
out.reachable=false;console.log(JSON.stringify(out));
