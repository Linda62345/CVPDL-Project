import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {DominoWorld} from './rigid_world.mjs';
const root=path.resolve(process.argv[2]||fileURLToPath(new URL('.',import.meta.url)));
const C=await import(pathToFileURL(path.join(root,'../../vendor/cannon-es.mjs')));
const cfg=JSON.parse(fs.readFileSync(path.join(root,'world.json')));
const advance=(sim,seconds)=>{for(let i=0;i<Math.round(seconds/sim.dt);i++)sim.step();};
const idle=new DominoWorld(C,cfg);advance(idle,15);
assert.equal(idle.snapshot().fallen,0,'Dominoes must remain upright without an intervention');
const results=[];
for(const [index,settle,speed] of [[0,1,1],[0,15,1],[1,1,.8]]){
  const sim=new DominoWorld(C,cfg);advance(sim,settle);assert.equal(sim.snapshot().fallen,0);
  assert(sim.shoot(index,sim.aimAtFirst(index),speed));advance(sim,10);
  const s=sim.snapshot();assert(s.finite);assert(s.fallen>=15,'A substantial collision chain must propagate');
  const firstDomino=sim.events.find(e=>e.a==='domino_00'||e.b==='domino_00');assert(firstDomino,'First domino must receive a real contact');
  if(index===0){const ballContact=sim.events.find(e=>[e.a,e.b].includes('white')&&[e.a,e.b].includes('red'));assert(ballContact);assert(ballContact.time<=firstDomino.time);}
  assert(sim.balls.every((b,i)=>b.position.z>=cfg.balls[i].radius-.001),'Balls must remain above the support plane');
  results.push({ball:cfg.balls[index].id,settle_seconds:settle,speed,fallen:s.fallen,total:s.total,contacts:s.contacts});
  sim.reset();assert.equal(sim.snapshot().fallen,0);assert.equal(sim.shots,0);assert.equal(sim.events.length,0);
  sim.balls.forEach((b,i)=>assert.deepEqual(b.position.toArray(),cfg.balls[i].position));
  sim.shoot(1,sim.aimAtFirst(1),.8);advance(sim,8);assert(sim.snapshot().fallen>=15,'Reset scene must be playable again');
}
const report={status:'PASS',idle_15_seconds_fallen:0,scenarios:results,notes:'Numerical proxy-physics checks, not validation against measured real-world trajectories'};
fs.writeFileSync(path.join(root,'physics_checks.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
