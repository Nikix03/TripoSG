# Guardian · registro de dependencias

## Guardian X2 · candidato CUDA aislado

El entorno de ensayo usa CPython 3.13.17 en Windows x64 y el índice oficial CUDA 13.2. CUDA 13.0 solo ofrecía PyTorch hasta 2.14.1 para este objetivo. El controlador 621.40 reportó CUDA 13.5 y el cálculo de prueba ejecutó físicamente en la RTX 5070. [Índice PyTorch CUDA 13.2](https://download.pytorch.org/whl/cu132/torch/) · [Índice TorchVision CUDA 13.2](https://download.pytorch.org/whl/cu132/torchvision/)

| Paquete | Awakening | X2 |
|---|---|---|
| Diffusers | 0.32.2 | 0.43.0 |
| Pillow | 12.3.0 | 13.0.0 |
| psd-tools | 1.14.2 | 1.27.0 |
| rembg | 2.0.69 | 2.0.88 |
| PyTorch | 2.11.0+cu128 | 2.15.0+cu132 |
| TorchVision | 0.26.0+cu128 | 0.29.2+cu132 |
| Transformers | 4.57.6 | 5.24.1 |
| setuptools | 81.0.0 | 84.2.1 |

Se consultó PyPI para las 94 versiones seleccionadas. Ninguna devolvió avisos en el campo público de vulnerabilidades de esa versión. Las correcciones declaradas en esa fuente cubren las versiones anteriores con parche publicado. Los registros históricos sin parche indicado requieren contrastar el rango con el mantenedor. El resultado acota la consulta a ese catálogo y fecha. No audita los binarios congelados del editor ni todas las bibliotecas nativas vendorizadas. La aprobación de redistribución sigue abierta.

rembg exigió elevar NumPy a 2.5.5 y scikit-image a 0.26.0. Diffusers y Transformers exigieron actualizar Hugging Face Hub y Safetensors. Se mantuvo la base de desarrollo. El lock, sus fuentes, los hashes, la licencia declarada cuando está disponible y el SBOM quedan bajo `packaging/forge/locks/guardian-x2-cuda-2.15-cu132-r1`. Pasaron `pip check`, un cálculo CUDA y una exportación GLB de control.

TripoSR necesitó una traducción condicionada por las claves esperadas del ViT de Transformers 5. La carga permanece estricta y conserva el checkpoint original. TripoSG ajusta la referencia a `torch.nn.LayerNorm`, la misma clase que Diffusers 0.32.2 exponía como alias para PyTorch moderno.

Inventario del runtime CUDA de Awakening, recuperado el 29 de noviembre de 2026. Los 84 registros incluyen alias de los mismos avisos. Las versiones corregidas corresponden a los datos recuperados de PyPI y requieren contrastar las discrepancias entre bases. Una celda «sin dato» indica ausencia de versión corregida en ese registro. Las notas de aplicabilidad son análisis estático de las rutas de Studio, con verificación dinámica pendiente.

| Paquete | Versión observada | Candidato y riesgo de compatibilidad |
|---|---|---|
| Diffusers | 0.32.2 | Probar 0.38.0 o una versión posterior revisada. Alto riesgo de cambio en carga de componentes del pipeline propio. |
| Pillow | 12.3.0 | Probar 13.0.0 o una versión posterior revisada en el runtime candidato. Auditar por separado Pillow del editor congelado. Riesgo en codecs nativos y formatos admitidos. |
| psd-tools | 1.14.2 | Probar 1.17.4 con el checkout de See-through. Riesgo en lectura y composiciones PSD. |
| rembg | 2.0.69 | Probar 2.0.82 con el conjunto compatible de NumPy, scikit-image y ONNX Runtime. Riesgo de que el resolvedor vuelva a una versión anterior si se mantienen restricciones incompatibles. |
| setuptools | 81.0.0 | Probar 84.1.0 o versión posterior revisada. Comprobar restricciones de PyTorch y la cadena privada de pip. |
| PyTorch | 2.11.0+cu128 | Revisar 2.13.0 y posteriores con el par TorchVision y el wheel CUDA oficial. Riesgo alto en ABI, dispositivos, memoria y carga de checkpoints. |
| Transformers | 4.57.6 | Evaluar 5.10.0 o posterior y sus cambios en Hub, DINO, PEFT y Diffusers. Varias fichas carecen de versión corregida en el inventario inicial. Riesgo alto por cambio de versión mayor. |

| Paquete instalado | Identificador | Corrección indicada | Impacto y aplicabilidad |
|---|---|---|---|
| diffusers 0.32.2 | [GHSA-7wx4-6vff-v64p](https://github.com/advisories/GHSA-7wx4-6vff-v64p) / CVE-2026-45804 | 0.38.0 | Ejecución de código en carga remota susceptible a carrera. La carga principal usa un directorio local. |
| diffusers 0.32.2 | [GHSA-98h9-4798-4q5v](https://github.com/advisories/GHSA-98h9-4798-4q5v) / CVE-2026-44513 | 0.38.0 | Ejecución de código durante carga de pipelines o componentes personalizados. Revisar configuraciones de modelos locales o descargados. |
| diffusers 0.32.2 | [PYSEC-2026-40](https://osv.dev/vulnerability/PYSEC-2026-40) / CVE-2026-44513 | 0.38.0 | Ejecución de código durante carga de pipelines o componentes personalizados. Revisar configuraciones de modelos locales o descargados. |
| diffusers 0.32.2 | [PYSEC-2026-41](https://osv.dev/vulnerability/PYSEC-2026-41) / CVE-2026-44827 | 0.38.0 | Ejecución de código durante carga de pipelines o componentes personalizados. Revisar configuraciones de modelos locales o descargados. |
| diffusers 0.32.2 | [PYSEC-2026-2446](https://osv.dev/vulnerability/PYSEC-2026-2446) / CVE-2026-45804 | 0.38.0 | Ejecución de código en carga remota susceptible a carrera. La carga principal usa un directorio local. |
| pillow 12.3.0 | [GHSA-p4wg-p73j-c528](https://github.com/advisories/GHSA-p4wg-p73j-c528) / CVE-2026-112895 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-65qm-jvmh-6pqg](https://github.com/advisories/GHSA-65qm-jvmh-6pqg) / CVE-2026-112400 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-58r4-6rv3-gfh8](https://github.com/advisories/GHSA-58r4-6rv3-gfh8) / CVE-2026-112397 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-pchr-8j38-3x4p](https://github.com/advisories/GHSA-pchr-8j38-3x4p) / CVE-2026-112896 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-q45j-58j2-45rg](https://github.com/advisories/GHSA-q45j-58j2-45rg) / CVE-2026-112897 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-462x-pgg6-55fp](https://github.com/advisories/GHSA-462x-pgg6-55fp) / CVE-2026-112395 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-c6hw-5grf-ff96](https://github.com/advisories/GHSA-c6hw-5grf-ff96) / CVE-2026-112404 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-vx6w-vv9f-6gvg](https://github.com/advisories/GHSA-vx6w-vv9f-6gvg) / CVE-2026-112899 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-7mwm-ghpf-9vrm](https://github.com/advisories/GHSA-7mwm-ghpf-9vrm) / CVE-2026-112402 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-w889-685w-c8fh](https://github.com/advisories/GHSA-w889-685w-c8fh) / CVE-2026-112900 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-j4m9-6w36-pw47](https://github.com/advisories/GHSA-j4m9-6w36-pw47) / CVE-2026-112893 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-27h8-gf7j-v5hc](https://github.com/advisories/GHSA-27h8-gf7j-v5hc) / CVE-2026-112392 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-fc9g-5qg7-mf45](https://github.com/advisories/GHSA-fc9g-5qg7-mf45) / CVE-2026-112891 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-cp9v-662q-vvx9](https://github.com/advisories/GHSA-cp9v-662q-vvx9) / CVE-2026-112405 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-22hg-r758-rrw9](https://github.com/advisories/GHSA-22hg-r758-rrw9) / CVE-2026-112390 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-74r2-7ff9-mjj2](https://github.com/advisories/GHSA-74r2-7ff9-mjj2) / CVE-2026-112401 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-xgh8-jp6q-p5x8](https://github.com/advisories/GHSA-xgh8-jp6q-p5x8) / CVE-2026-112901 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-254f-3936-288h](https://github.com/advisories/GHSA-254f-3936-288h) / CVE-2026-112391 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-jg86-v3jv-hrpm](https://github.com/advisories/GHSA-jg86-v3jv-hrpm) / CVE-2026-112894 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-f2g6-542v-9j58](https://github.com/advisories/GHSA-f2g6-542v-9j58) / CVE-2026-112406 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-5xm2-6676-qcp9](https://github.com/advisories/GHSA-5xm2-6676-qcp9) / CVE-2026-112399 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-gg2r-wvfm-q9rx](https://github.com/advisories/GHSA-gg2r-wvfm-q9rx) / CVE-2026-112892 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-332p-7hrc-92wf](https://github.com/advisories/GHSA-332p-7hrc-92wf) / CVE-2026-112393 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-4rr5-89j8-mwwm](https://github.com/advisories/GHSA-4rr5-89j8-mwwm) / CVE-2026-112396 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-24rc-8hj2-v98c](https://github.com/advisories/GHSA-24rc-8hj2-v98c) / CVE-2026-96638 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-4rm8-3hmm-39fg](https://github.com/advisories/GHSA-4rm8-3hmm-39fg) / CVE-2026-96641 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-mrfp-p49p-3hf2](https://github.com/advisories/GHSA-mrfp-p49p-3hf2) / CVE-2026-96640 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-3j72-p6qg-6xp7](https://github.com/advisories/GHSA-3j72-p6qg-6xp7) / CVE-2026-96642 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-v9pv-5gc8-w2m6](https://github.com/advisories/GHSA-v9pv-5gc8-w2m6) / CVE-2026-96639 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-g4qv-2jxx-769h](https://github.com/advisories/GHSA-g4qv-2jxx-769h) / CVE-2026-96643 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-g842-9rc4-69pw](https://github.com/advisories/GHSA-g842-9rc4-69pw) / CVE-2026-96637 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-9v9v-9qvf-h2hj](https://github.com/advisories/GHSA-9v9v-9qvf-h2hj) / CVE-2026-96644 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-g7cr-3p24-7wf7](https://github.com/advisories/GHSA-g7cr-3p24-7wf7) / CVE-2026-96778 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-p8hx-v2p6-rp84](https://github.com/advisories/GHSA-p8hx-v2p6-rp84) / CVE-2026-96636 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-78g4-xqwv-q3g8](https://github.com/advisories/GHSA-78g4-xqwv-q3g8) | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-654x-cwwv-5j9c](https://github.com/advisories/GHSA-654x-cwwv-5j9c) / CVE-2026-114501 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [GHSA-5x8w-8jj5-q52h](https://github.com/advisories/GHSA-5x8w-8jj5-q52h) / CVE-2026-112398 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4327](https://osv.dev/vulnerability/PYSEC-2026-4327) / CVE-2026-112394 | 13.0.0 | Exposición del plugin concreto pendiente de confirmar. Studio y los workers abren imágenes externas con Pillow. |
| pillow 12.3.0 | [PYSEC-2026-4328](https://osv.dev/vulnerability/PYSEC-2026-4328) / CVE-2026-112396 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [PYSEC-2026-4326](https://osv.dev/vulnerability/PYSEC-2026-4326) / CVE-2026-112392 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4339](https://osv.dev/vulnerability/PYSEC-2026-4339) / CVE-2026-96639 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4340](https://osv.dev/vulnerability/PYSEC-2026-4340) / CVE-2026-96641 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4343](https://osv.dev/vulnerability/PYSEC-2026-4343) / CVE-2026-96644 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4334](https://osv.dev/vulnerability/PYSEC-2026-4334) / CVE-2026-112896 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [PYSEC-2026-4337](https://osv.dev/vulnerability/PYSEC-2026-4337) / CVE-2026-96636 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4341](https://osv.dev/vulnerability/PYSEC-2026-4341) / CVE-2026-96642 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4330](https://osv.dev/vulnerability/PYSEC-2026-4330) / CVE-2026-112398 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4338](https://osv.dev/vulnerability/PYSEC-2026-4338) / CVE-2026-96637 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4335](https://osv.dev/vulnerability/PYSEC-2026-4335) / CVE-2026-112901 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4336](https://osv.dev/vulnerability/PYSEC-2026-4336) / CVE-2026-114501 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [PYSEC-2026-4331](https://osv.dev/vulnerability/PYSEC-2026-4331) / CVE-2026-112402 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [PYSEC-2026-4332](https://osv.dev/vulnerability/PYSEC-2026-4332) / CVE-2026-112403 | 13.0.0 | Exposición del plugin concreto pendiente de confirmar. Studio y los workers abren imágenes externas con Pillow. |
| pillow 12.3.0 | [PYSEC-2026-4329](https://osv.dev/vulnerability/PYSEC-2026-4329) / CVE-2026-112397 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4333](https://osv.dev/vulnerability/PYSEC-2026-4333) / CVE-2026-112405 | 13.0.0 | Codificación o composición. Depende del formato de salida o transformación y requiere revisar llamadas concretas. |
| pillow 12.3.0 | [PYSEC-2026-4342](https://osv.dev/vulnerability/PYSEC-2026-4342) / CVE-2026-96643 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [PYSEC-2026-4363](https://osv.dev/vulnerability/PYSEC-2026-4363) / CVE-2026-112902 | 13.0.0 | Exposición del plugin concreto pendiente de confirmar. Studio y los workers abren imágenes externas con Pillow. |
| pillow 12.3.0 | [GHSA-xcvg-w56q-r89m](https://github.com/advisories/GHSA-xcvg-w56q-r89m) / CVE-2026-128067 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| pillow 12.3.0 | [GHSA-wqgw-9xfh-qf2g](https://github.com/advisories/GHSA-wqgw-9xfh-qf2g) / CVE-2026-128066 | 13.0.0 | Imagen de entrada o plugin de decodificación. Exposición condicionada al formato y plugin. Prioridad alta si la ruta acepta imágenes externas. |
| psd-tools 1.14.2 | [GHSA-8q6g-vjhf-jp8m](https://github.com/advisories/GHSA-8q6g-vjhf-jp8m) / CVE-2026-59991 | 1.17.4 | Agotamiento de memoria al componer PSD. La ruta probada de See-through procesa una imagen y genera NPY. Confirmar usos indirectos. |
| psd-tools 1.14.2 | [PYSEC-2026-4139](https://osv.dev/vulnerability/PYSEC-2026-4139) / CVE-2026-59991 | 1.17.4 | Agotamiento de memoria al componer PSD. La ruta probada de See-through procesa una imagen y genera NPY. Confirmar usos indirectos. |
| rembg 2.0.69 | [GHSA-3wqj-33cg-xc48](https://github.com/advisories/GHSA-3wqj-33cg-xc48) / CVE-2026-40086 | 2.0.75 | Acceso a archivos o modelo personalizado. No se usa un SAM remoto en el worker. Confirmar ejecución indirecta de rembg en dependencias opcionales. |
| rembg 2.0.69 | [GHSA-55v6-g8pm-pw4c](https://github.com/advisories/GHSA-55v6-g8pm-pw4c) | 2.0.75 | SSRF y CORS permisivo en el servidor de rembg. El worker no inicia ese servidor. |
| rembg 2.0.69 | [PYSEC-2026-2274](https://osv.dev/vulnerability/PYSEC-2026-2274) / CVE-2026-40086 | 2.0.75 | Acceso a archivos o modelo personalizado. No se usa un SAM remoto en el worker. Confirmar ejecución indirecta de rembg en dependencias opcionales. |
| rembg 2.0.69 | [GHSA-qr6x-7v33-6qmg](https://github.com/advisories/GHSA-qr6x-7v33-6qmg) / CVE-2026-115924 | 2.0.82 | Acceso a archivos o modelo personalizado. No se usa un SAM remoto en el worker. Confirmar ejecución indirecta de rembg en dependencias opcionales. |
| setuptools 81.0.0 | [PYSEC-2026-3447](https://osv.dev/vulnerability/PYSEC-2026-3447) / CVE-2026-59890 | 83.0.0 | Exclusiones eludidas al crear sdist en ciertos sistemas macOS. La ruta de Forge instala wheels en Windows. |
| setuptools 81.0.0 | [GHSA-h35f-9h28-mq5c](https://github.com/advisories/GHSA-h35f-9h28-mq5c) / CVE-2026-59890 | 83.0.0 | Exclusiones eludidas al crear sdist en ciertos sistemas macOS. La ruta de Forge instala wheels en Windows. |
| setuptools 81.0.0 | [GHSA-xmj3-9gf7-h52w](https://github.com/advisories/GHSA-xmj3-9gf7-h52w) | 84.1.0 | Escritura fuera del destino en instalación heredada de wheels en Windows. Revisar los instaladores y bloquear fuentes externas. |
| torch 2.11.0 | [GHSA-rrmf-rvhw-rf47](https://github.com/advisories/GHSA-rrmf-rvhw-rf47) / CVE-2025-3000 | 2.13.0 | Corrupción de memoria al compilar código con JIT. No se encontró esa llamada en los workers propios. |
| transformers 4.57.6 | [PYSEC-2025-217](https://osv.dev/vulnerability/PYSEC-2025-217) / CVE-2025-14929 | sin dato | Exposición concreta no confirmada en los workers. Revisar la ficha antes de aprobar distribución. |
| transformers 4.57.6 | [GHSA-69w3-r845-3855](https://github.com/advisories/GHSA-69w3-r845-3855) / CVE-2026-1839 | 5.0.0rc3 | Ejecución de código en Trainer. No se usa entrenamiento en el flujo de Studio auditado. |
| transformers 4.57.6 | [GHSA-29pf-2h5f-8g72](https://github.com/advisories/GHSA-29pf-2h5f-8g72) / CVE-2026-4372 | 5.3.0 | Ejecución de código en Transformers. Exposición desde el cargador DINO pendiente de aislar. |
| transformers 4.57.6 | [PYSEC-2026-2290](https://osv.dev/vulnerability/PYSEC-2026-2290) / CVE-2026-5241 | sin dato | Ejecución de código al inicializar LightGlue. El worker usa DINO. |
| transformers 4.57.6 | [PYSEC-2026-2288](https://osv.dev/vulnerability/PYSEC-2026-2288) / CVE-2026-1839 | 5.0.0 | Ejecución de código en Trainer. No se usa entrenamiento en el flujo de Studio auditado. |
| transformers 4.57.6 | [PYSEC-2026-2289](https://osv.dev/vulnerability/PYSEC-2026-2289) / CVE-2026-4372 | 5.3.0 | Ejecución de código en Transformers. Exposición desde el cargador DINO pendiente de aislar. |
| transformers 4.57.6 | [GHSA-fgcw-684q-jj6r](https://github.com/advisories/GHSA-fgcw-684q-jj6r) / CVE-2026-5241 | 5.5.0 | Ejecución de código al inicializar LightGlue. El worker usa DINO. |
| transformers 4.57.6 | [GHSA-x9r9-c232-4q39](https://github.com/advisories/GHSA-x9r9-c232-4q39) / CVE-2026-80047 | sin dato | Descarga de código de generación antes del consentimiento. Los workers de geometría no llaman a generate de Transformers. |
| transformers 4.57.6 | [GHSA-xrqw-3rrv-vx5w](https://github.com/advisories/GHSA-xrqw-3rrv-vx5w) / CVE-2026-9856 | 5.10.0 | Escritura fuera del destino al guardar plantillas de chat. Studio no guarda modelos Transformers. |
| transformers 4.57.6 | [PYSEC-2026-3929](https://osv.dev/vulnerability/PYSEC-2026-3929) / CVE-2026-9856 | 5.10.0 | Escritura fuera del destino al guardar plantillas de chat. Studio no guarda modelos Transformers. |
| transformers 4.57.6 | [PYSEC-2026-4174](https://osv.dev/vulnerability/PYSEC-2026-4174) / CVE-2026-80047 | sin dato | Descarga de código de generación antes del consentimiento. Los workers de geometría no llaman a generate de Transformers. |
## 29 de noviembre de 2026 · Guardian X3 Resurrection

La validación manual de desarrollo recuperada pasó 187 pruebas en 75,131 s. Para el candidato CUDA, CPython 3.13.17 y las 94 versiones del lock coincidieron con los metadatos instalados. El inventario también contiene pip 26.2.2 como herramienta del entorno. `pip check` pasó. Esta comparación verifica versiones, mientras que los hashes de wheels y los binarios congelados requieren su propia revisión.

| Motor | Evidencia física recuperada y comprobación de salida |
| --- | --- |
| TripoSG CUDA | Referencia sintética RGBA 256 × 256, semilla 42, 5 pasos, guidance 7, 4 hilos, 16.000 caras y sin quitar el fondo según los parámetros de continuidad. `triposg-x2-v3` terminó en 225,730 s. GLB reabierto con 8.006 vértices, 16.000 caras, coordenadas finitas y volumen cerrado. Pico asignado de 5.614,8 MiB y reserva final de 5.970 MiB. Frente a la referencia previa: −2 vértices, mismas caras, −3,607 s, −99,8 MiB de pico y −46 MiB de reserva. Comparación de superficies y calidad visual pendientes. |
| TripoSR CUDA | Presupuestos de 4, 6 y 8 GiB, resolución 96, semilla 42, FP32, proporción de primer plano 0,85 y bloques de 8.192. Los tres GLB reabrieron con 6.216 vértices, 12.428 caras y volumen cerrado. Pico asignado de 1.858,4 MiB y pico reservado de 2.028 MiB. Predicción de 2,607 / 0,724 / 0,688 s. Los SHA-256 de las dos configuraciones locales coinciden con los pines. |
| See-through CUDA | El arreglo recuperado contiene 19 máscaras booleanas de 256 × 256, con 3 clases no vacías. Carga de 10,219 s, inferencia de 2,255 s sin calentamiento, pico asignado de 2.351,4 MiB y pico reservado de 2.670 MiB. Comparación visual y por clase pendiente. |
| ISNet | Se recuperó la comparación ONNX CPU con inferencias de 0,822 / 0,399 / 0,334 s y MAE registrado de 0,00002637. La regresión del empaquetado OpenVINO con NPU física sigue pendiente. |

El runtime OpenVINO independiente pasó la sonda física y repitió ISNet con el modelo y el tensor existentes. El dispositivo efectivo fue NPU. Compilación desde caché de 0,182 s, primera inferencia de 1,367 s y repetición de 0,161 s. La salida fue float32 finita con forma 1 × 1 × 1024 × 1024. La instalación del runtime desde el paquete sigue pendiente.

La comparación del GLB Guardian con el GLB CUDA X2 recuperado conservó el volumen cerrado. El área aumentó un 0,23 % y el volumen un 0,10 %. La diferencia máxima en los límites fue de 0,00122 unidades GLB. La malla pasó de cuatro a tres componentes, con más del 99,5 % de las caras en la pieza principal en ambas salidas. El percentil 95 de distancia de vértice a vértice más cercano fue 0,02703 y 0,02636 unidades en ambos sentidos. Esta métrica depende de la teselación.

Entre Guardian y CUDA X2, See-through conservó las 19 clases y las tres clases activas. Los IoU fueron 0,99721, 0,99400 y 0,99046 para los índices 11, 12 y 13. Hubo 114 celdas distintas entre todas las máscaras. La inferencia registrada pasó de 3,954 a 2,255 s y el pico asignado de 2.360,5 a 2.351,4 MiB. El pico reservado pasó de 2.660 a 2.670 MiB.

Los tres GLB recuperados de TripoSR CUDA X2 tienen el mismo SHA-256. Frente al GLB de Awakening a 4 GiB, la diferencia máxima en los límites fue de 0,0000381 unidades GLB y la variación de volumen fue de −0,0048 %. En la evidencia visual local `triposg-comparison-x2.png`, las tres vistas de TripoSG conservan la silueta general del objeto sintético con diferencias locales en la superficie.

La inspección del archivo PYZ dentro del editor congelado Guardian X2 confirmó Pillow 10.1.0. El editor incluye extensiones nativas de Pillow para CPython 3.10. El candidato CUDA tiene Pillow 13.0.0 y Diffusers 0.43.0. El aviso revisado de Diffusers indica corrección desde 0.38.0. Las notas oficiales de Pillow confirman correcciones de seguridad de formatos en 13.0.0 y el fin de su soporte para Python 3.10. La migración y validación del entorno de compilación del editor siguen pendientes. [Aviso de Diffusers](https://github.com/advisories/GHSA-7wx4-6vff-v64p) · [Notas de Pillow 13.0.0](https://pillow.readthedocs.io/en/stable/releasenotes/13.0.0.html)

La repetición física X3 ejecutó TripoSG del checkpoint `f92637a` en RTX 5070 con CPython 3.13.17 y PyTorch 2.15.0+cu132. Entrada RGBA 256 × 256 con SHA-256 `517b37c5586fe68a18db272b274c30f7a51e0ab7e278753cadfa036f38738f9e`. Se usaron semilla 42, 5 pasos, guidance 7, 4 hilos, 16.000 caras, canal alfa y modo offline. Terminó en 395,434 s, 166,097 s más que Guardian y 169,703 s más que X2. El denoising duró unos 2,9 s. El pico asignado fue de 5.614,8 MiB y la reserva final de 5.970 MiB. El GLB X3 tiene el mismo SHA-256 que X2 (`47fddad31fe044a2f1cb55cf9c2d364dec89fe4624c11557c173f2a4f6f65a43`). El aumento de tiempo se observó en una corrida y su causa queda por aislar.

See-through X3 usó el worker de la copia empaquetada local, su checkpoint V2 existente y la misma referencia sintética. Sin calentamiento, cargó en 10,856 s e infirió en 18,205 s frente a 2,255 s de X2. El asignador repitió los picos de 2.351,4 MiB asignados y 2.670 MiB reservados. Las 19 máscaras coinciden byte por byte con X2 (SHA-256 `4e5a4264697cf014a5f08ab692de8f91ae8eca95be4f16760aee43c3288420ba`). El tiempo de una ejecución en frío varió en el PC de desarrollo.

TripoSR X3 ejecutó el worker de la copia empaquetada local con los mismos archivos de configuración, checkpoint y referencia. Se conservó la carga estricta de PyTorch con `weights_only=True`. Los GLB a 4, 6 y 8 GiB repitieron el SHA-256 X2 (`1c33054b681591f30a9357f8c8951dfc713c458a8ddcd8a6fd169a01482cccd9`), 6.216 vértices y 12.428 caras. Los picos fueron iguales a X2 en los tres presupuestos. Los tiempos se midieron por etapa.

| Presupuesto | Carga | Predicción | Extracción y escritura |
| --- | ---: | ---: | ---: |
| 4 GiB | 16,862 s | 12,041 s | 0,622 s |
| 6 GiB | 3,291 s | 10,177 s | 0,289 s |
| 8 GiB | 3,120 s | 10,842 s | 0,232 s |

## 30 de noviembre de 2026 · Verificación de artefactos

`pip check` volvió a pasar en el candidato. Se reabrieron los GLB y arreglos de X3 y se recalcularon los SHA-256 de las salidas CUDA contra X2. Todos coincidieron. Los registros `triposg-x3.log`, `see-through-x3.log` y `triposr-x3-4gib.log` / `6gib.log` / `8gib.log` se conservan en `external/guardian-runtime`. La salida ISNet conserva forma y valores finitos. Los tiempos OpenVINO de X3 se conservan en el checkpoint anterior. Esta auditoría no volvió a medirlos.

En X3, las mediciones disponibles del asignador fueron 5.614,8 MiB de pico y 5.970 MiB de reserva final en TripoSG, 1.858,4 MiB de pico y 2.028 MiB de pico reservado en TripoSR, y 2.351,4 MiB de pico y 2.670 MiB de pico reservado en See-through. La RAM pico de cada corrida y la VRAM atribuible por WDDM no quedaron registradas. En la auditoría, el host reportó 31,63 GiB de RAM total y 17,04 GiB disponibles en una lectura puntual. NVIDIA reportó 12.227 MiB totales y 1.607 MiB globales en uso en otra lectura puntual. Los valores históricos de 622,50 MiB de RSS en cancelación y 906,36 MiB de RSS de ISNet pertenecen a ensayos anteriores.
## 30 de noviembre de 2026 · Genesis Renaissance

Se configuró OpenSSL y verificación TLS activa en el repositorio. GitHub confirmó el checkpoint previo publicado `106760b`. La sesión actual de Git sigue devolviendo `SSL certificate OpenSSL verify result: unable to get local issuer certificate (20)`. La migración del editor congelado y su validación antes de distribuir siguen pendientes.

El compilador Forge toma módulos de la `.venv` de desarrollo desde `PYTHONPATH`, mientras el Python privado de los workers se extrae por separado. Para migrar se propone un entorno editor CPython 3.13 x64 con Tk/Tcl, Pillow 13.0.0, PyInstaller 6.22.3 y sus hooks, NumPy y wheels Windows x64 de VTK, PyVista, Trimesh y ONNX Runtime CPU. Las versiones observadas de desarrollo son NumPy 1.26.4, VTK 9.7.2, PyVista 0.49.3 y Trimesh 4.0.5. La selección final de versiones y dependencias transitivas exige resolución y pruebas en el entorno aislado, seguida de inventario de DLL, licencias, avisos y SBOM. Se conservan los entornos funcionales actuales. [PyInstaller](https://pypi.org/project/pyinstaller/6.22.3/) · [VTK](https://pypi.org/project/vtk/9.7.2/) · [PyVista](https://pypi.org/project/pyvista/0.49.3/)
