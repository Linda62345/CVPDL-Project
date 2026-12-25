// Analytic contact construction for ball -> ball -> rigid target.
// Uses the current estimated world, not photo-specific aim angles or positions.
export function planRelay(config,positions,index){
  const source=config.objects[index];if(source?.shape!=='sphere')return null;
  const p=positions[index];let best=null;
  for(let j=0;j<config.objects.length;j++){
    const b=config.objects[j];if(j===index||b.shape!=='sphere')continue;
    const q=positions[j];
    for(let k=0;k<config.objects.length;k++){
      const target=config.objects[k];if(target.shape!=='box'||!['domino','wooden block'].includes(target.label))continue;
      const t=positions[k],dx=t[0]-q[0],dy=t[1]-q[1],distance=Math.hypot(dx,dy);if(distance<1e-9)continue;
      const nx=dx/distance,ny=dy/distance,R=source.radius+b.radius;
      const hit=[q[0]-nx*R,q[1]-ny*R],direction=[hit[0]-p[0],hit[1]-p[1]],length=Math.hypot(...direction);
      if(length<1e-8||(direction[0]*nx+direction[1]*ny)/length<.15)continue;
      // The constructed contact must be the first sphere intersection.
      const ox=p[0]-q[0],oy=p[1]-q[1],A=length*length,B=2*(direction[0]*ox+direction[1]*oy),D=B*B-4*A*(ox*ox+oy*oy-R*R);
      if(D<0)continue;const first=(-B-Math.sqrt(D))/(2*A);if(Math.abs(first-1)>.01)continue;
      const cost=length+distance;
      if(!best||cost<best.cost)best={direction,contactPoint:hit,relay:j,target:k,cost,method:'Analytic impact normal; estimated rigid world; no manual aim or pose changes'};
    }
  }
  return best;
}
