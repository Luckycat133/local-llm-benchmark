const scenes = [...document.querySelectorAll('.scene')];
const current = document.querySelector('#current');
const total = document.querySelector('#total');
let index = Math.min(
  scenes.length - 1,
  Math.max(0, Number(new URLSearchParams(location.search).get('scene') || 1) - 1),
);

function show(nextIndex) {
  index = (nextIndex + scenes.length) % scenes.length;
  scenes.forEach((scene, sceneIndex) => {
    const active = sceneIndex === index;
    scene.classList.toggle('is-active', active);
    scene.hidden = !active;
    scene.setAttribute('aria-hidden', String(!active));
  });
  current.textContent = String(index + 1);
  history.replaceState(null, '', `?scene=${index + 1}`);
}

total.textContent = String(scenes.length);
document.querySelector('#prev').addEventListener('click', () => show(index - 1));
document.querySelector('#next').addEventListener('click', () => show(index + 1));
document.querySelector('#fullscreen').addEventListener('click', () => document.documentElement.requestFullscreen());
addEventListener('keydown', (event) => {
  if (['ArrowRight', 'PageDown', ' '].includes(event.key)) show(index + 1);
  if (['ArrowLeft', 'PageUp'].includes(event.key)) show(index - 1);
  if (event.key.toLowerCase() === 'f') document.documentElement.requestFullscreen();
});
show(index);
