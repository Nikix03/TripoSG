# Genesis Liberation X · 12 diciembre 2026

Base 124e6bdf334cee99d7f43c3a05437ee857c32a28. Transcendence terminó con 291 pruebas correctas.
Frontal original 0026b234217a54c25e5a37a875e5e9e3e41a8774af401ea47337ae7fefb61988 verificada. Las cuatro vistas de CharacterGen 617 son sintéticas, orden 0/2/1/3. El atlas muestra iris verdes. Se reutilizó la reconstrucción sin inferencia adicional.

## Separación experimental

Desde lx con el Python del padre, ejecutar `python -m aethryx_liberation ../user_images/transcendence-20261212/niki-617-rig-verified.glb user_images/mod.glb`.
Cuerpo 27c6c71a0c7398d77fa888530bb775899fd7c4b08a1faa4dba03af8a19cebbea → rig c57abd25bf734b616209389d310ac93f688ad447cda0de93bef6d93a3371a61c → mod e0dbde7bb0772a22c82d5de41f462a9396b9321c7bb01106f4694ffdba9ea1ce. Métricas locales en mod.json.

Reapertura con cuatro nodos texturizados. Cuerpo residual 95.950 caras, cabello 22.927, falda 13.615 y botas 10.724. El atlas, la profundidad de cuatro proyecciones del propio GLB, las normales y la conectividad generan candidatos específicos de esta pose. Sin confirmación anatómica. Brazo izquierdo a 30°, umbral de movimiento 0,1 % de altura. El anclaje rígido cabeza/cadera reduce los vértices móviles de cabello de 4.379 a cero y falda de 2.663 a cero. El pico corporal se mantiene en 24,17 %. Hay bordes de corte abiertos y riesgo de grietas en pose. Faltan interiores, dinámica y revisión independiente. Siguiente paso, reducción regional y controles faciales sobre esta misma copia.

## Reducción regional y Studio

Neural Orchestra → Separar rig 617 y reducir a 100k. El diálogo conserva una copia modular y abre la reducida. Alternativa reproducible con `python -m scripts.liberation_budget user_images/mod.glb user_images/reduced.glb`.
Se conservan muestras originales de textura y pesos, se bloquean extremos de costura, cortes, contornos frontal y lateral, cercanía articular, manos y cabeza. Se comprueban inversiones locales en UV y espacio. La prueba de PyMeshLab tras serialización y soldadura por posición reúne las piezas en reposo. Cero caras autointersectadas, volumen cerrado y Euler −28 antes y después. La prueba no certifica las piezas aisladas ni las poses.

- 100.000 caras, SHA reproducido dos veces 292007829eac15459f4d412d2b7228a6f60853db78b6b88ed62d2314d57f273b.
- Objetivo 70.000, parada en 87.670, SHA 5727030d95968f48638789f2d0ad181007f92217d01ea7e5be346ca5cbb531d7. Mismos controles superados. Ambas derivan de mod.glb.

Seis pruebas de Orchestra correctas. Próximo paso, expresiones y prueba Unity sobre la de 100.000.
