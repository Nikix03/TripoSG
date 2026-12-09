# Genesis Metamorphosis — control facial experimental

Base estable: `2187e9a`, 279 pruebas Python reportadas por el fundador.

Se añadió un diagnóstico de solo lectura para candidatos de cabeza estáticos y aislados, con soldadura de posiciones exactas exclusivamente en memoria. Registra fragmentación, cierre, orientación, Euler, género topológico estimado (condicionado a una superficie manifold orientable), volumen y compacidad. Los umbrales son heurísticos, no reglas anatómicas ni aprobación automática. No usar como criterio general para cabello, prendas, avatares articulados o superficies intencionalmente abiertas.

Cuatro pruebas dirigidas pasaron en el entorno Linux de revisión con Trimesh 4.11.1. La suite completa de Windows y la integración con Studio/Orchestra quedan pendientes. El candidato facial defectuoso aislado (216.530 caras, género estimado 1.483, compacidad 0,00008891) activa dos alertas. Una reconstrucción volumétrica experimental (344.002 caras, género estimado 6, compacidad 0,06646) no activa estas alertas, pero sigue necesitando revisión visual y no está aprobada para injerto. No se publican mallas privadas, referencias ni hashes de esos activos.

Uso local: `python face_quality.py ruta-al-candidato.glb`. La salida JSON incluye huella local de la fuente. El diagnóstico no corrige geometría, no altera el archivo ni reemplaza la revisión anatómica. Próximo paso: comparar una extracción neuronal controlada con los mismos datos de entrada, parámetros y semilla, variando únicamente una condición por ensayo.
