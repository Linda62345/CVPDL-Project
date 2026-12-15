import * as THREE from 'three'
import { OrbitControls } from './vendor/OrbitControls.js'
import { GLTFLoader } from './vendor/GLTFLoader.js'

const renderScene = new THREE.Scene()
renderScene.background = new THREE.Color('#181b22')
const stage = document.querySelector('#stage')
const camera = new THREE.PerspectiveCamera(40, 1, .015, 90)
const renderer = new THREE.WebGLRenderer({antialias:true, preserveDrawingBuffer:true})
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5))
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.2
stage.appendChild(renderer.domElement)
const controls = new OrbitControls(camera,renderer.domElement)
controls.autoRotateSpeed = 1.1
controls.maxPolarAngle = Math.PI*.485
renderScene.add(new THREE.HemisphereLight(0xf3f6ff,0x6a6473,1.75))
for (const [x,y,z,power] of [[2,7,1,2.7],[-4,5,-3,1.3]]) {
  const light = new THREE.DirectionalLight(0xffffff,power)
  light.position.set(x,y,z)
  renderScene.add(light)
}
const selector = document.querySelector('#scene')
const replays = await fetch('./models/replays.json').then(r=>r.json())
for (const r of replays) selector.add(new Option(`${r.id}（${r.scene}）`, r.id))
const gfVideo = document.querySelector('#gf')
const loader = new GLTFLoader()
const status = document.querySelector('#status')
let model, data, balls, shadows, start, currentRequest = 0
let background, wallCenter, playing = false
const shadowTexture = (() => {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 64
  const ctx = canvas.getContext('2d')
  const gradient = ctx.createRadialGradient(32,32,0,32,32,32)
  gradient.addColorStop(0,'#050505b5')
  gradient.addColorStop(.45,'#05050568')
  gradient.addColorStop(1,'#05050500')
  ctx.fillStyle = gradient
  ctx.fillRect(0,0,64,64)
  return new THREE.CanvasTexture(canvas)
})()

function resize() {
  const {clientWidth:w, clientHeight:h} = stage
  renderer.setSize(w,h)
  camera.aspect = w/h
  camera.updateProjectionMatrix()
}
new ResizeObserver(resize).observe(stage)
resize()
function setFrame(frame) {
  if (!data) return
  setPositions(data.tracks[frame])
}
function setPositions(positions) {
  positions.forEach((xyz,i)=>{
    balls[i].position.fromArray(xyz)
    shadows[i].position.set(xyz[0],.002,xyz[2])
  })
}
function pose(angle, elevation=29) {
  const center = new THREE.Vector3().fromArray(data.center)
  const direction = new THREE.Vector3().fromArray(data.source_eye).sub(center)
  const yaw = Math.atan2(direction.z,direction.x) + angle*Math.PI/180
  const pitch = elevation*Math.PI/180
  const distance = Math.hypot(...data.span)*1.43
  camera.position.set(center.x+distance*Math.cos(pitch)*Math.cos(yaw),
                      center.y+distance*Math.sin(pitch),
                      center.z+distance*Math.cos(pitch)*Math.sin(yaw))

  controls.target.copy(center)
  controls.update()
}
async function load(name) {
  const serial = ++currentRequest
  status.value = '載入中'
  const [next, result] = await Promise.all([
    fetch(`./models/${name}.json`).then(r=>{if (!r.ok) throw Error('讀不到場景資料');return r.json()}),
    loader.loadAsync(`./models/${name}.glb`)
  ])
  if (serial!==currentRequest) return
  if (model) renderScene.remove(model)
  data = next
  model = result.scene
  renderScene.add(model)
  balls = data.ball_nodes.map(name=>model.getObjectByName(name))
  background = model.getObjectByName('Background_room_wall')
  wallCenter = background ? new THREE.Box3().setFromObject(background).getCenter(new THREE.Vector3()) : undefined
  shadows = balls.map(ball=>{
    const radius = ball.geometry.computeBoundingSphere() || ball.geometry.boundingSphere
    const size = 3.5*radius.radius
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(size,size),
      new THREE.MeshBasicMaterial({map:shadowTexture,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1}))
    mesh.rotation.x = -Math.PI/2
    model.add(mesh)
    return mesh
  })
  setFrame(0)
  pose(-16)
  start = performance.now()
  selector.value = name
  if (gfVideo) { gfVideo.src = `./videos/${name}.mp4`; gfVideo.load() }
  playing = false; document.querySelector('#motion').textContent='播放球路'
  status.value = `${balls.length} 顆球 · 拖曳旋轉／滾輪縮放`
}
selector.onchange=()=>load(selector.value).catch(e=>status.value=e.message)
document.querySelector('#orbit').onclick=e=>{
  controls.autoRotate=!controls.autoRotate
  e.currentTarget.textContent=controls.autoRotate?'暫停環繞':'自動環繞'
}
document.querySelector('#overview').onclick=()=>{camera.fov=40;camera.updateProjectionMatrix();pose(-16)}
function photoPose() {
  // 反推的原照片相機：OpenCV（x 右、y 下、z 前）→ three.js（x 右、y 上、看 -z）
  const pc = data.photo_camera; if (!pc) return pose(0,15)
  const R = pc.R
  const right = new THREE.Vector3(...R[0]), down = new THREE.Vector3(...R[1]), fwd = new THREE.Vector3(...R[2])
  camera.position.fromArray(pc.eye)
  const m = new THREE.Matrix4().makeBasis(right, down.clone().negate(), fwd.clone().negate())
  camera.quaternion.setFromRotationMatrix(m)
  camera.fov = 2*Math.atan(pc.size[1]/2/pc.f)*180/Math.PI; camera.updateProjectionMatrix()
  const dist = new THREE.Vector3().fromArray(data.center).sub(camera.position).length()
  controls.target.copy(camera.position.clone().add(fwd.multiplyScalar(dist)))
}
document.querySelector('#original').onclick=()=>photoPose()
document.querySelector('#motion').onclick=e=>{
  playing=!playing
  start=performance.now()
  if(!playing) setFrame(0)
  if (gfVideo) { gfVideo.currentTime = 0; playing ? gfVideo.play() : gfVideo.pause() }
  e.currentTarget.textContent=playing?'停止球路':'播放球路'
}
function render() {
  if (background) {
    const center = controls.target
    const side = wallCenter.clone().sub(center).dot(camera.position.clone().sub(center))
    background.visible = side < 0 && document.querySelector('#background').checked
  }
  renderer.render(renderScene,camera)
}
renderer.setAnimationLoop(()=>{
  if (window.__offline) return
  if(playing && data) {
    const t = (gfVideo && !gfVideo.paused) ? gfVideo.currentTime : (performance.now()-start)/1000
    setFrame(Math.min(Math.floor(t*data.fps), data.tracks.length-1))
    if (gfVideo && gfVideo.ended) { gfVideo.currentTime = 0; gfVideo.play() }
  }
  controls.update()
  render()
})

// ---- 離線輸出用（render_glb.py 透過 Playwright 呼叫）：指定相機、幀、球路，畫一張 ----
let trailLines = []
function snap(o) {
  if (o.width) { renderer.setSize(o.width, o.height); camera.aspect = o.width / o.height }
  playing = false
  setFrame(Math.min(o.frame, data.tracks.length - 1))
  camera.position.fromArray(o.eye); camera.up.fromArray(o.up || [0, 1, 0])
  camera.fov = o.fov
  if (o.viewOffset) camera.setViewOffset(...o.viewOffset); else camera.clearViewOffset()
  camera.updateProjectionMatrix()
  controls.target.fromArray(o.target); camera.lookAt(controls.target)
  for (const l of trailLines) model.remove(l)
  trailLines = []
  if (o.trails) {
    const cols = [0xffffff, 0xff4040, 0xffd000]
    data.cab_nodes.forEach((name, k) => {
      const i = data.ball_nodes.indexOf(name)
      const pts = data.tracks.slice(0, o.frame + 1).map(f => new THREE.Vector3(f[i][0], 0.004, f[i][2]))
      if (pts.length < 2) return
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({color: cols[k]}))
      model.add(line); trailLines.push(line)
    })
  }
  if (background) {
    const side = wallCenter.clone().sub(controls.target).dot(camera.position.clone().sub(controls.target))
    background.visible = side < 0
  }
  renderer.render(renderScene, camera)
  return renderer.domElement.toDataURL('image/png')
}
window.scenePreview = {load, pose, setFrame, setPositions, render, snap, get data() { return data }}

load(replays[0].id).catch(e=>status.value=e.message)
