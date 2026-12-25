import {installSIContacts} from './physics_policy.mjs';
// All bodies are created from the automatically inferred schema, with no scene-specific paths.
export class AutomaticWorld {
  constructor(C,config){
    this.C=C;this.config=config;this.time=0;this.shots=0;this.events=[];this.eventTimes=new Map();this.contactPairs=new Set();this.dt=1/240;
    this.world=new C.World({gravity:new C.Vec3(0,0,-9.81),allowSleep:true});this.world.solver.iterations=40;this.world.solver.tolerance=1e-8;this.world.broadphase=new C.SAPBroadphase(this.world);
    const ground=new C.Material('ground'),solid=new C.Material('object');
    const physics=config.physics||{};
    if(physics.si_contact_units)this.contactPolicy=installSIContacts(C,this.world,{frictionReduction:physics.friction_reduction===true});
    this.world.solver.iterations=physics.solver_iterations??40;
    this.world.addContactMaterial(new C.ContactMaterial(ground,solid,{friction:physics.ground_friction??.35,restitution:physics.ground_restitution??.08,contactEquationStiffness:physics.contact_stiffness??1e8,contactEquationRelaxation:physics.contact_relaxation??1}));
    this.world.addContactMaterial(new C.ContactMaterial(solid,solid,{friction:physics.object_friction??.2,restitution:physics.object_restitution??.35,contactEquationStiffness:physics.contact_stiffness??1e8,contactEquationRelaxation:physics.contact_relaxation??1}));
    const ball=physics.separate_ball_contacts?new C.Material('ball'):solid;
    if(ball!==solid){
      const common={contactEquationStiffness:physics.contact_stiffness??1e8,contactEquationRelaxation:physics.contact_relaxation??1};
      this.world.addContactMaterial(new C.ContactMaterial(ground,ball,{...common,friction:physics.ball_ground_friction??.2,restitution:physics.ball_ground_restitution??.02}));
      this.world.addContactMaterial(new C.ContactMaterial(ball,solid,{...common,friction:physics.ball_object_friction??.03,restitution:physics.ball_object_restitution??.12}));
      this.world.addContactMaterial(new C.ContactMaterial(ball,ball,{...common,friction:physics.ball_ball_friction??.005,restitution:physics.ball_ball_restitution??.65}));
    }
    const car=new C.Material('car_proxy');
    this.world.addContactMaterial(new C.ContactMaterial(ground,car,{friction:physics.car_ground_friction??.025,restitution:.02}));
    this.world.addContactMaterial(new C.ContactMaterial(solid,car,{friction:.25,restitution:.1}));
    this.world.addContactMaterial(new C.ContactMaterial(car,car,{friction:.25,restitution:.1}));
    this.floor=new C.Body({mass:0,shape:new C.Plane(),material:ground});this.floor.position.z=config.floor_z??-Math.max(0,...(config.surfaces||[]).map(s=>s.thickness));this.world.addBody(this.floor);this.supportBodies=new Set([this.floor]);
    this.staticBodies=[];
    for(const o of config.static_visuals||[]){
      if(!o.collision)continue;
      const b=new C.Body({mass:0,shape:new C.Box(new C.Vec3(...o.size.map(v=>v/2))),material:solid});b.position.set(...o.position);if(o.quaternion)b.quaternion.set(...o.quaternion);else if(o.quaternion)b.quaternion.set(...o.quaternion);else b.quaternion.setFromEuler(0,0,o.yaw||0);b.updateInertiaWorld(true);b.name=o.id;b.updateAABB();this.world.addBody(b);this.staticBodies.push(b);
    }
    for(const surface of config.surfaces||[]){
      const points=surface.boundary_world,center=points.reduce((s,p)=>s.map((v,k)=>v+p[k]/points.length),[0,0,0]);center[2]=(surface.top_z??0)-surface.thickness/2;
      const vertices=[...points.map(p=>new C.Vec3(p[0]-center[0],p[1]-center[1],surface.thickness/2)),...points.map(p=>new C.Vec3(p[0]-center[0],p[1]-center[1],-surface.thickness/2))];
      let faces=[[0,1,2,3],[4,7,6,5],[0,4,5,1],[1,5,6,2],[2,6,7,3],[3,7,4,0]];
      faces=faces.map(f=>{const a=vertices[f[0]],normal=vertices[f[1]].vsub(a).cross(vertices[f[2]].vsub(a));return normal.dot(a)<0?f.slice().reverse():f;});
      const ex=new C.Vec3(points[1][0]-points[0][0],points[1][1]-points[0][1],0),ey=new C.Vec3(points[3][0]-points[0][0],points[3][1]-points[0][1],0),L=ex.length(),B=ey.length();
      const rectangle=Math.abs(ex.dot(ey)/(L*B))<.02;
      const body=new C.Body({mass:0,shape:rectangle?new C.Box(new C.Vec3(L/2,B/2,surface.thickness/2)):new C.ConvexPolyhedron({vertices,faces}),material:ground});body.position.set(...center);if(rectangle)body.quaternion.setFromEuler(0,0,Math.atan2(ex.y,ex.x));body.name=surface.id;body.updateAABB();this.world.addBody(body);this.supportBodies.add(body);
    }
    this.bodies=config.objects.map(o=>{
      const shape=o.shape==='sphere'?new C.Sphere(o.radius):['mesh','compound','lathe'].includes(o.shape)&&o.collision_proxy!=='fitted_box'?null:new C.Box(new C.Vec3(...o.size.map(v=>v/2)));
      const isBall=o.shape==='sphere';
      const b=new C.Body({mass:o.mass,...(shape&&!o.center_of_mass_local?{shape}:{}),material:o.label==='toy car'?car:isBall?ball:solid,linearDamping:(isBall?physics.ball_linear_damping:physics.rigid_linear_damping)??.10,angularDamping:(isBall?physics.ball_angular_damping:physics.rigid_angular_damping)??.10,sleepSpeedLimit:(isBall?physics.ball_sleep_speed:physics.rigid_sleep_speed)??.025,sleepTimeLimit:.5});
      if(shape&&o.center_of_mass_local)b.addShape(shape,new C.Vec3(...o.center_of_mass_local.map(v=>-v)));
      if(o.shape==='compound')for(const part of o.parts){const shape=new C.Box(new C.Vec3(...part.size.map(v=>v/2)));b.addShape(shape,new C.Vec3(...part.position),new C.Quaternion(...part.quaternion));}
      if(['mesh','lathe'].includes(o.shape)&&o.collision_proxy!=='fitted_box')for(const part of o.collision_parts){
        const center=part.vertices.reduce((sum,v)=>{sum.vadd(new C.Vec3(...v),sum);return sum;},new C.Vec3());center.scale(1/part.vertices.length,center);
        const vertices=part.vertices.map(v=>new C.Vec3(...v).vsub(center));
        const faces=part.faces.map(face=>{const f=face.slice(),a=vertices[f[0]],normal=vertices[f[1]].vsub(a).cross(vertices[f[2]].vsub(a));if(normal.dot(a)<0)f.reverse();return f;});
        center.vsub(new C.Vec3(...(o.center_of_mass_local||[0,0,0])),center);b.addShape(new C.ConvexPolyhedron({vertices,faces}),center);
      }
      if(o.inertia_diagonal){if(o.inertia_diagonal.some(v=>!Number.isFinite(v)||v<=0))throw Error('Invalid physical inertia');b.inertia.set(...o.inertia_diagonal);b.invInertia.set(...o.inertia_diagonal.map(v=>1/v));b.updateInertiaWorld(true);}
      b.position.set(...o.position.map((v,k)=>v+(o.center_of_mass_local?.[k]||0)));if(o.quaternion)b.quaternion.set(...o.quaternion);else b.quaternion.setFromEuler(0,0,o.yaw||0);b.updateInertiaWorld(true);b.name=o.id;b.updateAABB();this.world.addBody(b);
      b.addEventListener('collide',e=>{if(this.supportBodies.has(e.body))return;const speed=Math.abs(e.contact.getImpactVelocityAlongNormal()),key=[b.name,e.body.name].sort().join('|');if(speed>.05&&this.time-(this.eventTimes.get(key)??-100)>.08){this.contactPairs.add(key);this.eventTimes.set(key,this.time);this.events.push({time:this.time,a:b.name,b:e.body.name,speed});if(this.events.length>1000)this.events.shift();}});
      return b;
    });
    this.joints=[];
    for(const spec of config.joints||[]){
      if(spec.type!=='pendulum')continue;const index=config.objects.findIndex(o=>o.id===spec.object);if(index<0)throw Error('Missing joint body');
      const anchor=new C.Body({mass:0});anchor.position.set(...spec.anchor);this.world.addBody(anchor);this.supportBodies.add(anchor);
      const b=this.bodies[index],constraint=new C.DistanceConstraint(anchor,b,spec.length,1e6);this.world.addConstraint(constraint);b.allowSleep=false;b.linearDamping=.015;b.angularDamping=.04;
      this.joints.push({spec,index,anchor,constraint});
    }
    this.geometryPositions=()=>this.bodies.map((b,i)=>b.position.vsub(b.quaternion.vmult(new C.Vec3(...(this.config.objects[i].center_of_mass_local||[0,0,0])))));
    this.initial=this.bodies.map(b=>({p:b.position.clone(),q:b.quaternion.clone()}));
  }
  applyWaterForces(){
    const fluid=this.config.water;if(!fluid)return;
    const C=this.C,rho=fluid.density_kg_m3??1000,g=Math.abs(this.world.gravity.z);
    this.bodies.forEach((b,i)=>{
      const spec=this.config.objects[i].buoyancy;if(!spec||b.mass<=0)return;
      const [W,D,H]=spec.size,origin=(spec.center_local||[0,0,0]).map((v,k)=>v-(this.config.objects[i].center_of_mass_local?.[k]||0));
      for(const x of [-.3,.3])for(const y of [-.3,.3]){
        const local=new C.Vec3(origin[0]+x*W,origin[1]+y*D,origin[2]),offset=b.quaternion.vmult(local),point=b.position.vadd(offset);
        const submerged=Math.max(0,Math.min(H,(fluid.level_z??0)-(point.z-H/2)));
        b.applyForce(new C.Vec3(0,0,rho*g*W*D*submerged/4),offset);
      }
      b.applyForce(new C.Vec3(-b.mass*(fluid.horizontal_drag_per_s??1.5)*b.velocity.x,-b.mass*(fluid.horizontal_drag_per_s??1.5)*b.velocity.y,-b.mass*(fluid.vertical_drag_per_s??4)*b.velocity.z));
      const inertia=(b.inertia.x+b.inertia.y+b.inertia.z)/3,drag=fluid.angular_drag_per_s??3;
      b.torque.vadd(b.angularVelocity.scale(-inertia*drag),b.torque);
    });
  }
  // V21 opt-in: constant rolling resistance for balls touching a support, horizontal only (linear damping
  // also slowed free fall and collisions). Used only when physics.ball_rolling_resistance_g is set.
  applyRolling(h){const c=this.config.physics?.ball_rolling_resistance_g;if(!c)return;
    const g=Math.abs(this.world.gravity.z);if(!this._rollIndex){this._rollIndex=new Map();this.config.objects.forEach((o,i)=>{if(o.shape==='sphere'&&o.mass>0&&this.bodies[i])this._rollIndex.set(this.bodies[i],o.radius);});}
    const touching=new Set();for(const ct of this.world.contacts){if(this.supportBodies.has(ct.bi))touching.add(ct.bj);else if(this.supportBodies.has(ct.bj))touching.add(ct.bi);}
    for(const [b,r] of this._rollIndex){if(!touching.has(b))continue;const v=b.velocity,sp=Math.hypot(v.x,v.y);if(sp<1e-9)continue;
      const k=Math.max(0,sp-c*g*h)/sp;v.x*=k;v.y*=k;b.angularVelocity.x*=k;b.angularVelocity.y*=k;}}
  step(){
    const h=this.config.physics?.internal_substep_s;
    if(!h){this.applyWaterForces();this.world.step(this.dt);this.applyRolling(this.dt);this.time+=this.dt;return;}
    if(!Number.isFinite(h)||h<=0)throw Error('Invalid internal physics timestep');
    this.physicsAccumulator=(this.physicsAccumulator||0)+this.dt;let count=0;
    while(this.physicsAccumulator+1e-12>=h){
      if(++count>256)throw Error('Internal timestep budget exceeded');
      this.applyWaterForces();this.world.step(h);this.applyRolling(h);this.time+=h;this.physicsAccumulator-=h;
    }
    this.integrationStats??={outer_steps:0,internal_steps:0,max_substeps:0,kernel_dt:h};this.integrationStats.outer_steps++;this.integrationStats.internal_steps+=count;this.integrationStats.max_substeps=Math.max(this.integrationStats.max_substeps,count);
  }
  push(index,direction,speed){const [x,y]=direction,n=Math.hypot(x,y);if(!Number.isFinite(n)||n<1e-9||!Number.isFinite(speed)||speed<=0||!this.bodies[index]||this.bodies[index].mass<=0)return false;const b=this.bodies[index];b.wakeUp();
    const o=this.config.objects[index];if(o.shape==='sphere'){b.velocity.set(x/n*speed,y/n*speed,b.velocity.z);if(this.joints.some(j=>j.index===index))b.angularVelocity.setZero();else b.angularVelocity.set(-y/n*speed/o.radius,x/n*speed/o.radius,0);}
    else{const impulse=new this.C.Vec3((x/n*speed-b.velocity.x)*b.mass,(y/n*speed-b.velocity.y)*b.mass,0);b.applyImpulse(impulse,new this.C.Vec3(0,0,o.label==='toy car'?0:o.size[2]*.35));}
    this.shots++;return true;}
  aim(index){const p=this.bodies[index].position;let best=null;for(let j=0;j<this.bodies.length;j++){if(j===index||this.bodies[j].mass<=0)continue;const q=this.bodies[j].position,d=[q.x-p.x,q.y-p.y],dist=Math.hypot(...d);if(!best||dist<best.dist)best={d,dist};}return best?.d||[1,0];}
  aimAssembly(index){
    const ball=this.bodies[index],o=this.config.objects[index],targetIndex=this.config.objects.findIndex(q=>q.shape==='compound');if(!ball||o.shape!=='sphere'||targetIndex<0)return null;
    const target=this.bodies[targetIndex],assembly=this.config.objects[targetIndex];const candidates=[];
    for(const part of assembly.parts){
      const q=target.quaternion.mult(new this.C.Quaternion(...part.quaternion));
      const center=target.position.vadd(target.quaternion.vmult(new this.C.Vec3(...part.position)));const halfZ=part.size.reduce((sum,v,k)=>sum+Math.abs(q.vmult(new this.C.Vec3(...[0,1,2].map(j=>j===k?1:0))).z)*v/2,0);
      if(center.z-halfZ>.004)continue;
      const d=[center.x-ball.position.x,center.y-ball.position.y],length=Math.hypot(...d);if(length<1e-5)continue;let blocked=0,minClearance=Infinity;
      this.bodies.forEach((b,j)=>{if(j===index||j===targetIndex)return;const t=((b.position.x-ball.position.x)*d[0]+(b.position.y-ball.position.y)*d[1])/(length*length);if(t<=0||t>=1)return;const shape=this.config.objects[j],radius=shape.shape==='sphere'?shape.radius:Math.hypot(...shape.size.slice(0,2))/2;const clearance=Math.hypot(b.position.x-ball.position.x-t*d[0],b.position.y-ball.position.y-t*d[1])-radius-o.radius;minClearance=Math.min(minClearance,clearance);if(clearance<.002)blocked++;});
      candidates.push({direction:d,targetIndex,targetPart:part.id,blocked,minClearance,score:blocked*10+length});
    }
    candidates.sort((a,b)=>a.score-b.score);return candidates[0]||null;
  }
  releasePendulum(){
    const joint=this.joints[0];if(!joint)return null;const {spec,index}=joint,b=this.bodies[index],theta=spec.release_angle,d=spec.direction,L=spec.length;
    b.position.set(spec.anchor[0]-d[0]*L*Math.sin(theta),spec.anchor[1]-d[1]*L*Math.sin(theta),spec.anchor[2]-L*Math.cos(theta));b.velocity.setZero();b.angularVelocity.setZero();b.force.setZero();b.torque.setZero();b.wakeUp();b.aabbNeedsUpdate=true;this.world.broadphase.dirty=true;this.shots++;
    return{index,angle_degrees:theta*180/Math.PI,length:L,target:spec.target};
  }
  reset(){this.bodies.forEach((b,i)=>{b.position.copy(this.initial[i].p);b.quaternion.copy(this.initial[i].q);b.velocity.setZero();b.angularVelocity.setZero();b.force.setZero();b.torque.setZero();b.aabbNeedsUpdate=true;b.wakeUp();});this.world.broadphase.dirty=true;this.integrationStats=null;this.physicsAccumulator=0;this.time=0;this.shots=0;this.events=[];this.eventTimes.clear();this.contactPairs.clear();}
  snapshot(){const up=new this.C.Vec3(0,0,1),positions=this.geometryPositions();return{time:this.time,shots:this.shots,contacts:this.events.length,contact_pairs:this.contactPairs.size,events:this.events.slice(-8),
    joints:this.joints.map(j=>({object:j.spec.object,length_error:Math.abs(this.bodies[j.index].position.distanceTo(j.anchor.position)-j.spec.length)})),finite:this.bodies.every(b=>[...b.position.toArray(),...b.quaternion.toArray()].every(Number.isFinite)),
    integration:this.integrationStats||null,objects:this.bodies.map((b,i)=>({id:b.name,p:positions[i].toArray(),q:b.quaternion.toArray(),tilt:Math.acos(Math.min(1,Math.max(-1,b.quaternion.vmult(up).z)))*180/Math.PI,
      displacement:positions[i].distanceTo(new this.C.Vec3(...this.config.objects[i].position))}))};}
}
