# AETHRYX Studio Bridge

En Unity 2022.3, añade el `package.json` desde el administrador de paquetes o copia esta carpeta a `Packages/com.nikix.aethryx`. Abre **Tools → AETHRYX → Importar avatar Genesis** y elige un GLB articulado exportado por Studio. El puente crea un prefab, mallas, materiales, clip y un Avatar Humanoid si Unity valida la jerarquía.

El importador admite el GLB nativo de AETHRYX, con posiciones, UV, pesos, matrices de enlace, morphs, clips de rotación y materiales Standard con textura base. Para revisar una malla experimental sin skin, abre **Tools → AETHRYX → Importar candidato estático**. Esta ruta admite transformaciones TRS y crea un prefab de revisión con atlas y color por vértice.

En un proyecto **Avatars** de Creator Companion con VRChat SDK, AETHRYX puede preparar el Avatar Descriptor, mapear visemas y Eye Look, y preparar un PhysBone para un componente compatible. Los materiales se importan con Standard o AETHRYX/Toon. Para usar Poiyomi, instala el paquete oficial en el proyecto de prueba y revisa manualmente la asignación de texturas, los modos de alfa y la emisión.

Para reproducir la prueba local, copia `scripts/AethryxBridgeSmoke.cs` al `Assets/Editor` de un proyecto temporal con el paquete instalado. Define `AETHRYX_UNITY_FIXTURE` con la ruta a un GLB de prueba con cuerpo y ojo izquierdo. Ejecuta Unity con `-batchmode -nographics -executeMethod AethryxBridgeSmoke.Run`. El registro `AETHRYX_SMOKE` contiene las verificaciones.

La revisión gráfica de Direct Bridge usa `AethryxBridgeSmoke.TestDirectBridgeReview` con gráficos habilitados. Define `AETHRYX_UNITY_FIXTURE` para el fixture de 53 juntas, `AETHRYX_UNITY_STATIC` para el candidato de piso corregido y `AETHRYX_UNITY_CAPTURES` para el directorio de salida existente. El ensayo reproduce el clip sobre una copia de la jerarquía original y conserva el prefab Humanoid resultante para la revisión.
