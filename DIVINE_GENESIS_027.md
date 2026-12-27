# AETHRYX Studio · Divine Genesis X

## Bitácora local del 27 de diciembre de 2026

1. Se verificó el worktree solicitado en `add9770` y la serie 018–026. El directorio 017 privado incluye además las variantes SkinHarmony y FacialSculpt. La plantilla de trabajo es esta última, con geometría 025B, anatomía 026A y controles 028. Los originales se leen sin guardarlos. La plantilla y la calibración 017 siguen siendo recursos externos.
2. Análisis del atlas privado de tres láminas de 1536 × 1024, 1366 × 433 y 2688 × 1512. Se contrastaron sus huellas con la calibración local. ISNet separó frontal, perfil y espalda. Se amplió el primer recorte para recuperar la mano derecha de la imagen. Preparación repetida en 6,15 s. La lámina ya corta parte de la mano opuesta.
3. TripoSG local en RTX 5070 de 12.227 MiB. Semilla 42, 50 pasos, guidance 7, resolución 256, precisión FP16, alfa de ISNet, sin RMBG, sin simplificación. En 348,76 s produjo una guía de 152.074 triángulos. Pico PyTorch asignado de 5.017,5 MiB, reserva al terminar de 5.898 MiB. El espesor normalizado 0,291 incluye el pelo. Se acota su contribución al ajuste de profundidad.
4. Primera prueba Blender 5.3.1. Se corrigieron pesos heredados al recrear grupos. En la primera exportación de diagnóstico se contaron 712.509 triángulos, 223 mallas y 59 huesos. Se observaron uñas y pulseras duplicadas por controladores de visibilidad y luz excesiva. La segunda iteración aísla las colecciones anteriores, reduce densidad y ajusta el sombreado. Las vistas de prueba quedan fuera de Git en `user_images/Genesis027`.
