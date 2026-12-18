# ==============================================================================
# Archivo  : src/generador_croquis/view/pestana_masivo.py
# Proyecto : Generador de Croquis
# ------------------------------------------------------------------------------
# CHANGELOG (versión interna del documento)
#   v1.1.0 | 2026-12-17 | Modo «Unidad predial» (propiedad horizontal). Solo se
#          |            | ven los controles del modo elegido. La capa de
#          |            | agrupación también puede venir de un GeoPackage.
#   v1.0.0 | 2026-12-04 | Creación. Pestaña «Masivo»: una imagen por
#          |            | construcción (otra capa del archivo) o por valor de
#          |            | un campo, nombre con uno o dos campos, carpeta,
#          |            | formato (JPG, PNG, PDF), progreso y cancelación.
# ==============================================================================
"""Pestaña «Masivo»: genera un lote de imágenes, una por construcción."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Sequence
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING

from generador_croquis.config import ARCHIVO_RESUMEN_LOTE, FORMATOS_LOTE, OPCION_NINGUNO
from generador_croquis.controller.masivo import POR_CAMPO, POR_CAPA, POR_UNIDAD, SIN_CAPA
from generador_croquis.view.componentes import CampoSeleccion, PaginaDesplazable, Tarjeta
from generador_croquis.view.estilos import TemaMaterial

if TYPE_CHECKING:
    from generador_croquis.controller.masivo import ControladorMasivo

AYUDA_UNIDADES = "Nombrada con su NPN. El campo se elige en «Generador»."


class PestanaMasivo(PaginaDesplazable):
    """Implementación Tkinter de :class:`~generador_croquis.controller.VistaMasivo`."""

    def __init__(self, parent: tk.Misc, tema: TemaMaterial):
        super().__init__(parent, tema.c.surface)
        self._tema = tema
        self._controlador: ControladorMasivo | None = None
        self._lista = False
        self._ocupado = False
        self.info_capa = tk.StringVar(value=SIN_CAPA)
        self.modo = tk.StringVar(value=POR_CAPA)
        self.capa_agrupacion = tk.StringVar()
        self.campo_agrupacion = tk.StringVar()
        self.info_unidades = tk.StringVar(value=AYUDA_UNIDADES)
        self.campo_nombre1 = tk.StringVar()
        self.campo_nombre2 = tk.StringVar()
        self.ejemplo = tk.StringVar()
        self._nombre_ejemplo = ""
        self.carpeta = tk.StringVar()
        self.formato = tk.StringVar(value=next(iter(FORMATOS_LOTE)))
        self.estado = tk.StringVar(value="")
        self._construir()
        self._actualizar_controles()

    def conectar(self, controlador: ControladorMasivo) -> None:
        self._controlador = controlador

    # ── construcción ─────────────────────────────────────────────────────────

    def _construir(self) -> None:
        pagina = ttk.Frame(self.contenido, padding=(24, 14, 24, 12))
        pagina.pack(fill=tk.BOTH, expand=True)
        pagina.columnconfigure(0, weight=1, uniform="col")
        pagina.columnconfigure(1, weight=1, uniform="col")

        # 1. Capa y campos (vienen de «Generador»)
        origen = Tarjeta(pagina, "1  Capa y campos")
        origen.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ttk.Label(
            origen.cuerpo, textvariable=self.info_capa, style="Key.TLabel", wraplength=900
        ).pack(anchor="w")
        ttk.Label(
            origen.cuerpo,
            text="Se usan las opciones de «Generador»: identificador, pisos, uso, "
            "informalidades y acotado. Cada imagen es una lámina como la de «Generador».",
            style="Helper.TLabel",
            wraplength=900,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        # 2. Agrupación
        agrupacion = Tarjeta(pagina, "2  Una imagen por…")
        agrupacion.grid(row=1, column=0, sticky="nsew", padx=(0, 16))
        cuerpo = agrupacion.cuerpo
        cuerpo.columnconfigure(0, weight=1)
        self.radio_capa = ttk.Radiobutton(
            cuerpo,
            text="Construcción de otra capa del archivo",
            value=POR_CAPA,
            variable=self.modo,
            style="Card.TRadiobutton",
            command=self._al_cambiar_modo,
        )
        self.radio_capa.grid(row=0, column=0, sticky="w")
        self.selector_capa = CampoSeleccion(
            cuerpo,
            "Capa de construcciones",
            "Cada polígono de esta capa es una imagen, con las unidades que caen dentro. "
            "Solo en GDB o GeoPackage (también dentro de un .zip).",
            self.capa_agrupacion,
            ancho_ayuda=380,
        )
        self.selector_capa.grid(row=1, column=0, sticky="ew", padx=(26, 0), pady=(6, 0))
        self.selector_capa.combo.bind("<<ComboboxSelected>>", self._al_cambiar_capa)
        self.radio_campo = ttk.Radiobutton(
            cuerpo,
            text="Valor de un campo de la capa de unidades",
            value=POR_CAMPO,
            variable=self.modo,
            style="Card.TRadiobutton",
            command=self._al_cambiar_modo,
        )
        self.radio_campo.grid(row=2, column=0, sticky="w", pady=(12, 0))
        self.selector_campo = CampoSeleccion(
            cuerpo,
            "Campo",
            "Una imagen por cada valor, nombrada con ese valor.",
            self.campo_agrupacion,
            ancho_ayuda=380,
        )
        self.selector_campo.grid(row=3, column=0, sticky="ew", padx=(26, 0), pady=(6, 0))
        self.selector_campo.combo.bind("<<ComboboxSelected>>", self._al_cambiar_nombre)

        self.radio_unidad = ttk.Radiobutton(
            cuerpo,
            text="Unidad predial (propiedad horizontal)",
            value=POR_UNIDAD,
            variable=self.modo,
            style="Card.TRadiobutton",
            command=self._al_cambiar_modo,
        )
        self.radio_unidad.grid(row=4, column=0, sticky="w", pady=(12, 0))
        self.ayuda_unidades = ttk.Label(
            cuerpo,
            textvariable=self.info_unidades,
            style="Helper.TLabel",
            wraplength=380,
            justify="left",
        )
        self.ayuda_unidades.grid(row=5, column=0, sticky="w", padx=(26, 0), pady=(2, 0))

        # 3. Nombre de los archivos
        nombre = Tarjeta(
            pagina,
            "3  Nombre de los archivos",
            "Campos de la capa de construcciones, unidos con guion bajo.",
        )
        nombre.grid(row=1, column=1, sticky="nsew")
        nombre.cuerpo.columnconfigure(0, weight=1)
        self.selector_nombre1 = CampoSeleccion(
            nombre.cuerpo,
            "Primer campo",
            "P. ej. CODIGO_CONSTRUCCION.",
            self.campo_nombre1,
            ancho_ayuda=380,
        )
        self.selector_nombre1.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.selector_nombre2 = CampoSeleccion(
            nombre.cuerpo,
            "Segundo campo",
            "Opcional; p. ej. ETIQUETA.",
            self.campo_nombre2,
            ancho_ayuda=380,
        )
        self.selector_nombre2.grid(row=1, column=0, sticky="ew")
        for selector in (self.selector_nombre1, self.selector_nombre2):
            selector.combo.bind("<<ComboboxSelected>>", self._al_cambiar_nombre)
        ttk.Label(
            nombre.cuerpo,
            textvariable=self.ejemplo,
            style="CardBody.TLabel",
            wraplength=380,
            justify="left",
        ).grid(row=2, column=0, sticky="w", pady=(12, 0))

        # 4. Salida y generación
        salida = Tarjeta(pagina, "4  Salida")
        salida.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        cuerpo = salida.cuerpo
        cuerpo.columnconfigure(0, weight=1)
        self.entrada_carpeta = ttk.Entry(cuerpo, textvariable=self.carpeta, state="readonly")
        self.entrada_carpeta.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        ttk.Button(
            cuerpo,
            text="Elegir carpeta…",
            style="OutlinedCard.TButton",
            command=self._elegir_carpeta,
        ).grid(row=0, column=1, padx=(0, 16))
        ttk.Label(cuerpo, text="Formato", style="CardBody.TLabel").grid(
            row=0, column=2, padx=(0, 8)
        )
        self.combo_formato = ttk.Combobox(
            cuerpo,
            textvariable=self.formato,
            values=list(FORMATOS_LOTE),
            state="readonly",
            width=6,
        )
        self.combo_formato.grid(row=0, column=3)
        self.combo_formato.bind("<<ComboboxSelected>>", lambda _e: self._pintar_ejemplo())
        ttk.Label(
            cuerpo,
            text=f"Los archivos con el mismo nombre se sobrescriben. Queda también "
            f"{ARCHIVO_RESUMEN_LOTE} con cada imagen y lo que no se pudo dibujar.",
            style="Helper.TLabel",
            wraplength=900,
            justify="left",
        ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.progreso = ttk.Progressbar(
            cuerpo, mode="determinate", maximum=1.0, style="Material.Horizontal.TProgressbar"
        )
        self.progreso.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        self.progreso.grid_remove()
        acciones = ttk.Frame(cuerpo, style="CardInner.TFrame")
        acciones.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        acciones.columnconfigure(0, weight=1)
        ttk.Label(
            acciones,
            textvariable=self.estado,
            style="CardBody.TLabel",
            wraplength=640,
            justify="left",
        ).grid(row=0, column=0, sticky="w")
        self.btn_cancelar = ttk.Button(
            acciones, text="Cancelar", style="OutlinedCard.TButton", command=self._cancelar
        )
        self.btn_cancelar.grid(row=0, column=1, padx=(0, 10))
        self.btn_generar = ttk.Button(
            acciones, text="Generar lote", style="Filled.TButton", command=self._generar
        )
        self.btn_generar.grid(row=0, column=2)

    def _actualizar_controles(self) -> None:
        """Habilita lo que corresponde según la capa, el modo y si hay un lote en curso."""
        libre = self._lista and not self._ocupado
        por_capa = self.modo.get() == POR_CAPA
        hay_capas = bool(self.selector_capa.combo.cget("values"))

        def estado(widget: tk.Misc, activo: bool) -> None:
            widget.state(["!disabled"] if activo else ["disabled"])

        # Solo los controles del modo elegido: así «Generar lote» queda a la vista.
        for widget, modo in (
            (self.selector_capa, POR_CAPA),
            (self.selector_campo, POR_CAMPO),
            (self.ayuda_unidades, POR_UNIDAD),
        ):
            widget.grid() if self.modo.get() == modo else widget.grid_remove()
        estado(self.radio_capa, libre and hay_capas)
        estado(self.radio_campo, libre)
        estado(self.radio_unidad, libre)
        for combo, activo in (
            (self.selector_capa.combo, por_capa and hay_capas),
            (self.selector_campo.combo, self.modo.get() == POR_CAMPO),
            (self.selector_nombre1.combo, por_capa),
            (self.selector_nombre2.combo, por_capa),
        ):
            combo.configure(state="readonly" if libre and activo else "disabled")
        self.combo_formato.configure(state="readonly" if not self._ocupado else "disabled")
        estado(self.btn_generar, libre)
        estado(self.btn_cancelar, self._ocupado)

    # ── eventos → controlador ────────────────────────────────────────────────

    def al_mostrarse(self) -> None:
        """El campo de la unidad pudo cambiar en «Generador»: se actualiza el ejemplo."""
        if self._lista and self.modo.get() == POR_UNIDAD:
            self._al_cambiar_nombre()

    def _al_cambiar_modo(self) -> None:
        self._actualizar_controles()
        self._al_cambiar_nombre()

    def _al_cambiar_capa(self, _evento: tk.Event | None = None) -> None:
        if self._controlador:
            self._controlador.cambiar_capa_agrupacion(self.capa_agrupacion.get())

    def _al_cambiar_nombre(self, _evento: tk.Event | None = None) -> None:
        if self._controlador:
            self._controlador.cambiar_nombre(
                self.modo.get(),
                self._agrupacion(),
                self.campo_nombre1.get(),
                self.campo_nombre2.get(),
            )

    def _agrupacion(self) -> str:
        return (
            self.capa_agrupacion.get()
            if self.modo.get() == POR_CAPA
            else self.campo_agrupacion.get()
        )

    def _elegir_carpeta(self) -> None:
        carpeta = filedialog.askdirectory(
            parent=self, title="Carpeta de salida de las imágenes", mustexist=False
        )
        if carpeta:
            self.carpeta.set(carpeta)
            self.entrada_carpeta.xview_moveto(1.0)

    def _generar(self) -> None:
        if self._controlador:
            self._controlador.generar(
                self.modo.get(),
                self._agrupacion(),
                self.campo_nombre1.get(),
                self.campo_nombre2.get(),
                self.carpeta.get(),
                self.formato.get(),
            )

    def _cancelar(self) -> None:
        if self._controlador:
            self._controlador.cancelar()

    def _pintar_ejemplo(self) -> None:
        extension = FORMATOS_LOTE.get(self.formato.get(), "")
        nombre = self._nombre_ejemplo
        self.ejemplo.set(f"Ejemplo: {nombre}{extension}" if nombre else "")

    # ── implementación de VistaMasivo ────────────────────────────────────────

    def mostrar_capa(self, texto: str, lista: bool) -> None:
        self.info_capa.set(texto)
        self._lista = lista
        self._actualizar_controles()

    def configurar_agrupacion(
        self, capas: Sequence[str], capa: str | None, campos: Sequence[str], campo: str | None
    ) -> None:
        self.selector_capa.configurar(capas, "Detectada" if capa else "No hay", capa is not None)
        self.selector_campo.configurar(campos, "Detectado" if campo else "Elíjalo", bool(campo))
        self.capa_agrupacion.set(capa or "")
        self.campo_agrupacion.set(campo or "")
        self.modo.set(POR_CAPA if capas else POR_CAMPO)
        self._actualizar_controles()

    def configurar_unidades(self, cantidad: int, sugerir: bool) -> None:
        detectadas = (
            f"{cantidad} detectada{'' if cantidad == 1 else 's'} en la capa. " if cantidad else ""
        )
        self.info_unidades.set(detectadas + AYUDA_UNIDADES)
        if sugerir:
            self.modo.set(POR_UNIDAD)
        self._actualizar_controles()

    def configurar_nombre(
        self, campos: Sequence[str], campo1: str | None, campo2: str | None
    ) -> None:
        self.selector_nombre1.configurar(campos, "Detectado" if campo1 else "Elíjalo", bool(campo1))
        self.selector_nombre2.configurar(
            [OPCION_NINGUNO, *campos], "Detectado" if campo2 else "Opcional", bool(campo2)
        )
        self.campo_nombre1.set(campo1 or "")
        self.campo_nombre2.set(campo2 or OPCION_NINGUNO)
        self._actualizar_controles()

    def mostrar_ejemplo(self, nombre: str) -> None:
        self._nombre_ejemplo = nombre
        self._pintar_ejemplo()

    def mostrar_estado(self, texto: str) -> None:
        self.estado.set(texto)

    def mostrar_progreso(self, fraccion: float | None) -> None:
        if fraccion is None:
            self.progreso.grid_remove()
        else:
            self.progreso.grid()
            self.progreso["value"] = fraccion

    def trabajando(self, activo: bool) -> None:
        self._ocupado = activo
        self.configure(cursor="watch" if activo else "")
        self._actualizar_controles()

    def confirmar(self, titulo: str, mensaje: str) -> bool:
        return messagebox.askyesno(titulo, mensaje, parent=self)

    def mostrar_aviso(self, titulo: str, mensaje: str) -> None:
        messagebox.showwarning(titulo, mensaje, parent=self)

    def mostrar_error(self, titulo: str, mensaje: str) -> None:
        messagebox.showerror(titulo, mensaje, parent=self)

    def mostrar_exito(self, titulo: str, mensaje: str) -> None:
        messagebox.showinfo(titulo, mensaje, parent=self)
