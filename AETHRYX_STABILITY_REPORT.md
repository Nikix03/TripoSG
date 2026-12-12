# Genesis Stability

Base 148605846ebc20b279537d9eeefa9d44353e0fca. Se conserva fitted.glb (7c0dfd88a8496ede219a329453ff2b5fd55cf6d8a95eee693d8bc33ffeadaece) en lx/user_images.

## Rodillas

Desde st ejecutar `../.venv/Scripts/python.exe -m scripts.stability ../lx/user_images/fitted.glb user_images/knee2.glb`. SHA-256 90ecc65cdbac020bfde82c56068e116221cf4803c17392e52b022a69f27f2d9c. Copia experimental. Se recentraron los pivotes de las dos cadenas inferiores sobre secciones locales y se recalcularon las matrices inversas. Se retiró la influencia distal sobre accesorios. La primera prueba dejó 17 caras cruzadas en una unión neuronal entre pantorrillas. Se interpolaron pesos entre cadenas en esa zona. La unión física persiste.

Con PyMeshLab sobre la copia reabierta y soldada por posición, la derecha a 25° pasa de 195 caras autointersectadas a cero. También cero en reposo y a 15°, 45° y 60°. Desplazamientos medios a 25° en unidades GLB, espinilla derecha 0,02904 → 0,03863, bota derecha 0,07779 → 0,09547 e izquierda 0,007745 → 0,000011. La izquierda aislada a 25° y 60° también queda en cero cruces. Pendiente comprobar brazos y continuidad de cortes. Sin aprobación de entrega ni distribución.

## Continuidad y brazos

`../.venv/Scripts/python.exe -m scripts.stability_seams user_images/knee2.glb user_images/closed.glb` produce 9316051d84d630d94a5e029770bbc416258804953f25f6f84e4e112cab8efafe. Se igualaron los pesos de las dos copias de cada vértice de corte y se suavizó la transición hacia pecho y cadera. Sin cambios en posiciones de reposo, UV ni materiales. Las cuatro mallas reunidas forman volumen cerrado en reposo con Euler −28. Siguen separadas y abiertas individualmente. Los dos iris son superficies independientes.

Brazo izquierdo +30° de 5 a 0 cruces y manga media 0,136057 → 0,136051. Derecho −30° de 16 a 0 y manga 0,123368 → 0,123368. Cero cruces combinando esos brazos, rodilla derecha 25°, cabeza 10° y segunda junta capilar 8°. Separación máxima en los cortes de cabello 0,05712 → 0, falda y botas cero al final. Segunda prueba de continuidad con cadera, pecho, cabeza y rodilla 60° también con separación cero. Queda comprobar la transferencia a la variante ligera.

## Variante de 70.000 y SDK

Desde la copia estable de 101.200 y la variante conservada de 87.670 (5727030d95968f48638789f2d0ad181007f92217d01ea7e5be346ca5cbb531d7), ejecutar `../.venv/Scripts/python.exe -m scripts.stability_budget user_images/closed.glb ../lx/user_images/reduced70.glb user_images/stable.glb` con destino nuevo. Las muestras se transfieren por posición y UV exactas. Se conservan las costuras y se flexibiliza la protección de contornos de curvatura baja. Primera variante descartada por cuatro caras cruzadas en la manga derecha a 10° y 20°. Se bloquearon ambos puños en la segunda reducción.

- stable.glb 11fa669fc18aca6ba838b57883cd6168aa69ca29e3828551826b39d608ee1436, reproducido como sweep.glb. 68.800 caras en las cuatro piezas y 1.200 en iris. Pesos normalizados con error máximo 1,2e−7. Cero cruces y cero distancia entre cortes en las dos rodillas por separado a 15/25/45/60°, ambos brazos a 10/20/25/30/35/45° y la combinación anterior. Media de bota derecha 0,09329 y mangas izquierda/derecha 0,13675/0,12393 en la combinación. Las 19 expresiones individuales dieron cero cruces y la distancia L2 mínima entre visemas fue 0,003445.
- Riesgo pendiente de estiramiento en la unión de pantorrillas. Control regional de aristas del cuerpo con primer extremo en X < 0,015 e Y entre −0,31 y −0,14, sobre topologías distintas. A 25° el máximo baja de 10,93× a 2,02×, pero el percentil 95 del cambio absoluto relativo sube de 15,49 % a 19,60 %. A 60° el máximo sigue en 4,02×. No se validó todo el rango continuo ni se reconstruyeron interiores.
- Unity 2022.3.22f1, proyecto temporal aislado. GenesisAvatar.prefab e39fd43d3bc687481d64de48471bba45e16e88b627cad8d72ad10690191e7164 → GenesisPoiyomi.prefab 2a7c836fe9a731b963ef6142e6286bf1b7556649e26fce9844e8871944756c76 → Research.prefab 0c6b3ebd755d982726bc0aaac6bf3c0805f305ac2b22cba256562edbe7d43dd2. Humanoid válido, albedo corporal conservado, 57 huesos, 15 visemas, 1 PhysBone, 1 collider y 2 clips. SDK PC Medium, móvil Very Poor por polígonos, seis renderizadores y seis materiales. Sin aprobación ni publicación de avatar. Evidencias locales en user_images/UnityStable, unity-stable.log, sweep.json y strain.json.

Tres pruebas dirigidas y 300 pruebas finales correctas en 96,649 s con el entorno del padre. El control físico de regresión requiere la copia local stable.glb.

## Genesis Refinement

Una estrategia sobre stable.glb intacto. Ejecutar `../.venv/Scripts/python.exe -m scripts.refine_calves user_images/stable.glb user_images/refined.glb` con destino nuevo. Se sustituyeron los 27 triángulos del puente por dos cierres independientes que muestrean sus UV originales. Se retiró la influencia cruzada. SHA-256 d27aee41c3cf90df424c278b7bd7394ab40daec862e77fbbcfb7d44ee66d83a6.

| Flexión derecha | Estiramiento máximo | Cambio relativo absoluto P95 |
|---|---|---|
| 25° | 2,02× → 1,19× | 19,60 % → 11,21 % |
| 60° | 4,02× → 1,42× | 44,86 % → 25,01 % |

A 60° las botas activas se desplazan en promedio 0,216 y 0,219 unidades, la opuesta menos de 1e−7. Cero cruces en reposo, 20 poses, cabeza, cabello y combinación. Cero separación entre cortes. El control adicional de tronco conserva las mismas 16 caras cruzadas de origen. Tres pruebas dirigidas correctas. Unity Humanoid y SDK Medium en PC, 70.000 triángulos, 57 huesos, 15 visemas y PhysBone en el prefab de investigación. Sin aprobación ni subida.

## Genesis Motion

`../.venv/Scripts/python.exe -m scripts.genesis_motion user_images/refined.glb user_images/motion.glb`. SHA-256 23cf075cecdd42d7a5a55328403de699a34a9d8af2ea86560827e311da18d287. Se descartó una redistribución global por altura por introducir cruces. La transferencia regional en hombros y paneles frontal y posterior reduce de 16 a cero las caras cruzadas del control del tronco. Sin cruces ni grietas en los 37 controles de motion.json, incluidos reposo, pecho en tres ejes a ±5° y ±10°, rodillas, brazos, cabeza, cabello y combinación. Media del pecho al flexionar 10° de 0,03461 a 0,03937, cadera 0,01606 en ambos. En combinación las mangas cambian menos de 0,00001 y las botas mantienen el desplazamiento. Pendiente confirmación del SDK. Sin aprobación de entrega.

### Párpados y validación final

`../.venv/Scripts/python.exe -m scripts.motion_blink user_images/motion.glb user_images/motion-final.glb`. SHA-256 b81d0b7aab115df227846e471ba69994b93fa6b288cfe072b125afcfa3fecdc7. Se reasignaron 320 triángulos interiores de iris a párpados vinculados a Head, conservando el contorno, las muestras UV retenidas y los materiales. Las dos superficies de iris mantienen su color y giro sin compresión. Primera variante con cobertura lateral incompleta. La segunda cubrió el 100 % de la proyección frontal en cierre con mirada centrada y a ±15° horizontales y ±12° verticales. Sin cruces en esos extremos. BlinkLeft y BlinkRight independientes. Control visual frontal en eyes.png. No se certifica el cierre desde cualquier ángulo ni el parpadeo automático en cliente.

37 controles finales sin cruces ni grietas. Unity 2022.3.22f1 verificó Humanoid, Poiyomi y albedo, 70.000 caras, 57 huesos, 15 visemas, un PhysBone y un collider. Blink movió 252 vértices y cada guiño 126. SDK PC Medium, móvil Very Poor. Research.prefab ded32c5fdbce05ff2b121cf65f2d009961cd01a9197197fde113809cc909402c en user_images/UnityMotionFinal. Dos avisos de memoria al salir de Unity (Persistent y TransformAccessArray), presentes también en el log de Refinement. Suite de 306 correcta sobre la primera variante y tres pruebas dirigidas correctas en la final. Sin aprobación ni subida.

## Genesis Voice

Desde motion-final.glb intacto (b81d0b7aab115df227846e471ba69994b93fa6b288cfe072b125afcfa3fecdc7), primera copia oral.glb 6a01f342f19a223baa81691de5373ca0dd5020ace56f21ec42e49b351b6a708c. Sustitución local de 206 caras por 174 con labios y fondo interior. Se descartó el trazado angular por cruces y se trianguló el anillo en la carta UV original. 69.968 caras. Cero caras cruzadas en reposo y 21 controles individuales reabiertos. Aperturas verticales aa 0,009, oh 0,0076, ou 0,0047, ff 0,0023 y pp 0,00006 en unidades GLB. Pendiente comprobación de accesorios orales y SDK. Sin aprobación de entrega.

## Genesis Voice - Recuperacion final

- Candidato local: user_images/voice.glb.
- SHA-256: 53a5dd721e78fb30bd8ea7cbb8ac916c28e1710e8b56b036780d744b8472c8b7.
- 70.000 triangulos.
- Placa dental superior y lengua procedural.
- 15 visemas evaluados.
- 22 estados sin autointersecciones detectadas.
- SHA-256 del GLB coincide con voice.json.
- Sintaxis Python y suite de regresion correctas.
- Evidencia visual local: voice.png.
- Pendiente validacion final en Unity y SDK VRChat.
- Avatar experimental sin aprobacion de entrega.

