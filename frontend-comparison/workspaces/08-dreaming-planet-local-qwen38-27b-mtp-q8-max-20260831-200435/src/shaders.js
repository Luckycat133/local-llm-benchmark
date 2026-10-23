// GLSL 着色器：星球地表 / 大气辉光 / 天空穹顶 / 星辰 / 尘埃

const NOISE = /* glsl */`
  float hash(vec3 p){ p = fract(p*0.3183099 + 0.1); p *= 17.0;
    return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
  float vnoise(vec3 x){
    vec3 i = floor(x); vec3 f = fract(x); f = f*f*(3.0-2.0*f);
    return mix(mix(mix(hash(i), hash(i+vec3(1,0,0)), f.x),
                   mix(hash(i+vec3(0,1,0)), hash(i+vec3(1,1,0)), f.x), f.y),
               mix(mix(hash(i+vec3(0,0,1)), hash(i+vec3(1,0,1)), f.x),
                   mix(hash(i+vec3(0,1,1)), hash(i+vec3(1,1,1)), f.x), f.y), f.z);
  }
  float fbm(vec3 p){
    float v = 0.0, a = 0.5;
    for(int i=0;i<5;i++){ v += a*vnoise(p); p *= 2.03; a *= 0.5; }
    return v;
  }
`

export const PLANET_VERT = /* glsl */`
  varying vec3 vNormal;
  varying vec3 vWorld;
  void main(){
    vNormal = normalize(mat3(modelMatrix) * normal);
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorld = wp.xyz;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`

export const PLANET_FRAG = /* glsl */`
  uniform float uTime;
  uniform float uModeA;
  uniform float uModeB;
  uniform float uBlend;
  uniform vec3 uColA;
  uniform vec3 uColB;
  uniform vec3 uColC;
  uniform vec3 uLightDir;
  uniform vec3 uAtmoColor;
  uniform float uAtmoI;
  varying vec3 vNormal;
  varying vec3 vWorld;
  ${NOISE}

  float pattern(float mode, vec3 p){
    float t = uTime;
    if(mode < 0.5){                       // 0 清醒：灰色岩陆
      float n = fbm(p*2.2 + 0.4);
      float land = smoothstep(0.47, 0.56, n);
      return land*0.85 + fbm(p*6.0)*0.18;
    } else if(mode < 1.5){                // 1 潮汐：流动的海与泡沫
      float w = fbm(p*3.0 + vec3(0.0, t*0.12, 0.0));
      float wave = sin(p.y*14.0 + t*1.3 + w*7.0)*0.5 + 0.5;
      float foam = smoothstep(0.55, 0.78, w*0.55 + wave*0.45);
      return w*0.45 + foam*0.75;
    } else if(mode < 2.5){                // 2 熔炉：脉动的岩浆裂隙
      float r = fbm(p*3.5 + vec3(t*0.02));
      float crack = 1.0 - abs(r*2.0 - 1.0);
      crack = pow(crack, 6.0);
      float pulse = 0.7 + 0.3*sin(t*1.6 + r*9.0);
      return crack*pulse*1.35 + r*0.1;
    } else if(mode < 3.5){                // 3 晶簇：紫罗兰晶格
      vec3 c = floor(p*4.0);
      float id = hash(c);
      float facet = abs(vnoise(p*8.0));
      float cell = smoothstep(0.05, 0.5, facet + id*0.5);
      float shine = pow(hash(c + 1.7), 24.0) * (0.5 + 0.5*sin(t*2.0 + id*40.0));
      return cell*0.45 + id*0.4 + shine*0.85;
    } else if(mode < 4.5){                // 4 萤林：磷光脉络
      float v = fbm(p*2.5 + vec3(t*0.05));
      float vein = 1.0 - abs(sin(v*9.0));
      vein = pow(vein, 14.0);
      float glow = pow(fbm(p*7.0 - t*0.08), 6.0);
      return vein*1.15 + glow*0.28 + v*0.08;
    } else {                              // 5 寂白：起伏的沙丘
      float d = fbm(p*1.8);
      float dune = sin(p.x*4.0 + d*5.0 + t*0.04);
      float ripple = sin(p.y*28.0 + dune*8.0)*0.1;
      return d*0.45 + dune*0.28 + ripple;
    }
  }

  void main(){
    vec3 p = normalize(vWorld) * 2.0;     // 球面坐标，保持图案稳定
    float s = mix(pattern(uModeA, p), pattern(uModeB, p), uBlend);
    s = clamp(s, 0.0, 1.0);
    vec3 col = mix(uColA, uColB, s);
    col = mix(col, uColC, clamp(s*s*1.25, 0.0, 1.0));
    vec3 n = normalize(vNormal);
    vec3 ld = normalize(uLightDir);
    float diff = max(dot(n, ld), 0.0);
    col *= 0.26 + diff*0.9;
    vec3 vdir = normalize(cameraPosition - vWorld);
    float fres = pow(1.0 - max(dot(n, vdir), 0.0), 2.6);
    col += uAtmoColor * fres * uAtmoI;
    gl_FragColor = vec4(col, 1.0);
  }
`

export const ATMO_FRAG = /* glsl */`
  uniform vec3 uAtmoColor;
  uniform float uAtmoI;
  varying vec3 vNormalV;
  void main(){
    float rim = pow(max(0.72 - dot(normalize(vNormalV), vec3(0.0,0.0,1.0)), 0.0), 3.0);
    gl_FragColor = vec4(uAtmoColor, rim * uAtmoI * 0.9);
  }
`

export const ATMO_VERT = /* glsl */`
  varying vec3 vNormalV;
  void main(){
    vNormalV = normalMatrix * normal;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`

export const SKY_VERT = /* glsl */`
  varying vec3 vDir;
  void main(){
    vDir = position;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`

export const SKY_FRAG = /* glsl */`
  uniform vec3 uTop;
  uniform vec3 uBottom;
  uniform vec3 uNebula;
  uniform float uNebulaI;
  uniform vec3 uAurora;
  uniform float uAuroraI;
  uniform float uTime;
  varying vec3 vDir;
  ${NOISE}
  void main(){
    vec3 d = normalize(vDir);
    float h = d.y*0.5 + 0.5;
    vec3 col = mix(uBottom, uTop, smoothstep(0.0, 1.0, h));
    float n  = fbm(d*2.0 + vec3(0.0, uTime*0.004, 0.0));
    float n2 = fbm(d*5.0 - uTime*0.003);
    col += uNebula * (smoothstep(0.45, 0.85, n)*0.55 + smoothstep(0.55, 0.9, n2)*0.3) * uNebulaI;
    float band = smoothstep(0.1, 0.55, d.y) * (1.0 - smoothstep(0.5, 0.98, d.y));
    float ab = sin(d.x*4.0 + uTime*0.35 + fbm(d*3.0 + uTime*0.08)*5.0)*0.5 + 0.5;
    col += uAurora * band * ab * uAuroraI * 0.55;
    gl_FragColor = vec4(col, 1.0);
  }
`

export const STARS_VERT = /* glsl */`
  attribute float aSize;
  attribute float aPhase;
  uniform float uTime;
  uniform float uOpacity;
  varying float vA;
  void main(){
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    float tw = 0.55 + 0.45*sin(uTime*1.4 + aPhase);
    vA = tw * uOpacity;
    gl_PointSize = min(aSize * (0.7 + 0.5*tw) * (160.0 / -mv.z), 22.0);
    gl_Position = projectionMatrix * mv;
  }
`

export const STARS_FRAG = /* glsl */`
  uniform vec3 uColor;
  varying float vA;
  void main(){
    vec2 c = gl_PointCoord - 0.5;
    float a = smoothstep(0.5, 0.05, length(c));
    a *= a;
    gl_FragColor = vec4(uColor, a * vA);
  }
`

export const MOON_VERT = /* glsl */`
  varying vec3 vNormal;
  varying vec3 vWorld;
  void main(){
    vNormal = normalize(mat3(modelMatrix) * normal);
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorld = wp.xyz;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`

export const MOON_FRAG = /* glsl */`
  uniform vec3 uColor;
  uniform vec3 uLightDir;
  varying vec3 vNormal;
  varying vec3 vWorld;
  ${NOISE}
  void main(){
    float m = fbm(normalize(vWorld)*3.0)*0.35;
    float diff = max(dot(normalize(vNormal), normalize(uLightDir)), 0.0);
    vec3 col = uColor * (0.12 + diff*0.95) * (1.0 - m);
    gl_FragColor = vec4(col, 1.0);
  }
`
