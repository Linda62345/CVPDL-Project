import * as THREE from 'three';
import {OrbitControls} from '../../vendor/OrbitControls.js';
import * as C from '../../vendor/cannon-es.mjs';
import {PendulumWorld,caseConfig} from './pendulum_world.mjs';
const $=s=>document.querySelector(s),stage=$('#stage');
addEventListener('error',e=>$('#error').textContent=e.message);addEventListener('unhandledrejection',e=>$('#error').textContent=String(e.reason));
const appearance=await(await fetch('./appearance.json')).json();
let kind=new URLSearchParams(location.search).get('case')||'source';if(!['source','chain','tower'].includes(kind))kind='source';
let config=caseConfig(kind),sim=new PendulumWorld(C,config),paused=false,dragging=false,accumulator=0,last=performance.now(),lastContact=0;
const scene=new THREE.Scene();scene.background=new THREE.Color('#4a4439');scene.fog=new THREE.Fog('#4a4439',4,10);
const camera=new THREE.PerspectiveCamera(42,1,.01,30);camera.up.set(0,0,1);
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1;stage.prepend(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.minDistance=.3;controls.maxDistance=6;controls.maxPolarAngle=Math.PI*.485;
scene.add(new THREE.HemisphereLight(0xfff5dc,0x3c3022,1.8));const key=new THREE.DirectionalLight(0xfff3d5,3);key.position.set(1.2,-.4,2.8);key.castShadow=true;key.shadow.mapSize.set(2048,2048);Object.assign(key.shadow.camera,{left:-2,right:2,top:2,bottom:-2,near:.1,far:6});key.shadow.normalBias=.0005;key.shadow.bias=-.00002;scene.add(key);key.target.position.set(0,0,.1);scene.add(key.target);
// An inferred room/window environment supplies moving gold reflections; it is not a recovered room.
const canvas=document.createElement('canvas');canvas.width=1024;canvas.height=512;const p=canvas.getContext('2d');const g=p.createLinearGradient(0,0,0,512);g.addColorStop(0,'#c0b8a3');g.addColorStop(.55,'#696054');g.addColorStop(1,'#30281c');p.fillStyle=g;p.fillRect(0,0,1024,512);p.fillStyle='#fff9e8';p.fillRect(580,90,270,220);p.fillStyle='#2b2a26';for(let x=580;x<855;x+=67)p.fillRect(x,90,8,220);p.fillRect(580,200,270,8);p.fillStyle='#aa9a73';p.fillRect(130,130,120,80);
const env=new THREE.CanvasTexture(canvas);env.colorSpace=THREE.SRGBColorSpace;env.mapping=THREE.EquirectangularReflectionMapping;const pmrem=new THREE.PMREMGenerator(renderer);scene.environment=pmrem.fromEquirectangular(env).texture;env.dispose();pmrem.dispose();
const tex=await new THREE.TextureLoader().loadAsync('./'+appearance.wood_patch);tex.colorSpace=THREE.SRGBColorSpace;
const bed=new THREE.Mesh(new THREE.BoxGeometry(2.8,1.6,.055),new THREE.MeshBasicMaterial({map:tex,toneMapped:false}));bed.position.set(.2,0,-.029);scene.add(bed);
const shadow=new THREE.Mesh(new THREE.PlaneGeometry(2.8,1.6),new THREE.ShadowMaterial({opacity:.3,depthWrite:false}));shadow.position.set(.2,0,.0003);shadow.receiveShadow=true;scene.add(shadow);
const wall=new THREE.Mesh(new THREE.PlaneGeometry(5,3),new THREE.MeshStandardMaterial({color:0x787264,roughness:1}));wall.rotation.x=Math.PI/2;wall.position.set(.2,.8,1.2);scene.add(wall);
const darkWood=new THREE.MeshStandardMaterial({color:0x332619,roughness:.38});
function box(size,pos,material,group=scene){const m=new THREE.Mesh(new THREE.BoxGeometry(...size),material);m.position.set(...pos);m.castShadow=true;m.receiveShadow=true;group.add(m);return m;}
box([.23,.14,.035],[-.48,.09,.0175],darkWood);
const post=new THREE.Mesh(new THREE.CylinderGeometry(.015,.015,.58,24),darkWood);post.rotation.x=Math.PI/2;post.position.set(-.48,.09,.325);post.castShadow=true;scene.add(post);
function cylinderBetween(a,b,r,material){const vec=b.clone().sub(a),mesh=new THREE.Mesh(new THREE.CylinderGeometry(r,r,vec.length(),16),material);mesh.position.copy(a).add(b).multiplyScalar(.5);mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),vec.normalize());mesh.castShadow=true;return mesh;}
scene.add(cylinderBetween(new THREE.Vector3(-.48,.09,.615),new THREE.Vector3(-.18,0,.615),.009,darkWood));
const metal=new THREE.MeshStandardMaterial({color:0x5b5646,metalness:.85,roughness:.25});scene.add(cylinderBetween(new THREE.Vector3(-.18,0,.615),new THREE.Vector3(...config.anchor),.003,metal));
const bobMesh=new THREE.Mesh(new THREE.SphereGeometry(config.radius,64,48),new THREE.MeshPhysicalMaterial({color:0xb9953b,metalness:1,roughness:.16,clearcoat:.4,envMapIntensity:1.4}));bobMesh.castShadow=true;bobMesh.receiveShadow=true;scene.add(bobMesh);
const links=new THREE.Group();scene.add(links);const linkGeo=new THREE.TorusGeometry(.0032,.00065,6,12);for(let i=0;i<48;i++){const m=new THREE.Mesh(linkGeo,metal);links.add(m);}
let blockGroup=new THREE.Group();scene.add(blockGroup);let blockMeshes=[];
function rebuildMeshes(){
  for(const mesh of blockMeshes){mesh.geometry.dispose();mesh.material.dispose();}blockGroup.clear();
  blockMeshes=config.blocks.map((o,i)=>{const color=i===0?new THREE.Color().setRGB(...appearance.red_rgb.map(v=>v/255),THREE.SRGBColorSpace):new THREE.Color(o.color);const mat=new THREE.MeshStandardMaterial({color,roughness:i===0?.48:.8,envMapIntensity:.35});return box(o.size,o.position,mat,blockGroup);});
}
function home(){const center=kind==='chain'?new THREE.Vector3(.25,0,.22):new THREE.Vector3(-.12,0,.28),radius=kind==='chain'?.88:.52;camera.up.set(0,0,1);camera.fov=42;camera.updateProjectionMatrix();const half=THREE.MathUtils.degToRad(21),horizontal=Math.atan(Math.tan(half)*camera.aspect),dist=radius/Math.sin(Math.min(half,horizontal))*1.08;controls.target.copy(center);camera.position.copy(center).add(new THREE.Vector3(.70,-1.30,.72).normalize().multiplyScalar(dist));controls.update();}
function reset(){sim.reset();paused=false;accumulator=0;lastContact=0;$('#pause').textContent='暫停';$('#status').textContent='已重設。拉開金球，再放手觀察碰撞。';}
function setCase(value){kind=value;config=caseConfig(kind);sim=new PendulumWorld(C,config);paused=false;accumulator=0;lastContact=0;$('#pause').textContent='暫停';rebuildMeshes();home();$('#angle').value=kind==='tower'?'65':'50';$('#angleValue').textContent=$('#angle').value+'°';$('#caseSelect').value=kind;
  $('#subtitle').textContent=kind==='source'?'Goal Force 原圖：金色擺球＋紅色方塊':kind==='chain'?'延伸配置：金球 → 紅方塊 → 15 張骨牌':'延伸配置：金球 → 紅方塊 → 輕木塔';
  $('#provenance').textContent=kind==='source'?'原圖案例含人工幾何與物理先驗；金屬、紅漆與木桌外觀參考原圖，支架及房間為推估。不是任意照片自動重建，也不是 Goal Force 生成影片。':'這是另外設計的延伸玩法：新增的骨牌／輕木塔不在原圖中，不計入照片自動重建成果。所有碰撞與倒下由即時剛體模擬計算。';
  $('#status').textContent='先按「示範一次」，也可以自己拉開擺球。';history.replaceState(null,'','?case='+kind);
}
$('#caseSelect').onchange=e=>setCase(e.target.value);
$('#pull').onclick=()=>{sim.pull(-Number($('#angle').value));$('#status').textContent='已拉開金球，按「放手」開始；也可拖曳金球調整。';};
$('#release').onclick=()=>{if(Math.abs(sim.angle)<5){sim.pull(-Number($('#angle').value));}sim.release();$('#status').textContent='已放手：重力、碰撞與約束正在即時計算。';};
$('#demo').onclick=()=>{reset();sim.pull(-Number($('#angle').value));sim.release();$('#status').textContent='開始擺動；可以轉到另一側或慢速檢查接觸。';};
$('#reset').onclick=reset;$('#pause').onclick=()=>{paused=!paused;$('#pause').textContent=paused?'繼續':'暫停';};
$('#angle').oninput=()=>{$('#angleValue').textContent=$('#angle').value+'°';sim.pull(-Number($('#angle').value));};
$('#speed').oninput=()=>$('#speedValue').textContent=$('#speed').value+'×';
$('#home').onclick=home;$('#side').onclick=()=>{const v=camera.position.clone().sub(controls.target);v.applyAxisAngle(new THREE.Vector3(0,0,1),Math.PI*.55);camera.position.copy(controls.target).add(v);controls.update();};
$('#top').onclick=()=>{const center=kind==='chain'?new THREE.Vector3(.25,0,.1):new THREE.Vector3(-.12,0,.1);controls.target.copy(center);camera.position.copy(center).add(new THREE.Vector3(0,-.001,kind==='chain'?2.8:1.9).multiplyScalar(Math.max(1,1/camera.aspect)));controls.update();};
const ray=new THREE.Raycaster(),dragPlane=new THREE.Plane(new THREE.Vector3(0,1,0),0);
function setRay(e){const r=renderer.domElement.getBoundingClientRect();ray.setFromCamera(new THREE.Vector2((e.clientX-r.left)/r.width*2-1,1-(e.clientY-r.top)/r.height*2),camera);}
renderer.domElement.addEventListener('pointerdown',e=>{if(e.button!==0||paused)return;setRay(e);if(!ray.intersectObject(bobMesh).length)return;dragging=true;controls.enabled=false;const a=config.anchor,current=THREE.MathUtils.radToDeg(Math.atan2(sim.bob.position.x-a[0],a[2]-sim.bob.position.z));sim.pull(current);renderer.domElement.setPointerCapture(e.pointerId);},true);
renderer.domElement.addEventListener('pointermove',e=>{if(!dragging)return;setRay(e);const hit=ray.ray.intersectPlane(dragPlane,new THREE.Vector3());if(!hit)return;const a=config.anchor,angle=THREE.MathUtils.radToDeg(Math.atan2(hit.x-a[0],a[2]-hit.z));sim.pull(angle);$('#status').textContent=`拉開 ${Math.abs(sim.angle).toFixed(0)}°；放開滑鼠即可擺動。`;});
function releaseDrag(e){if(!dragging)return;dragging=false;controls.enabled=true;sim.release();if(renderer.domElement.hasPointerCapture(e.pointerId))renderer.domElement.releasePointerCapture(e.pointerId);}
renderer.domElement.addEventListener('pointerup',releaseDrag);renderer.domElement.addEventListener('pointercancel',releaseDrag);
function resize(){renderer.setSize(stage.clientWidth,stage.clientHeight);camera.aspect=stage.clientWidth/stage.clientHeight;camera.updateProjectionMatrix();}new ResizeObserver(resize).observe(stage);resize();setCase(kind);
renderer.setAnimationLoop(now=>{
  const dt=Math.min((now-last)/1000,.06);last=now;if(!paused){accumulator+=dt*Number($('#speed').value);while(accumulator>=config.dt){sim.step();accumulator-=config.dt;}}
  bobMesh.position.copy(sim.bob.position);bobMesh.quaternion.copy(sim.bob.quaternion);sim.blocks.forEach((b,i)=>{blockMeshes[i].position.copy(b.position);blockMeshes[i].quaternion.copy(b.quaternion);});
  const start=new THREE.Vector3(...config.anchor),direction=start.clone().sub(bobMesh.position).normalize(),end=bobMesh.position.clone().addScaledVector(direction,config.radius+.007),vec=end.clone().sub(start);const length=vec.length(),count=Math.min(48,Math.floor(length/.008));
  links.children.forEach((link,i)=>{link.visible=i<count;if(i>=count)return;link.position.copy(start).addScaledVector(vec,(i+.5)/count);link.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),vec.clone().normalize());if(i%2)link.rotateY(Math.PI/2);});
  const s=sim.snapshot();$('#metrics').textContent=`紅塊傾斜 ${s.redTilt.toFixed(0)}° · 倒下 ${s.fallen}/${s.total}`;
  if(s.contacts!==lastContact){lastContact=s.contacts;$('#status').textContent=kind==='source'?'金球與方塊已接觸；轉視角查看碰撞後的結果。':'已產生連鎖接觸；所有物件共享同一份物理狀態。';}
  controls.update();renderer.render(scene,camera);const r=renderer.domElement.getBoundingClientRect(),pt=bobMesh.position.clone().project(camera);
  renderer.domElement.dataset.state=JSON.stringify({...s,paused,camera:camera.position.toArray(),screenBob:[r.x+(pt.x+1)*r.width/2,r.y+(1-pt.y)*r.height/2]});
});
