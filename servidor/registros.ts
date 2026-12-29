/**
 * Los registros técnicos del juego: por dónde iba y cuánta memoria llevaba pedida, por si el aparato lo cierra de golpe.
 * Se apuntan solo los campos de esta lista, cortados: aquí nunca puede llegar nada de lo que se habla.
 */
const TEXTOS = { visita: 40, version: 40, momento: 20, donde: 120, aparato: 240, pantalla: 40, calidad: 20, grafica: 80, motivo: 200 } as const;
const NUMEROS = ['n', 's', 'fps', 'programas', 'texturas', 'mallas', 'pico', 'parada'] as const;
const RENGLONES = 60;
const LARGO = 200;

/** Lo que se apunta, o nada si lo que llega no es un registro. */
export function registro(datos: unknown): string | undefined {
  const r = (datos as { registro?: Record<string, unknown> } | null)?.registro;
  if (typeof r !== 'object' || r === null) return;
  const limpio: Record<string, unknown> = {};
  for (const [campo, largo] of Object.entries(TEXTOS)) if (typeof r[campo] === 'string') limpio[campo] = r[campo].slice(0, largo);
  for (const campo of NUMEROS) if (Number.isFinite(r[campo])) limpio[campo] = r[campo];
  if (Array.isArray(r.renglones)) limpio.renglones = r.renglones.filter((t) => typeof t === 'string').slice(-RENGLONES).map((t: string) => t.slice(0, LARGO));
  return JSON.stringify({ juego: limpio });
}
