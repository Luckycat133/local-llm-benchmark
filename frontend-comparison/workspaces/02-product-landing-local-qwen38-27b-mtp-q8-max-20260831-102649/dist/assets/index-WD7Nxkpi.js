(function(){let e=document.createElement(`link`).relList;if(e&&e.supports&&e.supports(`modulepreload`))return;for(let e of document.querySelectorAll(`link[rel="modulepreload"]`))n(e);new MutationObserver(e=>{for(let t of e)if(t.type===`childList`)for(let e of t.addedNodes)e.tagName===`LINK`&&e.rel===`modulepreload`&&n(e)}).observe(document,{childList:!0,subtree:!0});function t(e){let t={};return e.integrity&&(t.integrity=e.integrity),e.referrerPolicy&&(t.referrerPolicy=e.referrerPolicy),t.credentials=e.crossOrigin===`use-credentials`?`include`:e.crossOrigin===`anonymous`?`omit`:`same-origin`,t}function n(e){if(e.ep)return;e.ep=!0;let n=t(e);fetch(e.href,n)}})();var e=(e,t=document)=>t.querySelector(e),t=(e,t=document)=>[...t.querySelectorAll(e)],n=matchMedia(`(prefers-reduced-motion: reduce)`).matches,r=[{id:`obsidian`,name:`曜石黑`,tag:`哑光深空`,desc:`深邃哑光涂层，低调而克制，是多数人的第一选择。`,check:`#f5f5fa`,vars:{"--accent":`#7fa8ff`,"--accent-2":`#5d7ce8`,"--accent-ink":`#0a1220`,"--glow":`rgba(127, 168, 255, 0.34)`,"--hp-cup-hi":`#3b3b47`,"--hp-cup-main":`#232330`,"--hp-cup-lo":`#0f0f16`,"--hp-band-hi":`#33333e`,"--hp-band-lo":`#1a1a22`,"--hp-pad-hi":`#26262e`,"--hp-pad-lo":`#0b0b10`,"--hp-plate":`#15151d`,"--hp-cushion":`#101017`}},{id:`moonstone`,name:`月岩白`,tag:`暖调陶瓷`,desc:`暖调陶瓷白，如月光落在岩石上，干净而温润。`,check:`#2a2118`,vars:{"--accent":`#ffb45e`,"--accent-2":`#ef8f3c`,"--accent-ink":`#2b1602`,"--glow":`rgba(255, 176, 94, 0.35)`,"--hp-cup-hi":`#ffffff`,"--hp-cup-main":`#e9e6de`,"--hp-cup-lo":`#c3beb0`,"--hp-band-hi":`#f4f1ea`,"--hp-band-lo":`#d7d2c4`,"--hp-pad-hi":`#f0ede6`,"--hp-pad-lo":`#cec9bb`,"--hp-plate":`#ddd8cc`,"--hp-cushion":`#cfc9bb`}},{id:`violet`,name:`暮光紫`,tag:`渐变夜幕`,desc:`暮色般的紫调，随光线流转出深空的渐变层次。`,check:`#f5f0ff`,vars:{"--accent":`#b18cff`,"--accent-2":`#8a63f0`,"--accent-ink":`#150a2e`,"--glow":`rgba(160, 120, 255, 0.4)`,"--hp-cup-hi":`#6a5b95`,"--hp-cup-main":`#4b3f70`,"--hp-cup-lo":`#2c2447`,"--hp-band-hi":`#5c4f85`,"--hp-band-lo":`#372e55`,"--hp-pad-hi":`#514579`,"--hp-pad-lo":`#251d3d`,"--hp-plate":`#372f56`,"--hp-cushion":`#2a2244`}},{id:`glacier`,name:`冰川蓝`,tag:`极地晨光`,desc:`极地冰川的蓝，冷静清澈，自带一份疏离的高级感。`,check:`#06222e`,vars:{"--accent":`#6fd8ff`,"--accent-2":`#3fb0e8`,"--accent-ink":`#03222f`,"--glow":`rgba(110, 210, 255, 0.4)`,"--hp-cup-hi":`#4c7396`,"--hp-cup-main":`#33516f`,"--hp-cup-lo":`#1d344c`,"--hp-band-hi":`#42658a`,"--hp-band-lo":`#24405c`,"--hp-pad-hi":`#3a5876`,"--hp-pad-lo":`#1a2f46`,"--hp-plate":`#28415c`,"--hp-cushion":`#1e3550`}}],i={color:0,qty:1,cart:0};function a(e){return`
<svg viewBox="40 128 440 424" role="img" aria-label="AURA X1 无线头戴耳机">
  <defs>
    <linearGradient id="hpb${e}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" class="hp-stop" style="stop-color:var(--hp-band-hi)"/>
      <stop offset="1" class="hp-stop" style="stop-color:var(--hp-band-lo)"/>
    </linearGradient>
    <radialGradient id="hpc${e}" cx="0.34" cy="0.28" r="0.95">
      <stop offset="0" class="hp-stop" style="stop-color:var(--hp-cup-hi)"/>
      <stop offset="0.55" class="hp-stop" style="stop-color:var(--hp-cup-main)"/>
      <stop offset="1" class="hp-stop" style="stop-color:var(--hp-cup-lo)"/>
    </radialGradient>
    <radialGradient id="hpp${e}" cx="0.4" cy="0.32" r="1">
      <stop offset="0" class="hp-stop" style="stop-color:var(--hp-pad-hi)"/>
      <stop offset="1" class="hp-stop" style="stop-color:var(--hp-pad-lo)"/>
    </radialGradient>
    <radialGradient id="hps${e}" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="rgba(0,0,0,0.4)"/>
      <stop offset="1" stop-color="rgba(0,0,0,0)"/>
    </radialGradient>
  </defs>

  <ellipse cx="260" cy="514" rx="185" ry="26" fill="url(#hps${e})"/>

  <path d="M118 310 C118 116 402 116 402 310" fill="none" stroke="url(#hpb${e})" stroke-width="44" stroke-linecap="round"/>
  <path class="hp-cushion-line" d="M146 306 C146 148 374 148 374 306" fill="none" stroke="var(--hp-cushion)" stroke-width="20" stroke-linecap="round" opacity="0.9"/>
  <path d="M128 292 C128 128 392 128 392 292" fill="none" stroke="rgba(255,255,255,0.13)" stroke-width="5" stroke-linecap="round" opacity="0.55"/>

  <rect x="97" y="290" width="42" height="84" rx="17" fill="url(#hpb${e})"/>
  <rect x="381" y="290" width="42" height="84" rx="17" fill="url(#hpb${e})"/>
  <line class="hp-notch" x1="106" y1="308" x2="130" y2="308"/>
  <line class="hp-notch" x1="390" y1="308" x2="414" y2="308"/>

  <g>
    <ellipse cx="118" cy="408" rx="68" ry="88" fill="url(#hpc${e})"/>
    <ellipse class="hp-edge" cx="118" cy="408" rx="68" ry="88" fill="none" stroke-width="1.5"/>
    <ellipse cx="118" cy="408" rx="48" ry="66" fill="url(#hpp${e})"/>
    <ellipse class="hp-plate" cx="118" cy="408" rx="30" ry="45" fill="var(--hp-plate)"/>
  </g>
  <g>
    <ellipse cx="402" cy="408" rx="68" ry="88" fill="url(#hpc${e})"/>
    <ellipse class="hp-edge" cx="402" cy="408" rx="68" ry="88" fill="none" stroke-width="1.5"/>
    <ellipse cx="402" cy="408" rx="48" ry="66" fill="url(#hpp${e})"/>
    <ellipse class="hp-plate" cx="402" cy="408" rx="30" ry="45" fill="var(--hp-plate)"/>
    <circle class="hp-led" cx="402" cy="440" r="4"/>
    <text class="hp-brand" x="402" y="404" text-anchor="middle">AURA</text>
  </g>
</svg>`}var o=0;t(`.hp-slot`).forEach(e=>{e.innerHTML=a(++o)});var s=e(`#colorName`),c=e(`#colorDesc`),l=e(`#buyColorName`),u=e(`meta[name="theme-color"]`);function d(e){i.color=e;let n=r[e],a=document.documentElement;for(let[e,t]of Object.entries(n.vars))a.style.setProperty(e,t);t(`.swatch`).forEach(t=>{let n=+t.dataset.i===e;t.classList.toggle(`active`,n),t.setAttribute(`aria-checked`,String(n))}),s.textContent=n.name,s.setAttribute(`data-tag`,n.tag),c.textContent=n.desc,l.textContent=n.name}function f(e){r.forEach((t,n)=>{let r=document.createElement(`button`);r.type=`button`,r.className=`swatch`,r.dataset.i=String(n),r.setAttribute(`role`,`radio`),r.setAttribute(`aria-label`,`${t.name}配色`),r.title=t.name,r.style.background=`linear-gradient(135deg, ${t.vars[`--hp-cup-hi`]}, ${t.vars[`--hp-cup-main`]} 55%, ${t.vars[`--hp-cup-lo`]})`,r.style.setProperty(`--check`,t.check),r.addEventListener(`click`,()=>d(n)),e.appendChild(r)})}f(e(`#swatchesColor`)),f(e(`#swatchesBuy`)),d(0);var p=e(`#themeBtn`);function m(e){document.documentElement.dataset.theme=e,p.setAttribute(`aria-pressed`,String(e===`light`));try{localStorage.setItem(`aura-theme`,e),u.setAttribute(`content`,e===`light`?`#f4f3ef`:`#08080d`)}catch{}}try{let e=localStorage.getItem(`aura-theme`),t=new URLSearchParams(location.search).get(`theme`);t===`light`||t===`dark`?m(t):e===`light`&&m(`light`)}catch{}p.addEventListener(`click`,()=>{m(document.documentElement.dataset.theme===`dark`?`light`:`dark`)});var h=e(`#nav`),g=e(`#hpParallax`),_=!1;function v(){let e=window.scrollY;h.classList.toggle(`scrolled`,e>24),!n&&g&&e<window.innerHeight*1.3&&(g.style.transform=`translate3d(0, ${Math.min(e*.16,150)}px, 0)`),_=!1}window.addEventListener(`scroll`,()=>{_||(_=!0,requestAnimationFrame(v))},{passive:!0}),v();var y=t(`.reveal`);if(n||!(`IntersectionObserver`in window))y.forEach(e=>e.classList.add(`in`));else{let e=new IntersectionObserver(t=>{t.forEach(t=>{t.isIntersecting&&(t.target.classList.add(`in`),e.unobserve(t.target))})},{threshold:.16,rootMargin:`0px 0px -7% 0px`});y.forEach(t=>e.observe(t))}function b(e){let t=parseFloat(e.dataset.count),r=parseInt(e.dataset.decimals||`0`,10),i=e.dataset.prefix||``,a=e.dataset.suffix||``;if(n){e.textContent=i+t.toFixed(r)+a;return}let o=performance.now();function s(n){let c=Math.min((n-o)/1500,1),l=1-(1-c)**3;e.textContent=i+(t*l).toFixed(r)+a,c<1&&requestAnimationFrame(s)}requestAnimationFrame(s)}var x=t(`[data-count]`);if(`IntersectionObserver`in window&&!n){let e=new IntersectionObserver(t=>{t.forEach(t=>{t.isIntersecting&&(b(t.target),e.unobserve(t.target))})},{threshold:.5});x.forEach(t=>e.observe(t))}var S=e(`#toast`),C;function w(e){S.textContent=e,S.classList.add(`show`),clearTimeout(C),C=setTimeout(()=>S.classList.remove(`show`),2800)}var T=e(`#qtyVal`);function E(e){i.qty=Math.max(1,Math.min(9,e)),T.textContent=i.qty}e(`#qtyMinus`).addEventListener(`click`,()=>E(i.qty-1)),e(`#qtyPlus`).addEventListener(`click`,()=>E(i.qty+1));var D=e(`#cartPill`),O=e(`#cartBadge`);function k(){D.hidden=!1,D.classList.remove(`bump`),D.offsetWidth,D.classList.add(`bump`)}e(`#addCart`).addEventListener(`click`,()=>{i.cart+=i.qty,O.textContent=i.cart,k(),w(`已加入购物袋 · ${r[i.color].name} × ${i.qty}`)}),e(`#buyNow`).addEventListener(`click`,()=>{w(`已为你锁定 ${r[i.color].name} × ${i.qty}，即将前往结算（演示）`)});var A=e(`#burger`),j=e(`#mobileMenu`);function M(e){document.body.classList.toggle(`menu-open`,e),A.setAttribute(`aria-expanded`,String(e)),j.setAttribute(`aria-hidden`,String(!e)),document.body.style.overflow=e?`hidden`:``}A.addEventListener(`click`,()=>M(!document.body.classList.contains(`menu-open`))),t(`#mobileMenu a`).forEach(e=>e.addEventListener(`click`,()=>M(!1))),window.addEventListener(`keydown`,e=>{e.key===`Escape`&&document.body.classList.contains(`menu-open`)&&M(!1)});