# Genesis Stability

Base 148605846ebc20b279537d9eeefa9d44353e0fca. Se conserva fitted.glb (7c0dfd88a8496ede219a329453ff2b5fd55cf6d8a95eee693d8bc33ffeadaece) en lx/user_images.

## Rodillas

Desde st ejecutar `../.venv/Scripts/python.exe -m scripts.stability ../lx/user_images/fitted.glb user_images/knee2.glb`. SHA-256 90ecc65cdbac020bfde82c56068e116221cf4803c17392e52b022a69f27f2d9c. Copia experimental. Se recentraron los pivotes de las dos cadenas inferiores sobre secciones locales y se recalcularon las matrices inversas. Se retiró la influencia distal sobre accesorios. La primera prueba dejó 17 caras cruzadas en una unión neuronal entre pantorrillas. Se interpolaron pesos entre cadenas en esa zona. La unión física persiste.

Con PyMeshLab sobre la copia reabierta y soldada por posición, la derecha a 25° pasa de 195 caras autointersectadas a cero. También cero en reposo y a 15°, 45° y 60°. Desplazamientos medios a 25° en unidades GLB, espinilla derecha 0,02904 → 0,03863, bota derecha 0,07779 → 0,09547 e izquierda 0,007745 → 0,000011. La izquierda aislada a 25° y 60° también queda en cero cruces. Pendiente comprobar brazos y continuidad de cortes. Sin aprobación de entrega ni distribución.

## Continuidad y brazos

`../.venv/Scripts/python.exe -m scripts.stability_seams user_images/knee2.glb user_images/closed.glb` produce 9316051d84d630d94a5e029770bbc416258804953f25f6f84e4e112cab8efafe. Se igualaron los pesos de las dos copias de cada vértice de corte y se suavizó la transición hacia pecho y cadera. Sin cambios en posiciones de reposo, UV ni materiales. Las cuatro mallas reunidas forman volumen cerrado en reposo con Euler −28. Siguen separadas y abiertas individualmente. Los dos iris son superficies independientes.

Brazo izquierdo +30° de 5 a 0 cruces y manga media 0,136057 → 0,136051. Derecho −30° de 16 a 0 y manga 0,123368 → 0,123368. Cero cruces combinando esos brazos, rodilla derecha 25°, cabeza 10° y segunda junta capilar 8°. Separación máxima en los cortes de cabello 0,05712 → 0, falda y botas cero al final. Segunda prueba de continuidad con cadera, pecho, cabeza y rodilla 60° también con separación cero. Queda comprobar la transferencia a la variante ligera.
