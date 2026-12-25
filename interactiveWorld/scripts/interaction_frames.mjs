// Record one push for viewing: same push target and direction as physics_probe.mjs (V21 scoring uses scale 0.4).
// Poses are recorded from t=-1 s (as built, before settling) through the 1 s settle, the push at t=0, and 4 s after.
//   node scripts/interaction_frames.mjs world.json vendor/cannon-es.mjs out.json [push_scale=0.4] [fps=15]
import fs from 'node:fs';import path from 'node:path';import {pathToFileURL} from 'node:url';
import {AutomaticWorld} from '../viewer/rigid_world.mjs';
const [worldFile,vendorFile,outFile,scaleArg,fpsArg]=process.argv.slice(2);const scale=Number(scaleArg??.4),fps=Number(fpsArg??15);
if(fs.existsSync(outFile))throw Error(`${outFile} exists; old output is kept`);
const cfg=JSON.parse(fs.readFileSync(worldFile)),C=await import(pathToFileURL(path.resolve(vendorFile)));
const s=new AutomaticWorld(C,cfg);const dyn=cfg.objects.map((o,i)=>({o,i})).filter(x=>x.o.mass>0);const span=o=>Math.max(...o.size);
const frames=[];const rec=t=>frames.push({t:+t.toFixed(3),poses:s.bodies.map(b=>b?[...b.position.toArray(),...b.quaternion.toArray()]:null)});
const run=(t0,dur)=>{const n=Math.round(dur*fps);for(let k=1;k<=n;k++){const steps=Math.round(1/fps/s.dt);for(let i=0;i<steps;i++)s.step();rec(t0+k/fps);}};
rec(-1);run(-1,1);
let action=null;
if(dyn.length){
  if(s.joints?.length){s.releasePendulum();action={kind:'release_pendulum',index:s.joints[0].index};}
  else{const ball=dyn.find(x=>x.o.shape==='sphere');const pushed=(ball||dyn.slice().sort((a,b)=>span(b.o)-span(a.o))[0]).i;
    const others=dyn.filter(x=>x.i!==pushed).map(x=>({x,d:s.bodies[x.i].position.distanceTo(s.bodies[pushed].position)})).sort((a,b)=>a.d-b.d);
    const P=s.bodies[pushed].position;const dir=others.length?[s.bodies[others[0].x.i].position.x-P.x,s.bodies[others[0].x.i].position.y-P.y]:[cfg.camera.right[0],cfg.camera.right[1]];
    const speed=scale*Math.max(.6,Math.min(3,2.5*Math.sqrt(9.81*span(cfg.objects[pushed]))));s.push(pushed,dir,speed);
    action={kind:'push',index:pushed,target:others[0]?.x.i??null,direction:dir,speed};}
}
run(0,4);
fs.writeFileSync(outFile,JSON.stringify({world:worldFile,push_scale:scale,fps,action,object_ids:cfg.objects.map(o=>o.id),frames}));
console.log(JSON.stringify({out:outFile,frames:frames.length,action}));
