// Assisted photo case plus explicitly designed extensions. All reactions are rigid dynamics.
export function caseConfig(kind='source') {
  const blocks=[{id:'red_block',position:[.04,0,.12],size:[.04,.105,.24],mass:.12,color:'#a62612',source:'photo_shape_prior'}];
  if(kind==='chain')for(let i=0;i<15;i++)blocks.push({id:`domino_${i}`,position:[.24+i*.052,0,.05],size:[.012,.042,.10],mass:.015,color:i%2?'#e6d8ae':'#c4ac73',source:'designed_extension'});
  if(kind==='tower')for(let layer=0;layer<7;layer++)for(let j=0;j<3;j++)blocks.push({id:`tower_${layer}_${j}`,
    position:[.285+(layer%2?0:(j-1)*.041),(layer%2?(j-1)*.041:0),.013+layer*.026+.0001],
    size:layer%2?[.123,.039,.026]:[.039,.123,.026],mass:.008,color:layer%2?'#cda679':'#b88b5d',source:'designed_extension'});
  return {kind,anchor:[-.18,0,.55],length:.42,radius:.055,mass:.7,dt:1/240,blocks,
    source:'assets/source.png',assisted:true,physical_parameters:'Unmeasured priors; no inverse physics estimation',
    note:kind==='source'?'Goal Force Pendulum photo, assisted geometry and material estimates':'Designed extension of Pendulum; additional objects do not come from the photo'};
}

export class PendulumWorld {
  constructor(C,config){
    this.C=C;this.config=config;this.time=0;this.releases=0;this.events=[];this.contactKeys=new Map();this.holding=true;this.angle=0;this.azimuth=0;this.maxLengthError=0;
    this.world=new C.World({gravity:new C.Vec3(0,0,-9.81),allowSleep:true});this.world.solver.iterations=45;this.world.solver.tolerance=1e-9;this.world.broadphase=new C.SAPBroadphase(this.world);
    const groundMat=new C.Material('ground'),solidMat=new C.Material('solid'),goldMat=new C.Material('gold');
    const contact=(a,b,friction,restitution)=>this.world.addContactMaterial(new C.ContactMaterial(a,b,{friction,restitution,contactEquationStiffness:1e8,contactEquationRelaxation:1}));
    contact(groundMat,solidMat,.55,.025);contact(solidMat,solidMat,.35,.06);contact(goldMat,solidMat,.2,.15);contact(goldMat,groundMat,.2,.05);
    this.floor=new C.Body({mass:0,shape:new C.Plane(),material:groundMat});this.world.addBody(this.floor);
    this.anchor=new C.Body({mass:0});this.anchor.position.set(...config.anchor);this.world.addBody(this.anchor);
    this.bob=new C.Body({mass:config.mass,shape:new C.Sphere(config.radius),material:goldMat,linearDamping:.012,angularDamping:.04,allowSleep:false});this.bob.name='gold_ball';this.bob.position.set(config.anchor[0],config.anchor[1],config.anchor[2]-config.length);this.world.addBody(this.bob);
    this.constraint=new C.DistanceConstraint(this.anchor,this.bob,config.length,1e6);this.constraint.collideConnected=false;
    this.world.addConstraint(this.constraint);
    this.blocks=config.blocks.map(o=>{const b=new C.Body({mass:o.mass,shape:new C.Box(new C.Vec3(...o.size.map(v=>v/2))),material:solidMat,linearDamping:.025,angularDamping:.055,sleepSpeedLimit:.025,sleepTimeLimit:.5});b.position.set(...o.position);b.name=o.id;this.world.addBody(b);return b;});
    this.dynamic=[this.bob,...this.blocks];
    for(const b of this.dynamic)b.addEventListener('collide',e=>{
      if(e.body===this.floor)return;const impact=Math.abs(e.contact.getImpactVelocityAlongNormal()),key=[b.name,e.body.name].sort().join('|');
      if(impact>.06&&this.time-(this.contactKeys.get(key)??-100)>.08){this.contactKeys.set(key,this.time);this.events.push({time:this.time,a:b.name,b:e.body.name,impact});if(this.events.length>1000)this.events.shift();}
    });
    this.pull(0);
  }
  pull(degrees,azimuth=0){
    this.angle=Math.max(-75,Math.min(75,degrees));this.azimuth=azimuth;
    const theta=this.angle*Math.PI/180,L=this.config.length,a=this.config.anchor;
    this.constraint.disable();this.holding=true;this.bob.type=this.C.Body.KINEMATIC;this.bob.updateMassProperties();
    this.bob.position.set(a[0]+L*Math.sin(theta)*Math.cos(azimuth),a[1]+L*Math.sin(theta)*Math.sin(azimuth),a[2]-L*Math.cos(theta));
    this.bob.velocity.setZero();this.bob.angularVelocity.setZero();this.bob.force.setZero();this.bob.torque.setZero();this.bob.aabbNeedsUpdate=true;this.world.broadphase.dirty=true;this.bob.wakeUp();
  }
  release(){
    if(!this.holding)return false;
    this.holding=false;this.bob.type=this.C.Body.DYNAMIC;this.bob.updateMassProperties();this.bob.wakeUp();this.constraint.enable();this.releases++;return true;
  }
  step(){this.world.step(this.config.dt);this.time+=this.config.dt;this.maxLengthError=Math.max(this.maxLengthError,Math.abs(this.bob.position.distanceTo(this.anchor.position)-this.config.length));}
  reset(){
    this.blocks.forEach((b,i)=>{b.position.set(...this.config.blocks[i].position);b.quaternion.set(0,0,0,1);b.velocity.setZero();b.angularVelocity.setZero();b.force.setZero();b.torque.setZero();b.aabbNeedsUpdate=true;b.wakeUp();});
    this.time=0;this.events=[];this.contactKeys.clear();this.releases=0;this.maxLengthError=0;this.world.time=0;this.world.accumulator=0;this.bob.quaternion.set(0,0,0,1);this.pull(0);
  }
  snapshot(){
    const up=new this.C.Vec3(0,0,1),tilt=this.blocks.map(b=>Math.acos(Math.min(1,Math.max(-1,b.quaternion.vmult(up).z)))*180/Math.PI);
    return{kind:this.config.kind,time:this.time,releases:this.releases,holding:this.holding,angle:this.angle,
      bob:this.bob.position.toArray(),bobQuaternion:this.bob.quaternion.toArray(),blocks:this.blocks.map(b=>({p:b.position.toArray(),q:b.quaternion.toArray()})),
      redTilt:tilt[0],fallen:tilt.filter(v=>v>45).length,total:tilt.length,events:this.events.slice(-8),contacts:this.events.length,
      lengthError:Math.abs(this.bob.position.distanceTo(this.anchor.position)-this.config.length),maxLengthError:this.maxLengthError,
      finite:this.dynamic.every(b=>[...b.position.toArray(),...b.quaternion.toArray()].every(Number.isFinite))};
  }
}
