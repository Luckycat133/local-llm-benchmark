import * as THREE from 'three'
import { PLANET_VERT, PLANET_FRAG, ATMO_VERT, ATMO_FRAG } from './shaders.js'

export class Planet {
  constructor(scene) {
    this.group = new THREE.Group()
    scene.add(this.group)

    const geo = new THREE.SphereGeometry(2.2, 96, 96)
    this.mat = new THREE.ShaderMaterial({
      vertexShader: PLANET_VERT,
      fragmentShader: PLANET_FRAG,
      uniforms: {
        uTime: { value: 0 },
        uModeA: { value: 0 },
        uModeB: { value: 0 },
        uBlend: { value: 1 },
        uColA: { value: new THREE.Color() },
        uColB: { value: new THREE.Color() },
        uColC: { value: new THREE.Color() },
        uLightDir: { value: new THREE.Vector3(0.4, 0.3, 1) },
        uAtmoColor: { value: new THREE.Color('#6f9ec6') },
        uAtmoI: { value: 0.75 },
      },
    })
    this.mesh = new THREE.Mesh(geo, this.mat)
    this.group.add(this.mesh)

    // 大气辉光壳（背面 + 加法混合）
    const atmoGeo = new THREE.SphereGeometry(2.2 * 1.16, 64, 64)
    this.atmoMat = new THREE.ShaderMaterial({
      vertexShader: ATMO_VERT,
      fragmentShader: ATMO_FRAG,
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.BackSide,
      uniforms: {
        uAtmoColor: { value: new THREE.Color('#6f9ec6') },
        uAtmoI: { value: 0.75 },
      },
    })
    this.atmo = new THREE.Mesh(atmoGeo, this.atmoMat)
    this.group.add(this.atmo)
  }

  // vis = 插值后的视觉状态
  apply(vis, t) {
    const u = this.mat.uniforms
    u.uTime.value = t
    u.uModeA.value = vis.planet.modeA
    u.uModeB.value = vis.planet.modeB
    u.uBlend.value = vis.planet.blend
    u.uColA.value.copy(vis.planet.colA)
    u.uColB.value.copy(vis.planet.colB)
    u.uColC.value.copy(vis.planet.colC)
    u.uLightDir.value.copy(vis.lightDir)
    u.uAtmoColor.value.copy(vis.planet.atmo)
    u.uAtmoI.value = vis.planet.atmoI
    this.atmoMat.uniforms.uAtmoColor.value.copy(vis.planet.atmo)
    this.atmoMat.uniforms.uAtmoI.value = vis.planet.atmoI * 1.1
  }

  update(t, dt, vis) {
    this.mesh.rotation.y += vis.planet.spin * dt
    // 孤独的漂浮：轻微起伏与摆动
    this.group.position.y = Math.sin(t * 0.23) * 0.14
    this.group.rotation.z = Math.sin(t * 0.11) * 0.05
  }
}
