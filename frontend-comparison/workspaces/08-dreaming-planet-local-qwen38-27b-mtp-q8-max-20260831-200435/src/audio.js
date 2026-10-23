// 程序化声音引擎：纯 Web Audio 合成，每个梦境一套配方
// 结构：drone(osc) -> filter -> voiceGain;  noise -> nfilter -> voiceGain;  events -> voiceGain
//       voiceGain -> master ->(dry + convolver wet)-> destination

class Voice {
  constructor(ctx, out, recipe) {
    this.ctx = ctx
    this.recipe = recipe
    const t0 = ctx.currentTime
    const g = ctx.createGain()
    g.gain.value = 0
    g.connect(out)
    this.gain = g

    const nodes = []
    const rec = recipe

    // 低通/高通滤波器（承载所有 drone）
    const filt = ctx.createBiquadFilter()
    filt.type = rec.filter.t
    filt.frequency.value = rec.filter.f
    filt.connect(g)
    nodes.push(filt)
    if (rec.filter.lfo) {
      const lfo = ctx.createOscillator()
      lfo.frequency.value = rec.filter.lfo.r
      const lg = ctx.createGain()
      lg.gain.value = rec.filter.f * rec.filter.lfo.d
      lfo.connect(lg).connect(filt.frequency)
      lfo.start(t0)
      nodes.push(lfo, lg)
    }

    // drone 振荡器
    for (const d of rec.drones) {
      const osc = ctx.createOscillator()
      osc.type = d.t
      osc.frequency.value = d.f
      if (d.d) osc.detune.value = d.d
      const dg = ctx.createGain()
      dg.gain.value = d.g * rec.masterG
      osc.connect(dg).connect(filt)
      osc.start(t0)
      nodes.push(osc, dg)
    }

    // 噪声层（海浪 / 炉火 / 风 / 晶鸣）
    if (rec.noise) {
      const src = ctx.createBufferSource()
      src.buffer = Voice.noiseBuffer(ctx)
      src.loop = true
      const nf = ctx.createBiquadFilter()
      nf.type = rec.noise.t
      nf.frequency.value = rec.noise.f
      nf.Q.value = rec.noise.q || 0.8
      const ng = ctx.createGain()
      ng.gain.value = rec.noise.g * rec.masterG
      src.connect(nf).connect(ng).connect(g)
      src.start(t0)
      nodes.push(src, nf, ng)
      if (rec.noise.lfo) {
        const lfo = ctx.createOscillator()
        lfo.frequency.value = rec.noise.lfo.r
        const lg = ctx.createGain()
        lg.gain.value = rec.noise.g * rec.masterG * rec.noise.lfo.d
        lfo.connect(lg).connect(ng.gain)
        lfo.start(t0)
        nodes.push(lfo, lg)
      }
    }
    this.nodes = nodes
  }

  static noiseBuffer(ctx) {
    const len = ctx.sampleRate * 2
    const buf = ctx.createBuffer(1, len, ctx.sampleRate)
    const data = buf.getChannelData(0)
    for (let i = 0; i < len; i++) data[i] = Math.random() * 2 - 1
    return buf
  }

  fadeTo(level, dur) {
    const now = this.ctx.currentTime
    this.gain.gain.cancelScheduledValues(now)
    this.gain.gain.setValueAtTime(this.gain.gain.value, now)
    this.gain.gain.linearRampToValueAtTime(level, now + dur)
  }

  playNote(note, ev) {
    const ctx = this.ctx
    const now = ctx.currentTime
    const osc = ctx.createOscillator()
    osc.type = ev.t
    osc.frequency.value = note
    if (ev.slide) osc.frequency.setTargetAtTime(note * ev.slide, now + 0.06, 0.35)
    const env = ctx.createGain()
    env.gain.setValueAtTime(0, now)
    env.gain.linearRampToValueAtTime(ev.g * this.recipe.masterG, now + 0.06)
    env.gain.exponentialRampToValueAtTime(0.0001, now + ev.dec)
    osc.connect(env).connect(this.gain)
    osc.start(now)
    osc.stop(now + ev.dec + 0.1)
  }

  dispose() {
    for (const n of this.nodes) {
      try {
        if (n.stop) n.stop()
        n.disconnect()
      } catch (e) { /* 已停止 */ }
    }
    try { this.gain.disconnect() } catch (e) { /* 已断开 */ }
  }
}

export class AudioEngine {
  constructor() {
    this.ctx = null
    this.master = null
    this.voice = null
    this.nextEvent = 0
    this.pending = null
  }

  get ready() { return !!this.ctx }

  // 必须在用户手势中调用
  start() {
    if (this.ctx) {
      if (this.ctx.state === 'suspended') this.ctx.resume()
      return
    }
    const ctx = new (window.AudioContext || window.webkitAudioContext)()
    this.ctx = ctx

    const master = ctx.createGain()
    master.gain.value = 0
    master.connect(ctx.destination)

    // 干声 + 卷积混响
    const dry = ctx.createGain()
    dry.gain.value = 0.65
    master.connect(dry).connect(ctx.destination)

    const len = Math.floor(ctx.sampleRate * 2.6)
    const ir = ctx.createBuffer(2, len, ctx.sampleRate)
    for (let ch = 0; ch < 2; ch++) {
      const d = ir.getChannelData(ch)
      for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 2.8) * 0.4
    }
    const conv = ctx.createConvolver()
    conv.buffer = ir
    const wet = ctx.createGain()
    wet.gain.value = 0.5
    master.connect(conv).connect(wet).connect(ctx.destination)
    this.master = master

    // 淡入总音量
    master.gain.setValueAtTime(0, ctx.currentTime)
    master.gain.linearRampToValueAtTime(0.4, ctx.currentTime + 2.5)

    if (this.pending) {
      const v = new Voice(ctx, master, this.pending)
      v.fadeTo(1, 2.0)
      this.voice = v
      this.nextEvent = ctx.currentTime + 2
      this.pending = null
    }
  }

  setDream(dream, dur = 3.2) {
    if (!this.ctx) { this.pending = dream.audio; return }
    const old = this.voice
    const v = new Voice(this.ctx, this.master, dream.audio)
    v.fadeTo(1, dur)
    this.voice = v
    this.nextEvent = this.ctx.currentTime + dur * 0.8
    if (old) {
      old.fadeTo(0, dur)
      setTimeout(() => old.dispose(), (dur + 0.4) * 1000)
    }
  }

  // 每帧调用：按当前梦境配方随机触发事件音
  tick() {
    if (!this.ctx || !this.voice) return
    const now = this.ctx.currentTime
    const ev = this.voice.recipe.events
    if (!ev) return
    if (this.nextEvent < 0) this.nextEvent = now + 1
    if (now >= this.nextEvent) {
      const note = ev.notes[Math.floor(Math.random() * ev.notes.length)]
      this.voice.playNote(note, ev)
      this.nextEvent = now + ev.min + Math.random() * (ev.max - ev.min)
    }
  }
}
