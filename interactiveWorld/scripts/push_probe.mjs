// Acceptance probe: does a push move the pushed object, does anything else respond,
// and does the scene stay at rest without a push. Works for single-object scenes.
//   node scripts/push_probe.mjs world.json vendor/cannon-es.mjs
import fs from 'node:fs';import path from 'node:path';import {pathToFileURL} from 'node:url';
import {AutomaticWorld} from '../viewer/rigid_world.mjs';
const [worldFile,vendorFile]=process.argv.slice(2);const cfg=JSON.parse(fs.readFileSync(worldFile)),C=await import(pathToFileURL(path.resolve(vendorFile)));
const run=(s,t)=>{for(let i=0;i<Math.round(t/s.dt);i++)s.step();};
const dyn=cfg.objects.map((o,i)=>({o,i})).filter(x=>x.o.mass>0);const span=o=>Math.max(...o.size);
const out={dynamic:dyn.length,joints:(cfg.joints||[]).length};
if(!dyn.length){out.pass=false;out.reason='no dynamic object';console.log(JSON.stringify(out));process.exit(0);}
const idle=new AutomaticWorld(C,cfg);run(idle,1);const p0=idle.bodies.map(b=>b.position.clone());run(idle,8);
out.idle_max_rel=Math.max(...dyn.map(x=>idle.bodies[x.i].position.distanceTo(p0[x.i])/span(x.o)));
const s=new AutomaticWorld(C,cfg);run(s,1);const q0=s.bodies.map(b=>b.position.clone());
let pushed;
if(s.joints?.length){pushed=s.joints[0].index;s.releasePendulum();out.action='release_pendulum';}
else{const sel=dyn.slice().sort((a,b)=>span(b.o)-span(a.o));const ball=dyn.find(x=>x.o.shape==='sphere');pushed=(ball||sel[0]).i;
 // push toward the nearest other dynamic object if any, else along camera right
 const others=dyn.filter(x=>x.i!==pushed).map(x=>({x,d:s.bodies[x.i].position.distanceTo(s.bodies[pushed].position)})).sort((a,b)=>a.d-b.d);
 const P=s.bodies[pushed].position;const dir=others.length?[s.bodies[others[0].x.i].position.x-P.x,s.bodies[others[0].x.i].position.y-P.y]:[cfg.camera.right[0],cfg.camera.right[1]];
 s.push(pushed,dir,Math.max(.6,Math.min(3,2.5*Math.sqrt(9.81*span(cfg.objects[pushed])))));out.action='push';}
let peak=0;for(let i=0;i<Math.round(6/s.dt);i++){s.step();peak=Math.max(peak,s.bodies[pushed].position.distanceTo(q0[pushed]));}const finite=s.bodies.every(b=>Number.isFinite(b.position.x)&&Number.isFinite(b.position.z));
out.finite=finite;out.pushed_label=cfg.objects[pushed].label;out.pushed_moved_rel=peak/span(cfg.objects[pushed]);  // peak over the run: a pendulum swings back
out.others_moved=dyn.filter(x=>x.i!==pushed&&s.bodies[x.i].position.distanceTo(q0[x.i])>.25*span(x.o)).length;
out.fell_below_support=dyn.filter(x=>s.bodies[x.i].position.z<(cfg.floor_z??0)-span(x.o)).length;
out.stable=out.idle_max_rel<.25;out.push_moves=finite&&out.pushed_moved_rel>.5;out.interaction=dyn.length<2&&!out.joints?null:out.others_moved>0;
out.pass=out.stable&&out.push_moves&&(out.interaction!==false);
console.log(JSON.stringify(out));
