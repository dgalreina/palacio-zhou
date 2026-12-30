/** El botón «Sentarse», o «Tocar» ante la cítara (y la E, y ✕ en el mando). `puede` dice qué pone, si es que sale. Devuelve lo que hay que llamar en cada fotograma. */
export function ponerSentarse(puede: () => string | undefined, sentar: () => void) {
  const boton = document.createElement('button');
  boton.id = 'sentarse';
  boton.type = 'button';
  boton.hidden = true;
  document.body.append(boton);
  const pulsar = () => {
    if (!boton.hidden) sentar();
  };
  boton.addEventListener('click', pulsar);
  window.addEventListener('keydown', (e) => e.code === 'KeyE' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && pulsar());
  window.addEventListener('mando-hablar', pulsar);
  return () => {
    const pone = puede();
    boton.hidden = !pone;
    if (pone && boton.textContent !== pone) boton.textContent = pone;
  };
}
