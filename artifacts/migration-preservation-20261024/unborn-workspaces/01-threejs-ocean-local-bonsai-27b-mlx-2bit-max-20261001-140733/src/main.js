/* =====================================================================
   海洋风景 · Three.js  (越真实越好)
   ---------------------------------------------------------------------
   真实感来源:
     1) 海面 = 6 倍谐波正弦波场 (顶点几何位移 + 解析法线), 微细层高光闪烁
     2) 天空 = 96x48 球面穹顶: 垂直色温梯度 + 太阳光盘 + 多层光晕 + fBm 程序云
     3) 水体 = 反射同一天空函数(准确倒影, 含太阳) + Fresnel + 深浅水体色
             + 太阳 glitter(窄高光 + 宽泛型) + 浪尖泡沫 + 地平线雾混合
     4) 后处理 Fullscreen pass: S 曲线、饱和、温差色调、
             屏幕太阳眩光、暗角 vignette、UV 粒度
   ===================================================================== */

import './style.css'
import * as THREE from 'three'

/* ----------------------------------------------------------------------
   共享 GLSL：2D 哈希 + 分形噪声（天空云 / 海面泡沫共用）
   ---------------------------------------------------------------------- */
const NOISE = /* glsl */ `
  float hash21( vec2 p ) {
    vec3 p3 = fract( p * vec3( 127.1, 311.7, 74.7 ) );
    p3 += dot( p3, p3.yzx + 0.543 );
    return fract( p3.x );
  }
  float vnoise2( vec2 p ) {
    vec2 i = floor( p );
    vec2 f = p - i;
    vec2 u = f * f * ( 1.0 - 2.0 * f );
    float a = hash21( i + vec2( 0.0, 0.0 ) );
    float b = hash21( i + vec2( 1.0, 0.0 ) );
    float c = hash21( i + vec2( 0.0, 1.0 ) );
    float d = hash21( i + vec2( 1.0, 1.0 ) );
    return mix( mix( a, b, u.x ), mix( c, d, u.x ), u.y );
  }
  float fbm2( vec2 p ) {
    float v = 0.0;
    float a = 1.0;
    for ( int i = 0; i < 5; i++ ) {
      v += a * vnoise2( p + vec2( float( i ) * 37.1 + 11.3, float( i ) * 17.3 + 7.7 ) );
      a *= 0.5;
      p *= 2.03;
      p += vec2( 0.13, 0.37 );
    }
    return v;
  }
`

/* ----------------------------------------------------------------------
   共享 GLSL：天空颜色函数 (天空穹顶 + 海面反射共用 → "真实倒影")
   使用 uniform: uTime uSunDir uZenith uMid uHorizon uSunColor
   ---------------------------------------------------------------------- */
const SKY_FUNC = /* glsl */ `
  ${NOISE}

  vec3 skyColor( vec3 d ) {
    /* ---- 1. 垂直色温梯度 ---- */
    float hh = max( d.y, 0.0 );
    vec3 col = mix(
      uHorizon,
      mix( uMid, uZenith, smoothstep( 0.10, 1.0, hh * 1.2 ) ),
      smoothstep( 0.00, 0.30, hh )
    );

    /* ---- 2. 太阳光盘 / 光晕 / 大范围散色 ---- */
    float sa = dot( d, uSunDir );
    col += uSunColor * (
      pow( max( sa, 0.0 ),   6.0  ) * 0.22
    + pow( max( sa, 0.0 ),  38.0  ) * 0.42
    + pow( max( sa, 0.0 ), 1400.0 ) * 5.5
    );

    /* ---- 3. 程序云 (fBm; 靠近地平线更细, 高空更粗) ---- */
    float sy = max( hh, 0.02 );
    if ( sy > 0.0 && sa > -0.25 ) {
      vec2 uv = d.xz / ( sy * 1.6 + 0.30 );
      uv.y   *= 0.85;
      float n  = fbm2( uv * 0.55 + vec2( uTime * 0.004, 0.0 ) );
      float c  = smoothstep( 0.52, 0.82, n );
      c      *= ( 1.0 - smoothstep( 0.55, 1.15, sy ) );
      c      *= 0.9;
      float lit = smoothstep( -0.15, 0.55, sa );
      vec3 cc   = mix( vec3( 0.55, 0.60, 0.66 ), vec3( 1.0, 0.93, 0.80 ), lit );
      col  = mix( col, cc, c * 0.45 );
      col += vec3( 1.0, 0.88, 0.65 ) * c * lit * 0.08;
    }
    return col;
  }
`

/* ----------------------------------------------------------------------
   材质 1：天空穹顶
   ---------------------------------------------------------------------- */
function makeSkyMaterial() {
  return new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() {
        vDir = normalize( position );
        gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float  uTime;
      uniform vec3   uSunDir;
      uniform vec3   uZenith;
      uniform vec3   uMid;
      uniform vec3   uHorizon;
      uniform vec3   uSunColor;
      varying vec3 vDir;
      ${SKY_FUNC}
      void main() {
        gl_FragColor = vec4( skyColor( normalize( vDir ) ), 1.0 );
      }
    `
  })
}

/* ----------------------------------------------------------------------
   材质 2：海面
   ---------------------------------------------------------------------- */
const WATER_VERT = /* glsl */ `
  varying vec3 vPos;
  void main() {
    vPos = ( modelMatrix * vec4( position, 1.0 ) ).xyz;
    gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
  }
`

const WATER_FRAG = /* glsl */ `
  uniform float  uTime;
  uniform vec3   uCam;
  uniform vec3   uSunDir;
  uniform vec3   uZenith;
  uniform vec3   uMid;
  uniform vec3   uHorizon;
  uniform vec3   uSunColor;
  uniform vec3   uShallow;
  uniform vec3   uDeep;
  uniform vec3   uHorizonFog;
  uniform float  uFogStart;
  uniform float  uFogEnd;

  varying vec3 vPos;
  ${SKY_FUNC}

  /* ---- 6 次谐波波场: 高度 + 解析梯度 (端限豆化波峰/波谷更陡) ---- */
  void waveField( vec2 p, float t, out float h, out vec2 grad ) {
    h = 0.0;
    grad = vec2( 0.0 );

    float ph;
    ph =  0.52 * p.x +  0.25 * p.y + 0.62 * t + 0.00;
    h += 1.35 * cos( ph ); grad -= vec2(  0.52,   0.25 ) * 1.35 * sin( ph );

    ph =  1.28 * p.x - 0.40 * p.y + 0.94 * t + 1.75;
    h += 0.70 * cos( ph ); grad -= vec2(  1.28,  -0.40 ) * 0.70 * sin( ph );

    ph =  2.66 * p.x + 0.30 * p.y + 1.40 * t + 4.12;
    h += 0.34 * cos( ph ); grad -= vec2(  2.66,   0.30 ) * 0.34 * sin( ph );

    ph =  5.54 * p.x - 0.85 * p.y + 2.05 * t + 9.21;
    h += 0.16 * cos( ph ); grad -= vec2(  5.54,  -0.85 ) * 0.16 * sin( ph );

    ph = 11.0  * p.x + 0.62 * p.y + 3.05 * t + 14.77;
    h += 0.075 * cos( ph ); grad -= vec2( 11.0,   0.62 ) * 0.075 * sin( ph );

    ph = 22.5  * p.x - 1.15 * p.y + 4.35 * t + 21.54;
    h += 0.038 * cos( ph ); grad -= vec2( 22.5,  -1.15 ) * 0.038 * sin( ph );
  }

  void main() {
    /* 波高度 + 解析法线 (水面法线 = normalize( gradX, gradY, 1 ) 反向) */
    float h;
    vec2 grad;
    waveField( vPos.xz, uTime, h, grad );
    vec3 N = normalize( vec3( -grad.x, -grad.y, 1.0 ) );

    /* 视线、反射方向(用于天空镜像采样) */
    vec3 V = normalize( uCam - vPos );
    vec3 R = reflect( V, N );
    vec3 skyR = skyColor( R );

    /* Fresnel 反射率 */
    float F = 0.02 + 0.98 * pow( 1.0 - max( dot( N, V ), 0.0 ), 5.0 );

    /* 水体本体颜色: 几乎水平时深蓝, 垂直下看时偏浅 */
    float deepMix = clamp( -V.y, 0.0, 1.0 ) * 0.55;
    vec3 water = mix( uShallow, uDeep, deepMix );

    vec3 col = mix( water, skyR, F );

    /* ---- 太阳 glitter: 宽泛型 + 窄高光 ---- */
    vec3 H  = normalize( V + uSunDir );
    float m = max( dot( N, H ), 0.0 );
    float spec = pow( m, 14.0 ) * 0.10 + pow( m, 250.0 ) * 3.5;
    float sunLow = 1.0 - min( 1.0, uSunDir.y * 5.0 );
    col += uSunColor * spec * F * ( 1.0 + 1.2 * sunLow );

    /* ---- 浪尖泡沫 ---- */
    float crest = smoothstep( 0.58, 0.92, h );
    float fluff = fbm2( vPos.xz * 0.14 + vec2( 0.0, uTime * 0.45 ) );
    float foamMask = smoothstep( 0.78, 0.96, fluff ) * crest
                    * ( 1.0 - smoothstep( 320.0, 520.0, length( vPos.xz ) ) );
    col = mix( col, vec3( 0.98, 0.97, 0.93 ), foamMask * 0.32 );

    /* ---- 地平线雾混合 ---- */
    float d = length( vPos.xz );
    col = mix( col, uHorizonFog, smoothstep( uFogStart, uFogEnd, d ) );

    gl_FragColor = vec4( col, 1.0 );
  }
`

/* ----------------------------------------------------------------------
   材质 3：后处理 (S 曲线 / 饱和 / 色调 / 太阳眩光 / vignette / 粒度)
   ---------------------------------------------------------------------- */
const POST_VERT = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = position.xy * 0.5 + 0.5;
    gl_Position = vec4( position.xy, 0.0, 1.0 );
  }
`

const POST_FRAG = /* glsl */ `
  uniform sampler2D uImage;
  uniform vec2      uRes;
  uniform vec2      uSunUV;
  uniform float     uSunCore;
  uniform float     uSunHalo;
  uniform float     uTime;

  varying vec2 vUv;
  ${NOISE}

  void main() {
    vec3 c = texture2D( uImage, vUv ).rgb;

    /* S 曲线对比 */
    c = 1.0 + ( c - 0.5 ) * 0.62;

    /* 饱和提升 */
    float luma = dot( c, vec3( 0.2126, 0.7152, 0.0722 ) );
    c = vec3( luma ) + ( c - vec3( luma ) ) * 1.18;

    /* 温差色调: 水偏青, 高光偏暖 */
    c = c + vec3( -0.010, 0.004, 0.015 );

    /* 屏幕空间太阳眩光 (宽晕 + 亮核) */
    vec2 sp = vUv - uSunUV;
    float sd = length( sp );
    c += vec3( 1.0, 0.84, 0.60 ) * uSunHalo * ( 1.0 - smoothstep( 0.0, 0.30, sd ) );
    c += vec3( 1.0, 0.90, 0.70 ) * uSunCore * ( 1.0 - smoothstep( 0.0, 0.05, sd ) );

    /* 暗角 vignette */
    float d2 = length( vUv - 0.5 ) * 2.0;
    c *= ( 1.0 - 0.32 * smoothstep( 0.42, 1.15, d2 ) );

    /* UV 粒度 */
    float gn = hash21( vUv * uRes + vec2( uTime * 31.7, uTime * 47.3 ) ) * 2.0 - 1.0;
    c += gn * 0.012;

    gl_FragColor = vec4( clamp( c, 0.0, 1.5 ), 1.0 );
  }
`

/* =====================================================================
   场景组装
   ===================================================================== */
const COL = {
  zenith:   new THREE.Color( 0.004, 0.032, 0.105 ),
  mid:      new THREE.Color( 0.045, 0.200, 0.520 ),
  horizon:  new THREE.Color( 0.620, 0.685, 0.710 ),
  sunColor: new THREE.Color( 1.000, 0.845, 0.580 ),
  shallow:  new THREE.Color( 0.028, 0.170, 0.210 ),
  deep:     new THREE.Color( 0.003, 0.042, 0.090 ),
  fog:      new THREE.Color( 0.600, 0.670, 0.700 )
}
const SUN_DIR = new THREE.Vector3( -0.33, 0.10, -0.941 ).normalize()

const LIGHTHOUSE_SUN_DIR = SUN_DIR.clone()  /* 仅用于 UI/光线方向 */

/* 天空/海面共享的 uniform 对象(同一引用, 两个 material 共用值) */
const shared = {
  uTime:     { value: 0 },
  uSunDir:   { value: SUN_DIR },
  uZenith:   { value: COL. zenith },
  uMid:      { value: COL.mid },
  uHorizon:  { value: COL.horizon },
  uSunColor: { value: COL.sunColor }
}

/* -------- 渲染器 -------- */
const canvas = document.createElement( 'canvas' )
canvas.style.cssText = 'position:fixed;inset:0;display:block;width:100vw;height:100vh;'
document.body.appendChild( canvas )
const renderer = new THREE.WebGLRenderer({
  canvas,
  antialias: true,
  powerPreference: 'high-performance'
})
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.02
renderer.outputColorSpace = THREE.SRGBColorSpace

/* -------- 场景 / 相机 -------- */
const scene = new THREE.Scene()
const camera = new THREE.PerspectiveCamera( 58, 1, 0.1, 4000 )
const LOOK = new THREE.Vector3( 0, 2.0, 0 )
const CAMR = 40

/* -------- 天空穹顶 -------- */
const skyMesh = new THREE.Mesh(
  new THREE.SphereGeometry( 620, 96, 64 ),
  makeSkyMaterial()
)
scene.add( skyMesh )

/* -------- 海面 -------- */
const waterMesh = new THREE.Mesh(
  new THREE.PlaneGeometry( 1200, 1200, 192, 192 ),
  new THREE.ShaderMaterial({
    side: THREE.FrontSide,
    vertexShader: WATER_VERT,
    fragmentShader: WATER_FRAG,
    uniforms: {
      ...shared,
      uCam:        { value: new THREE.Vector3() },
      uShallow:    { value: COL.shallow },
      uDeep:       { value: COL.deep },
      uHorizonFog: { value: COL.fog },
      uFogStart:   { value: 240.0 },
      uFogEnd:     { value: 520.0 }
    }
  })
)
waterMesh.geometry.rotateX( -Math.PI / 2 )
scene.add( waterMesh )

/* -------- 后处理 -------- */
const rt = new THREE.WebGLRenderTarget( innerWidth * ( renderer.dpr || 1 ), innerHeight * ( renderer.dpr || 1 ) )
const postMat = new THREE.ShaderMaterial({
  uniforms: {
    uImage: { value: null },
    uRes:   { value: new THREE.Vector2( innerWidth, innerHeight ) },
    uSunUV: { value: new THREE.Vector2( 0.5, 0.5 ) },
    uSunCore: { value: 0 },
    uSunHalo: { value: 0 },
    uTime: shared.uTime
  },
  fragmentShader: POST_FRAG,
  vertexShader: POST_VERT,
  depthWrite: false
})
const postMesh = new THREE.Mesh( new THREE.PlaneGeometry( 2, 2 ), postMat )
const postScene = new THREE.Scene()
postScene.add( postMesh )

/* -------- UI: 黑幕 veil + 提示文字 -------- */
const veil = document.createElement( 'div' )
veil.style.cssText = 'position:fixed;inset:0;background:#060a16;pointer-events:none;transition:opacity 2.2s ease-out;z-index:9999;'
document.body.appendChild( veil )

const hint = document.createElement( 'div' )
hint.textContent = 'OPEN SEA · three.js · 6-octave wave field · Fresnel · ACES'
hint.style.cssText = `
  position:fixed;left:14px;bottom:14px;z-index:10;
  color:rgba(232,238,244,0.55);font:500 11.5px/1.5 system-ui,-apple-system,sans-serif;
  letter-spacing:0.14em;pointer-events:none;user-select:none;
  text-shadow:0 0 8px rgba(0,0,0,0.7);
`
document.body.appendChild( hint )

/* -------- 自适应 -------- */
function onResize() {
  const dpr = Math.min( window.devicePixelRatio || 1, 2 )
  const w = window.innerWidth
  const h = window.innerHeight
  camera.aspect = w / h
  camera.updateProjectionMatrix()
  renderer.setSize( w, h )
  const bs = Math.min( window.innerWidth, window.innerHeight )
  rt.setSize( bs * dpr, bs * dpr )  /* 短边为分辨率, 性能/质量平衡 */
  postMat.uniforms.uRes.value.set( bs * dpr, bs * dpr )
}
window.addEventListener( 'resize', onResize )
onResize()

/* -------- 时钟 & 渲染主循环 -------- */
const clock = new THREE.Clock()
const sunNdc = new THREE.Vector3()
const viewDir = new THREE.Vector3()
const cameraV = shared.uCam.value
const LOOK_COPY = LOOK.clone()

const ss = ( a, b, x ) => {
  const t = THREE.MathUtils.clamp( ( x - a ) / ( b - a ), 0, 1 )
  return t * t * ( 3 - 2 * t )
}

function updateCamera( t ) {
  const swayA = Math.sin( t * 0.022 ) * 0.14
  camera.position.set(
    Math.sin( swayA ) * CAMR,
    4.4 + Math.sin( t * 1.15 ) * 0.18,
    Math.cos( swayA ) * CAMR
  )
  camera.lookAt( LOOK_COPY )
}
updateCamera( 0 )

function renderLoop() {
  requestAnimationFrame( renderLoop )
  const dt = Math.min( 0.08, clock.getDelta() )
  const t = performance.now() * 0.001

  shared.uTime.value = t

  updateCamera( t )
  shared.uCam.value.copy( camera.position )

  /* 太阳屏幕坐标 + 眩光强度 */
  sunNdc.copy( SUN_DIR ).project( camera )
  viewDir.set(
    LOOK_COPY.x - camera.position.x,
    LOOK_COPY.y - camera.position.y,
    LOOK_COPY.z - camera.position.z
  ).normalize()
  const cosA = THREE.MathUtils.clamp( viewDir.dot( SUN_DIR ), -1, 1 )
  const inView = sunNdc.z < 1.0
  if ( inView ) {
    postMat.uniforms.uSunUV.value.set(
      0.5 + sunNdc.x * 0.5,
      0.5 - sunNdc.y * 0.5
    )
    postMat.uniforms.uSunCore.value = ss( 0.88, 0.995, cosA ) * 0.85
    postMat.uniforms.uSunHalo.value = ss( 0.05, 0.85, cosA ) * 0.30
  } else {
    postMat.uniforms.uSunCore.value = 0
    postMat.uniforms.uSunHalo.value = 0
  }

  /* 两 pass: 场景 → RT; 后处理 → 屏幕 */
  renderer.setRenderTarget( rt )
  renderer.render( scene, camera )
  renderer.setRenderTarget( null )

  postMat.uniforms.uImage.value = rt.texture
  renderer.render( postScene, camera )
}
renderLoop()

/* 黑幕淡出 */
setTimeout( () => { veil.style.opacity = '0' }, 2400 )
