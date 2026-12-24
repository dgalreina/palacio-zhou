import { empezar, fallar } from './carga';

// Este archivo es diminuto: enseña la carga y empieza a bajar los modelos mientras llega el juego.
if (empezar()) import('./main').catch((error) => fallar(error));
