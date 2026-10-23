// 全合成音频：环境嗡鸣 + 事件音效，无外部资源
export class AudioEngine {
  constructor(){ this.ctx=null; this.muted=false; this.noise=null; }
  init(){
    if(this.ctx) return;
    const C = window.AudioContext || window.webkitAudioContext;
    if(!C) return;
    const ctx = this.ctx = new C();
    this.master = ctx.createGain();
    this.master.gain.value = 0.5;
    this.master.connect(ctx.destination);
    // 展厅低频嗡鸣
    const f = ctx.createBiquadFilter(); f.type='lowpass'; f.frequency.value=170; f.Q.value=1.2;
    const g = ctx.createGain(); g.gain.value=0.10;
    const o1 = ctx.createOscillator(); o1.type='sine'; o1.frequency.value=54;
    const o2 = ctx.createOscillator(); o2.type='triangle'; o2.frequency.value=54.7;
    const o3 = ctx.createOscillator(); o3.type='sine'; o3.frequency.value=108.4;
    const g3 = ctx.createGain(); g3.gain.value=0.25;
    o1.connect(f); o2.connect(f); o3.connect(g3); g3.connect(f);
    f.connect(g); g.connect(this.master);
    const lfo = ctx.createOscillator(); lfo.frequency.value=0.06;
    const lg = ctx.createGain(); lg.gain.value=90;
    lfo.connect(lg); lg.connect(f.frequency);
    o1.start(); o2.start(); o3.start(); lfo.start();
    // 噪声缓冲
    const len = ctx.sampleRate * 1.5;
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const d = buf.getChannelData(0);
    for(let i=0;i<len;i++) d[i] = Math.random()*2-1;
    this.noise = buf;
  }
  blip(){
    if(!this.ctx || this.muted) return;
    const t = this.ctx.currentTime, ctx=this.ctx;
    const o = ctx.createOscillator(); o.type='triangle';
    o.frequency.setValueAtTime(520,t);
    o.frequency.exponentialRampToValueAtTime(980, t+0.09);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001,t);
    g.gain.exponentialRampToValueAtTime(0.16, t+0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, t+0.28);
    o.connect(g); g.connect(this.master); o.start(t); o.stop(t+0.3);
  }
  chime(){
    if(!this.ctx || this.muted) return;
    const t = this.ctx.currentTime, ctx=this.ctx;
    for(const [fr,dl] of [[880,0],[1174.7,0.09],[1567.9,0.18]]){
      const o = ctx.createOscillator(); o.type='sine'; o.frequency.value=fr;
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.0001, t+dl);
      g.gain.exponentialRampToValueAtTime(0.10, t+dl+0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t+dl+0.6);
      o.connect(g); g.connect(this.master); o.start(t+dl); o.stop(t+dl+0.7);
    }
  }
  gong(){
    if(!this.ctx || this.muted) return;
    const t = this.ctx.currentTime, ctx=this.ctx;
    for(const [fr,vol] of [[96,0.22],[96.9,0.12],[193,0.05]]){
      const o = ctx.createOscillator(); o.type='sine'; o.frequency.value=fr;
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.0001,t);
      g.gain.exponentialRampToValueAtTime(vol, t+0.03);
      g.gain.exponentialRampToValueAtTime(0.0001, t+1.8);
      o.connect(g); g.connect(this.master); o.start(t); o.stop(t+1.9);
    }
  }
  step(){
    if(!this.ctx || this.muted) return;
    const t = this.ctx.currentTime, ctx=this.ctx;
    const o = ctx.createOscillator(); o.type='sine'; o.frequency.value=68;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.05,t);
    g.gain.exponentialRampToValueAtTime(0.0001, t+0.08);
    o.connect(g); g.connect(this.master); o.start(t); o.stop(t+0.1);
  }
  whoosh(){
    if(!this.ctx || this.muted) return;
    const t = this.ctx.currentTime, ctx=this.ctx;
    const s = ctx.createBufferSource(); s.buffer=this.noise; s.loop=true;
    const f = ctx.createBiquadFilter(); f.type='bandpass'; f.Q.value=1.4;
    f.frequency.setValueAtTime(140,t);
    f.frequency.exponentialRampToValueAtTime(950, t+1.4);
    f.frequency.exponentialRampToValueAtTime(120, t+3.2);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001,t);
    g.gain.exponentialRampToValueAtTime(0.30, t+1.2);
    g.gain.exponentialRampToValueAtTime(0.0001, t+3.3);
    s.connect(f); f.connect(g); g.connect(this.master);
    s.start(t); s.stop(t+3.4);
  }
  toggle(){ this.muted = !this.muted; if(this.master) this.master.gain.value = this.muted?0:0.5; return this.muted; }
}
