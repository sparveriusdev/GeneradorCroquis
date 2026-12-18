<!--
==============================================================================
Archivo  : docs/MANUAL_DE_USO.md
Proyecto : Generador de Croquis
------------------------------------------------------------------------------
CHANGELOG (versión interna del documento)
  v1.13.0 | 2026-12-17 | Versión 1.9.0: GeoPackage (.gpkg), también dentro de
          |            | un .zip, con sus dominios.
  v1.12.0 | 2026-12-17 | Versión 1.8.0: un croquis por unidad predial
          |            | (propiedad horizontal y condominios), también en
          |            | Masivo; capturas nuevas.
  v1.11.0 | 2026-12-04 | Versión 1.7.0: dominio del uso para capas
          |            | exportadas sin dominios (incluido o desde un CSV).
  v1.10.0 | 2026-12-04 | Versión 1.6.0: nueva sección «Croquis en lote
          |            | (pestaña Masivo)»; referencia gris de las
          |            | informalidades a menos de 5 m o la más cercana;
          |            | capturas nuevas.
  v1.9.0 | 2026-11-20 | Versión 1.5.0: informalidades (posición 22 del
         |            | NPN), croquis adicional y PLANTA_UBICACION como
         |            | campo de pisos propuesto; imágenes nuevas.
  v1.8.0 | 2026-11-06 | Versión 1.4.0: campo «Uso» (opcional) con la
         |            | descripción del dominio de la GDB en las
         |            | convenciones; capturas actualizadas.
  v1.7.0 | 2026-11-06 | Versión 1.3.0: etiqueta del identificador fuera de
         |            | la construcción con línea guía y arrastrable en la
         |            | vista previa; ejemplo actualizado.
  v1.6.0 | 2026-11-05 | Versión 1.2.1: vista desde arriba (cada zona con el
         |            | color del piso más alto), contornos superiores
         |            | punteados y cota común con el color del piso más alto.
  v1.5.0 | 2026-11-05 | Opción «El campo indica» (piso de la unidad / total
         |            | de pisos) y etiqueta pequeña del identificador.
  v1.4.0 | 2026-11-05 | Versión 1.2.0: convenciones por piso, unidades
         |            | superpuestas discontinuas, cota común gris, ejes
         |            | con decimales automáticos.
  v1.3.0 | 2026-11-05 | Nueva subsección «Vértices principales y tolerancia»:
         |            | qué son, cómo elegir la tolerancia (valores
         |            | orientativos), riesgos y comparación visual.
  v1.2.0 | 2026-11-05 | Versión 1.1.0: acotado por vértices principales,
         |            | cotas del color de su unidad, sin solapes; nueva
         |            | opción «Acotado» y ejemplo actualizado.
  v1.1.0 | 2026-11-05 | Actualizado a la interfaz 1.0.2 (Material Design):
         |            | nuevos nombres de botones, tarjetas, resumen,
         |            | barra de estado, pestaña Ayuda y capturas nuevas.
  v1.0.0 | 2026-11-05 | Creación. Manual de usuario para la versión 1.0.1 de
         |            | la aplicación: instalación, preparación de datos,
         |            | generación y exportación de croquis, actualizaciones
         |            | y solución de problemas.
==============================================================================
-->
# Manual de uso — Generador de Croquis

> Corresponde a la versión **1.9.0** de la aplicación.

## Contenido

1. [¿Qué hace el programa?](#1-qué-hace-el-programa)
2. [Instalación](#2-instalación)
3. [Preparar los datos](#3-preparar-los-datos)
4. [Generar croquis paso a paso](#4-generar-croquis-paso-a-paso)
5. [Cómo leer un croquis](#5-cómo-leer-un-croquis)
6. [Guardar y exportar](#6-guardar-y-exportar)
7. [Croquis en lote (pestaña Masivo)](#7-croquis-en-lote-pestaña-masivo)
8. [Actualizar el programa](#8-actualizar-el-programa)
9. [Solución de problemas](#9-solución-de-problemas)

---

## 1. ¿Qué hace el programa?

El Generador de Croquis lee una capa de **polígonos** (construcciones, predios, edificaciones)
y produce una lámina con un **croquis técnico por construcción**. Cada croquis muestra:

- La planta de la construcción, con cada parte (unidad) en un color distinto.
- La **medida de cada lado** en metros, entre los **vértices principales**, con la cota del
  mismo color que su unidad y sin que las etiquetas se monten unas sobre otras.
- Los **huecos interiores** (patios, vacíos) con línea punteada.
- Una etiqueta con el **identificador** y el **número de pisos**, fuera de la construcción y
  unida a ella con una línea guía.
- Las **convenciones** de cada piso, con su área y, si se elige el campo de uso, el **uso** de
  sus unidades.
- El **área total** y el **perímetro total** al pie del croquis.

![Ejemplo de croquis](img/ejemplo_croquis.png)

## 2. Instalación

No hace falta instalar Python ni ninguna librería. Descargue el archivo de su sistema desde la
página de **Releases** del repositorio:
<https://github.com/sparveriusdev/GeneradorCroquis/releases>

### Windows 10/11

1. Descargue `GeneradorCroquis-X.Y.Z-windows-x64.exe`.
2. Haga doble clic. Si aparece **"Windows protegió su PC"** (SmartScreen), pulse
   **Más información → Ejecutar de todas formas**. El aviso sale porque el ejecutable no tiene
   firma digital comercial.
3. Opcional: mueva el `.exe` a una carpeta fija (por ejemplo `C:\Programas\GeneradorCroquis`) y
   cree un acceso directo en el escritorio.

> La primera vez tarda unos segundos más en abrir: el ejecutable se descomprime en una
> carpeta temporal.

### macOS (Apple Silicon: M1, M2, M3…)

1. Descargue `GeneradorCroquis-X.Y.Z-macos-arm64.zip` y descomprímalo.
2. Arrastre `GeneradorCroquis.app` a **Aplicaciones**.
3. La primera vez: **clic derecho → Abrir → Abrir**. Si macOS no lo permite, vaya a
   **Ajustes del Sistema → Privacidad y seguridad** y pulse **Abrir igualmente**.

### Linux (x64)

```bash
tar xzf GeneradorCroquis-X.Y.Z-linux-x64.tar.gz
./GeneradorCroquis
```

### Verificar la descarga (opcional)

Cada release incluye `SHA256SUMS.txt` con la huella de cada archivo:

- Windows (PowerShell): `Get-FileHash .\GeneradorCroquis-X.Y.Z-windows-x64.exe`
- macOS / Linux: `shasum -a 256 GeneradorCroquis-X.Y.Z-*`

El valor debe coincidir con el que aparece en `SHA256SUMS.txt`.

## 3. Preparar los datos

### Formatos aceptados

| Formato | Cómo abrirlo | Notas |
|---|---|---|
| Shapefile (`.shp`) | **Abrir archivo…** | Deben estar en la misma carpeta, como mínimo, `.shp`, `.shx` y `.dbf`; conviene incluir también `.prj`. |
| GeoPackage (`.gpkg`) | **Abrir archivo…** | Si tiene varias capas, el programa pregunta cuál usar. Solo se ofrecen las capas con geometría. Los dominios del archivo se leen como los de una GDB. |
| Archivo `.zip` | **Abrir archivo…** | Puede contener shapefiles, GeoPackages y/o carpetas `.gdb`, en cualquier subcarpeta. Si hay varios, el programa pregunta cuál usar. |
| File Geodatabase (`.gdb`) | **Abrir carpeta GDB…** | Seleccione la **carpeta** `.gdb`. Si tiene varias capas, el programa pregunta cuál usar. |

### Requisitos de la capa

- **Geometría de polígonos** (Polygon o MultiPolygon). Puntos y líneas se ignoran; si la capa no
  tiene polígonos, el programa lo avisa.
- **Sistema de coordenadas (CRS)**:
  - Si la capa está en un sistema **proyectado en metros** (por ejemplo MAGNA-SIRGAS /
    Origen Nacional, EPSG:9377), las medidas se usan tal cual.
  - Si está en **coordenadas geográficas** (grados, por ejemplo WGS84 / EPSG:4326), el programa
    la **reproyecta automáticamente a EPSG:9377** para obtener metros, y lo indica con un aviso
    en *Resumen de la capa*.
  - Si la capa **no tiene CRS** (falta el `.prj`), las medidas salen en las unidades originales
    del archivo y se muestra un aviso.

### Campos recomendados

| Campo | Para qué sirve | Nombres que se detectan solos |
|---|---|---|
| **Identificador** | Agrupa los polígonos que forman una misma construcción. | `id`, `cod`, `codigo`, `code`, `id_construccion`, `predio`, `lote`, `ficha`, `npn`, `matricula`, `objectid`… |
| **Pisos** | Número de pisos que se muestra en el croquis. | `pisos`, `piso`, `niveles`, `floors`, `num_pisos`, `nro_pisos`, `plantas`… |
| **Uso** | Uso de cada unidad, que se muestra en las convenciones. | `uso`, `uso_construccion`, `uso_unidad`, `destino`, `destinacion`, `use`… |
| **Número predial (NPN)** | Detecta las informalidades y las unidades prediales. | `CODIGO_UNIDAD_CONSTRUCCION`, `CODIGO_CONSTRUCCION`, `TERRENO_CODIGO`, `npn`… o cualquier campo con códigos de 30 caracteres |

Los nombres se reconocen sin distinguir mayúsculas y también como parte de un nombre más largo
(por ejemplo `COD_CONST` o `NUM_PISOS`). Si no se detectan, se eligen a mano en la lista.

> **Varias partes, una construcción:** si una construcción está dibujada en varios polígonos
> (por ejemplo, cuerpo principal y anexo), todos deben tener el **mismo valor** en el campo
> identificador. Si los pisos difieren entre partes, se muestra el valor **más alto**.

## 4. Generar croquis paso a paso

La ventana tiene cuatro pestañas: **Generador**, **Masivo** (croquis en lote), **Ayuda** (este manual) y **Acerca de**. En la
pestaña **Generador** el trabajo se hace en tres pasos, de arriba abajo, y la **barra de estado**
inferior indica siempre qué hacer a continuación.

![Pestaña Generador](img/pestana_generador.png)

1. **Datos de entrada.** Pulse **Abrir archivo…** (`.zip` / `.shp` / `.gpkg`) o **Abrir carpeta GDB…**
   (carpeta `.gdb`). Si el archivo tiene varias capas o conjuntos de datos, elija uno en la
   lista (doble clic o **Enter** para aceptar, **Escape** para cancelar).
2. **Campos de la capa.** El programa propone los campos y lo indica con la marca verde
   **Detectado automáticamente**. Cámbielos si no son los correctos:
   - *Identificador de la construcción*: los polígonos con el mismo valor se dibujan juntos.
     Con `(ninguno)` se dibuja un croquis por cada polígono.
   - *Pisos*: opcional; con `(ninguno)` los croquis no muestran pisos. Debajo, **El campo
     indica** dice qué significa ese campo. Se elige solo por el nombre, y puede cambiarse:

     | Opción | Ejemplo de campo | Resultado |
     |---|---|---|
     | **Piso de la unidad** | `PLANTA_UBICACION`, `nivel`, `piso` | Cada unidad con el color de su piso (piso 1 azul, piso 2 verde…), leyenda de convenciones **aunque el croquis tenga una sola unidad** y título «Piso 2» o «Pisos 1, 2». |
     | **Total de pisos** | `NUMERO_PISOS`, `pisos`, `niveles` | El total se muestra en el título («3 pisos»); los colores siguen el orden de las unidades. |

     Con **Piso de la unidad**, los valores **90 a 99 son sótanos**: 99 es «Sótano 1», 98 es
     «Sótano 2», y así hasta el 90. Van por debajo del piso 1. Con **Total de pisos** no se
     aplica esta regla.

     En capas LADM-COL de unidades de construcción, el programa propone `PLANTA_UBICACION`
     con **Piso de la unidad** (no `ALTURA`, que es la altura en metros). Para ver juntas todas las unidades de una construcción, agrupe por un código
     que compartan (p. ej. `CODIGO_UNIDAD_CONSTRUCCION`); si agrupa por `IDENTIFICADOR`, cada
     unidad sale en su propio croquis, con su piso y su leyenda.
   - *Uso*: opcional; con `(ninguno)` las convenciones no muestran usos. Si se elige, cada
     entrada de las convenciones muestra debajo del piso y su área el uso de sus unidades
     (si un piso tiene unidades con usos distintos, se listan todos). La leyenda aparece
     aunque el croquis tenga una sola unidad.

     En una **File Geodatabase** o un **GeoPackage** (también dentro de un `.zip`), el campo suele guardar un
     **código** con un **dominio** que lo describe. El programa lee ese dominio y muestra la
     descripción: en LADM-COL, `USO = 11` aparece como «(Residencial) Vivienda hasta 3
     pisos». Los usos largos se parten en varias líneas.

     Si la capa **no trae el dominio** (una GDB exportada «con valores», o un Shapefile) y
     el campo tiene códigos numéricos, el programa lo avisa al abrirla, o al elegir ese
     campo, y ofrece aplicar uno:

     ![Diálogo del dominio del uso](img/dialogo_dominio_uso.png)

     - **Dominio de usos LADM-COL incluido**: el catálogo de usos que trae el programa
       (105 códigos). La opción indica cuántos códigos de la capa reconoce.
     - **Cargar el dominio desde un archivo CSV…**: un archivo de dos columnas, código y
       descripción, separadas por coma o punto y coma (la primera fila puede ser el
       encabezado, por ejemplo `Code,Description`).
     - **No aplicar**: los croquis muestran los códigos tal como están.

     El dominio elegido aparece en el *Resumen de la capa* (por ejemplo, «usos LADM-COL
     incluido (6 de 6 códigos)») y se usa también en la pestaña *Masivo*. Un código que el
     dominio no tiene se muestra tal cual. Si el campo ya tiene texto («Residencial»), no
     se pregunta nada.
   - *Informalidades*: si el número predial (NPN) de algún polígono tiene un **2 en la
     posición 22** (condición de propiedad), es un **predio informal**, normalmente
     construido sobre un predio formal. El programa lo detecta al abrir la capa, lo indica en
     el *Resumen de la capa* (por ejemplo, «2 polígonos (predio P001)») y activa la casilla
     **Generar croquis adicional de informalidades**, marcada por defecto:

     ![Opción de informalidades](img/opcion_informalidades.png)

     - **Marcada:** cada informalidad tiene su propio croquis en la misma lámina, después de
       los formales, con el título **INFORMALIDAD P001** (el número que el NPN tiene en el
       lugar del terreno), sus cotas y convenciones. Las construcciones formales a menos de
       **5 m** (o, si no hay ninguna tan cerca, la más cercana) se dibujan en **gris y sin
       cotas**, para ubicar la informalidad.
     - **Desmarcada:** solo se dibujan los croquis formales.

     En ambos casos los croquis formales **nunca incluyen** las informalidades, aunque
     compartan identificador (en LADM-COL ambas suelen tener `IDENTIFICADOR = 1`). Si la
     capa no tiene informalidades, la casilla queda desactivada.

     ![Ejemplo con informalidad](img/ejemplo_informalidad.png)
   - *Propiedad horizontal*: en un edificio con reglamento de propiedad horizontal (RPH), o en
     un condominio, cada apartamento, local o casa es una **unidad predial**. El programa las
     detecta por el NPN y marca la casilla **Un croquis por unidad predial**:

     ![Opción de propiedad horizontal](img/opcion_propiedad_horizontal.png)

     | Posiciones del NPN | Significado |
     |---|---|
     | 22 | `9` = propiedad horizontal; `8` = condominio |
     | 23 y 24 | Torre o edificio |
     | 25 y 26 | Piso (99 = sótano 1, 98 = sótano 2…) |
     | 27 a 30 | Número de la unidad predial (`0000` = zona común) |

     - **Marcada:** cada unidad tiene su croquis, con el título **UNIDAD PREDIAL 0001**, su
       predio, torre y piso, y sus cotas. Si una unidad está dibujada en varios polígonos con
       el mismo NPN (un dúplex, un garaje), van juntos. En **gris y sin cotas** se dibuja el
       **resto de su piso** en la misma torre, con las zonas comunes si la capa las tiene; en
       un condominio, las **unidades vecinas** (a menos de 5 m o, si no hay, la más cercana).
       Si la unidad está sola en su piso, no hay nada en gris.
     - **Desmarcada:** los polígonos se agrupan por el identificador, como cualquier
       construcción.

     Los polígonos que no son de propiedad horizontal se dibujan como siempre. Las zonas
     comunes no tienen croquis propio.

     **Campo de la unidad**: se propone el campo con el NPN. Si su capa trae el número de la
     unidad en otro campo (por ejemplo, `APTO` con `301`), elíjalo en la lista: cada valor
     distinto es una unidad y los polígonos sin valor se toman como zonas comunes.

     El piso sale del campo *Pisos* si indica el **piso de la unidad**; si no, del NPN.

     ![Ejemplo de unidad predial](img/ejemplo_unidad_predial.png)
   - *Acotado*: con **Acotar solo vértices principales** activado (recomendado), los vértices
     de ajuste que se apartan menos que la **tolerancia** (0,15 m por defecto) de la recta
     entre esquinas no se acotan: el lado se mide de esquina a esquina, sumando sus tramos.
     Suba la tolerancia si aún aparecen cotas de tramos muy cortos; bájela o desactive la
     casilla para acotar vértice a vértice. Acepta coma o punto decimal (`0,15` o `0.15`).
     Vea [Vértices principales y tolerancia](#vértices-principales-y-tolerancia).

   La tarjeta **Resumen de la capa** muestra el archivo, el número de polígonos y de
   construcciones, el sistema de coordenadas y las columnas, junto con los avisos (por ejemplo,
   si la capa se reproyectó o no tiene sistema de coordenadas).
3. **Generar y exportar.** Pulse **Generar croquis**. Se abre una ventana con la lámina
   completa.
   - Si hay más de **30 construcciones**, el programa pide confirmación porque la imagen puede
     tardar y consumir mucha memoria. Para muchas construcciones use la pestaña
     [Masivo](#7-croquis-en-lote-pestaña-masivo): una imagen por construcción.
4. **Explorar la vista previa** con la barra inferior de esa ventana:
   - 🔍 **Zoom**: dibuje un rectángulo sobre la zona a ampliar.
   - ✥ **Mover**: arrastre para desplazarse.
   - 🏠 **Inicio**: vuelve a la vista completa.
   - 🏷️ **Mover la etiqueta naranja**: con **Zoom** y **Mover** desactivados, arrástrela con
     el ratón a donde se lea mejor. La línea guía la sigue y sigue apuntando a su
     construcción. **Exportar imagen…** guarda la etiqueta en la nueva posición; si vuelve a
     pulsar **Generar croquis**, las etiquetas regresan a su posición automática.

También puede abrir un archivo directamente desde la terminal:
`GeneradorCroquis ruta/al/archivo.zip`.

### Vértices principales y tolerancia

En catastro, un polígono suele tener más vértices que esquinas: al ajustar la construcción o
el terreno a la cartografía aparecen **vértices de ajuste** casi alineados con el lado. Si se
acotan todos, el croquis se llena de medidas cortas que no corresponden a lados reales.

Con **Acotar solo vértices principales** activado, el programa conserva solo las **esquinas
reales** (puntos grandes) y une los tramos intermedios en un único lado, cuya medida es la
**suma de sus tramos**. Los vértices de ajuste se siguen dibujando como puntos pequeños: la
geometría, el área y el perímetro **no cambian**, solo qué lados se acotan.

![Comparación de tolerancias](img/tolerancia_comparacion.png)

**¿Qué es la tolerancia?** Es la distancia máxima, en metros, que un vértice puede apartarse de
la recta entre las esquinas vecinas para considerarse de ajuste. Si se aparta más, es una
esquina real y se acota.

**Valores orientativos**

| Tolerancia | Cuándo usarla |
|---|---|
| **0,05 m** | Levantamientos precisos (estación total, GNSS) en los que casi todos los vértices son esquinas reales. |
| **0,15 m** *(por defecto)* | Catastro general: elimina los vértices de ajuste habituales y conserva quiebres desde unos 20 cm. |
| **0,30 – 0,50 m** | Digitalizaciones irregulares (sobre ortofoto o planos escaneados) con bordes ondulados. |

**Cómo ajustarla**

1. Empiece con **0,15 m** y pulse **Generar croquis**.
2. Si todavía aparecen cotas de **tramos muy cortos** que no son esquinas, súbala de
   **0,05 en 0,05 m** y genere de nuevo.
3. Si **desapareció un lado real corto** (un entrante, un retroceso de fachada), bájela por
   debajo de la longitud de ese lado.
4. Para acotar **vértice a vértice**, como en versiones anteriores, desactive la casilla.

> [!WARNING]
> Una tolerancia demasiado alta **absorbe esquinas reales**. En el ejemplo, con 1,00 m el
> quiebre de 0,60 m desaparece y el lado superior pasa a medir 12,60 m (8,00 + 0,60 + 4,00).
> Regla práctica: la tolerancia debe ser **menor que el lado real más corto** que quiera
> conservar.

### La pestaña Ayuda

Muestra este mismo manual con formato. Al abrirla, el programa descarga de GitHub la versión
más reciente (marca verde **Versión más reciente (GitHub)**); si no hay internet, muestra la
copia incluida en el programa (**Copia incluida · sin conexión**). Los enlaces del índice
llevan a cada sección; **Recargar** vuelve a consultar y **Abrir en GitHub** lo abre en el
navegador.

![Pestaña Ayuda](img/pestana_ayuda.png)

## 5. Cómo leer un croquis

| Elemento | Significado |
|---|---|
| Título **INFORMALIDAD P001** (naranja) | Croquis adicional de una informalidad: el número es el de su predio en el NPN. |
| Título **UNIDAD PREDIAL 0001** | Croquis de una unidad de propiedad horizontal o condominio: las 4 últimas posiciones de su NPN. Debajo, su predio, torre y piso. |
| Zona gris sin cotas | Solo es una referencia. Las convenciones dicen qué es: «Formal de referencia» (en una informalidad), «Resto del piso» o «Unidades vecinas» (en una unidad predial). |
| Título `Construcción: X  \|  3 pisos  \|  M partes` | Identificador, pisos («3 pisos» si el campo es el total; «Piso 2» o «Pisos 1, 2» si es el piso de cada unidad) y número de polígonos que la forman. |
| Etiqueta naranja con línea guía | Identificador y pisos. Se coloca **fuera** de la construcción, en un hueco libre de cotas, y la línea termina en un punto (•) dentro de la construcción. Si no hay espacio afuera, queda adentro. Los códigos largos se parten en varias líneas; el código completo está en el título. Puede moverla en la vista previa. |
| Cotas (`10.00 m`) | Longitud de cada lado del contorno exterior entre vértices principales, en metros, con dos decimales. Si el lado tiene vértices de ajuste, es la **suma de sus tramos**. |
| Color de la cota | El mismo de la unidad a la que pertenece el lado. Cada piso tiene siempre el mismo color: piso 1 azul, piso 2 verde, piso 3 rojo, piso 4 morado… |
| Cota de un lado común | Si varias unidades comparten un lado con la misma medida, se acota una sola vez, con el color del **piso más alto** que tiene ese lado (el mismo color de la zona que se ve junto a la cota). |
| Línea fina hacia una cota | La cota se apartó de su lado para no tocar otra etiqueta; la línea la une con su lado. |
| Línea punteada | Hueco interior (patio o vacío). Sus lados no se acotan. |
| Puntos grandes | Vértices principales (esquinas reales). |
| Puntos pequeños | Vértices de ajuste: forman parte del polígono, pero no se acotan. |
| Recuadro «Convenciones» | Color y estilo de línea de cada piso, con su área y, debajo, el **uso** de sus unidades si se eligió el campo de uso. Aparece cuando la construcción tiene 2 o más unidades, siempre si el campo de pisos indica el **piso de la unidad** y siempre que haya un uso. |
| Color de relleno de cada zona | Vista desde arriba: cada zona se pinta con el color (en tono claro) del **piso más alto** que la cubre. Así se ve de un vistazo qué parte tiene 2, 3 o 4 pisos. |
| Línea continua gruesa | Contorno del piso más bajo (o de una unidad que no está encima de otra). |
| Línea punteada | Contorno de una unidad que está **encima** de otra de un piso inferior. Deja ver los límites de cada piso aunque su zona quede cubierta por un piso más alto. |
| Pie del croquis | Área total (m²) y perímetro total (m), sumando todas las partes. |
| Ejes | Coordenadas completas del sistema de referencia de la capa, en metros (útiles para ubicar la construcción). Solo se muestran los decimales necesarios: normalmente ninguno. |

> En construcciones con varias partes (por ejemplo, unidades superpuestas de distintos pisos),
> el **área** y el **perímetro** son la suma de los de cada parte; el área de cada piso aparece
> en las convenciones.

## 6. Guardar y exportar

1. Después de generar, pulse **Exportar imagen…**.
2. Elija el nombre y el formato:

| Formato | Recomendado para |
|---|---|
| **PNG** | Uso general, documentos e informes (300 dpi). |
| **JPEG** | Archivos más livianos para correo. |
| **PDF** | Impresión y anexos técnicos; el texto se mantiene nítido a cualquier zoom. |
| **SVG** | Edición posterior en Inkscape, Illustrator o CAD. |

La imagen se exporta **siempre con su tamaño original**, aunque haya cambiado el tamaño de la
ventana de vista previa.

## 7. Croquis en lote (pestaña Masivo)

Para un sector o un municipio completo, la pestaña **Masivo** genera **una imagen por
construcción** en una carpeta, con un nombre de archivo tomado de los datos (por ejemplo,
`CODIGO_CONSTRUCCION_ETIQUETA.jpg`).

![Pestaña Masivo](img/pestana_masivo.png)

1. En la pestaña **Generador**, abra el archivo y elija la **capa de unidades** (por ejemplo,
   `u_lc_unidadconstruccion`) y sus opciones: identificador, pisos, uso, informalidades y
   acotado. El lote usa exactamente esas opciones; no hace falta pulsar *Generar croquis*.
2. Abra la pestaña **Masivo** y elija qué va en cada imagen:
   - **Construcción de otra capa del archivo** (GDB o GeoPackage, también dentro de un `.zip`): cada
     polígono de esa capa (por ejemplo, `u_lc_construccion`) es una imagen, con las unidades
     que caen dentro de él. El programa propone la capa de construcciones.
   - **Valor de un campo de la capa de unidades** (por ejemplo, en un Shapefile): los
     polígonos con el mismo valor van en la misma imagen, que se nombra con ese valor.
   - **Unidad predial (propiedad horizontal)**: una imagen por unidad, nombrada con su NPN. Usa
     el **Campo de la unidad** de *Generador*, aunque su casilla no esté marcada. Se propone
     cuando toda la capa es de propiedad horizontal o condominio; los polígonos que no lo son
     quedan sin dibujar en este modo. Para dibujarlo todo, use uno de los otros modos.
3. **Nombre de los archivos**: uno o dos campos de la capa de construcciones, unidos con guion
   bajo. Se proponen `CODIGO_CONSTRUCCION` y `ETIQUETA`; debajo se ve un ejemplo. Si dos
   construcciones dan el mismo nombre, la segunda se guarda como `…_2`.
4. **Salida**: elija la carpeta y el formato (**JPG**, el más liviano; **PNG**; o **PDF**).
   Las imágenes con el mismo nombre se **sobrescriben**; si la carpeta ya tiene imágenes, el
   programa lo avisa antes de empezar.
5. Pulse **Generar lote**. La barra muestra el avance («Generando imágenes… 12 de 144») y la
   ventana sigue respondiendo. **Cancelar** detiene el lote al terminar la imagen en curso.

Cada imagen es una lámina como la de *Generador*: si una construcción tiene unidades con
distinto identificador, sus croquis van uno al lado del otro. Con **Generar croquis adicional
de informalidades** marcado, las informalidades salen con su título **INFORMALIDAD Pxxx** y la
construcción formal cercana en gris (de toda la capa, no solo de esa construcción); si está
desmarcado, una construcción que solo tiene informalidades no genera imagen.

Al terminar, en la carpeta queda **`resumen_croquis.csv`** (se abre con Excel), con una fila
por imagen (tipo formal, informal, mixta o unidad predial, número de croquis y de polígonos) y otra por cada
cosa que **no** se dibujó:

| Tipo | Significa |
|---|---|
| `omitido` | La construcción no tiene unidades dentro, o solo tiene informalidades y no se pidió su croquis. |
| `suelta` | Un polígono que no cae en ninguna construcción (revíselo en la GDB), que no tiene valor en el campo elegido o, en el modo **Unidad predial**, que no es una unidad. |
| `error` | No se pudo dibujar esa construcción; el lote sigue con las demás. |

## 8. Actualizar el programa

![Pestaña Acerca de](img/pestana_acerca_de.png)

1. Abra la pestaña **Acerca de**. Ahí se ve la **versión instalada**, los créditos, la licencia
   y los enlaces al repositorio y a este manual.
2. Pulse **Buscar actualizaciones**. El programa consulta GitHub (necesita internet; es la
   única función que se conecta a la red).
3. Si hay una versión nueva, el botón cambia a **Descargar vX.Y.Z**. Púlselo y elija la carpeta
   donde guardarla; la barra muestra el avance.
4. Al terminar, **cierre el programa** y abra el archivo descargado. En Windows puede borrar el
   `.exe` anterior.

**Ver todas las versiones** abre en el navegador la página del release con las novedades de
cada versión.

## 9. Solución de problemas

| Problema | Causa probable | Solución |
|---|---|---|
| *"Shapefile incompleto: … (falta .dbf)"* | Faltan archivos compañeros del `.shp`. | Copie juntos `.shp`, `.shx`, `.dbf` y `.prj`, o comprímalos en un `.zip`. |
| *"No se encontró ningún .shp, .gdb ni .gpkg válido dentro del .zip"* | El `.zip` no tiene datos espaciales o están incompletos. | Revise el contenido del `.zip`. |
| *"La capa no contiene polígonos"* | Se eligió una capa de puntos o líneas. | Elija la capa de construcciones / polígonos. |
| *"No se pudo leer el GDB"* | Se seleccionó una carpeta que no es `.gdb` o la geodatabase está dañada. | Con **Abrir carpeta GDB…**, seleccione la carpeta que termina en `.gdb`. |
| Las medidas no parecen metros | La capa no tiene CRS (falta `.prj`). | Asigne el sistema de coordenadas en QGIS/ArcGIS y vuelva a exportar. |
| Las convenciones muestran números (`11`, `93`) en lugar del uso | La capa se exportó sin dominios. | Al abrirla, elija **Dominio de usos LADM-COL incluido** o cargue su CSV de dominio. |
| En *Masivo* no aparece la opción «Construcción de otra capa» | El archivo es un Shapefile, o la GDB o el GeoPackage tiene una sola capa. | Use **Valor de un campo**, o abra una GDB o un GeoPackage con la capa de construcciones. |
| *"… no tiene capas con geometría"* | El GeoPackage solo tiene tablas de atributos. | Abra el GeoPackage que tiene las construcciones. |
| La casilla **Un croquis por unidad predial** está desactivada | El NPN no tiene un `9` u `8` en la posición 22, o sus 4 últimas posiciones son `0000`. | Elija en **Campo de la unidad** el campo con el número de la unidad, o corrija el NPN en la capa. |
| El lote avisa de polígonos «fuera de toda construcción» | Hay unidades sin una construcción que las contenga. | Vea las filas `suelta` de `resumen_croquis.csv` y corrija la GDB. |
| Hay un croquis por polígono en lugar de por construcción | El campo identificador está en `(ninguno)` o no es el correcto. | Elija el campo que identifica cada construcción. |
| *"No se pudo conectar con GitHub"* | Sin internet, proxy o firewall. | Revise la conexión o descargue manualmente desde la página de Releases. |
| *"GitHub limitó temporalmente las consultas"* | Demasiadas consultas desde la misma red en una hora. | Intente de nuevo más tarde. |
| Windows / macOS bloquea el programa al abrirlo | El ejecutable no está firmado. | Vea [Instalación](#2-instalación). |

### Archivo de registro

Los errores se guardan con detalle técnico en:

- **Windows:** `C:\Users\<usuario>\.generador_croquis\croquis.log`
- **macOS / Linux:** `~/.generador_croquis/croquis.log`

Al reportar un problema, adjunte ese archivo y, si es posible, un `.zip` con datos de ejemplo
en un *issue* del repositorio:
<https://github.com/sparveriusdev/GeneradorCroquis/issues>
