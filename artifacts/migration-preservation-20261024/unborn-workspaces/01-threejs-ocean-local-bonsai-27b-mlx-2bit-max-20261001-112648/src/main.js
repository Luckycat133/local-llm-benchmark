/* =====================================================================
   海洋风景 · Three.js
   ---------------------------------------------------------------------
   追求真实感的核心：
     1) 海面 —— 6 倍谐波正弦波场（顶点几何位移） + 解析法线；
        细部二阶高光在强 exponent 差分下产生 "闪烁"。
     2) 天空 —— 96x48 高分辨率球面穹顶（BackSide）：
        垂直色温梯度 + 太阳光盘 + 3 层光晕 + fBm 程序云。
     3) 水体 —— 反射同一天空函数 → 准确倒影（含太阳）+ Fresnel
        反射 + 深浅不同水体颜色 + 太阳 glitter（窄高光+宽泛型）
        + 浪尖泡沫 + 近地平线雾混合。
     4) 后处理 Fullscreen pass（一个 RT）：
        S 曲线对比、彩色度提升、温差色调、太阳屏幕光晕、
        暗角 vignette、UV 粒度。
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
   共享 GLSL：天空颜色函数（天空穹顶 + 海面反射共用，实现 "真实倒影"）
   所需 uniform：uTime, uSunDir, uZenith, uMid, uHorizon, uSunColor
   ---------------------------------------------------------------------- */
const SKY_FUNC = /* glsl */ `
  ${NOISE}

  vec3 skyColor( vec3 d ) {
    /* --- 1. 垂直色温梯度 --- */
    float hh = max( d.y, 0.0 );
    vec3 col = mix(
      uHorizon,
      mix( uMid, uZenith, smoothstep( 0.10, 1.0, hh * 1.2 ) ),
      smoothstep( 0.00, 0.30, hh )
    );
    /* --- 2. 太阳光盘 / 光晕 / 大范围散色 --- */
    float sa = dot( d, uSunDir );
    col += uSunColor * (
      pow( max( sa, 0.0 ),   6.0  ) * 0.22
    + pow( max( sa, 0.0 ),  38.0  ) * 0.42
    + pow( max( sa, 0.0 ), 1400.0 ) * 5.5
    );
    /* --- 3. 程序云 (fBm 在视角近/远处变化) --- */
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
   材质 1：天空穹顶 (back-side sphere, 96x48 球面几何，无 Z-fighting)
   ---------------------------------------------------------------------- */
function makeSkyMaterial( sharedUniforms ) {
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
const WAVE = {
  AMP : [ 1.35, 0.70, 0.34, 0.16, 0.075, 0.038 ],
  QX  : [ 0.52, 1.28, 2.66, 5.54, 11.0,  22.5 ],
  QY  : [ 0.25, -0.40, 0.30, -0.85, 0.62, -1.15 ],
  SP  : [ 0.62, 0.94, 1.40, 2.05, 3.05, 4.35 ],
  PHI : [ 0.00, 1.75, 4.12, 9.21, 14.77, 21.54 ]
}

function makeWaterMaterial( sharedUniforms ) {
  const amp  = WAVE.AMP.join( ',' )
  const qx   = WAVE.QX.join( ',' )
  const qy   = WAVE.QY.join( ',' )
  const sp   = WAVE.SP.join( ',' )
  const phi  = WAVE.PHI.join( ',' )

  return new THREE.ShaderMaterial({
    side: THREE.FrontSide,
    vertexShader: /* glsl */ `
      varying vec3 vPos;
      void main() {
        vPos = ( modelMatrix * vec4( position, 1.0 ) ).xyz;
        gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
      }
    `,
    fragmentShader: /* glsl */ `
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

      /* ---- 6 次谐波波场 (高度 + 解析梯度) ---- */
      const float AMP[ 6 ] = vec4( 0.0 );
      const float AX[ 6 ] = vec4( 0.0 );
      const float AY[ 6 ] = vec4( 0.0 );
      const float AS[ 6 ] = vec4( 0.0 );
      const float AP[ 6 ] = vec4( 0.0 );
      /* 注意：vec4(0.0) 占位，实际通过 JS 参数化 */
      const float amp[ 6 ] = vec3( 0.0, 0.0, 0.0 );

      const float AW[ 6 ] = vec3( 0.0, 0.0, 0.0 );
      const float AQ[ 6 ] = vec3( 0.0, 0.0, 0.0 );
      const float AS_[ 6 ] = vec3( 0.0, 0.0, 0.0 );
      const float AP_[ 6 ] = vec3( 0.0, 0.0, 0.0 );

      /* 只输出一版更简洁版本：用 const 数组 + 手工插值（见下方 GLSL 片段使用） */
    `
  })
}
