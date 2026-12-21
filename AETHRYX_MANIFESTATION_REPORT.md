# Niki · Apotheosis X · Final Manifestation

La entrega privada incluye un maestro Blender con imágenes empacadas, FBX, GLB, prefab PC, paquete de Unity y un visor de Windows. En la escena de Unity se pueden recorrer siete movimientos, cambiar las expresiones, alternar las cámaras y girar alrededor de Niki. La entrega local está en `user_images/AETHRYX_Apotheosis_Final_Manifestation` dentro del worktree de Apotheosis. Las instrucciones de apertura están en `ABRIR.md`.

## Selección de la base

| Candidato | Evidencia visual y decisión |
|---|---|
| InstantMesh | La vista frontal retiene la postura asimétrica y parte de la silueta del cabello. En el perfil y la espalda se funden brazos, adornos y pelo. Se conservó como guía. |
| CharacterGen | La variante con brazos separados conservaba UV y un cuerpo aprovechable para el rig. La cara, los dedos y el detalle posterior de la reconstrucción requerían intervención. |
| Rebirth | Su cabeza ajustada aporta ojos independientes y formas faciales. La expresión y proporción del rostro son una interpretación de la ilustración. |
| Fusion | El registro regional permite elegir la base y anotar qué partes sirven como referencia. El commit de partida implementa un plan de selección. La geometría combinada de esta entrega procede de Texture Forge. |
| Texture Forge PC | Conserva la base de CharacterGen, la cabeza de Rebirth y las prendas, manos y mechones ajustados. Se eligió para el ensayo por la separación visible de las manos, la lectura de ambos iris y el comportamiento del pelo al levantar los brazos. |

La lámina privada `Evidence/engines.png` permite revisar los motores. `Comparativa.png` conserva el comparativo de la etapa anterior. `Cuello-antes-despues.png` compara dos renders nuevos con encuadre e iluminación idénticos.

## Geometría y Blender

La primera reconstrucción desde el cuerpo registrado y el PNG original reprodujo el GLB anterior con SHA-256 `e2f18a790e578a7f593fadb09e95ac9a66fb2b62c7a9e09a5cac1cd1ea7e84f7`. El primer plano mostró fragmentos del torso que sobresalían por encima del collar. Texture Forge retrae ahora el borde superior del escaneo dentro de la huella del cuello con una transición radial. Las fuentes se conservaron. El GLB resultante tiene SHA-256 `281d04d55f75c8aad9a1218a0b7be521dd3f647a8453a96a077494a575c4848d`. El ajuste tardó 4,52 s y registró 15,30 GiB de RAM disponibles al acabar.

El proceso automático de AETHRYX genera el rig, aplica los pesos, ajusta la geometría y las texturas, y lanza la exportación con Blender. Blender 5.3.1 creó las copias FBX y BLEND, empacó las imágenes y renderizó frente, perfil, espalda, rostro, mano, pose y cuatro expresiones. El horneado CPU de normales y AO a 2048² tardó 1,23 y 4,12 s. La elección artística de la base y la definición del ajuste de cuello fueron decisiones de revisión. La corrección se reproduce por script. No hubo escultura ni pintura manual de vértices durante esta ejecución.

Quedan bordes angulosos en mechones, uñas y botas. El cuello y la ropa proceden de superficies distintas. Los mapas y las vistas posteriores sintetizadas ofrecen evidencia parcial de la identidad original. La topología conserva cortes e islas. El informe de Blender cuenta 10.312 aristas abiertas en el cuerpo y 4.094 en la otra malla. El recuento por sí solo no identifica costuras anatómicas.

## Unity, movimiento y VRChat

| Comprobación | Resultado observado |
|---|---|
| Importación del FBX final | Unity 2022.3.22f1 reconoció Humanoid, dos renderers articulados, 69.640 triángulos y 20 formas. El ensayo de once articulaciones midió desplazamiento en todas, incluidos índice izquierdo 0,01016, pulgar derecho 0,00298 y pie derecho 0,03721 en coordenadas locales. |
| Prefab PC | SDK Avatars y Base 3.10.6, Poiyomi 10.0.32. Dos renderers, tres materiales texturizados, 61 huesos, descriptor con 15 visemas, mirada, párpados y dos PhysBones. SDK PC **Good**. |
| Escala y orientación | Escala de instancia (1,1,1), eje forward de la raíz +Z, bounds aproximados de 0,88 × 1,02 × 0,46 unidades. El avatar muestra el rostro a la cámara situada hacia −Z. Altura y posición para un usuario concreto en VRChat pendientes de revisión en cliente. |
| Pesos | En el giro de brazos la revisión clasificó 648 vértices por influencia principal de huesos de pelo. Ninguno se desplazó más de 0,00001 unidades locales. Los 1.562 vértices clasificados como mano sí se movieron. El cierre de dedos movió 980 de esos vértices. El ensayo identifica regiones por pesos y cubre únicamente las poses registradas. |
| Escena de inspección | Dos cámaras y controles para respiración, caminata en el sitio, brazos, piernas, dedos, cabeza, oscilación de pelo, parpadeo, sonrisa, tristeza, apertura y visemas. La primera ejecución reveló que el emulador reemplazaba el Animator. La escena final usa una instancia de inspección sin descriptor. El prefab PC mantiene sus componentes VRChat. |
| Evidencia de ejecución | 12 capturas de cámara en Play Mode y vídeo MP4 de 288 fotogramas, 640 × 800, 15 fps y 19,2 s. El inspector muestra un aviso de conflicto de curvas del clip genérico con huesos Humanoid. La demostración mueve las articulaciones y formas en tiempo de ejecución. |
| Visor Windows | La compilación desde el proyecto VRChat falló porque una DLL del SDK depende de UnityEditor. El proyecto aislado compiló un reproductor de 99.943.142 bytes según BuildReport, con los mismos recursos de malla y texturas y un shader Unlit. Se abrió y se capturó su ventana en el PC de desarrollo. |

Las capturas de Inspector y SDK proceden de una ventana de Unity que muestra el editor del Animator y las calificaciones de AvatarPerformance del SDK instalado. La oscilación de pelo de la demo es controlada. La respuesta física de PhysBones, la sincronización vocal, el seguimiento de ojos en cliente y las colisiones durante sesiones largas están pendientes. Se conserva la aprobación artística y de distribución por separado. No se subió el avatar a VRChat.
