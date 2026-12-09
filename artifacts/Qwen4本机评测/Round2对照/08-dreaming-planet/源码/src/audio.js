// Procedural ambient engine: a themed drone + a themed noise bed (waves, wind,
// fire roar, glass shimmer...) + sparse melodic notes, all re-tuned per dream.

export class AudioEngine {
  constructor() {
    this.ready = false;
    this.muted = false;
    this.theme = null;
    this.nextNote = 0;
    this.nextCrackle = 0;
  }

  init() {
    if (this.ready) return;
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    const c = new Ctx();
    this.ctx = c;

    this.master = c.createGain();
    this.master.gain.value = 0.0;
    const comp = c.createDynamicsCompressor();
    this.master.connect(comp);
    comp.connect(c.destination);

    // space: feedback delay
    this.delay = c.createDelay(2.0);
    this.delay.delayTime.value = 0.45;
    this.delayFilter = c.createBiquadFilter();
    this.delayFilter.type = 'lowpass';
    this.delayFilter.frequency.value = 2600;
    this.fb = c.createGain();
    this.fb.gain.value = 0.42;
    this.delay.connect(this.delayFilter);
    this.delayFilter.connect(this.fb);
    this.fb.connect(this.delay);
    this.wet = c.createGain();
    this.wet.gain.value = 0.5;
    this.delay.connect(this.wet);
    this.wet.connect(this.master);

    this.bus = c.createGain();
    this.bus.gain.value = 1.0;
    this.bus.connect(this.master);
    this.bus.connect(this.delay);

    // drone
    this.droneFilter = c.createBiquadFilter();
    this.droneFilter.type = 'lowpass';
    this.droneFilter.frequency.value = 400;
    this.droneFilter.Q.value = 0.8;
    this.droneGain = c.createGain();
    this.droneGain.gain.value = 0.0;
    this.droneFilter.connect(this.droneGain);
    this.droneGain.connect(this.master);
    this.droneGain.connect(this.delay);

    this.oscs = [];
    const levels = [0.5, 0.26, 0.16];
    for (let i = 0; i < 3; i++) {
      const o = c.createOscillator();
      o.type = 'sine';
      o.frequency.value = 55 * (i + 1);
      const g = c.createGain();
      g.gain.value = levels[i];
      o.connect(g);
      g.connect(this.droneFilter);
      o.start();
      this.oscs.push({ o, g });
    }

    // slow filter LFO so the drone breathes
    this.lfo = c.createOscillator();
    this.lfo.frequency.value = 0.07;
    this.lfoGain = c.createGain();
    this.lfoGain.gain.value = 130;
    this.lfo.connect(this.lfoGain);
    this.lfoGain.connect(this.droneFilter.frequency);
    this.lfo.start();

    // noise bed: one looping brown-noise source, filtered per dream
    const len = Math.floor(c.sampleRate * 2);
    const buf = c.createBuffer(1, len, c.sampleRate);
    const data = buf.getChannelData(0);
    let last = 0;
    for (let i = 0; i < len; i++) {
      const white = Math.random() * 2 - 1;
      last = (last + 0.02 * white) / 1.02;
      data[i] = last * 3.5;
    }
    this.noiseBuf = buf;
    this.noiseSrc = c.createBufferSource();
    this.noiseSrc.buffer = buf;
    this.noiseSrc.loop = true;
    this.noiseFilter = c.createBiquadFilter();
    this.noiseFilter.type = 'lowpass';
    this.noiseFilter.frequency.value = 400;
    this.noiseGain = c.createGain();
    this.noiseGain.gain.value = 0.0;
    this.noiseLfo = c.createOscillator();
    this.noiseLfo.frequency.value = 0.1;
    this.noiseLfoGain = c.createGain();
    this.noiseLfoGain.gain.value = 0.0;
    this.noiseLfo.connect(this.noiseLfoGain);
    this.noiseLfoGain.connect(this.noiseGain.gain);
    this.noiseSrc.connect(this.noiseFilter);
    this.noiseFilter.connect(this.noiseGain);
    this.noiseGain.connect(this.master);
    this.noiseSrc.start();
    this.noiseLfo.start();

    this.ready = true;
    this.master.gain.setTargetAtTime(0.85, c.currentTime, 1.6);
    this.droneGain.gain.setTargetAtTime(0.13, c.currentTime, 2.2);
    this.nextNote = c.currentTime + 1.0;
    this.nextCrackle = c.currentTime + 0.5;
  }

  resume() {
    if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume();
  }

  setTheme(theme) {
    this.theme = theme;
    if (!this.ready) return;
    const c = this.ctx;
    const t = c.currentTime;
    const a = theme.audio;
    this.oscs.forEach((osc, i) => {
      osc.o.frequency.setTargetAtTime(a.drone[i % a.drone.length], t, 1.4);
      osc.o.type = a.wave;
    });
    this.droneFilter.frequency.setTargetAtTime(a.filter, t, 1.6);
    this.delay.delayTime.setTargetAtTime(0.28 + a.tempo * 0.5, t, 1.2);
    this.setAmbience(a.ambience);
  }

  setAmbience(a) {
    if (!this.ready || !a) return;
    const t = this.ctx.currentTime;
    this.noiseFilter.type = a.type;
    this.noiseFilter.frequency.setTargetAtTime(a.freq, t, 1.5);
    this.noiseFilter.Q.setTargetAtTime(a.q ?? 0.7, t, 1.5);
    this.noiseGain.gain.setTargetAtTime(a.gain, t, 1.5);
    this.noiseLfo.frequency.setTargetAtTime(a.lfoRate, t, 1.0);
    this.noiseLfoGain.gain.setTargetAtTime(a.lfoDepth, t, 1.0);
  }

  note(freq, dur, gainVal, type) {
    if (!this.ready || this.muted) return;
    const c = this.ctx;
    const t = c.currentTime;
    const o = c.createOscillator();
    o.type = type || (this.theme ? this.theme.audio.wave : 'sine');
    o.frequency.value = freq;
    const g = c.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(gainVal, t + 0.03);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g);
    g.connect(this.bus);
    o.start(t);
    o.stop(t + dur + 0.1);
  }

  // short filtered noise burst — ember crackle
  crackle() {
    if (!this.ready || this.muted || !this.noiseBuf) return;
    const c = this.ctx;
    const t = c.currentTime;
    const src = c.createBufferSource();
    src.buffer = this.noiseBuf;
    src.loop = true;
    const f = c.createBiquadFilter();
    f.type = 'bandpass';
    f.frequency.value = 1200 + Math.random() * 2600;
    f.Q.value = 1.6;
    const g = c.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(0.045 + Math.random() * 0.05, t + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.05 + Math.random() * 0.07);
    src.connect(f);
    f.connect(g);
    g.connect(this.bus);
    src.start(t, Math.random() * 1.5);
    src.stop(t + 0.2);
  }

  // energy (0..1 from mouse agitation) brightens the drone and quickens notes.
  update(energy) {
    if (!this.ready || !this.theme || this.muted) return;
    const c = this.ctx;
    const a = this.theme.audio;
    this.droneFilter.frequency.setTargetAtTime(a.filter + energy * 900, c.currentTime, 0.4);

    if (a.crackle && c.currentTime >= this.nextCrackle) {
      this.crackle();
      this.nextCrackle = c.currentTime + 0.06 + Math.random() * 0.5;
    }

    if (c.currentTime >= this.nextNote) {
      const deg = a.scale[Math.floor(Math.random() * a.scale.length)];
      const semi = deg + 24 + (a.oct || 0) + (Math.random() < 0.3 ? 12 : 0);
      const freq = a.root * Math.pow(2, semi / 12);
      const range = a.dur || [1.2, 3.2];
      const dur = range[0] + Math.random() * (range[1] - range[0]);
      this.note(freq, dur, 0.10 + Math.random() * 0.06);
      const gap = a.tempo * (0.6 + Math.random() * 1.6) * (1.0 - energy * 0.4);
      this.nextNote = c.currentTime + Math.max(0.18, gap);
    }
  }

  toggleMute() {
    this.muted = !this.muted;
    if (this.ready) {
      this.master.gain.setTargetAtTime(this.muted ? 0.0 : 0.85, this.ctx.currentTime, 0.2);
    }
    return this.muted;
  }

  // a soft swell when a dream begins
  swell() {
    if (!this.ready || this.muted || !this.theme) return;
    const a = this.theme.audio;
    this.note(a.root * 2, 2.5, 0.12);
    this.note(a.root * 3, 2.5, 0.08);
  }
}