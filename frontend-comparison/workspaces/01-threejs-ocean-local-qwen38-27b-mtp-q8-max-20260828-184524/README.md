# 海 · Three.js 海洋风景

纯程序化生成的写实海洋实时渲染（无任何外部贴图/模型）。

## 运行

```bash
npm install
npm run dev      # 开发
npm run build    # 构建到 dist/
```

## 实现

- **海面**：5 方向 Gerstner 波（顶点位移，物理色散相速度）+ 两级 FBM 噪声涟漪法线
- **光照**：Fresnel 天空反射、锐/宽双层太阳镜面（金色光路）、浪尖次表面散射（SSS）、浪尖泡沫
- **天空**：程瑞利风格三段渐变、程序化 FBM 卷云（域扭曲 + 云量/光照）、大气地平线雾
- **后期**：ACES 色调映射 + UnrealBloom（太阳辉光与浪花高光）
- **交互**：OrbitControls（拖拽/缩放），右上角面板可调时间（黄昏↔正午）、浪高、涟漪、云量、泛光、镜头漂移

## 调试

控制台暴露了 `window.__ocean`（{ skyMat, waterMat, camera, renderer, composer }），可直接检查 uniform。
