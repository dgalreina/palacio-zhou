Cómo se midió la cara de Yun, con tres vistas en vez de dos. Son los guiones tal como se usaron, sin limpiar: sirven de modelo, no se lanzan sin
más (esperan sus fotos y sus `.npy` en la carpeta desde la que se lanzan, y las rutas a blender/ son relativas al repositorio).

1. `yun-medir1.py` (Blender): la cabeza sin amoldar, de frente y de perfil.
2. `yun-tresvistas.py`: con los puntos de la foto de frente, la de tres cuartos y la de perfil, la hondura de cada punto (`fondo`).
3. `yun-datos.py`: escribe blender/retratos/yun.json (malla, meta, foto, lado, perfil y fondo).
4. `yun-cara1.py` (Blender): la cara ya amoldada con la luz del retrato, para compararlas; con `perfil`, mide cuánto falta por adelantar en cada altura.
