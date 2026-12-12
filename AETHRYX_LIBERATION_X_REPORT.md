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

## Rostro y Unity

Desde la reducción de 100k, usar el botón de mirada y visemas en Neural Orchestra o `python -m scripts.liberation_face user_images/reduced.glb user_images/face2.glb`. SHA 223af888fff135c8a71af4c182dfe981c903c549bc078f255067652a8d613f3b. Dos superficies procedurales abiertas con iris rosa y celeste inspiradas en la frontal original. Centros calibrados en la proyección del rig. Ensayo inicial rechazado por nueve caras autointersectadas. Al adelantar los pivotes 0,008 unidades se midieron cero en reposo, mirada individual ±15° horizontal y ±12° vertical, y 19 expresiones individuales. Distancia L2 mínima entre los 15 visemas reabiertos 0,003445. Se deforma la superficie labial cerrada. Blink comprime iris y contorno, falta contacto real de párpados y comprobar holgura visual. Sin cavidad oral ni validación fonética. Identidad pendiente con límite 2,5 % y controles artísticos independientes.

Unity 2022.3.22f1 en copia temporal lx617u, AethryxBridgeSmoke.TestGeneratedAvatar. Animator Humanoid válido, brazo 0,2405584. GenesisAvatar.prefab 10c6acebd351db66eee42622e683015e87719b7c394b7665bc74347ed3643804 → GenesisPoiyomi.prefab b503a4649862b6dd33d86219033498a68a41ca977f260e12ac0a50e9505f7a23. Se verificó la misma referencia de albedo corporal de 1024 px, se configuró VRCAvatarDescriptor en memoria sobre la copia y se consultó el SDK. Log privado face2-unity.log. 101.200 triángulos, 53 huesos, 6 renderizadores, 6 materiales, 15 visemas, 19 morphs corporales, 0 PhysBones. Very Poor en PC por PolyCount y en móvil también por SkinnedMeshCount y MaterialCount. Sin subida. Tres pruebas dirigidas correctas. Siguiente paso, mano y dinámica capilar.

## Movimiento, mano y prefab

Sobre face2.glb, usar Probar cadena capilar e índice 617 en Studio o `python -m scripts.liberation_motion user_images/face2.glb user_images/motion3.glb`. Cuatro articulaciones añadidas. Giro capilar de 8° con 312 caras autointersectadas sin atenuación, 23 con distancia 0,045 y cero con 0,10, moviendo 2.707 muestras en esta última variante. Índice a 20° rechazado. La articulación está a 0,0571 del vértice más próximo, sin muestras asignables al índice dentro de 0,025. Se movieron 96 muestras del cuerpo con 46 caras autointersectadas y cero compresiones de arista por debajo de 0,1. La proximidad a huesos es un indicador insuficiente para separar dedos. El brazo a 30° conserva cabello y falda inmóviles, pero se detectaron 213 caras autointersectadas frente a 23 en el rig original de 143.216. No se aprueba la pose. Próxima tarea, continuidad de cortes y pesos en hombro.

Cadena de SHA-256 local de validación en Unity 2022.3.22f1, directorio temporal lx617u. Importar el GLB y seleccionar la raíz con AETHRYX → Research → 617. Se verificó también el menú sobre otra copia.
- motion3.glb 28caba3a54ec9846817e498b3d65f38acce302a8d067e99a0912f8faf69a95b5 → GenesisAvatar 800894298abb833f38a5fa48c4cf804576557e4c6392b0cc4b2eb72a6e3b3061 → GenesisPoiyomi ea540542aa0d5ce5379669f234cb6acb127ecf2c2bb874237d603f5b2fcaac0e → Research.prefab 09f8145d99061c23c8395bfba9ee8b0c473ede3c0b46ef43b819c0924242a902.
- Hide.anim 81dbd5862642052bdb6b01fa745cd18bb129467a29dcbb24253bad127075bcf8 y Show.anim cff98851f0e9364fc05361427f32bdff499a88189686bf2d103f1b5de6cb0cc6 cambian el renderer en muestreo. Falta menú de expresiones y superficie debajo de la falda.
- motion3-unity.log confirma 57 huesos, 1 PhysBone, 1 collider configurado, 15 visemas y la misma clasificación Very Poor. Sin simulación en cliente ni prueba de interacción física. Suite previa de 295 correcta, seis pruebas de Orchestra correctas tras añadir el botón.

## Corrección del arrastre y revisión KIRIA

La comparación visual descubrió que el pico de 0,2405584 del brazo estaba en una tira bajo la falda. El índice movía esa misma zona. Se descartó usar el máximo global como prueba de articulación. Se ensayó distancia sobre aristas, difusión y finalmente una transición espacial de 0,14 con límites de altura, ponderación de la manga distal y transferencia a pecho o cadera. El botón de cadena guarda la etapa intermedia y aplica la transición. Alternativa desde motion3.glb con `python -m scripts.liberation_seams user_images/motion3.glb user_images/fitted.glb`. Desde el rig original y fitted.glb ejecutar `python -m scripts.liberation_compare RIG.glb user_images/fitted.glb user_images/fitted.png`. Son proyecciones del GLB con color por centro de triángulo, sin evidencia artística adicional.

- motion3 → fitted 7c0dfd88a8496ede219a329453ff2b5fd55cf6d8a95eee693d8bc33ffeadaece. Brazo izquierdo a 30°, media de manga 0,138115 → 0,136057, máximo por debajo de Y 0,035 de 0,240558 a 1,3e−8, 213 → 5 caras autointersectadas. Derecho a −30° con 16. Índice a 20° sin movimiento útil ni cruces. Rodilla a 25° con 195. Pendiente localizar articulaciones reales y reconstruir dedos y superficies ocultas. PNG 8a2457131b679762e7838d7024dcb68acde8e45ee5e85413430cd8bdc889d451.
- fitted → GenesisAvatar 222be3030a32ea7e31860d69eff54fac085b0b356e17e21e38325e46376408e4 → GenesisPoiyomi 444f7e653a19204777e9e8ca649e2bac6605a429e9441bdc7ae7ad725fab37b1 → Liberation617 3/Research.prefab e34a284b4b3bc7a8f4a0dcde8ea31f838fda3e9fbc3b8b6bbc4f0b8ac656d8cb. Unity confirma Humanoid y pico corregido 0,1586439. Misma clasificación Very Poor, log local fitted-unity.log.
- KIRIA usa la última revisión determinista de poses al consultar arrastre en Studio. Se limita a 180 s el worker CPU técnico con IR de al menos 2 GiB. La evidencia previa kiria-4b-retry.json ya mostraba un reintento completado. En CPU y con cuatro hilos, dos casos por modelo con el veredicto calculado previamente (ICP 20,91 % > 2,5 % y cero intersecciones en reposo). 0.6B acertó 1/2, 1.7B 2/2, 4B 2/2 por sentido y 1/2 por formato exacto. Tiempos internos en segundos 9,83/1,97, 3,12/3,02 y 9,34/7,24. Sin CUDA, VRAM no medida. Ver scripts.liberation_kiria y kiria.jsonl local. El ensayo evalúa comunicación del resultado, no razonamiento autónomo. La suite pasó 296 pruebas en 92,822 s antes del último ajuste de pesos, verificado físicamente.
