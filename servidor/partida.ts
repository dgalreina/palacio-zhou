/**
 * La partida, guardada en internet para seguirla en otro aparato: los mismos cajones que guarda el navegador, tal cual.
 * Solo hay una. Manda el último aparato que la abrió: el anterior ya no puede guardar, y así no se pisan.
 */
export const CAJONES = [
  'por-donde-iba',
  'intendente-vistos',
  'charla-entre-intendente',
  ...['dan', 'intendente', 'douzi', 'shitou', 'miying'].flatMap((quien) => [`charla-${quien}`, `recuerdos-${quien}`]),
] as const;
export type Cajones = Record<string, string>;

const LARGO = 100_000;

export interface Almacen {
  leer(): Promise<{ sesion?: string; cajones: Cajones }>;
  /** Apunta quién la tiene. Con `si`, solo si la tenía ese o no la tenía nadie; dice si ha podido. */
  tomar(sesion: string, si?: string): Promise<boolean>;
  /** Guarda si la sigue teniendo `sesion`; dice si ha podido. */
  guardar(sesion: string, cajones: Cajones): Promise<boolean>;
}

export type PeticionPartida = { abre: string; si?: string } | { sesion: string; guarda: Cajones };
/** `antes`: quién la tenía. `ajena`: la tiene otro. */
export type RespuestaPartida = { antes?: string; cajones: Cajones } | { ajena: true } | { guardada: true };

const esSesion = (v: unknown): v is string => typeof v === 'string' && /^[\w-]{8,64}$/.test(v);

/** Lo que se pide de la partida, o nada si lo que llega es otra cosa. */
export function pidePartida(datos: unknown): PeticionPartida | undefined {
  const p = (datos as { partida?: Record<string, unknown> } | null)?.partida;
  if (typeof p !== 'object' || p === null) return;
  if (esSesion(p.abre)) return { abre: p.abre, si: typeof p.si === 'string' ? p.si : undefined };
  if (!esSesion(p.sesion) || typeof p.guarda !== 'object' || p.guarda === null) return;
  const guarda: Cajones = {};
  for (const cajon of CAJONES) {
    const valor = (p.guarda as Record<string, unknown>)[cajon];
    if (typeof valor === 'string' && valor.length <= LARGO) guarda[cajon] = valor;
  }
  return { sesion: p.sesion, guarda };
}

export async function atenderPartida(p: PeticionPartida, almacen: Almacen): Promise<RespuestaPartida> {
  if ('guarda' in p) return (await almacen.guardar(p.sesion, p.guarda)) ? { guardada: true } : { ajena: true };
  // Primero se toma y luego se lee: lo que el otro guarde entre medias ya no entra.
  const { sesion: antes } = await almacen.leer();
  if (!(await almacen.tomar(p.abre, p.si))) return { ajena: true };
  return { antes, cajones: (await almacen.leer()).cajones };
}

/** En desarrollo, mientras dure vite. */
export function enMemoria(): Almacen {
  let sesion: string | undefined;
  const cajones: Cajones = {};
  return {
    leer: async () => ({ sesion, cajones: { ...cajones } }),
    tomar: async (nueva, si) => {
      if (si !== undefined && sesion !== undefined && sesion !== si) return false;
      sesion = nueva;
      return true;
    },
    guardar: async (suya, nuevos) => {
      if (suya !== sesion) return false;
      Object.assign(cajones, nuevos);
      return true;
    },
  };
}
