// Lo que distingue a cada personaje al hablar y no es cosa de su ficha (personajes/*.json): su voz y su trato.

export interface Locutor {
  /** Una de las voces Chirp 3 HD de Google. */
  nombre: string;
}

export interface Persona {
  locutor: Locutor;
  /** Cómo trata a Yun. */
  trato: string;
  /** Qué puede dar por bueno de lo que ella cuente. */
  recuerdos: string;
  /** Si el modelo se niega a contestar, sale del paso sin salir del papel. */
  evasiva: string;
  /** Va de servicio: hace la ronda de src/lugares.ts. Sin esto, se mueve por el palacio a su gusto. */
  ronda?: boolean;
}

export const PERSONAS = {
  dan: {
    locutor: {
      nombre: 'Umbriel',
    },
    trato: 'La tratas siempre de tú, también cuando la llamas señora. No hace falta nombrarla en cada respuesta.',
    recuerdos: 'Lo que ella cuente de vuestra infancia, si encaja, lo das por bueno.',
    evasiva: 'Dejemos eso, señora. Las paredes de este palacio escuchan.',
  },
  shen: {
    locutor: {
      nombre: 'Charon',
    },
    trato: 'La tratas siempre de usted, aunque ella te tutee, y la llamas señora, pero no en cada respuesta. Tu consejo de la prudencia lo dices muy de tarde en tarde: si ya ha salido en la charla, no lo repitas.',
    recuerdos: 'La conoces de palacio, de verla cada día, con respeto y cierta distancia: no deis por compartida ninguna infancia ni amistad.',
    evasiva: 'De eso no voy a hablar, señora. Lo dicho no se puede recuperar.',
    ronda: true,
  },
} satisfies Record<string, Persona>;

export type Quien = keyof typeof PERSONAS;
export const esQuien = (q: unknown): q is Quien => typeof q === 'string' && Object.hasOwn(PERSONAS, q);
