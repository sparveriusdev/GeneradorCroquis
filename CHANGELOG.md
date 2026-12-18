<!--
==============================================================================
Archivo  : CHANGELOG.md
Proyecto : Generador de Croquis
------------------------------------------------------------------------------
CHANGELOG (versión interna del documento)
  v1.12.0 | 2026-12-17 | Añade la versión 1.9.0 (GeoPackage).
  v1.11.0 | 2026-12-17 | Añade la versión 1.8.0 (unidades prediales).
  v1.10.0 | 2026-12-04 | Añade la versión 1.7.0 (dominio del uso).
  v1.9.0 | 2026-12-04 | Añade la versión 1.6.0 (croquis en lote).
  v1.8.0 | 2026-11-20 | Añade la versión 1.5.0 (informalidades).
  v1.7.0 | 2026-11-06 | Añade la versión 1.4.0 (uso en las convenciones).
  v1.6.0 | 2026-11-06 | Añade la versión 1.3.0 (etiqueta del ID afuera).
  v1.5.0 | 2026-11-05 | Añade la versión 1.2.1 (vista desde arriba).
  v1.4.0 | 2026-11-05 | Añade la versión 1.2.0 (convenciones por piso).
  v1.3.1 | 2026-11-05 | Pendientes: avisos de GitHub en la Ayuda, manual.
  v1.3.0 | 2026-11-05 | Añade la versión 1.1.0 (acotado inteligente).
  v1.2.0 | 2026-11-05 | Añade la versión 1.0.2 (rediseño Material Design).
  v1.1.1 | 2026-11-05 | 1.0.1: documentación y licencia.
  v1.1.0 | 2026-11-05 | Añade la versión 1.0.1 de la aplicación.
  v1.0.0 | 2026-11-05 | Creación. Historial de versiones de la aplicación
         |            | (formato Keep a Changelog + SemVer). El flujo de
         |            | release extrae de aquí las notas de cada versión.
==============================================================================
-->
# Changelog

Todos los cambios relevantes de la **aplicación** se documentan aquí.
Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/)
y versionado con [SemVer](https://semver.org/lang/es/).

## [Unreleased]

## [1.9.0] - 2026-12-17

Soporte para GeoPackage.

### Añadido
- **GeoPackage (`.gpkg`)**: se abre con *Abrir archivo…*, o dentro de un `.zip`. Si tiene
  varias capas, el programa pregunta cuál usar; las tablas sin geometría (por ejemplo, las de
  dominios) no se ofrecen.
- Los **dominios** del GeoPackage (los que escriben GDAL, QGIS y ArcGIS) se leen como los de
  una GDB: `USO = 11` aparece como «(Residencial) Vivienda hasta 3 pisos». Una GDB convertida
  con `ogr2ogr` conserva sus dominios.
- *Masivo*: la capa de construcciones puede salir del mismo GeoPackage.

## [1.8.0] - 2026-12-17

Un croquis por cada unidad predial en propiedad horizontal y condominios.

### Añadido
- **Propiedad horizontal**: el programa detecta las unidades prediales por el NPN (un `9` o un
  `8` en la posición 22 y el número de la unidad en las 4 últimas) y ofrece **Un croquis por
  unidad predial**, marcado por defecto. Las partes con el mismo NPN van juntas.
- Cada croquis lleva el título «UNIDAD PREDIAL 0001» con su predio, torre y piso, y las cotas
  solo de esa unidad. En gris, sin cotas: el resto de su piso y las zonas comunes o, en un
  condominio, las unidades vecinas.
- **Campo de la unidad**: si la capa trae el número de la unidad en otro campo, se elige a mano.
- *Masivo*: nuevo modo **Unidad predial**, una imagen por unidad nombrada con su NPN.
- El *Resumen de la capa* indica las unidades prediales y las zonas comunes.
- **Sótanos**: si el campo indica el piso de la unidad, los valores 90 a 99 se muestran como
  sótanos (99 = «Sótano 1», 98 = «Sótano 2»…) y se ordenan por debajo del piso 1.

### Cambiado
- *Masivo* muestra solo los controles del modo elegido.
- El aviso de polígonos sueltos del lote dice el motivo según el modo.

## [1.7.0] - 2026-12-04

Dominio del uso para las capas exportadas sin dominios.

### Añadido
- Si el campo de uso tiene **códigos sin dominio** (una GDB exportada «con valores», o un
  Shapefile), al abrir la capa o al elegir ese campo el programa ofrece:
  - aplicar el **dominio de usos LADM-COL incluido** (105 códigos), indicando cuántos
    códigos de la capa reconoce;
  - **cargar el dominio desde un CSV** de dos columnas (código y descripción, con coma o
    punto y coma);
  - o no aplicar ninguno y mostrar los códigos.
- El *Resumen de la capa* indica el dominio aplicado (por ejemplo, «usos LADM-COL incluido
  (6 de 6 códigos)»). La pestaña *Masivo* también lo usa.

### Cambiado
- El *Resumen de la capa* muestra solo los cinco primeros predios informales («… y 68 más»);
  con muchas informalidades, la lista ocupaba toda la tarjeta.

## [1.6.0] - 2026-12-04

Croquis en lote: una imagen por construcción.

### Añadido
- Nueva pestaña **Masivo**: genera **una imagen por construcción** en una carpeta, con las
  opciones de la pestaña *Generador* (identificador, pisos, uso, informalidades y acotado).
  - **Qué va en cada imagen:** cada polígono de otra capa del mismo archivo (por ejemplo,
    `u_lc_construccion` de una GDB, también dentro de un `.zip`), con las unidades que caen
    dentro de él; o cada valor de un campo de la capa de unidades (útil con Shapefile).
  - **Nombre de los archivos:** uno o dos campos unidos con guion bajo; se proponen
    `CODIGO_CONSTRUCCION` y `ETIQUETA` (`…00000000_1.jpg`). Los nombres repetidos se
    numeran (`_2`, `_3`…) para no perder imágenes.
  - **Formato** JPG, PNG o PDF. Las imágenes con el mismo nombre se sobrescriben, con aviso
    previo si la carpeta ya tiene imágenes.
  - Barra de avance, **Cancelar** y la ventana sigue respondiendo mientras trabaja.
  - **`resumen_croquis.csv`** en la carpeta: una fila por imagen y otra por lo que no se
    dibujó (construcciones sin unidades y unidades que no caen en ninguna construcción).
- En el lote, cada informalidad se dibuja con la construcción formal cercana de toda la capa
  como referencia, aunque pertenezca a otra construcción.

### Cambiado
- La construcción formal de referencia de una informalidad (en gris) es ahora la que está a
  menos de **5 m**, o la más cercana si ninguna está tan cerca (antes, todas a menos de
  50 m). En sectores densos, 50 m traía muchas construcciones y la informalidad se veía
  diminuta.

## [1.5.0] - 2026-11-20

Croquis adicional para las informalidades (predios informales sobre un predio formal).

### Añadido
- El programa detecta las **informalidades** por el número predial nacional (NPN): un `2` en
  la **posición 22** (condición de propiedad) indica un predio informal. El campo del NPN se
  reconoce solo, por su nombre (`CODIGO_UNIDAD_CONSTRUCCION`, `CODIGO_CONSTRUCCION`,
  `TERRENO_CODIGO`…) o por su contenido (códigos de 30 caracteres).
- Nueva sección **Informalidades** en *Campos de la capa*: la casilla **Generar croquis
  adicional de informalidades** se activa (y se marca) solo si la capa las tiene. El
  *Resumen de la capa* indica cuántos polígonos informales hay y su predio (p. ej. `P001`).
- Cada informalidad tiene su propio croquis, en la misma lámina y después de los formales,
  con el título **INFORMALIDAD P001**, sus cotas y convenciones, y la construcción formal
  cercana (a menos de 50 m) en **gris, sin cotas**, como referencia de ubicación.

### Corregido
- Una unidad informal ya no se mezcla con una formal que tenga el mismo identificador (en
  LADM-COL ambas suelen tener `IDENTIFICADOR = 1`): los croquis formales nunca incluyen las
  informalidades.
- El campo de pisos se detectaba como `ALTURA` (la altura en metros) en las capas de
  unidades de construcción LADM-COL; ahora se propone `PLANTA_UBICACION` y `ALTURA` solo se
  usa si no hay otro candidato.

## [1.4.0] - 2026-11-06

Las convenciones de cada croquis pueden mostrar el uso de las unidades.

### Añadido
- Nuevo campo **Uso** (opcional) en *Campos de la capa*. Se detecta solo (`uso`, `destino`,
  `use`…). Cada entrada de las convenciones muestra, debajo del piso y su área, el uso de sus
  unidades; si un piso tiene usos distintos, se listan todos.
- En una **File Geodatabase** (también dentro de un `.zip`) se leen los **dominios de
  valores codificados** y se muestra la descripción en lugar del código: en LADM-COL,
  `USO = 11` aparece como «(Residencial) Vivienda hasta 3 pisos». Sin dominio (por ejemplo,
  en un Shapefile) se muestra el valor tal cual.
- Con campo de uso, la leyenda aparece aunque el croquis tenga una sola unidad.

### Cambiado
- La etiqueta del identificador busca su hueco en todo el croquis, no solo alrededor de la
  construcción. Así queda afuera también en croquis pequeños o con leyenda ancha, y puede
  usar huecos como la muesca de una L, sin entrar en los patios.

## [1.3.0] - 2026-11-06

La etiqueta naranja del identificador ya no tapa la construcción ni sus cotas.

### Añadido
- En la vista previa se puede **arrastrar la etiqueta del identificador** con el ratón (con
  Zoom y Mover desactivados). La línea guía la sigue y **Exportar imagen…** guarda la nueva
  posición. Un aviso en la ventana lo recuerda.

### Cambiado
- La etiqueta del identificador se coloca **fuera de la construcción**, después de las cotas,
  en el hueco libre con la línea guía más corta y sin cruzar otras etiquetas. Una **línea
  guía** la une con un punto dentro de la construcción. Si no hay espacio afuera, queda
  adentro como antes.
- El recuadro de la etiqueta es más opaco, porque ya no va sobre el relleno.

## [1.2.1] - 2026-11-05

Mejora visual a partir de la retroalimentación de la oficina: en la 1.2.0 los pisos superiores
no tenían relleno y sus contornos de trazos alternados se leían como un achurado.

### Cambiado
- **Vista desde arriba**: todos los pisos vuelven a tener relleno de su color. Cada zona se
  pinta con el color claro del piso más alto que la cubre, sin mezclas de colores.
- Los contornos de los pisos superiores son **punteados** y de un solo color (antes, trazos
  de varios colores alternados).
- La **cota de un lado común** a varias unidades toma el color del piso más alto que tiene
  ese lado, el mismo de la zona vecina. Desaparecen las cotas grises y la entrada «Cota
  común» de la leyenda.

## [1.2.0] - 2026-11-05

### Añadido
- **Convenciones (leyenda)** en cada croquis con 2 o más unidades: color y estilo de línea de
  cada piso con su área (p. ej. «Piso 2 · 23.93 m²»), y la cota común.
- **Color fijo por piso**: las unidades se ordenan de abajo hacia arriba y el piso 1 es siempre
  azul, el 2 verde, el 3 rojo… en todos los croquis.
- **Unidades superpuestas visibles**: el piso inferior va con línea gruesa y relleno; los
  superiores con línea fina discontinua y sin relleno. Donde varios pisos coinciden, sus
  trazos se alternan para que se vean todos.
- Opción **El campo indica: Piso de la unidad / Total de pisos**, propuesta según el nombre
  del campo (`PLANTA_UBICACION` → piso de la unidad; `NUMERO_PISOS` → total). Con «piso de la
  unidad», cada croquis lleva el color de su piso y la leyenda **aunque tenga una sola unidad**
  (p. ej. al agrupar por `IDENTIFICADOR`), y el título dice «Piso 2» o «Pisos 1, 2».
- Manual: subsección **Vértices principales y tolerancia** con valores orientativos,
  procedimiento de ajuste y comparación visual.

### Cambiado
- Las **cotas comunes** a varias unidades se muestran en gris neutro (antes, con el color de
  la primera unidad).
- **Coordenadas de los ejes con decimales automáticos**: en metros se muestran enteras
  (`4811905`), sin «.0000»; solo aparecen decimales si las marcas están a menos de 1 m.
- Con «total de pisos», una construcción de una sola unidad usa siempre el primer color.
- **Etiqueta del identificador más pequeña** y semitransparente; los códigos largos se parten
  en varias líneas en lugar de ocupar todo el ancho del croquis.

### Corregido
- La pestaña Ayuda muestra los avisos de GitHub (`> [!WARNING]`, `[!NOTE]`…) con su título en
  lugar del marcador, y sin un hueco entre el título y el texto.
- Ayuda: las tablas dentro de una lista se dibujan como tabla, y la numeración de las listas
  ya no cuenta las sub-viñetas.

## [1.1.0] - 2026-11-05

### Añadido
- **Acotado por vértices principales**: los vértices de ajuste (los que se apartan menos que
  la tolerancia de la recta entre esquinas) ya no generan cotas; el lado se mide de esquina a
  esquina como la **suma de sus tramos**. Las esquinas reales y los quiebres cortos se
  conservan. Opción **Acotar solo vértices principales** con **tolerancia** ajustable
  (0,15 m por defecto, admite coma decimal).
- **Cotas del color de su unidad**: en construcciones con varias partes (p. ej. unidades
  superpuestas de distintos pisos) cada cota usa el color de su polígono.
- **Cotas sin solapes**: cada etiqueta se coloca en la primera posición libre (afuera del
  lado, desplazada a lo largo o más lejos, con línea guía). Si alguna no encuentra espacio,
  la barra de estado lo indica.
- Los lados comunes a varias unidades con la misma medida se acotan una sola vez.
- Vértices principales (puntos grandes) y de ajuste (puntos pequeños) se distinguen.
- La página Generador se desplaza en pantallas bajas (p. ej. portátiles de 768 px).

### Cambiado
- Paleta de unidades más oscura y legible sobre blanco (se quitó el amarillo).
- Ejes con coordenadas completas a 4 decimales, sin notación científica (antes «+4.81e6»);
  el área y el perímetro se muestran debajo de las coordenadas.
- El resumen de la capa se actualiza al cambiar el campo identificador y abrevia la lista de
  columnas.

### Corregido
- En polígonos cóncavos (forma de L, entrantes) algunas cotas podían quedar del lado de
  adentro: la dirección exterior ahora se calcula con la orientación del contorno.

## [1.0.2] - 2026-11-05

### Añadido
- **Rediseño de la interfaz con Material Design 3**: barra superior con el logo, navegación
  por pestañas con indicador, tarjetas, botones redondeados (con relleno, tonales, con contorno
  y de texto), campos con contorno, progreso lineal y barra de estado que indica el siguiente
  paso.
- Tipografía **Roboto** incluida en la aplicación (licencia SIL OFL 1.1), sin instalarla en el
  sistema. En Windows el texto se ve nítido en pantallas de alta resolución.
- **Logo e icono** de la aplicación en la ventana, la barra superior y los ejecutables
  (`.exe`, `.app` y Linux).
- Pestaña **Ayuda**: muestra el manual de uso con formato (títulos, tablas, imágenes, índice
  navegable). Descarga de GitHub la versión más reciente y, sin conexión, usa la copia incluida.
- **Resumen de la capa** en forma de tabla, con avisos destacados.

### Cambiado
- Textos de la interfaz más claros: pasos numerados, ayudas bajo cada campo y mensajes que
  indican qué hacer a continuación.
- Botones renombrados: *Abrir archivo…*, *Abrir carpeta GDB…*, *Generar croquis*,
  *Exportar imagen…*, *Buscar actualizaciones*.
- Al exportar se propone el nombre `croquis_<archivo>`.
- Manual de uso actualizado con la nueva interfaz y capturas nuevas.

## [1.0.1] - 2026-11-05

### Añadido
- Pestaña **Acerca de**: versión instalada, créditos (Gabriel Gómez Baena, autor de la idea y del
  script base; David Vásquez, desarrollo de las nuevas versiones) y enlace al repositorio.
- Comprobación de nuevas versiones en GitHub. Si existe una más reciente, se puede descargar el
  ejecutable del sistema operativo actual con barra de progreso.
- La consulta y la descarga se ejecutan en segundo plano, sin congelar la interfaz.
- Manual de uso (`docs/MANUAL_DE_USO.md`), guía de contribución (`CONTRIBUTING.md`) y licencia
  **GNU GPL v3.0 o posterior** (`LICENSE`, también incluida en cada release).

### Corregido
- El nombre del archivo interno de un `.zip` se mostraba con `\` en Windows; ahora usa `/`
  en todos los sistemas.

## [1.0.0] - 2026-11-05

Primera versión como programa estructurado, a partir del script `generador_v1.py`
(conservado en `legacy/` como referencia).

### Añadido
- Arquitectura Modelo-Vista-Controlador con capas de dominio, datos, servicios y renderizado.
- Ejecutables para Windows (`.exe`), Linux y macOS (`.app`) generados por GitHub Actions.
- Vista previa del croquis dentro de la aplicación, con zoom y desplazamiento.
- Opción `--version` y posibilidad de abrir un archivo pasado como argumento.
- Registro de eventos en `~/.generador_croquis/croquis.log` (rotativo).
- Suite de pruebas automatizadas (pytest) y lint (ruff) en CI.
- Atajos en el diálogo de selección: doble clic / Enter para aceptar, Escape para cancelar.

### Cambiado
- El contenido de los `.zip` se extrae a un directorio temporal que se elimina en cuanto
  termina la lectura.
- Detección de campos unificada; los candidatos cortos (`id`, `fid`…) solo coinciden por
  palabra completa (antes `width` se detectaba como identificador).
- Los valores de pisos no numéricos se ignoran en lugar de anular el dato de todo el grupo.
- La imagen exportada conserva su tamaño original aunque se redimensione la vista previa.
- Un error al cargar un archivo ya no deja cargada una capa anterior.

### Eliminado
- Instalación automática de librerías con `pip` al arrancar (ahora las gestiona `uv`
  o vienen incluidas en el ejecutable).

### Seguridad
- Protección contra rutas maliciosas en archivos `.zip` (*zip slip*).

[Unreleased]: ../../compare/v1.4.0...HEAD
[1.4.0]: ../../releases/tag/v1.4.0
[1.3.0]: ../../releases/tag/v1.3.0
[1.2.1]: ../../releases/tag/v1.2.1
[1.2.0]: ../../releases/tag/v1.2.0
[1.1.0]: ../../releases/tag/v1.1.0
[1.0.2]: ../../releases/tag/v1.0.2
[1.0.1]: ../../releases/tag/v1.0.1
[1.0.0]: ../../releases/tag/v1.0.0
