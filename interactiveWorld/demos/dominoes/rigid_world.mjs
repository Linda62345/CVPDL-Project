// One rigid world is shared by every camera. No scripted toppling or video playback.
export class DominoWorld {
  constructor(C, config) {
    this.C=C;this.config=config;this.time=0;this.shots=0;this.events=[];this.initial=[];
    this.world=new C.World({gravity:new C.Vec3(0,0,-9.81),allowSleep:true});
    this.world.solver.iterations=config.physics.solver_iterations;
    this.world.solver.tolerance=1e-8;
    this.world.broadphase=new C.SAPBroadphase(this.world);
    const ground=new C.Material('felt'),ball=new C.Material('ball'),domino=new C.Material('ivory');
    this.world.defaultContactMaterial.friction=.35;this.world.defaultContactMaterial.restitution=.08;
    const contact=(a,b,friction,restitution)=>this.world.addContactMaterial(new C.ContactMaterial(a,b,{friction,restitution,contactEquationStiffness:config.physics.contact_stiffness,contactEquationRelaxation:config.physics.contact_relaxation}));
    contact(ground,ball,.12,.12);contact(ground,domino,.45,.02);contact(ball,domino,.25,.12);contact(domino,domino,.3,.04);contact(ball,ball,.05,.72);
    this.ground=new C.Body({mass:0,shape:new C.Plane(),material:ground});this.world.addBody(this.ground);
    this.balls=config.balls.map(o=>{
      const body=new C.Body({mass:o.mass,shape:new C.Sphere(o.radius),material:ball,linearDamping:.16,angularDamping:.16,sleepSpeedLimit:.02,sleepTimeLimit:.4});
      body.position.set(...o.position);body.name=o.id;this.world.addBody(body);return body;
    });
    this.dominoes=config.dominoes.map(o=>{
      const body=new C.Body({mass:o.mass,shape:new C.Box(new C.Vec3(...o.size.map(v=>v/2))),material:domino,
        linearDamping:.03,angularDamping:.08,sleepSpeedLimit:.012,sleepTimeLimit:.4});
      body.position.set(...o.position);body.quaternion.setFromEuler(0,0,o.yaw);body.name=o.id;this.world.addBody(body);return body;
    });
    this.dynamic=[...this.balls,...this.dominoes];
    for(const body of this.dynamic){
      this.initial.push({p:body.position.clone(),q:body.quaternion.clone()});
      body.addEventListener('collide',e=>{
        if(e.body===this.ground)return;
        const speed=Math.abs(e.contact.getImpactVelocityAlongNormal());
        if(speed>.025&&this.events.length<3000)this.events.push({time:this.time,a:body.name,b:e.body.name,speed});
      });
    }
    this.dt=config.physics.fixed_dt;
  }
  step(){this.world.step(this.dt);this.time+=this.dt;}
  shoot(index, direction, speed){
    const [x,y]=direction,n=Math.hypot(x,y);if(!Number.isFinite(n)||n<1e-8||index<0||index>=this.balls.length)return false;
    const body=this.balls[index],v=Math.max(.15,Math.min(2,speed));body.wakeUp();
    body.velocity.set(x/n*v,y/n*v,body.velocity.z);body.angularVelocity.set(-y/n*v/this.config.balls[index].radius,x/n*v/this.config.balls[index].radius,0);
    this.shots++;return true;
  }
  aimAtFirst(index=0){const p=this.balls[index].position,target=index===0?this.balls[1].position:this.dominoes[0].position;return[target.x-p.x,target.y-p.y];}
  reset(){
    this.dynamic.forEach((b,i)=>{b.position.copy(this.initial[i].p);b.quaternion.copy(this.initial[i].q);b.velocity.setZero();b.angularVelocity.setZero();b.force.setZero();b.torque.setZero();b.aabbNeedsUpdate=true;b.wakeUp();});
    this.time=0;this.shots=0;this.events=[];this.world.time=0;this.world.accumulator=0;
    this.world.broadphase.dirty=true;
  }
  snapshot(){
    const up=new this.C.Vec3(0,0,1);
    const tilt=this.dominoes.map(b=>Math.acos(Math.min(1,Math.max(-1,b.quaternion.vmult(up).z))));
    return{time:this.time,shots:this.shots,fallen:tilt.filter(t=>t>Math.PI/4).length,total:tilt.length,tilt,
      balls:this.balls.map(b=>b.position.toArray()),dominoes:this.dominoes.map(b=>({p:b.position.toArray(),q:b.quaternion.toArray()})),
      events:this.events.slice(-12),contacts:this.events.length,
      finite:this.dynamic.every(b=>[...b.position.toArray(),...b.quaternion.toArray(),...b.velocity.toArray()].every(Number.isFinite))};
  }
}
