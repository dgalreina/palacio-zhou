/** El botón «Sentarse» (y la E, y ✕ en el mando). Devuelve lo que hay que llamar en cada fotograma para que salga o se esconda. */
export function ponerSentarse(puede: () => boolean, sentar: () => void) {
  const boton = document.createElement('button');
  boton.id = 'sentarse';
  boton.type = 'button';
  boton.textContent = 'Sentarse';
  boton.hidden = true;
  document.body.append(boton);
  const pulsar = () => {
    if (!boton.hidden) sentar();
  };
  boton.addEventListener('click', pulsar);
  window.addEventListener('keydown', (e) => e.code === 'KeyE' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && pulsar());
  window.addEventListener('mando-hablar', pulsar);
  return () => {
    boton.hidden = !puede();
  };
}
