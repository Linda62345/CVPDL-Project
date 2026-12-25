import * as THREE from 'three';
import {OrbitControls} from '../../vendor/OrbitControls.js';
import * as CANNON from '../../vendor/cannon-es.mjs';
import {DominoWorld} from './rigid_world.mjs';
const $=s=>document.querySelector(s),stage=$('#stage'),status=$('#status');
addEventListener('error',e=>$('#error').textContent=e.message);
addEventListener('unhandledrejection',e=>$('#error').textContent=String(e.reason));
const config=await(await fetch('./world.json')).json(),sim=new DominoWorld(CANNON,config);
const scene=new THREE.Scene();scene.background=new THREE.Color('#243b36');scene.fog=new THREE.Fog('#243b36',4,9);
const camera=new THREE.PerspectiveCamera(43,1,.005,30);camera.up.set(0,0,1);
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,2));
renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.05;stage.prepend(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.minDistance=.16;controls.maxDistance=4;controls.maxPolarAngle=Math.PI*.485;
const center=new THREE.Vector3(-.06,.94,.045);
function home(){camera.up.set(0,0,1);controls.target.copy(center);camera.fov=43;camera.updateProjectionMatrix();const vertical=THREE.MathUtils.degToRad(camera.fov/2),horizontal=Math.atan(Math.tan(vertical)*camera.aspect),distance=.48/Math.sin(Math.min(vertical,horizontal))*1.07;camera.position.copy(center).add(new THREE.Vector3(-.40,-.75,.60).normalize().multiplyScalar(distance));controls.update();}
const hemi=new THREE.HemisphereLight(0xe9f3ed,0x36483b,2.1);scene.add(hemi);
const key=new THREE.DirectionalLight(0xfff3dc,2.6);key.position.set(-.7,.3,2.3);key.castShadow=true;
key.shadow.mapSize.set(2048,2048);Object.assign(key.shadow.camera,{left:-1.5,right:1.5,top:1.5,bottom:-1.5,near:.01,far:5});key.shadow.normalBias=.0005;key.shadow.bias=-.00002;scene.add(key);scene.add(key.target);key.target.position.set(0,1,0);
const envCanvas=document.createElement('canvas');envCanvas.width=1024;envCanvas.height=512;const ctx=envCanvas.getContext('2d');ctx.fillStyle='#343933';ctx.fillRect(0,0,1024,512);const grad=ctx.createLinearGradient(0,0,0,512);grad.addColorStop(0,'#bec6b0');grad.addColorStop(.55,'#313a31');grad.addColorStop(1,'#101914');ctx.fillStyle=grad;ctx.fillRect(0,0,1024,512);ctx.fillStyle='#fff8df';ctx.fillRect(80,140,160,70);ctx.fillStyle='#93a293';ctx.fillRect(650,180,100,40);
const env=new THREE.CanvasTexture(envCanvas);env.mapping=THREE.EquirectangularReflectionMapping;env.colorSpace=THREE.SRGBColorSpace;const pmrem=new THREE.PMREMGenerator(renderer);scene.environment=pmrem.fromEquirectangular(env).texture;env.dispose();pmrem.dispose();
const floorColor=new THREE.Color().setRGB(...config.floor_color_rgb.map(v=>v/255),THREE.SRGBColorSpace);
const bed=new THREE.Mesh(new THREE.BoxGeometry(2.4,2.5,.045),new THREE.MeshBasicMaterial({color:floorColor,toneMapped:false}));bed.position.set(0,1.03,-.024);scene.add(bed);
const shadow=new THREE.Mesh(new THREE.PlaneGeometry(2.4,2.5),new THREE.ShadowMaterial({opacity:.3,depthWrite:false}));shadow.position.set(0,1.03,.0002);shadow.receiveShadow=true;scene.add(shadow);
// Plain matching felt, no projected duplicate pieces, holes or image stretching.
const wood=new THREE.MeshStandardMaterial({color:0x372b22,roughness:.6});
for(const x of [-1.24,1.24]){const rail=new THREE.Mesh(new THREE.BoxGeometry(.08,2.66,.075),wood);rail.position.set(x,1.03,-.004);scene.add(rail);}
for(const y of [-.26,2.32]){const rail=new THREE.Mesh(new THREE.BoxGeometry(2.56,.08,.075),wood);rail.position.set(0,y,-.004);scene.add(rail);}
const cream=new THREE.MeshStandardMaterial({color:0xc8c49c,roughness:.5,envMapIntensity:.25});
const texLoader=new THREE.TextureLoader();
const dominoMeshes=[];
for(const [i,o] of config.dominoes.entries()){
  const photo=await texLoader.loadAsync('./'+o.face);photo.colorSpace=THREE.SRGBColorSpace;photo.anisotropy=renderer.capabilities.getMaxAnisotropy();
  const face=new THREE.MeshBasicMaterial({map:photo,toneMapped:false});
  const c=document.createElement('canvas');c.width=128;c.height=320;const p=c.getContext('2d');p.fillStyle='#c8c49c';p.fillRect(0,0,128,320);p.fillStyle='#28291d';p.fillRect(6,158,116,3);
  const spots=[[.25,.2],[.75,.2],[.5,.35],[.25,.5],[.75,.5],[.25,.8],[.75,.8]];
  for(let k=0;k<2;k++)for(let j=0;j<(i+k)%6+1;j++){const [x,y]=spots[j];p.beginPath();p.ellipse(x*128,k*160+y*145,7,8,0,0,Math.PI*2);p.fill();}
  const backTex=new THREE.CanvasTexture(c);backTex.colorSpace=THREE.SRGBColorSpace;
  const back=new THREE.MeshStandardMaterial({map:backTex,roughness:.55});
  // Assign the observed crop to the side actually visible from the source camera.
  // Other faces use explicit inferred pips, never a camera-facing billboard.
  const mats=[back,back,back,back,cream,cream];
  const toEye=new THREE.Vector3(...config.camera.position).sub(new THREE.Vector3(...o.position));
  const localX=new THREE.Vector3(Math.cos(o.yaw),Math.sin(o.yaw),0),localY=new THREE.Vector3(-Math.sin(o.yaw),Math.cos(o.yaw),0);
  const dx=toEye.dot(localX),dy=toEye.dot(localY);
  mats[Math.abs(dx)>Math.abs(dy)?(dx>0?0:1):(dy>0?2:3)]=face;
  const mesh=new THREE.Mesh(new THREE.BoxGeometry(...o.size),mats);
  mesh.castShadow=true;mesh.receiveShadow=true;scene.add(mesh);dominoMeshes.push(mesh);
}
// The source arch is retained as a static, approximate background structure.
for(const [i,o] of config.arch.entries()){
  const tex=await texLoader.loadAsync('./'+config.dominoes[i%9].face);tex.colorSpace=THREE.SRGBColorSpace;
  const mat=new THREE.MeshBasicMaterial({map:tex,toneMapped:false});const mesh=new THREE.Mesh(new THREE.BoxGeometry(...o.size),[cream,cream,mat,mat,cream,cream]);mesh.position.set(...o.position);mesh.castShadow=true;scene.add(mesh);
}
const ballMeshes=config.balls.map(o=>{
  const mesh=new THREE.Mesh(new THREE.SphereGeometry(o.radius,64,40),new THREE.MeshPhysicalMaterial({color:o.color,roughness:.18,metalness:0,clearcoat:1,clearcoatRoughness:.1,envMapIntensity:.9}));mesh.castShadow=true;mesh.receiveShadow=true;scene.add(mesh);return mesh;
});
let paused=false,last=performance.now(),accumulator=0,lastContact=0,drag=null,selected=0;
const arrow=new THREE.ArrowHelper(new THREE.Vector3(1,0,0),new THREE.Vector3(),.1,0xd7f39c,.02,.009);arrow.visible=false;scene.add(arrow);
const plane=new THREE.Plane(new THREE.Vector3(0,0,1),-config.balls[0].radius),raycaster=new THREE.Raycaster();
function point(e){const r=renderer.domElement.getBoundingClientRect();raycaster.setFromCamera(new THREE.Vector2((e.clientX-r.left)/r.width*2-1,1-(e.clientY-r.top)/r.height*2),camera);return raycaster.ray.intersectPlane(plane,new THREE.Vector3());}
function shoot(index,dir){if(paused)return;selected=index;sim.shoot(index,dir,+$('#power').value);status.textContent=index===0?'白球已推出：觀察紅球接力與骨牌翻倒。':'紅球已推出：可以轉視角看真實剛體碰撞。';}
$('#demo').onclick=()=>shoot(0,sim.aimAtFirst(0));$('#redDemo').onclick=()=>shoot(1,sim.aimAtFirst(1));
$('#pause').onclick=()=>{paused=!paused;$('#pause').textContent=paused?'繼續':'暫停';};
$('#reset').onclick=()=>{sim.reset();paused=false;lastContact=0;accumulator=0;$('#pause').textContent='暫停';status.textContent='已回復原始擺位；可再次推球。';};
$('#power').oninput=()=>$('#powerValue').textContent=(+$('#power').value).toFixed(2);
$('#speed').oninput=()=>$('#speedValue').textContent=$('#speed').value+'×';
$('#home').onclick=home;$('#side').onclick=()=>{const offset=camera.position.clone().sub(controls.target);offset.applyAxisAngle(new THREE.Vector3(0,0,1),Math.PI*.65);camera.position.copy(controls.target).add(offset);controls.update();};
$('#top').onclick=()=>{camera.up.set(0,0,1);camera.fov=43;camera.updateProjectionMatrix();controls.target.copy(center);camera.position.copy(center).add(new THREE.Vector3(0,-.001,1.15*Math.max(1,1/camera.aspect)));controls.update();};
$('#sourceView').onclick=()=>{camera.position.set(...config.camera.position);camera.up.set(0,0,1);controls.target.set(...config.camera.target);camera.fov=THREE.MathUtils.radToDeg(2*Math.atan(config.camera.image_size[1]/(2*config.camera.focal_px)));camera.updateProjectionMatrix();controls.update();status.textContent='推估的照片相機；窄螢幕可能裁切，立體全景可看完整場景。';};
renderer.domElement.addEventListener('pointerdown',e=>{
  if(e.button!==0||paused)return;const p=point(e);if(!p)return;
  const dist=sim.balls.map(b=>Math.hypot(p.x-b.position.x,p.y-b.position.y));const i=dist.indexOf(Math.min(...dist));
  if(dist[i]>config.balls[i].radius*1.8)return;
  selected=i;drag={i,p};controls.enabled=false;renderer.domElement.setPointerCapture(e.pointerId);
},true);
renderer.domElement.addEventListener('pointermove',e=>{if(!drag)return;const p=point(e);if(!p)return;drag.p=p;const b=sim.balls[drag.i].position;const d=new THREE.Vector3(p.x-b.x,p.y-b.y,0);const len=d.length();if(len>.01){arrow.position.set(b.x,b.y,.07);arrow.setDirection(d.normalize());arrow.setLength(Math.min(len,.35),.025,.012);arrow.visible=true;}});
function release(e){if(!drag)return;const b=sim.balls[drag.i].position,d=[drag.p.x-b.x,drag.p.y-b.y];if(Math.hypot(...d)>.018)shoot(drag.i,d);drag=null;arrow.visible=false;controls.enabled=true;if(renderer.domElement.hasPointerCapture(e.pointerId))renderer.domElement.releasePointerCapture(e.pointerId);}
renderer.domElement.addEventListener('pointerup',release);renderer.domElement.addEventListener('pointercancel',()=>{drag=null;arrow.visible=false;controls.enabled=true;});
function resize(){const w=stage.clientWidth,h=stage.clientHeight;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix();}new ResizeObserver(resize).observe(stage);resize();home();
renderer.setAnimationLoop(now=>{
  const dt=Math.min((now-last)/1000,.06);last=now;
  if(!paused){accumulator+=dt*Number($('#speed').value);while(accumulator>=sim.dt){sim.step();accumulator-=sim.dt;}}
  sim.dynamic.forEach((b,i)=>{const mesh=i<ballMeshes.length?ballMeshes[i]:dominoMeshes[i-ballMeshes.length];mesh.position.copy(b.position);mesh.quaternion.copy(b.quaternion);});
  const state=sim.snapshot();$('#counter').textContent=`倒下 ${state.fallen} / ${state.total}`;$('#stats').textContent=`${state.fallen} 張翻倒 · ${state.shots} 次操作`;
  if(state.contacts!==lastContact){lastContact=state.contacts;const e=state.events.at(-1);if(e)status.textContent=`碰撞：${e.a==='white'?'白球':e.a==='red'?'紅球':'骨牌'} → ${e.b==='white'?'白球':e.b==='red'?'紅球':'骨牌'} · 可暫停、換角度檢查`;}
  controls.update();renderer.render(scene,camera);
  const rect=renderer.domElement.getBoundingClientRect();renderer.domElement.dataset.state=JSON.stringify({...state,paused,camera:camera.position.toArray(),target:controls.target.toArray(),
    screenBalls:ballMeshes.map(b=>{const p=b.position.clone().project(camera);return[rect.x+(p.x+1)*rect.width/2,rect.y+(1-p.y)*rect.height/2];})});
});
