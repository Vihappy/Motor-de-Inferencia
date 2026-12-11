"""
Sistemas Expertos - Interfaz gráfica del motor de inferencia
El usuario digita una frase y la ventana muestra:
  · la tabla de equivalencias (conectores de cada oración),
  · las fórmulas de la base de conocimiento y sus átomos,
  · el árbol semántico dibujado,
  · el resultado: ramas abiertas y cerradas, modelos e inferencia.
Usa la lógica de 'Motor Inferencia.py' (debe estar en la misma carpeta).
"""
import importlib.util
import os
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

# ─── Cargar el motor (su nombre de archivo tiene un espacio) ───
_RUTA_MOTOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Motor Inferencia.py")
_spec = importlib.util.spec_from_file_location("motor_inferencia", _RUTA_MOTOR)
motor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(motor)

# Texto nítido en pantallas con escala (Windows)
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

FUENTE = "Segoe UI"
FUENTE_FORMULA = "Segoe UI Symbol"   # tiene ∧ ∨ Δ ⇒ ↔ ~

COLOR = {
    "fondo": "#f4f6fa", "encabezado": "#1f3b63", "texto": "#1d2433", "tenue": "#5b6578",
    "nodo": "#ffffff", "borde_nodo": "#5577aa",
    "abierta": "#e3f6e8", "borde_abierta": "#2e8b57", "txt_abierta": "#1e6b40",
    "cerrada": "#fde8e8", "borde_cerrada": "#c0392b", "txt_cerrada": "#a1281c",
    "aviso": "#b26a00", "linea": "#8a96ab",
}

EJEMPLO = [
    "si llueve entonces el piso está mojado",
    "Llueve",
    "si el piso está mojado, me resbalo",
    "llueve o hace sol",
]


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistemas Expertos · Motor de inferencia")
        self.geometry("1400x860")
        self.minsize(1000, 640)
        self.configure(bg=COLOR["fondo"])
        try:
            self.state("zoomed")
        except tk.TclError:
            pass

        self.escala = max(1.0, self.winfo_fpixels("1i") / 96)   # pantallas con zoom
        self.oraciones = []      # textos digitados (la base se recalcula con ellos)
        self.registros = []
        self.atomos = motor.Atomos()
        self.raiz = None
        self.tam_arbol = 10     # tamaño de letra del árbol (zoom)

        self._estilos()
        self._construir()
        self.refrescar()
        self.entrada.focus_set()

    # ─────────────────────────── ESTILOS Y DISEÑO ───────────────────────────

    def _estilos(self):
        st = ttk.Style(self)
        if "clam" in st.theme_names():
            st.theme_use("clam")
        st.configure(".", font=(FUENTE, 10), background=COLOR["fondo"])
        st.configure("TLabelframe", background=COLOR["fondo"])
        st.configure("TLabelframe.Label", font=(FUENTE, 10, "bold"),
                     foreground=COLOR["encabezado"], background=COLOR["fondo"])
        st.configure("Treeview", font=(FUENTE_FORMULA, 10),
                     rowheight=int(24 * max(1.0, self.winfo_fpixels("1i") / 96)))
        st.configure("Treeview.Heading", font=(FUENTE, 10, "bold"))
        st.configure("Accion.TButton", font=(FUENTE, 10, "bold"))
        st.configure("Dato.TLabel", font=(FUENTE, 11, "bold"))

    def _construir(self):
        # Encabezado y entrada
        cab = tk.Frame(self, bg=COLOR["encabezado"])
        cab.pack(fill="x")
        tk.Label(cab, text="Motor de inferencia · Conectores lógicos",
                 font=(FUENTE, 15, "bold"), fg="white", bg=COLOR["encabezado"]
                 ).pack(side="left", padx=16, pady=10)
        tk.Label(cab, text="Termina con '?' para preguntar a la base",
                 font=(FUENTE, 10), fg="#c9d6ea", bg=COLOR["encabezado"]
                 ).pack(side="right", padx=16)

        fila = ttk.Frame(self, padding=(12, 10, 12, 4))
        fila.pack(fill="x")
        ttk.Label(fila, text="Oración:", font=(FUENTE, 11, "bold")).pack(side="left")
        self.entrada = ttk.Entry(fila, font=(FUENTE, 12))
        self.entrada.pack(side="left", fill="x", expand=True, padx=8, ipady=3)
        self.entrada.bind("<Return>", lambda e: self.enviar())
        ttk.Button(fila, text="Analizar ⏎", style="Accion.TButton",
                   command=self.enviar).pack(side="left", padx=2)
        ttk.Button(fila, text="Quitar seleccionada", command=self.quitar).pack(side="left", padx=2)
        ttk.Button(fila, text="Reiniciar", command=self.reiniciar).pack(side="left", padx=2)
        ttk.Button(fila, text="Cargar ejemplo", command=self.ejemplo).pack(side="left", padx=2)

        ayuda = ("Conectores:  y / e (∧)   ·   o / u (∨)   ·   o … o (Δ)   ·   si … entonces, "
                 "si p, q, q si p, p implica q (⇒)   ·   si y solo si (↔)   ·   no, es falso que (~)"
                 "      Agrupar:  ( … )   ,y  ,o   \"texto literal\"")
        ttk.Label(self, text=ayuda, foreground=COLOR["tenue"], padding=(14, 0, 12, 6),
                  font=(FUENTE, 9)).pack(fill="x")

        principal = ttk.PanedWindow(self, orient="horizontal")
        principal.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        izquierda = ttk.PanedWindow(principal, orient="vertical")
        derecha = ttk.PanedWindow(principal, orient="vertical")
        principal.add(izquierda, weight=5)
        principal.add(derecha, weight=6)
        self._paneles = (izquierda, derecha)
        self._paneles_listos = False
        self.bind("<Map>", self._repartir_paneles, add="+")

        # ── Izquierda: análisis, tabla de equivalencias, fórmulas y átomos ──
        marco = ttk.LabelFrame(izquierda, text="Análisis de la oración", padding=6)
        self.analisis = tk.Text(marco, height=9, wrap="word", font=(FUENTE_FORMULA, 10),
                                relief="flat", bg="white", padx=8, pady=6)
        self.analisis.pack(fill="both", expand=True)
        for tag, opciones in {
            "etq": {"font": (FUENTE, 10, "bold"), "foreground": COLOR["encabezado"]},
            "formula": {"font": (FUENTE_FORMULA, 12, "bold")},
            "aviso": {"foreground": COLOR["aviso"]},
            "error": {"foreground": COLOR["txt_cerrada"], "font": (FUENTE, 10, "bold")},
            "si": {"foreground": COLOR["txt_abierta"], "font": (FUENTE, 12, "bold")},
            "no": {"foreground": COLOR["txt_cerrada"], "font": (FUENTE, 12, "bold")},
            "nose": {"foreground": COLOR["aviso"], "font": (FUENTE, 12, "bold")},
        }.items():
            self.analisis.tag_configure(tag, **opciones)
        izquierda.add(marco, weight=2)

        marco = ttk.LabelFrame(izquierda, text="Tabla de equivalencias", padding=6)
        self.tabla = self._treeview(marco, [
            ("#", 36, "center"), ("Oración digitada", 260, "w"), ("Átomos", 220, "w"),
            ("Operación lógica", 140, "w"), ("Esquema", 70, "center"),
            ("Significado", 130, "w")])
        self.tabla.tag_configure("par", background="#eef2f9")
        self.tabla.tag_configure("invalida", foreground=COLOR["txt_cerrada"])
        self.tabla.bind("<<TreeviewSelect>>", self._al_seleccionar)
        izquierda.add(marco, weight=3)

        abajo = ttk.Frame(izquierda)
        marco = ttk.LabelFrame(abajo, text="Fórmulas (base de conocimiento)", padding=6)
        marco.pack(side="left", fill="both", expand=True)
        self.formulas = self._treeview(marco, [
            ("Regla", 52, "center"), ("Tipo", 60, "center"), ("Fórmula", 150, "w"),
            ("Valor lógico", 120, "w")])
        marco = ttk.LabelFrame(abajo, text="Átomos", padding=6)
        marco.pack(side="left", fill="both", padx=(8, 0))
        self.tabla_atomos = self._treeview(marco, [("Letra", 50, "center"),
                                                   ("Significado", 190, "w")])
        izquierda.add(abajo, weight=3)

        # ── Derecha: árbol semántico y resultado ──
        marco = ttk.LabelFrame(derecha, text="Árbol semántico", padding=6)
        barra = ttk.Frame(marco)
        barra.pack(fill="x")
        ttk.Label(barra, text="Se suponen verdaderas todas las reglas;  A ⇒ B se divide en "
                              "~A | B;  una rama con X y ~X se cierra ✗.",
                  foreground=COLOR["tenue"], font=(FUENTE_FORMULA, 9)).pack(side="left")
        ttk.Button(barra, text="A+", width=3, command=lambda: self._zoom(1)).pack(side="right")
        ttk.Button(barra, text="A−", width=3, command=lambda: self._zoom(-1)).pack(side="right")
        contenedor = ttk.Frame(marco)
        contenedor.pack(fill="both", expand=True, pady=(4, 0))
        self.lienzo = tk.Canvas(contenedor, bg="white", highlightthickness=0)
        sy = ttk.Scrollbar(contenedor, orient="vertical", command=self.lienzo.yview)
        sx = ttk.Scrollbar(contenedor, orient="horizontal", command=self.lienzo.xview)
        self.lienzo.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.lienzo.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        contenedor.rowconfigure(0, weight=1)
        contenedor.columnconfigure(0, weight=1)
        self.lienzo.bind("<MouseWheel>",
                         lambda e: self.lienzo.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.lienzo.bind("<Shift-MouseWheel>",
                         lambda e: self.lienzo.xview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.lienzo.bind("<Configure>", lambda e: self._centrar_arbol())
        derecha.add(marco, weight=3)

        marco = ttk.LabelFrame(derecha, text="Resultado: ramas abiertas y cerradas", padding=6)
        tarjetas = ttk.Frame(marco)
        tarjetas.pack(fill="x", pady=(0, 6))
        self.lbl_total = self._tarjeta(tarjetas, "Ramas", COLOR["encabezado"])
        self.lbl_abiertas = self._tarjeta(tarjetas, "Abiertas ✓", COLOR["txt_abierta"])
        self.lbl_cerradas = self._tarjeta(tarjetas, "Cerradas ✗", COLOR["txt_cerrada"])
        self.lbl_veredicto = tk.Label(tarjetas, text="", font=(FUENTE, 11, "bold"),
                                      bg=COLOR["fondo"], anchor="w", justify="left")
        self.lbl_veredicto.pack(side="left", padx=12, fill="x", expand=True)
        self.lbl_veredicto.bind("<Configure>", lambda e: self.lbl_veredicto.configure(
            wraplength=max(e.width - 4, 100)))

        pestanas = ttk.Notebook(marco)
        pestanas.pack(fill="both", expand=True)
        p = ttk.Frame(pestanas, padding=4)
        self.tabla_ramas = self._treeview(p, [("Rama", 50, "center"), ("Camino", 330, "w"),
                                              ("Estado", 90, "center"), ("Detalle", 200, "w")])
        self.tabla_ramas.tag_configure("abierta", foreground=COLOR["txt_abierta"])
        self.tabla_ramas.tag_configure("cerrada", foreground=COLOR["txt_cerrada"])
        pestanas.add(p, text="Ramas")
        p = ttk.Frame(pestanas, padding=4)
        self.marco_modelos = p
        self.tabla_modelos = None
        pestanas.add(p, text="Modelos (valores V/F)")
        p = ttk.Frame(pestanas, padding=4)
        self.inferencia = tk.Text(p, wrap="word", font=(FUENTE_FORMULA, 10), relief="flat",
                                  bg="white", padx=8, pady=6)
        self.inferencia.pack(fill="both", expand=True)
        self.inferencia.tag_configure("etq", font=(FUENTE, 10, "bold"),
                                      foreground=COLOR["encabezado"])
        self.inferencia.tag_configure("v", foreground=COLOR["txt_abierta"])
        self.inferencia.tag_configure("f", foreground=COLOR["txt_cerrada"])
        pestanas.add(p, text="Inferencia paso a paso")
        derecha.add(marco, weight=2)

    def _repartir_paneles(self, _evento=None):
        """Tamaño inicial de los paneles: el árbol se lleva la mayor parte."""
        if self._paneles_listos:
            return
        self.update_idletasks()
        izquierda, derecha = self._paneles
        alto = izquierda.winfo_height()
        if alto < 200:
            return
        self._paneles_listos = True
        izquierda.sashpos(0, int(alto * 0.30))
        izquierda.sashpos(1, int(alto * 0.64))
        derecha.sashpos(0, int(derecha.winfo_height() * 0.60))

    def _treeview(self, padre, columnas):
        marco = ttk.Frame(padre)
        marco.pack(fill="both", expand=True)
        arbol = ttk.Treeview(marco, columns=[c[0] for c in columnas], show="headings",
                             selectmode="browse")
        for nombre, ancho, alinear in columnas:
            arbol.heading(nombre, text=nombre)
            arbol.column(nombre, width=int(ancho * self.escala), anchor=alinear,
                         stretch=alinear == "w")
        sy = ttk.Scrollbar(marco, orient="vertical", command=arbol.yview)
        arbol.configure(yscrollcommand=sy.set)
        arbol.pack(side="left", fill="both", expand=True)
        sy.pack(side="right", fill="y")
        return arbol

    def _tarjeta(self, padre, texto, color):
        caja = tk.Frame(padre, bg="white", highlightbackground="#d5dbe6", highlightthickness=1)
        caja.pack(side="left", padx=(0, 8))
        valor = tk.Label(caja, text="0", font=(FUENTE, 18, "bold"), fg=color, bg="white", width=4)
        valor.pack(padx=10, pady=(4, 0))
        tk.Label(caja, text=texto, font=(FUENTE, 9), fg=COLOR["tenue"], bg="white"
                 ).pack(padx=10, pady=(0, 4))
        return valor

    # ─────────────────────────── ACCIONES ───────────────────────────

    def enviar(self):
        texto = self.entrada.get().strip()
        if not motor.tokenizar(texto)[0]:
            self._escribir_analisis([("Escribe una oración para analizar.", "aviso")])
            return
        self.entrada.delete(0, "end")
        if motor.es_pregunta(texto):
            self.preguntar(texto)
            return
        self.oraciones.append(texto)
        self.refrescar(seleccionar=len(self.oraciones) - 1)

    def quitar(self):
        sel = self.tabla.selection()
        if not sel:
            return
        # Una oración compuesta ocupa varias filas: cualquiera de ellas la quita
        indice = self._oracion_de.get(sel[0], -1)
        if 0 <= indice < len(self.oraciones):
            del self.oraciones[indice]
            self.refrescar()

    def reiniciar(self):
        self.oraciones.clear()
        self.refrescar()

    def ejemplo(self):
        self.oraciones = list(EJEMPLO)
        self.refrescar(seleccionar=len(self.oraciones) - 1)

    def _zoom(self, paso):
        self.tam_arbol = min(20, max(7, self.tam_arbol + paso))
        self.dibujar_arbol()

    def _al_seleccionar(self, _evento=None):
        sel = self.tabla.selection()
        if sel and sel[0] in self._oracion_de:
            reg = self.registros[self._oracion_de[sel[0]]]
            # Solo cambia el análisis si el usuario eligió otra oración
            if reg["n"] != self._mostrada:
                self.mostrar_analisis(reg)

    # ─────────────────────────── ACTUALIZAR TODO ───────────────────────────

    def refrescar(self, seleccionar=None):
        """Recalcula la base desde cero con las oraciones y redibuja todo."""
        self.atomos = motor.Atomos()
        self.registros = [motor.procesar_oracion(t, self.atomos, i + 1)
                          for i, t in enumerate(self.oraciones)]
        self.base = [r for r in self.registros if r["ast"] is not None]

        self.llenar_tabla()
        self.llenar_formulas()
        self.construir_arbol()
        self.dibujar_arbol()
        self.llenar_resultado()

        self._mostrada = None
        if seleccionar is not None and self.registros:
            fila = self.tabla.get_children()[self._fila_de[seleccionar]]
            self.mostrar_analisis(self.registros[seleccionar])
            self.tabla.selection_set(fila)
            self.tabla.see(fila)
        elif not self.registros:
            self._escribir_analisis([
                ("Escribe una oración arriba y presiona Enter, o usa «Cargar ejemplo».\n\n", ""),
                ("Ejemplos:  ", "etq"),
                ("si llueve entonces el piso está mojado  ·  llueve  ·  "
                 "el piso no está mojado  ·  ¿me resbalo?", "")])

    def llenar_tabla(self):
        self.tabla.delete(*self.tabla.get_children())
        self._fila_de = {}       # índice de oración -> posición de su primera fila
        self._oracion_de = {}    # id de fila -> índice de su oración
        posicion = 0
        for i, reg in enumerate(self.registros):
            atomos = "; ".join(f"{l} = {f}" for l, f in reg["atomos"]) or "—"
            filas = reg["filas"] if reg["ast"] is not None else [("No válida", "—", reg["error"])]
            etiquetas = ("par",) if i % 2 else ()
            if reg["ast"] is None:
                etiquetas += ("invalida",)
            self._fila_de[i] = posicion
            for j, (operacion, esquema, significado) in enumerate(filas):
                if j == 0:
                    valores = (reg["n"], reg["oracion"], atomos, operacion, esquema, significado)
                else:
                    valores = ("", "", "", operacion, esquema, significado)
                fila = self.tabla.insert("", "end", values=valores, tags=etiquetas)
                self._oracion_de[fila] = i
                posicion += 1

    def llenar_formulas(self):
        self.formulas.delete(*self.formulas.get_children())
        for reg in self.base:
            tipo = "HECHO" if motor.es_literal(reg["ast"]) else "REGLA"
            clase = reg["clase"].split(" (")[0].capitalize()
            self.formulas.insert("", "end", values=(f"R{reg['n']}", tipo,
                                                    motor.formato(reg["ast"]), clase))
        self.tabla_atomos.delete(*self.tabla_atomos.get_children())
        for letra, frase in self.atomos.items():
            self.tabla_atomos.insert("", "end", values=(letra, frase))

    # ─────────────────────────── ANÁLISIS / PREGUNTAS ───────────────────────────

    def _escribir_analisis(self, partes):
        self.analisis.configure(state="normal")
        self.analisis.delete("1.0", "end")
        for texto, tag in partes:
            self.analisis.insert("end", texto, tag)
        self.analisis.configure(state="disabled")

    def mostrar_analisis(self, reg):
        self._mostrada = reg["n"]
        p = [(f"Oración #{reg['n']}:  ", "etq"), (reg["oracion"] + "\n", ""),
             ("Tokens:  ", "etq"), (" | ".join(reg["tokens"]) + "\n", "")]
        if reg["error"]:
            p.append(("⚠ No se pudo construir la fórmula: " + reg["error"] + "\n", "error"))
        else:
            conectores = ", ".join(f"{motor.CONECTORES[c][0]} {motor.CONECTORES[c][1]}"
                                   for c in reg["conectores"]) or "ninguno"
            p += [("Conectores:  ", "etq"), (conectores + "\n", ""),
                  ("Átomos:  ", "etq"),
                  ("   ".join(f"{l} = {f}" for l, f in reg["atomos"]) + "\n", ""),
                  ("Fórmula:  ", "etq"), (motor.formato(reg["ast"]) + "\n", "formula"),
                  ("Valor lógico:  ", "etq"), (reg["clase"] + "\n", ""),
                  ("Verdadera si:  ", "etq"),
                  (" | ".join(motor.condicion(m) for m in reg["verdaderas"]) or "nunca", ""),
                  ("\nFalsa si:  ", "etq"),
                  ((" | ".join(motor.condicion(m) for m in reg["falsas"]) or "nunca") + "\n", "")]
        for aviso in reg["avisos"]:
            p.append(("⚠ " + aviso + "\n", "aviso"))
        self._escribir_analisis(p)

    def preguntar(self, texto):
        self.update()            # termina eventos pendientes de la tabla
        self._mostrada = None    # al volver a hacer clic en una oración se muestra
        tokens, avisos = motor.tokenizar(texto)
        copia = self.atomos.copia()
        p = [("Pregunta:  ", "etq"), (texto + "\n", "")]
        try:
            f = motor.parsear(tokens, copia)
        except ValueError as error:
            p.append(("⚠ No se pudo construir la fórmula: " + str(error), "error"))
            self._escribir_analisis(p)
            return
        nuevos = [l for l in motor.atomos_en(f) if l not in self.atomos.frases]
        p += [("Fórmula:  ", "etq"), (motor.formato(f) + "\n", "formula"),
              ("Átomos:  ", "etq"),
              ("   ".join(f"{l} = {copia.frases[l]}" + (" (no está en la base)" if l in nuevos
                                                        else "")
                          for l in motor.atomos_en(f)) + "\n\n", "")]
        formulas = [r["ast"] for r in self.base]
        if not formulas:
            p.append(("La base de conocimiento está vacía; agrega oraciones primero.", "aviso"))
        elif not motor.modelos_de(formulas):
            p.append(("✗ La base es inconsistente: de ella se deduce cualquier cosa.", "no"))
        else:
            r = motor.se_deduce(formulas, f)
            if r is True:
                p.append(("✓ SÍ — es VERDADERO: se deduce de la base de conocimiento.", "si"))
            elif r is False:
                p.append(("✗ NO — es FALSO: la base implica lo contrario.", "no"))
            else:
                p.append(("? NO SE SABE — la base no alcanza para decidirlo.", "nose"))
        for aviso in avisos:
            p.append(("\n⚠ " + aviso, "aviso"))
        self._escribir_analisis(p)

    # ─────────────────────────── ÁRBOL SEMÁNTICO ───────────────────────────

    def construir_arbol(self):
        self.modelos = []
        self.hojas = []
        if not self.base:
            self.raiz = None
            return
        self.raiz = motor.Nodo("")
        motor.expandir(self.raiz, [(r["ast"], f"R{r['n']}") for r in self.base],
                       {}, self.modelos)
        self._numerar_hojas(self.raiz, [])

    def _numerar_hojas(self, nodo, camino):
        """Guarda cada rama (hoja) con el camino de decisiones que la forman."""
        camino = camino + ([f"[{nodo.origen}] {nodo.etiqueta}"] if nodo.origen else [])
        if not nodo.hijos:
            self.hojas.append((nodo, camino))
            nodo.numero = len(self.hojas)
        for hijo in nodo.hijos:
            self._numerar_hojas(hijo, camino)

    def _lineas_nodo(self, nodo):
        if nodo is self.raiz:
            lineas = [("Raíz · se suponen verdaderas", "titulo")]
            lineas += [(f"R{r['n']}: {motor.formato(r['ast'])}", "") for r in self.base]
        else:
            lineas = [(f"[{nodo.origen}]  {nodo.etiqueta}", "titulo")]
        lineas += [("· " + nota, "nota") for nota in nodo.notas]
        if nodo.estado == "cerrada":
            lineas.append((f"✗ CERRADA ({nodo.detalle})", "estado"))
        elif nodo.estado == "abierta":
            lineas.append(("✓ ABIERTA", "estado"))
        return lineas

    def dibujar_arbol(self):
        c = self.lienzo
        c.delete("all")
        if self.raiz is None:
            c.create_text(20, 20, anchor="nw", fill=COLOR["tenue"], font=(FUENTE, 11),
                          text="El árbol aparecerá cuando agregues oraciones válidas.")
            c.configure(scrollregion=(0, 0, 400, 100))
            return
        normal = tkfont.Font(family=FUENTE_FORMULA, size=self.tam_arbol)
        negrita = tkfont.Font(family=FUENTE_FORMULA, size=self.tam_arbol, weight="bold")
        chica = tkfont.Font(family=FUENTE_FORMULA, size=max(self.tam_arbol - 2, 7))
        fuentes = {"titulo": negrita, "": normal, "nota": chica, "estado": negrita}
        alto_linea = {k: f.metrics("linespace") + 2 for k, f in fuentes.items()}
        relleno, sep_h, sep_v = 8, 18, 34

        def medir(nodo):
            nodo._lineas = self._lineas_nodo(nodo)
            nodo._w = max(fuentes[t].measure(s) for s, t in nodo._lineas) + 2 * relleno
            nodo._h = sum(alto_linea[t] for _, t in nodo._lineas) + 2 * relleno
            if nodo.hijos:
                hijos = sum(medir(h) for h in nodo.hijos) + sep_h * (len(nodo.hijos) - 1)
                nodo._sw = max(nodo._w, hijos)
            else:
                nodo._sw = nodo._w
            return nodo._sw

        def colocar(nodo, izquierda, y):
            nodo._x, nodo._y = izquierda + nodo._sw / 2, y
            total = sum(h._sw for h in nodo.hijos) + sep_h * (len(nodo.hijos) - 1)
            x = nodo._x - total / 2
            for h in nodo.hijos:
                colocar(h, x, y + nodo._h + sep_v)
                x += h._sw + sep_h

        def pintar(nodo):
            for h in nodo.hijos:
                c.create_line(nodo._x, nodo._y + nodo._h, h._x, h._y,
                              fill=COLOR["linea"], width=2)
                pintar(h)
            if nodo.estado == "cerrada":
                fondo, borde, txt = COLOR["cerrada"], COLOR["borde_cerrada"], COLOR["txt_cerrada"]
            elif nodo.estado == "abierta":
                fondo, borde, txt = COLOR["abierta"], COLOR["borde_abierta"], COLOR["txt_abierta"]
            else:
                fondo, borde, txt = COLOR["nodo"], COLOR["borde_nodo"], COLOR["texto"]
            x0 = nodo._x - nodo._w / 2
            c.create_rectangle(x0, nodo._y, x0 + nodo._w, nodo._y + nodo._h,
                               fill=fondo, outline=borde, width=2)
            y = nodo._y + relleno
            for texto, tipo in nodo._lineas:
                color = txt if tipo == "estado" else (COLOR["tenue"] if tipo == "nota"
                                                      else COLOR["texto"])
                c.create_text(x0 + relleno, y, anchor="nw", text=texto,
                              font=fuentes[tipo], fill=color)
                y += alto_linea[tipo]
            if not nodo.hijos:     # hoja (también la raíz si no se ramificó)
                c.create_text(nodo._x, nodo._y + nodo._h + 4, anchor="n",
                              text=f"Rama {nodo.numero}", font=chica, fill=COLOR["tenue"])

        medir(self.raiz)
        colocar(self.raiz, 20, 16)
        pintar(self.raiz)
        x0, y0, x1, y1 = c.bbox("all")
        self._caja_arbol = (x0 - 20, y0 - 16, x1 + 20, y1 + 24)
        self._centrar_arbol()

    def _centrar_arbol(self):
        """Si el árbol es más angosto que el lienzo lo centra; si no, muestra la raíz."""
        if self.raiz is None or not hasattr(self, "_caja_arbol"):
            return
        x0, y0, x1, y1 = self._caja_arbol
        visible = self.lienzo.winfo_width()
        if x1 - x0 <= visible:
            margen = (visible - (x1 - x0)) / 2
            self.lienzo.configure(scrollregion=(x0 - margen, y0, x1 + margen, y1))
        else:
            self.lienzo.configure(scrollregion=(x0, y0, x1, y1))
            self.lienzo.xview_moveto(max(0, (self.raiz._x - x0 - visible / 2) / (x1 - x0)))

    # ─────────────────────────── RESULTADO ───────────────────────────

    def llenar_resultado(self):
        abiertas = [h for h, _ in self.hojas if h.estado == "abierta"]
        cerradas = [h for h, _ in self.hojas if h.estado == "cerrada"]
        self.lbl_total.configure(text=len(self.hojas))
        self.lbl_abiertas.configure(text=len(abiertas))
        self.lbl_cerradas.configure(text=len(cerradas))
        if self.raiz is None:
            self.lbl_veredicto.configure(text="Sin oraciones válidas todavía.", fg=COLOR["tenue"])
        elif abiertas:
            self.lbl_veredicto.configure(
                fg=COLOR["txt_abierta"],
                text=f"✓ SATISFACIBLE — {len(abiertas)} rama(s) abierta(s): "
                     "las oraciones pueden ser verdaderas a la vez.")
        else:
            self.lbl_veredicto.configure(
                fg=COLOR["txt_cerrada"],
                text="✗ INCONSISTENTE — todas las ramas se cerraron: las oraciones "
                     "no pueden ser verdaderas a la vez.")

        # Ramas
        self.tabla_ramas.delete(*self.tabla_ramas.get_children())
        for nodo, camino in self.hojas:
            if nodo.estado == "cerrada":
                estado, detalle = "✗ Cerrada", f"contradicción: {nodo.detalle}"
            else:
                estado, detalle = "✓ Abierta", motor.condicion(nodo.modelo)
            self.tabla_ramas.insert("", "end", tags=(nodo.estado,), values=(
                nodo.numero, "  →  ".join(camino) or "(raíz)", estado, detalle))

        # Modelos: una columna por rama abierta
        if self.tabla_modelos is not None:
            self.tabla_modelos.master.destroy()
        columnas = [("Átomo", 55, "center"), ("Significado", 200, "w")]
        columnas += [(f"Rama {h.numero}", 95, "center") for h in abiertas]
        self.tabla_modelos = self._treeview(self.marco_modelos, columnas)
        for letra, frase in self.atomos.items():
            valores = [letra, frase]
            for h in abiertas:
                valores.append({True: "V", False: "F"}.get(h.modelo.get(letra), "V o F"))
            self.tabla_modelos.insert("", "end", values=valores)

        self.llenar_inferencia(bool(abiertas))

    def llenar_inferencia(self, satisfacible):
        t = self.inferencia
        t.configure(state="normal")
        t.delete("1.0", "end")
        if not self.base:
            t.insert("end", "Agrega oraciones para ver la inferencia.")
        elif not satisfacible:
            t.insert("end", "La base es inconsistente: no tiene sentido inferir.", "f")
        else:
            reglas = [(f"R{r['n']}", r["ast"]) for r in self.base]
            pasos, conocidos, conflicto = motor.encadenar(reglas)
            t.insert("end", "Encadenamiento hacia adelante\n", "etq")
            if not pasos:
                t.insert("end", "No hay hechos de los que partir.\n")
            for i, (nombre, f, usados, letra, valor, regla) in enumerate(pasos, start=1):
                premisa = motor.formato(f) + (f"  con {motor.condicion(usados)}" if usados else "")
                t.insert("end", f"Paso {i}: [{nombre}] {regla}: {premisa}  ⇒  {letra} = ")
                t.insert("end", "VERDADERO" if valor else "FALSO", "v" if valor else "f")
                t.insert("end", f"   ({self.atomos.frases[letra]})\n")
            t.insert("end", "\nConclusiones\n", "etq")
            formulas = [r["ast"] for r in self.base]
            for letra, frase in self.atomos.items():
                if letra in conocidos:
                    valor, como = conocidos[letra], "deducido paso a paso"
                else:
                    valor, como = motor.se_deduce(formulas, ("atomo", letra)), "por el árbol semántico"
                t.insert("end", f"{letra} = {frase}:  ")
                if valor is None:
                    t.insert("end", "no se puede deducir\n")
                else:
                    t.insert("end", "VERDADERO" if valor else "FALSO", "v" if valor else "f")
                    t.insert("end", f"  ({como})\n")
        t.configure(state="disabled")


if __name__ == "__main__":
    Aplicacion().mainloop()
