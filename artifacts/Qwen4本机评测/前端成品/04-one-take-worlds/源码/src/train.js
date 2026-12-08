import * as THREE from 'three'
import { radialTexture, canvasTexture, clamp, lerp } from './utils.js'

const TRAIL_COUNT = 260

export function buildTrain() {
  const group = new THREE.Group()

  const bodyMat = new THREE.MeshStandardMaterial({
    color: 0x1d2b33, roughness: 0.42, metalness: 0.55,
    emissive: 0x16222a, emissiveIntensity: 0.35, // faint rim so the silhouette reads in the dark
  })
  const trimMat = new THREE.MeshStandardMaterial({ color: 0xc9a15a, roughness: 0.3, metalness: 0.9 })
  const darkMat = new THREE.MeshStandardMaterial({ color: 0x0c1116, roughness: 0.7, metalness: 0.3 })
  const glassMat = new THREE.MeshStandardMaterial({
    color: 0x120d05, emissive: 0xffd9a0, emissiveIntensity: 1.0, roughness: 0.4,
  })
  const lampMat = new THREE.MeshStandardMaterial({
    color: 0x201808, emissive: 0xfff1c9, emissiveIntensity: 1.8, roughness: 0.3,
  })

  const wheels = []
  const addWheel = (x, z, r = 1.05) => {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 0.42, 18), darkMat)
    w.rotation.x = Math.PI / 2
    w.position.set(x, r, z)
    const spoke = new THREE.Mesh(new THREE.BoxGeometry(r * 1.7, 0.16, 0.5), trimMat)
    w.add(spoke)
    group.add(w)
    wheels.push(w)
    return w
  }

  // ---- locomotive ----
  const loco = new THREE.Group()
  const chassis = new THREE.Mesh(new THREE.BoxGeometry(13.5, 1.1, 5.4), darkMat)
  chassis.position.y = 1.7
  loco.add(chassis)

  const boiler = new THREE.Mesh(new THREE.CylinderGeometry(2.5, 2.5, 8.6, 20), bodyMat)
  boiler.rotation.z = Math.PI / 2
  boiler.position.set(1.6, 4.1, 0)
  loco.add(boiler)

  const boilerBand = new THREE.Mesh(new THREE.TorusGeometry(2.56, 0.16, 8, 24), trimMat)
  boilerBand.rotation.y = Math.PI / 2
  boilerBand.position.set(3.4, 4.1, 0)
  loco.add(boilerBand)
  const boilerBand2 = boilerBand.clone()
  boilerBand2.position.x = -0.6
  loco.add(boilerBand2)

  const cab = new THREE.Mesh(new THREE.BoxGeometry(5.2, 5.4, 5.6), bodyMat)
  cab.position.set(-4.4, 4.9, 0)
  loco.add(cab)
  const cabRoof = new THREE.Mesh(new THREE.BoxGeometry(6.0, 0.5, 6.4), darkMat)
  cabRoof.position.set(-4.4, 7.8, 0)
  loco.add(cabRoof)

  // cab windows (both sides)
  for (const zs of [-1, 1]) {
    const win = new THREE.Mesh(new THREE.BoxGeometry(2.6, 1.7, 0.12), glassMat)
    win.position.set(-4.4, 5.9, zs * 2.85)
    loco.add(win)
  }

  const stack = new THREE.Mesh(new THREE.CylinderGeometry(0.85, 1.15, 3.1, 14), darkMat)
  stack.position.set(4.6, 7.6, 0)
  loco.add(stack)
  const stackLip = new THREE.Mesh(new THREE.CylinderGeometry(1.35, 0.95, 0.7, 14), trimMat)
  stackLip.position.set(4.6, 9.2, 0)
  loco.add(stackLip)

  const dome = new THREE.Mesh(new THREE.SphereGeometry(1.15, 16, 12), trimMat)
  dome.position.set(1.2, 6.6, 0)
  loco.add(dome)

  // headlight + beam
  const headLamp = new THREE.Mesh(new THREE.SphereGeometry(0.85, 14, 10), lampMat)
  headLamp.position.set(6.6, 6.2, 0)
  loco.add(headLamp)

  // soft volumetric-ish headlight: gradient fades along the cone length
  const beamFade = canvasTexture(8, 64, (ctx, w, h) => {
    const g = ctx.createLinearGradient(0, 0, 0, h)
    g.addColorStop(0, 'rgba(255,255,255,0.85)')
    g.addColorStop(0.55, 'rgba(255,255,255,0.28)')
    g.addColorStop(1, 'rgba(255,255,255,0)')
    ctx.fillStyle = g
    ctx.fillRect(0, 0, w, h)
  })
  const beam = new THREE.Mesh(
    new THREE.ConeGeometry(4.6, 22, 20, 1, true),
    new THREE.MeshBasicMaterial({
      map: beamFade, color: 0xffe9c0, transparent: true, opacity: 0.3, side: THREE.FrontSide,
      blending: THREE.AdditiveBlending, depthWrite: false,
    }),
  )
  beam.rotation.z = Math.PI / 2 // apex at the lamp, spreading forward
  beam.position.set(6.9 + 11, 5.4, 0)
  loco.add(beam)

  // cowcatcher
  const catcher = new THREE.Mesh(new THREE.ConeGeometry(2.4, 3.4, 4), trimMat)
  catcher.rotation.z = -Math.PI / 2
  catcher.rotation.x = Math.PI / 4
  catcher.position.set(7.6, 2.1, 0)
  loco.add(catcher)

  addWheel(3.4, 2.9, 1.5); addWheel(3.4, -2.9, 1.5)
  addWheel(-0.4, 2.9, 1.5); addWheel(-0.4, -2.9, 1.5)
  addWheel(-4.6, 2.9, 1.5); addWheel(-4.6, -2.9, 1.5)
  group.add(loco)

  // ---- carriages ----
  const buildCar = (cx) => {
    const car = new THREE.Group()
    const body = new THREE.Mesh(new THREE.BoxGeometry(11.5, 4.4, 5.2), bodyMat)
    body.position.set(0, 4.2, 0)
    car.add(body)
    const roof = new THREE.Mesh(new THREE.CylinderGeometry(2.7, 2.7, 11.6, 14, 1, false, 0, Math.PI), darkMat)
    roof.rotation.z = Math.PI / 2
    roof.position.set(0, 6.3, 0)
    car.add(roof)
    for (const zs of [-1, 1]) {
      for (let i = -1; i <= 1; i++) {
        const win = new THREE.Mesh(new THREE.BoxGeometry(2.5, 1.8, 0.12), glassMat)
        win.position.set(i * 3.4, 4.6, zs * 2.66)
        car.add(win)
      }
    }
    const under = new THREE.Mesh(new THREE.BoxGeometry(11.8, 0.9, 4.6), darkMat)
    under.position.set(0, 1.9, 0)
    car.add(under)
    addWheel(cx - 3.6, 2.7, 1.1); addWheel(cx - 3.6, -2.7, 1.1)
    addWheel(cx + 3.6, 2.7, 1.1); addWheel(cx + 3.6, -2.7, 1.1)
    car.position.x = cx
    group.add(car)
    return car
  }
  buildCar(-13.5)
  buildCar(-26.5)

  // couplings
  for (const cx of [-7.2, -20.2]) {
    const c = new THREE.Mesh(new THREE.BoxGeometry(1.6, 0.5, 0.5), trimMat)
    c.position.set(cx, 2.1, 0)
    group.add(c)
  }

  // ---- energy / smoke trail ----
  const trailGeo = new THREE.BufferGeometry()
  const tPos = new Float32Array(TRAIL_COUNT * 3)
  const tLife = new Float32Array(TRAIL_COUNT)
  trailGeo.setAttribute('position', new THREE.BufferAttribute(tPos, 3))
  trailGeo.setAttribute('aLife', new THREE.BufferAttribute(tLife, 1))
  const trailMat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: {
      uColor: { value: new THREE.Color(0xffbe6e) },
      uTex: { value: radialTexture('255,255,255', 64) },
      uScale: { value: 1 },
    },
    vertexShader: `
      attribute float aLife;
      varying float vLife;
      uniform float uScale;
      void main() {
        vLife = aLife;
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = (2.0 + aLife * 9.0) * uScale * (140.0 / -mv.z);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `
      uniform vec3 uColor;
      uniform sampler2D uTex;
      varying float vLife;
      void main() {
        vec4 t = texture2D(uTex, gl_PointCoord);
        float a = t.a * vLife * 0.85;
        if (a < 0.01) discard;
        gl_FragColor = vec4(uColor * (0.7 + vLife), a);
      }`,
  })
  const trail = new THREE.Points(trailGeo, trailMat)
  trail.frustumCulled = false
  group.add(trail)

  const parts = []
  for (let i = 0; i < TRAIL_COUNT; i++) parts.push({ life: 0, vx: 0, vy: 0, vz: 0, x: 0, y: -999, z: 0 })
  let emitAcc = 0

  const api = {
    group,
    wheels,
    glassMat,
    lampMat,
    beam,
    trailMat,
    headlight: null,
  }

  // warm cab lantern so the little train always reads as the hero
  const cabLight = new THREE.PointLight(0xffd9a0, 50, 80, 2)
  cabLight.position.set(-3, 8.5, 5)
  cabLight.userData.base = 50
  group.add(cabLight)

  // headlight spot (attached to scene by main, positioned here)
  const spot = new THREE.SpotLight(0xffe6b8, 0, 260, 0.42, 0.55, 1.2)
  spot.position.set(6.6, 6.2, 0)
  const spotTarget = new THREE.Object3D()
  spotTarget.position.set(90, -2, 0)
  group.add(spotTarget)
  spot.target = spotTarget
  group.add(spot)
  api.headlight = spot

  api.update = (dt, t, speed, weights, accent, motionScale = 1) => {
    // wheels
    const spin = (speed * dt) / 1.4
    for (const w of wheels) w.rotation.y -= spin

    // gentle sway & bob — the miniature train riding the one take
    const bobA = 0.16 + weights[2] * 0.5 + weights[4] * 0.9
    group.position.y = Math.sin(t * 2.1) * 0.12 * bobA * motionScale + weights[4] * 7.5
    group.rotation.z = Math.sin(t * 1.7 + 1.3) * 0.012 * bobA * motionScale
    group.rotation.x = Math.sin(t * 1.3) * 0.01 * bobA * motionScale

    // headlight stronger in dark worlds
    const headPow = 30 + weights[1] * 90 + weights[2] * 70 + weights[3] * 60 + weights[4] * 40
    spot.intensity = dampNum(spot.intensity, headPow, 4, dt)
    cabLight.intensity = dampNum(
      cabLight.intensity,
      35 + weights[0] * 35 + weights[1] * 30 + weights[2] * 35 + weights[3] * 14 + weights[4] * 18,
      4, dt,
    )
    beam.material.opacity = 0.02 + (weights[1] + weights[2] + weights[3]) * 0.025 + weights[4] * 0.02

    // trail color follows world accent
    trailMat.uniforms.uColor.value.lerp(accent, clamp(dt * 3, 0, 1))
    const emitRate = 26 + weights[2] * 30 + weights[3] * 22 + weights[4] * 55 + weights[1] * 10
    emitAcc += emitRate * dt

    // emit from stack (smoke/energy) and rear
    while (emitAcc >= 1) {
      emitAcc -= 1
      const p = parts.find((q) => q.life <= 0)
      if (!p) break
      const fromStack = Math.random() < 0.55
      p.life = 1
      if (fromStack) {
        p.x = 4.6 + (Math.random() - 0.5); p.y = 9.6; p.z = (Math.random() - 0.5) * 0.8
        p.vx = -2 - Math.random() * 3; p.vy = 3.5 + Math.random() * 3; p.vz = (Math.random() - 0.5) * 1.6
      } else {
        p.x = -31 + (Math.random() - 0.5) * 2; p.y = 1.6 + Math.random() * 1.5; p.z = (Math.random() - 0.5) * 2
        p.vx = -6 - Math.random() * 5; p.vy = 0.6 + Math.random() * 1.6; p.vz = (Math.random() - 0.5) * 2.4
      }
    }

    const posAttr = trailGeo.attributes.position
    const lifeAttr = trailGeo.attributes.aLife
    for (let i = 0; i < TRAIL_COUNT; i++) {
      const p = parts[i]
      if (p.life > 0) {
        p.life -= dt * 0.75
        p.x += p.vx * dt
        p.y += p.vy * dt
        p.z += p.vz * dt
        p.vy += (weights[2] > 0.4 ? 2.2 : 0.6) * dt // bubbles rise underwater
        p.vx *= 1 - 0.6 * dt
      } else {
        p.y = -999
      }
      posAttr.setXYZ(i, p.x, p.y, p.z)
      lifeAttr.setX(i, Math.max(0, p.life))
    }
    posAttr.needsUpdate = true
    lifeAttr.needsUpdate = true
  }

  return api
}

function dampNum(cur, tgt, lambda, dt) {
  return lerp(cur, tgt, 1 - Math.exp(-lambda * dt))
}