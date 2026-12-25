// Contact-friction policies for Cannon-es. Engine source remains unmodified; the solver is wrapped.
//
// v1 'si_contacts_v1'      (frictionReduction:true, mode:'heuristic'): Cannon's reduced-mass*g friction
//                          limit converted from force to impulse (x dt), averaged friction per shape pair.
//                          Kept for reproducing earlier worlds.
// v4 'coulomb_pgs_v4'      (default, 2026-12-16): friction impulse bound = mu * normal impulse of the same
//                          contact, updated every Gauss-Seidel iteration (projected Gauss-Seidel coupling as
//                          in Box2D/Bullet). Found because toppled dominos slid ~1.5 m under v1 in full
//                          scenes, while per-contact heuristic limits either over- (4 corners -> 4x) or
//                          under-estimate impact friction (domino-domino chains stalled at 12/31).
// The coupled solver is still an iterative approximation, not an exact LCP solution.
export function installSIContacts(C,world,{frictionReduction=false,mode=frictionReduction?'heuristic':'coulomb'}={}){
 world.narrowphase.enableFrictionReduction=frictionReduction;
 if(mode==='heuristic'){
  const solve=world.solver.solve.bind(world.solver);
  world.solver.solve=(dt,w)=>{for(const e of world.solver.equations)if(e instanceof C.FrictionEquation){e.minForce*=dt;e.maxForce*=dt;}return solve(dt,w);};
  return {version:'si_contacts_v1',friction_force_to_impulse:true,friction_reduction:frictionReduction};
 }
 if(frictionReduction)throw Error('Coulomb coupling needs one friction pair per contact point');
 const np=world.narrowphase,create=np.createFrictionEquationsFromContact.bind(np),g=()=>(world.frictionGravity||world.gravity).length();
 np.createFrictionEquationsFromContact=(contact,out)=>{
  const ok=create(contact,out);
  if(ok){const r=contact.bi.invMass+contact.bj.invMass,reduced=r>0?1/r:0;const mu=reduced>0?out[out.length-1].maxForce/(g()*reduced):0;
   for(const f of out.slice(-2)){f.contact=contact;f.mu=mu;}}
  return ok;
 };
 const lambda=[],Bs=[],invCs=[],link=[];
 world.solver.solve=(h,w)=>{
  const eqs=world.solver.equations,N=eqs.length,bodies=w.bodies;let iter=0;
  if(N===0)return 0;
  for(const b of bodies)b.updateSolveMassProperties();
  const index=new Map();for(let i=0;i<N;i++)if(eqs[i] instanceof C.ContactEquation)index.set(eqs[i],i);
  lambda.length=Bs.length=invCs.length=link.length=N;
  for(let i=0;i<N;i++){const c=eqs[i];lambda[i]=0;Bs[i]=c.computeB(h);invCs[i]=1/c.computeC();link[i]=c instanceof C.FrictionEquation&&c.contact?index.get(c.contact)??-1:-1;}
  for(const b of bodies){b.vlambda.set(0,0,0);b.wlambda.set(0,0,0);}
  const tol2=world.solver.tolerance*world.solver.tolerance;
  for(iter=0;iter!==world.solver.iterations;iter++){
   let tot=0;
   for(let j=0;j<N;j++){
    const c=eqs[j],lj=lambda[j];let lo=c.minForce,hi=c.maxForce;
    if(link[j]>=0){hi=c.mu*lambda[link[j]];lo=-hi;}
    else if(c instanceof C.FrictionEquation){hi=c.maxForce*h;lo=c.minForce*h;}
    let d=invCs[j]*(Bs[j]-c.computeGWlambda()-c.eps*lj);
    if(lj+d<lo)d=lo-lj;else if(lj+d>hi)d=hi-lj;
    lambda[j]+=d;tot+=d>0?d:-d;c.addToWlambda(d);
   }
   if(tot*tot<tol2)break;
  }
  for(const b of bodies){b.vlambda.vmul(b.linearFactor,b.vlambda);b.velocity.vadd(b.vlambda,b.velocity);b.wlambda.vmul(b.angularFactor,b.wlambda);b.angularVelocity.vadd(b.wlambda,b.angularVelocity);}
  for(let l=0;l<N;l++)eqs[l].multiplier=lambda[l]/h;
  return iter;
 };
 return {version:'coulomb_pgs_v4',friction_force_to_impulse:true,friction_reduction:false,coupling:'mu*normal_impulse per contact, per iteration'};
}
