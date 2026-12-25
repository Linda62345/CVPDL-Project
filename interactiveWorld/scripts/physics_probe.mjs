// V21 physics plausibility probe. Same push as push_probe.mjs (kept unchanged for history), plus
// measurements of whether the motion obeys basic physics:
//   energy_gain_rel   max increase of total mechanical energy after the push, relative to the kinetic
//                     energy the push injected (a passive scene must not gain energy; > .10 = violation)
//   speed_ratio       fastest non-pushed body / push speed (an elastic hit gives at most ~2x)
//   launch_rel        largest rise of any body above its rest height, in body spans (things flying up)
//   penetration_rel   deepest contact penetration between dynamic bodies, relative to the smaller span
//   acausal           bodies that moved (> .1 span) before a chain of contacts from the pushed body reached them
//   settle_dz_rel     largest vertical settling in the first second, in spans (> .05 = placed floating or sunk)
//   rest_speed        fastest body at the end of the 6 s run (report only)
//   node scripts/physics_probe.mjs world.json vendor/cannon-es.mjs [push_scale]
// push_scale multiplies the V20 push speed (default 1). Acceptance V21 judges the world with a gentle
// push (0.4) and reports the V20 hard push separately: a hard flick can legitimately send a light
// object airborne, but a gentle push must not.
import fs from 'node:fs';import path from 'node:path';import {pathToFileURL} from 'node:url';
import {AutomaticWorld} from '../viewer/rigid_world.mjs';
const [worldFile,vendorFile,scaleArg]=process.argv.slice(2);const scale=Number(scaleArg??1);const cfg=JSON.parse(fs.readFileSync(worldFile)),C=await import(pathToFileURL(path.resolve(vendorFile)));
const run=(s,t)=>{for(let i=0;i<Math.round(t/s.dt);i++)s.step();};
const dyn=cfg.objects.map((o,i)=>({o,i})).filter(x=>x.o.mass>0);const span=o=>Math.max(...o.size),minspan=o=>Math.min(...o.size);
const out={dynamic:dyn.length};
if(!dyn.length){out.pass=false;out.reason='no dynamic object';console.log(JSON.stringify(out));process.exit(0);}
const g=9.81;
const energy=s=>{let E=0;for(const {i} of dyn){const b=s.bodies[i],v=b.velocity,w=b.angularVelocity,I=b.inertia;E+=.5*b.mass*(v.x*v.x+v.y*v.y+v.z*v.z)+.5*(I.x*w.x*w.x+I.y*w.y*w.y+I.z*w.z*w.z)+b.mass*g*b.position.z;}return E;};
const potential=s=>dyn.reduce((E,{i})=>E+s.bodies[i].mass*g*s.bodies[i].position.z,0);
const penetration=s=>{let worst=0;const byBody=new Map(dyn.map(x=>[s.bodies[x.i],x.o]));
  for(const c of s.world.contacts){const oi=byBody.get(c.bi),oj=byBody.get(c.bj);if(!oi||!oj)continue;
    const pi=c.bi.position.vadd(c.ri),pj=c.bj.position.vadd(c.rj),d=pj.vsub(pi).dot(c.ni);if(d<0)worst=Math.max(worst,-d/Math.min(minspan(oi),minspan(oj)));}
  return worst;};
const s=new AutomaticWorld(C,cfg);const z_init=s.bodies.map(b=>b.position.z);run(s,1);const q0=s.bodies.map(b=>b.position.clone());
// initial contact: a body placed above its support drops, one placed inside pops up, during the first second
out.settle_dz_rel=Math.max(0,...dyn.filter(x=>!(cfg.joints||[]).some(j=>j.object===x.o.id)).map(x=>Math.abs(q0[x.i].z-z_init[x.i])/span(x.o)));
const restPen=penetration(s);let pushed,speed=null;
if(s.joints?.length){pushed=s.joints[0].index;s.releasePendulum();out.action='release_pendulum';}
else{const ball=dyn.find(x=>x.o.shape==='sphere');pushed=(ball||dyn.slice().sort((a,b)=>span(b.o)-span(a.o))[0]).i;
  const others=dyn.filter(x=>x.i!==pushed).map(x=>({x,d:s.bodies[x.i].position.distanceTo(s.bodies[pushed].position)})).sort((a,b)=>a.d-b.d);
  if(others.length){const n=others[0].x.o,pp=cfg.objects[pushed];out.nearest_gap_rel=Math.max(0,others[0].d-span(n)/2-span(pp)/2)/span(pp);}
  const P=s.bodies[pushed].position;const dir=others.length?[s.bodies[others[0].x.i].position.x-P.x,s.bodies[others[0].x.i].position.y-P.y]:[cfg.camera.right[0],cfg.camera.right[1]];
  speed=scale*Math.max(.6,Math.min(3,2.5*Math.sqrt(9.81*span(cfg.objects[pushed]))));out.push_speed=speed;s.push(pushed,dir,speed);out.action='push';}
const pushedName=cfg.objects[pushed].id;
const E0=energy(s),KE0=Math.max(E0-potential(s),1e-9);let Emax=E0,pen=0,vmax=0,launch=0;
const dynNames=new Set(dyn.map(x=>x.o.id));const reached=new Set([pushedName]);const firstMove=new Map(),firstReach=new Map([[pushedName,0]]);const t0=s.time;
// causality: a body is reached once it touches (any speed, any substep) a dynamic body already reached
const touch=(a,b)=>{if(!dynNames.has(a)||!dynNames.has(b))return;if(reached.has(a)&&!reached.has(b)){reached.add(b);firstReach.set(b,s.time-t0);}else if(reached.has(b)&&!reached.has(a)){reached.add(a);firstReach.set(a,s.time-t0);}};
for(const {i} of dyn)s.bodies[i].addEventListener('collide',e=>touch(s.bodies[i].name,e.body.name));
for(let k=0;k<Math.round(6/s.dt);k++){s.step();
  if(k%4===0){Emax=Math.max(Emax,energy(s));pen=Math.max(pen,penetration(s));}
  for(const {o,i} of dyn){const b=s.bodies[i];if(i!==pushed)vmax=Math.max(vmax,b.velocity.length());launch=Math.max(launch,(b.position.z-q0[i].z)/span(o));
    if(!firstMove.has(o.id)&&b.position.distanceTo(q0[i])>.1*span(o))firstMove.set(o.id,s.time-t0);}}
if(speed===null)speed=Math.max(...dyn.map(({i})=>s.bodies[i].velocity.length()),1e-3);
out.pushed_label=cfg.objects[pushed].label;
out.energy_gain_rel=(Emax-E0)/KE0;out.speed_ratio=vmax/speed;out.launch_rel=launch;out.penetration_rel=pen;out.rest_penetration_rel=restPen;
out.acausal=[...firstMove].filter(([n,t])=>n!==pushedName&&!(firstReach.has(n)&&firstReach.get(n)<=t+.02)).map(([n])=>n);
out.others_moved=dyn.filter(x=>x.i!==pushed&&s.bodies[x.i].position.distanceTo(q0[x.i])>.25*span(x.o)).length;out.joints=(cfg.joints||[]).length;
out.rest_speed=Math.max(...dyn.map(({i})=>s.bodies[i].velocity.length()));out.finite=s.bodies.every(b=>Number.isFinite(b.position.x)&&Number.isFinite(b.position.z));
const pend=out.action==='release_pendulum';
out.violations=[!out.finite&&'non-finite',out.energy_gain_rel>.10&&'energy gain',!pend&&out.speed_ratio>2.2&&'speed > 2.2x push',!pend&&out.launch_rel>(scale<1?.5:1)&&'launched',out.penetration_rel>.10&&'penetration',out.acausal.length&&'moved before contact',out.settle_dz_rel>.05&&'floating or sunk at start'].filter(Boolean);
out.physics_ok=out.violations.length===0;
console.log(JSON.stringify(out));
