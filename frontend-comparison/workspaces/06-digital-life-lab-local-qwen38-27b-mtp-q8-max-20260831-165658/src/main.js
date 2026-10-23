import './style.css';
import { Lab } from './engine.js';
import { setupUI } from './ui.js';

const canvas = document.getElementById('scene');
const lab = new Lab(
  canvas,
  document.getElementById('log-list'),
  {
    pop: document.getElementById('st-pop'),
    adult: document.getElementById('st-adult'),
    egg: document.getElementById('st-egg'),
    gen: document.getElementById('st-gen'),
    learn: document.getElementById('st-learn'),
  },
);
setupUI(lab, canvas);

let last = performance.now();
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  lab.update(dt);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
window.addEventListener('resize', () => lab.resize());
