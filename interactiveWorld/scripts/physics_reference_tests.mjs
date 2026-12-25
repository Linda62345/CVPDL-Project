// V21 physics reference tests: does the simulator, with the exact physics settings the compiler writes
// into every world, reproduce closed-form mechanics? Each case is a tiny synthetic world.
//   node scripts/physics_reference_tests.mjs [world.json to take physics settings from] > out.json
// Cases (expected value from textbook mechanics; tolerance in brackets):
//   free_fall          drop 0.5 m, time to ground = sqrt(2h/g)                                   [5%]
//   ball_collision     equal balls, head-on, B at rest: vB/vA (A just before contact) = (1+e)/2, e = ball-ball restitution [10%]
//   momentum           same collision: total momentum when B is fastest / before                 [5%]
//   box_slide          box sliding at 1 m/s stops after v^2 / (2 mu g), mu = ground friction        [25%]
//   ball_roll          rolling ball: deceleration / g = effective rolling-resistance coefficient
//                      (report only; real values ~0.01 felt/billiard cloth, ~0.05-0.1 short grass)
//   pendulum_period    small swing: T = 2 pi sqrt(L/g) (1 + theta^2/16)                           [5%]
//   tip_threshold      block of height H, base B on a tilting push: tips when push height x force...
//                      replaced by the static check below
//   rest_tall_box      a tall box (H/B = 3) standing still must stay upright                      [no tilt]
import fs from 'node:fs';import path from 'node:path';import {pathToFileURL} from 'node:url';
import {AutomaticWorld} from '../viewer/rigid_world.mjs';
const ROOT=path.resolve(path.dirname(new URL(import.meta.url).pathname),'..');
const C=await import(pathToFileURL(path.join(ROOT,'vendor/cannon-es.mjs')));
const src=process.argv[2];const physics=src?JSON.parse(fs.readFileSync(src)).physics:{si_contact_units:true,internal_substep_s:1/1920,ground_friction:.45,ground_restitution:.02,object_friction:.3,object_restitution:.12,separate_ball_contacts:true};
const g=9.81;const cam={right:[1,0,0],down:[0,0,-1],forward:[0,1,0],position:[0,-2,.5],focal_px:800,image_size:[800,600]};
const world=objects=>new AutomaticWorld(C,{objects,physics,floor_z:0,camera:cam,joints:[]});
const ball=(id,x,r=.03,m=.17)=>({id,label:'ball',shape:'sphere',radius:r,size:[2*r,2*r,2*r],position:[x,0,r],mass:m,yaw:0});
const box=(id,x,s,m)=>({id,label:'box',shape:'box',size:s,position:[x,0,s[2]/2],mass:m,yaw:0});
const run=(s,t)=>{for(let i=0;i<Math.round(t/s.dt);i++)s.step();};
const res=[];const add=(name,measured,expected,tol,note)=>res.push({name,measured,expected,rel_error:expected==null?null:Math.abs(measured/expected-1),pass:tol==null?null:Math.abs(measured/expected-1)<=tol,note});

{ // free fall
  const s=world([{...ball('a',0),position:[0,0,.5+.03]}]);let t=0;while(s.bodies[0].position.z>.03+1e-3&&t<2){s.step();t+=s.dt;}
  add('free_fall_time_s',t,Math.sqrt(2*.5/g),.05);}
{ // equal-ball head-on collision
  const s=world([ball('a',0),ball('b',.2)]);run(s,.5);const v0=1;s.bodies[0].velocity.set(v0,0,0);s.bodies[0].angularVelocity.set(0,v0/.03,0);
  let vb=0,pAt=0,vpre=v0;for(let i=0;i<Math.round(.4/s.dt);i++){if(s.bodies[1].velocity.x<.005)vpre=s.bodies[0].velocity.x;s.step();if(s.bodies[1].velocity.x>vb){vb=s.bodies[1].velocity.x;pAt=s.bodies[0].mass*s.bodies[0].velocity.x+s.bodies[1].mass*s.bodies[1].velocity.x;}}
  const e=physics.ball_ball_restitution??.65;add('ball_collision_vB_over_vA',vb/vpre,(1+e)/2,.10,`e=${e}; vA just before contact`);
  add('collision_momentum_ratio',pAt/(s.bodies[0].mass*vpre),1,.05,'total momentum at the instant B is fastest / before');}
{ // sliding box
  const s=world([box('a',0,[.1,.1,.05],.5)]);run(s,.5);s.bodies[0].velocity.set(1,0,0);const x0=s.bodies[0].position.x;run(s,3);
  const mu=physics.ground_friction??.35;add('box_slide_distance_m',s.bodies[0].position.x-x0,1/(2*mu*g),.25,`mu=${mu}; linear damping also slows the box`);}
{ // rolling ball
  const s=world([ball('a',0)]);run(s,.5);s.bodies[0].velocity.set(1,0,0);s.bodies[0].angularVelocity.set(0,1/.03,0);
  run(s,.2);const v1=s.bodies[0].velocity.x;run(s,1);const v2=s.bodies[0].velocity.x;add('ball_roll_resistance_coeff',(v1-v2)/1/g,null,null,'deceleration/g; real ~0.01 cloth, 0.05-0.1 grass');}
{ // rolling stop distance from 1 m/s, compared with a constant rolling resistance c: v^2/(2 c g)
  const s=world([ball('a',0)]);run(s,.5);s.bodies[0].velocity.set(1,0,0);s.bodies[0].angularVelocity.set(0,1/.03,0);const x0=s.bodies[0].position.x;run(s,8);
  const dist=s.bodies[0].position.x-x0,c=1/(2*g*dist);add('ball_roll_stop_distance_m',dist,null,null,`equivalent constant rolling resistance ${c.toFixed(3)} g`);res[res.length-1].equivalent_crr=c;}
{ // tall box at rest
  const s=world([box('a',0,[.04,.04,.12],.1)]);run(s,3);const q=s.bodies[0].quaternion;const tilt=2*Math.acos(Math.min(1,Math.abs(q.w)));
  add('tall_box_rest_tilt_rad',tilt,0,null,'must stay ~0');res[res.length-1].pass=tilt<.01;}
{ // pendulum period, using the engine's pendulum joint
  const L=.3,th=.2;const anchor=[0,0,.6];const bob={...ball('bob',0),position:[L*Math.sin(th),0,.6-L*Math.cos(th)]};
  const cfg={objects:[bob],physics,floor_z:0,camera:cam,joints:[{type:'pendulum',object:'bob',anchor,length:L,release_angle:0,direction:[1,0]}]};
  let s;try{s=new AutomaticWorld(C,cfg);}catch(e){res.push({name:'pendulum_period_s',error:String(e)});}
  if(s){const b=s.bodies[0];let prev=b.position.x,cross=[];for(let i=0;i<Math.round(4/s.dt);i++){s.step();const x=b.position.x;if(prev>0&&x<=0)cross.push(s.time);prev=x;}
    const T=cross.length>1?(cross[cross.length-1]-cross[0])/(cross.length-1):NaN;add('pendulum_period_s',T,2*Math.PI*Math.sqrt(L/g)*(1+th*th/16),.05,`L=${L} m, amplitude ${th} rad`);}}
const summary={cases:res.length,passed:res.filter(r=>r.pass===true).length,failed:res.filter(r=>r.pass===false).map(r=>r.name),physics_source:src||'compiler default'};
console.log(JSON.stringify({summary,results:res},null,1));
