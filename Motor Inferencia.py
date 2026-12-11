"""
Sistemas Expertos - Motor de inferencia con conectores lógicos
Texto -> Tokens -> Conectores -> Átomos -> Reglas -> Árbol semántico -> Inferencia
Cada oración digitada se guarda en una tabla y en la base de conocimiento.
Las oraciones que terminan en '?' son preguntas a la base de conocimiento.
"""
import re
import sys
import string
import textwrap
import unicodedata

# Evita problemas con los símbolos (∧ ∨ Δ ⇒ ↔) en terminales de Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Tabla de la imagen "Conectores_Logicos":
# clave: (símbolo, operación lógica, esquema, significado)
CONECTORES = {
    "conjuncion":           ("∧", "Conjunción",           "p ∧ q", "p y q"),
    "disyuncion":           ("∨", "Disyunción",           "p ∨ q", "p o q"),
    "disyuncion_exclusiva": ("Δ", "Disyunción exclusiva", "p Δ q", "o p o q"),
    "condicional":          ("⇒", "Condicional",          "p ⇒ q", "si p entonces q"),
    "bicondicional":        ("↔", "Bicondicional",        "p ↔ q", "p si y solo si q"),
    "negacion":             ("~", "Negación",             "~ p",   "no p"),
}

# Símbolo y conector de cada tipo de nodo de la fórmula
SIMBOLOS = {"y": "∧", "o": "∨", "xor": "Δ", "cond": "⇒", "bicond": "↔"}
NODO_A_CONECTOR = {"y": "conjuncion", "o": "disyuncion", "xor": "disyuncion_exclusiva",
                   "cond": "condicional", "bicond": "bicondicional", "no": "negacion"}

# Variantes que significan lo mismo: "e" es "y" (padre e hijo), "u" es "o" (siete u ocho)
SINONIMOS = {"e": "y", "u": "o"}

BICOND = ["si", "y", "solo", "si"]                  # "si y solo si" son 4 palabras
SOLO_SI = ["solo", "si"]                            # "p solo si q"  =  p ⇒ q
CONSECUENCIA = [["implica", "que"], ["implica"], ["entonces"],   # "p implica q" = p ⇒ q
                ["por", "lo", "tanto"], ["por", "consiguiente"],
                ["en", "consecuencia"], ["asi", "que"]]
NEGACION_GLOBAL = [["no", "es", "cierto", "que"], ["no", "es", "verdad", "que"],
                   ["es", "falso", "que"]]           # niegan todo lo que sigue
PALABRAS_CLAVE = {"si", "no", "entonces", "solo", "y", "o", "es", "implica"}

LETRAS = "pqrstuvwxyz"
ANCHO_LINEA = 64

# Comillas "…" o «…», paréntesis, comas o palabras
PATRON_TOKEN = re.compile(r'"[^"]*"|“[^”]*”|«[^»]*»|[()\[\]]|[,;]|[^\s,;()\[\]"“”«»]+')
PUNTUACION = string.punctuation + "¡¿…"


# ─────────────────────────── TEXTO ───────────────────────────

def sin_acentos(texto):
    """Quita acentos solo para comparar (sí -> si, ó -> o)."""
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def clave(token):
    """Forma de comparar un token: minúsculas, sin acentos y con sinónimos (e -> y)."""
    k = sin_acentos(token.lower())
    return SINONIMOS.get(k, k)


def normalizar(frase):
    """Forma de comparar átomos: 'El piso está mojado' == 'el piso esta mojado'."""
    return " ".join(sin_acentos(frase.lower()).replace('"', " ").split())


def es_grupo(token):
    """Un texto entre comillas se toma tal cual como un solo átomo."""
    return len(token) > 1 and token[0] == '"'


def tokenizar(oracion):
    """Separa la oración en tokens (en minúsculas). Conserva comas y paréntesis,
    y deja como un solo token el texto entre comillas y los nombres propios unidos
    por 'y'/'o' (Juan y María). Devuelve (tokens, avisos)."""
    crudos = []   # (texto original, tipo)
    for m in PATRON_TOKEN.finditer(oracion):
        t = m.group()
        if t[0] in '"“«':
            interior = t[1:-1].strip()
            if interior:
                crudos.append((interior, "grupo"))
        elif t in "([":
            crudos.append(("(", "parentesis"))
        elif t in ")]":
            crudos.append((")", "parentesis"))
        elif t in ",;":
            crudos.append((",", "coma"))
        else:
            palabra = t.strip(PUNTUACION)
            if palabra:
                crudos.append((palabra, "palabra"))

    # Nombres propios: "Juan y María" es un solo sujeto. No aplica si todo
    # está en mayúsculas, porque ahí no se distinguen los nombres.
    revisar_nombres = not oracion.isupper()

    def es_nombre(j):
        return (revisar_nombres and j < len(crudos) and crudos[j][1] == "palabra"
                and crudos[j][0][0].isupper() and clave(crudos[j][0]) not in PALABRAS_CLAVE)

    def es_union(j):
        return j < len(crudos) and crudos[j][1] == "palabra" and clave(crudos[j][0]) in ("y", "o")

    tokens, avisos = [], []
    i = 0
    while i < len(crudos):
        if es_nombre(i) and es_union(i + 1) and es_nombre(i + 2):
            grupo, j = [crudos[i][0]], i
            while es_union(j + 1) and es_nombre(j + 2):
                grupo += [crudos[j + 1][0], crudos[j + 2][0]]
                j += 2
            texto = " ".join(grupo)
            tokens.append('"' + texto.lower() + '"')
            avisos.append(f"«{texto}» se tomó como un solo sujeto (nombres propios). "
                          "Si eran dos ideas, sepáralas con coma: «…, y …».")
            i = j + 1
            continue
        texto, tipo = crudos[i]
        tokens.append('"' + texto.lower() + '"' if tipo == "grupo" else texto.lower())
        i += 1
    return tokens, avisos


def mostrar_token(token):
    return token[1:-1] if es_grupo(token) else token


# ─────────────────────────── ÁTOMOS ───────────────────────────

class Atomos:
    """Átomos compartidos por todas las oraciones: misma frase = misma letra.
    La comparación ignora mayúsculas y acentos."""

    def __init__(self):
        self.claves = {}   # frase normalizada -> letra
        self.frases = {}   # letra -> frase como se escribió la primera vez

    def letra(self, frase):
        k = normalizar(frase)
        if k not in self.claves:
            n = len(self.claves)
            letra = LETRAS[n] if n < len(LETRAS) else f"p{n}"
            self.claves[k] = letra
            self.frases[letra] = frase
        return self.claves[k]

    def copia(self):
        c = Atomos()
        c.claves, c.frases = dict(self.claves), dict(self.frases)
        return c

    def actualizar(self, otro):
        self.claves, self.frases = dict(otro.claves), dict(otro.frases)

    def items(self):
        """Pares (letra, frase) en el orden en que aparecieron."""
        return self.frases.items()

    def clear(self):
        self.claves.clear()
        self.frases.clear()


# ─────────────────────────── FÓRMULAS ───────────────────────────
# Una fórmula es una tupla:
#   ("atomo", "p")         ("no", f)
#   ("y" | "o" | "xor" | "cond" | "bicond", izquierda, derecha)

def nivel_cero(tokens):
    """Para cada token dice si está fuera de todo paréntesis."""
    fuera, profundidad = [], 0
    for t in tokens:
        if t == "(":
            fuera.append(False)
            profundidad += 1
        elif t == ")":
            profundidad -= 1
            if profundidad < 0:
                raise ValueError("Hay un ')' que no tiene su '('.")
            fuera.append(False)
        else:
            fuera.append(profundidad == 0)
    if profundidad != 0:
        raise ValueError("Hay un '(' que no se cerró.")
    return fuera


def quitar_bordes(tokens):
    """Quita comas sueltas en los extremos y paréntesis que envuelven todo."""
    while True:
        while tokens and tokens[0] == ",":
            tokens = tokens[1:]
        while tokens and tokens[-1] == ",":
            tokens = tokens[:-1]
        if not tokens or tokens[0] != "(":
            return tokens
        profundidad, cierre = 0, None
        for i, t in enumerate(tokens):
            profundidad += (t == "(") - (t == ")")
            if profundidad == 0:
                cierre = i
                break
        if cierre != len(tokens) - 1:
            return tokens      # no envuelve todo (o no se cerró: lo avisa nivel_cero)
        tokens = tokens[1:-1]


def parsear(tokens, atomos):
    """Traduce los tokens a una fórmula. Orden (de menor a mayor precedencia):
    ', y' / ', o'  →  es falso que  →  ↔  →  ⇒  →  Δ  →  ∨  →  ∧  →  ~.
    Solo se buscan conectores fuera de paréntesis."""
    tokens = quitar_bordes(tokens)
    if not tokens:
        raise ValueError("Falta una proposición a un lado de un conector.")
    k = [clave(t) for t in tokens]
    top = nivel_cero(tokens)
    n = len(tokens)

    def hay(i, frase):
        m = len(frase)
        return k[i:i + m] == frase and all(top[i:i + m])

    def dividir(op, i, largo):
        return (op, parsear(tokens[:i], atomos), parsear(tokens[i + largo:], atomos))

    # 0. Una coma antes de 'y'/'o' separa con más fuerza: "p o q, y r" = (p ∨ q) ∧ r
    con_coma = [i for i in range(1, n) if top[i] and k[i - 1] == "," and k[i] in ("o", "y")]
    if con_coma:
        disy = [i for i in con_coma if k[i] == "o"]
        i = disy[0] if disy else con_coma[0]
        if k[i] == "o" and k[0] == "o":                      # o p, o q
            return ("xor", parsear(tokens[1:i], atomos), parsear(tokens[i + 1:], atomos))
        return dividir("o" if k[i] == "o" else "y", i, 1)

    # Negación de todo lo que sigue: "es falso que ...", "no es cierto que ..."
    for frase in NEGACION_GLOBAL:
        if hay(0, frase):
            return ("no", parsear(tokens[len(frase):], atomos))

    # 1. Bicondicional: p si y solo si q
    for i in range(n):
        if hay(i, BICOND):
            return dividir("bicond", i, 4)

    # 2. p solo si q   =   p ⇒ q
    for i in range(n):
        if hay(i, SOLO_SI):
            return dividir("cond", i, 2)

    # 3. si p entonces q   |   si p, q
    if k[0] == "si":
        for separador in ("entonces", ","):
            for j in range(1, n):
                if top[j] and k[j] == separador:
                    return ("cond", parsear(tokens[1:j], atomos),
                            parsear(tokens[j + 1:], atomos))
        raise ValueError("Después de «si …» falta «entonces» o una coma "
                         "(ej.: si llueve, me mojo).")

    # 4. q si p   =   p ⇒ q   (solo si antes del 'si' no hay 'y', 'o' ni coma,
    #    y después no viene su propio 'entonces')
    for i in range(1, n):
        if top[i] and k[i] == "si":
            antes = any(top[j] and k[j] in ("y", "o", ",") for j in range(i))
            despues = any(top[j] and k[j] == "entonces" for j in range(i + 1, n))
            if not antes and not despues:
                return ("cond", parsear(tokens[i + 1:], atomos), parsear(tokens[:i], atomos))
            break

    # 5. p implica q  |  p entonces q  |  p, por lo tanto q   (= p ⇒ q)
    for i in range(1, n):
        if any(top[j] and k[j] == "si" for j in range(i)):
            break                      # ese 'entonces' le pertenece a un 'si'
        for frase in CONSECUENCIA:
            if hay(i, frase):
                return dividir("cond", i, len(frase))

    # 6. Disyunción exclusiva: o p o q
    if k[0] == "o":
        for j in range(2, n):
            if top[j] and k[j] == "o":
                return ("xor", parsear(tokens[1:j], atomos), parsear(tokens[j + 1:], atomos))
        raise ValueError("Una «o» al inicio necesita otra «o» (o p o q).")

    # 7. Disyunción: p o q        8. Conjunción: p y q
    for op in ("o", "y"):
        for i in range(n):
            if top[i] and k[i] == op:
                return dividir(op, i, 1)

    # 9. Negación al inicio: no p, no (p y q)
    if k[0] == "no":
        return ("no", parsear(tokens[1:], atomos))

    # 10. Átomo: proposición simple. Un 'no' dentro de la frase la niega:
    #     "el piso no está mojado"  =  ~(el piso está mojado)
    palabras = [t for t in tokens if t not in (",", "(", ")")]
    claves = [clave(t) for t in palabras]
    for palabra in ("si", "entonces"):
        if palabra in claves:
            raise ValueError(f"No se pudo interpretar «{palabra}» en "
                             f"«{' '.join(map(mostrar_token, palabras))}». "
                             "Usa paréntesis o comas para agrupar.")
    negada = claves.count("no") % 2 == 1
    resto = [t for t, c in zip(palabras, claves) if c != "no"]
    if not resto:
        raise ValueError("Hay un «no» sin proposición.")
    atomo = ("atomo", atomos.letra(" ".join(mostrar_token(t) for t in resto)))
    return ("no", atomo) if negada else atomo


def formato(f, raiz=True):
    """Convierte una fórmula a texto, por ejemplo (p ∧ q) ↔ ~r."""
    if f[0] == "atomo":
        return f[1]
    if f[0] == "no":
        return "~" + formato(f[1], False)
    texto = f"{formato(f[1], False)} {SIMBOLOS[f[0]]} {formato(f[2], False)}"
    return texto if raiz else f"({texto})"


def conectores_en(f, lista=None):
    """Conectores de la fórmula, empezando por el principal."""
    if lista is None:
        lista = []
    if f[0] != "atomo":
        lista.append(NODO_A_CONECTOR[f[0]])
        for sub in f[1:]:
            conectores_en(sub, lista)
    return lista


def neg(f):
    """Negación de una fórmula (evita dobles negaciones)."""
    return f[1] if f[0] == "no" else ("no", f)


def atomos_en(f, lista=None):
    """Letras de los átomos que aparecen en la fórmula, en orden."""
    if lista is None:
        lista = []
    if f[0] == "atomo":
        if f[1] not in lista:
            lista.append(f[1])
    else:
        for sub in f[1:]:
            atomos_en(sub, lista)
    return lista


def es_literal(f):
    return f[0] == "atomo" or (f[0] == "no" and f[1][0] == "atomo")


def literal(f):
    """Un literal como (letra, valor): p -> ('p', True), ~p -> ('p', False)."""
    return (f[1], True) if f[0] == "atomo" else (f[1][1], False)


def evaluar(f, valores):
    """Valor de la fórmula con valores parciales: True, False o None (no se sabe)."""
    if f[0] == "atomo":
        return valores.get(f[1])
    if f[0] == "no":
        v = evaluar(f[1], valores)
        return None if v is None else not v
    a, b = evaluar(f[1], valores), evaluar(f[2], valores)
    if f[0] == "y":
        if a is False or b is False:
            return False
        return True if a and b else None
    if f[0] == "o":
        if a is True or b is True:
            return True
        return False if a is False and b is False else None
    if f[0] == "cond":
        if a is False or b is True:
            return True
        return False if a is True and b is False else None
    if a is None or b is None:
        return None
    return a == b if f[0] == "bicond" else a != b


# ─────────────────────────── ÁRBOL SEMÁNTICO (TABLEAU) ───────────────────────────

class Nodo:
    """Un nodo del árbol semántico."""

    def __init__(self, etiqueta="", origen=""):
        self.etiqueta = etiqueta   # fórmulas con las que nace la rama
        self.origen = origen       # regla (R1, R2...) que se descompuso
        self.notas = []            # descomposiciones sin ramificar (∧, ~∨, ...)
        self.hijos = []
        self.estado = None         # "cerrada" | "abierta" | None
        self.detalle = ""          # motivo de cierre
        self.modelo = None         # átomos -> True/False de una rama abierta


def descomponer(f):
    """Clasifica una fórmula según el método del tableau:
    ('literal', None)          -> átomo o átomo negado
    ('alfa', [partes])         -> todas las partes siguen en la misma rama
    ('beta', [rama1, rama2])   -> la rama se divide en dos"""
    if f[0] == "atomo":
        return "literal", None
    if f[0] == "no":
        g = f[1]
        if g[0] == "atomo":
            return "literal", None
        if g[0] == "no":
            return "alfa", [g[1]]
        a, b = g[1], g[2]
        if g[0] == "y":                       # ~(A ∧ B)  =>  ~A | ~B
            return "beta", [[neg(a)], [neg(b)]]
        if g[0] == "o":                       # ~(A ∨ B)  =>  ~A, ~B
            return "alfa", [neg(a), neg(b)]
        if g[0] == "cond":                    # ~(A ⇒ B)  =>  A, ~B
            return "alfa", [a, neg(b)]
        if g[0] == "bicond":                  # ~(A ↔ B)  =>  (A, ~B) | (~A, B)
            return "beta", [[a, neg(b)], [neg(a), b]]
        return "beta", [[a, b], [neg(a), neg(b)]]   # ~(A Δ B)
    a, b = f[1], f[2]
    if f[0] == "y":                           # A ∧ B  =>  A, B
        return "alfa", [a, b]
    if f[0] == "o":                           # A ∨ B  =>  A | B
        return "beta", [[a], [b]]
    if f[0] == "cond":                        # A ⇒ B  =>  ~A | B
        return "beta", [[neg(a)], [b]]
    if f[0] == "bicond":                      # A ↔ B  =>  (A, B) | (~A, ~B)
        return "beta", [[a, b], [neg(a), neg(b)]]
    return "beta", [[a, neg(b)], [neg(a), b]]       # A Δ B


ORDEN_CLASE = {"literal": 0, "alfa": 1, "beta": 2}


def expandir(nodo, pendientes, literales, modelos):
    """Construye el árbol. 'pendientes' son (fórmula, regla) por descomponer y
    'literales' los átomos ya fijados en la rama (átomo -> True/False)."""
    literales = dict(literales)
    pendientes = list(pendientes)
    while pendientes:
        # Primero los literales, luego las reglas sin ramas y al final las que ramifican
        pendientes.sort(key=lambda it: ORDEN_CLASE[descomponer(it[0])[0]])
        f, origen = pendientes.pop(0)
        clase, partes = descomponer(f)

        if clase == "literal":
            letra, valor = literal(f)
            if letra in literales and literales[letra] != valor:
                nodo.estado = "cerrada"                 # X y ~X  =>  rama cerrada ✗
                nodo.detalle = f"{letra} y ~{letra}"
                return
            literales[letra] = valor

        elif clase == "alfa":
            nodo.notas.append(f"{origen}: {formato(f)}  ⇒  "
                              + ", ".join(formato(p) for p in partes))
            pendientes += [(p, origen) for p in partes]

        else:  # beta: se crean dos ramas
            for rama in partes:
                hijo = Nodo(", ".join(formato(p) for p in rama), origen)
                nodo.hijos.append(hijo)
                expandir(hijo, pendientes + [(p, origen) for p in rama],
                         literales, modelos)
            return

    nodo.estado = "abierta"                             # rama abierta ✓
    nodo.modelo = literales
    modelos.append(literales)


def modelos_de(formulas):
    """Ramas abiertas del árbol de un conjunto de fórmulas (sus modelos)."""
    modelos = []
    expandir(Nodo(), [(f, "") for f in formulas], {}, modelos)
    return modelos


def se_deduce(base, f):
    """True si la base obliga a f, False si obliga a ~f, None si no se sabe."""
    if not modelos_de(base + [neg(f)]):
        return True
    if not modelos_de(base + [f]):
        return False
    return None


def condicion(modelo):
    """Texto tipo 'p=V, q=F' para un modelo."""
    if not modelo:
        return "cualquier valor"
    return ", ".join(f"{a}={'V' if v else 'F'}" for a, v in sorted(modelo.items()))


def dibujar_arbol(nodo, prefijo="  "):
    """Imprime el árbol con ramas ├─ └─ marcando las cerradas ✗ y abiertas ✓."""
    for i, hijo in enumerate(nodo.hijos):
        ultimo = i == len(nodo.hijos) - 1
        rama, cont = ("└─", "   ") if ultimo else ("├─", "│  ")
        if hijo.estado == "cerrada":
            marca = f"   ✗ CERRADA ({hijo.detalle})"
        elif hijo.estado == "abierta":
            marca = "   ✓ ABIERTA"
        else:
            marca = ""
        print(f"{prefijo}{rama}[{hijo.origen}] {hijo.etiqueta}{marca}")
        for nota in hijo.notas:
            print(f"{prefijo}{cont}   · {nota}")
        dibujar_arbol(hijo, prefijo + cont)


# ─────────────────────────── INFERENCIA HACIA ADELANTE ───────────────────────────

def nombre_regla(f, conocidos):
    """Nombre de la regla de inferencia que se aplicó a la fórmula f."""
    if es_literal(f):
        return "Hecho"
    if f[0] == "cond":
        if evaluar(f[1], conocidos) is True:
            return "Modus ponens"
        if evaluar(f[2], conocidos) is False:
            return "Modus tollens"
        return "Condicional"
    if f[0] == "o":
        return "Silogismo disyuntivo"
    if f[0] == "y":
        return "Simplificación"
    if f[0] == "bicond":
        return "Bicondicional"
    if f[0] == "xor":
        return "Disyunción exclusiva"
    return "Negación (De Morgan)"


def encadenar(reglas):
    """Encadenamiento hacia adelante: parte de los hechos y aplica las reglas
    (modus ponens, modus tollens, silogismo disyuntivo...) hasta que ya no se
    deduce nada nuevo. 'reglas' es una lista de (nombre, fórmula).
    Devuelve (pasos, conocidos, regla_en_conflicto)."""
    conocidos, pasos = {}, []
    cambio = True
    while cambio:
        cambio = False
        for nombre, f in reglas:
            valor = evaluar(f, conocidos)
            if valor is False:
                return pasos, conocidos, nombre
            if valor is True:
                continue
            for letra in atomos_en(f):
                if letra in conocidos:
                    continue
                falla_v = evaluar(f, {**conocidos, letra: True}) is False
                falla_f = evaluar(f, {**conocidos, letra: False}) is False
                if falla_v and falla_f:
                    return pasos, conocidos, nombre
                if falla_v or falla_f:
                    usados = {a: conocidos[a] for a in atomos_en(f) if a in conocidos}
                    regla = nombre_regla(f, conocidos)
                    conocidos[letra] = falla_f      # si con F falla, tiene que ser V
                    pasos.append((nombre, f, usados, letra, conocidos[letra], regla))
                    cambio = True
    return pasos, conocidos, None


# ─────────────────────────── PANTALLA ───────────────────────────

def titulo(texto):
    """Línea de título tipo:  ── Texto ─────────"""
    relleno = max(ANCHO_LINEA - len(texto) - 4, 2)
    return f"── {texto} " + "─" * relleno


def mostrar_bienvenida():
    marco = "═" * (ANCHO_LINEA - 2)
    print("╔" + marco + "╗")
    print("║" + "SISTEMAS EXPERTOS  ·  Motor de inferencia".center(ANCHO_LINEA - 2) + "║")
    print("╚" + marco + "╝")
    mostrar_ayuda()


def mostrar_ayuda():
    print()
    print(titulo("Instrucciones"))
    print("  1. Escribe una oración en lenguaje común y presiona Enter.")
    print("  2. El programa la pasa a minúsculas y la separa en tokens.")
    print("  3. Detecta conectores y átomos, y la agrega a la tabla.")
    print("  4. Escribe 'arbol' para construir el árbol semántico con")
    print("     todas las oraciones y ver qué es verdadero o falso.")
    print("  5. Termina una oración con '?' para preguntarle a la base,")
    print("     por ejemplo: ¿el piso está mojado?")
    print()
    print(titulo("Conectores reconocidos"))
    for simbolo, operacion, _, significado in CONECTORES.values():
        print(f"  {simbolo:<2} {operacion:<22} {significado}")
    print("     También: e (= y), u (= o), q si p, p solo si q, p implica q,")
    print("     p entonces q, p por lo tanto q, si p, q, es falso que p,")
    print("     y un 'no' en medio: «el piso no está mojado».")
    print()
    print(titulo("Agrupar"))
    print("  ( … )     agrupa:  no (llueve y hace frío)")
    print("  , y  , o  separa con más fuerza:  llueve o nieva, y hace frío")
    print("  \" … \"     texto literal, un solo átomo:  \"Juan y María\" llegan")
    print()
    print(titulo("Comandos"))
    print("  arbol      → árbol semántico, valores de verdad e inferencia")
    print("  inferir    → solo el encadenamiento hacia adelante")
    print("  historial  → ver la tabla acumulada")
    print("  reiniciar  → borrar todas las oraciones")
    print("  ayuda      → ver estas instrucciones")
    print("  salir      → terminar el programa")
    print("─" * ANCHO_LINEA)


def tabla_simple(encabezados, filas):
    """Tabla sencilla con bordes para listas de filas."""
    anchos = [max(len(str(x)) for x in col) for col in zip(encabezados, *filas)]

    def borde(izq, med, der):
        return izq + med.join("─" * (a + 2) for a in anchos) + der

    def fila(valores):
        return "│" + "│".join(f" {str(v):<{a}} " for v, a in zip(valores, anchos)) + "│"

    print(borde("┌", "┬", "┐"))
    print(fila(encabezados))
    print(borde("├", "┼", "┤"))
    for f in filas:
        print(fila(f))
    print(borde("└", "┴", "┘"))


def imprimir_tabla(registros):
    """Dibuja la tabla acumulada. Cada registro es un dict con:
    'oracion', 'atomos' (lista de (letra, frase)) y
    'filas' (lista de (operación, esquema, significado))."""
    encabezados = ["#", "Oración digitada", "Átomos",
                   "Operación lógica", "Esquema", "Significado"]
    max_oracion = 26
    max_atomo = 22

    # Cada registro es un bloque: una lista de líneas por columna
    grupos = []
    for reg in registros:
        oracion = textwrap.wrap(reg["oracion"], max_oracion) or [""]

        atomos = []  # cada átomo va en su propia línea
        for letra, frase in reg["atomos"]:
            atomos += textwrap.wrap(f"{letra} = {frase}", max_atomo,
                                    subsequent_indent="    ")
        atomos = atomos or ["—"]

        operaciones = [f[0] for f in reg["filas"]]
        esquemas = [f[1] for f in reg["filas"]]
        significados = [f[2] for f in reg["filas"]]
        grupos.append([[str(reg["n"])], oracion, atomos,
                       operaciones, esquemas, significados])

    # Anchos de columna
    anchos = [len(h) for h in encabezados]
    for grupo in grupos:
        for c, lineas in enumerate(grupo):
            anchos[c] = max(anchos[c], max(len(l) for l in lineas))

    def borde(izq, med, der):
        return izq + med.join("─" * (a + 2) for a in anchos) + der

    def fila(valores):
        return "│" + "│".join(f" {v:<{a}} " for v, a in zip(valores, anchos)) + "│"

    print(borde("┌", "┬", "┐"))
    print(fila(encabezados))
    for grupo in grupos:
        print(borde("├", "┼", "┤"))
        alto = max(len(lineas) for lineas in grupo)
        for r in range(alto):
            print(fila([lineas[r] if r < len(lineas) else "" for lineas in grupo]))
    print(borde("└", "┴", "┘"))


def procesar_oracion(oracion, atomos, n):
    """Analiza una oración (la número n) sin imprimir nada y devuelve su registro.
    Lo usan tanto la consola como la interfaz gráfica."""
    tokens, avisos = tokenizar(oracion)
    reg = {"n": n, "oracion": oracion.strip(), "tokens": tokens, "avisos": avisos,
           "ast": None, "error": None, "conectores": [], "atomos": [],
           "clase": None, "verdaderas": [], "falsas": []}

    # Los átomos son compartidos entre oraciones; si hay error no se guardan
    copia = atomos.copia()
    try:
        ast = parsear(tokens, copia)
    except ValueError as error:
        reg["error"] = str(error)
    else:
        atomos.actualizar(copia)
        reg["ast"] = ast
        reg["conectores"] = conectores_en(ast)
        reg["atomos"] = [(letra, atomos.frases[letra]) for letra in atomos_en(ast)]

        # ¿La sentencia es verdadera o falsa? Se buscan las ramas abiertas de
        # su árbol y del árbol de su negación.
        reg["verdaderas"] = modelos_de([ast])
        reg["falsas"] = modelos_de([neg(ast)])
        if reg["verdaderas"] and reg["falsas"]:
            reg["clase"] = "CONTINGENTE (puede ser verdadera o falsa)"
        elif reg["verdaderas"]:
            reg["clase"] = "TAUTOLOGÍA (siempre verdadera)"
        else:
            reg["clase"] = "CONTRADICCIÓN (siempre falsa)"

    # Filas para la tabla (una por conector de la fórmula)
    reg["filas"] = [CONECTORES[c][1:] for c in reg["conectores"]] \
        or [("Proposición simple", "p", "sin conector")]
    return reg


def analizar(oracion, atomos, n):
    """Analiza una oración (la número n), la muestra y devuelve su registro."""
    reg = procesar_oracion(oracion, atomos, n)

    print()
    print(titulo("Análisis"))
    print("  Minúsculas :", oracion.lower())
    print("  Tokens     :", " | ".join(reg["tokens"]))
    if reg["error"]:
        print("  ⚠ No se pudo construir la fórmula:", reg["error"])
    else:
        print("  Conectores :", ", ".join(f"{CONECTORES[c][0]} {CONECTORES[c][1]}"
                                         for c in reg["conectores"]) or "ninguno")
        for letra, frase in reg["atomos"]:
            print(f"  Átomo {letra:<3}  : {frase}")
        print("  Fórmula    :", formato(reg["ast"]))
        print("  Valor lógico:", reg["clase"])
        print("  Verdadera si:", " | ".join(condicion(m) for m in reg["verdaderas"]) or "nunca")
        print("  Falsa si    :", " | ".join(condicion(m) for m in reg["falsas"]) or "nunca")
    for aviso in reg["avisos"]:
        print("  ⚠", aviso)
    return reg


def mostrar_historial(registros):
    print()
    n = len(registros)
    print(titulo(f"Tabla acumulada ({n} {'oración' if n == 1 else 'oraciones'})"))
    if registros:
        imprimir_tabla(registros)
    else:
        print("  Aún no has digitado ninguna oración.")


def base_valida(registros):
    return [r for r in registros if r["ast"] is not None]


def mostrar_inferencia(base, atomos):
    """07 - Encadenamiento hacia adelante y conclusiones de cada átomo."""
    print()
    print(titulo("07 Inferencia (encadenamiento hacia adelante)"))
    formulas = [r["ast"] for r in base]
    pasos, conocidos, conflicto = encadenar([(f"R{r['n']}", r["ast"]) for r in base])

    if not pasos:
        print("  No hay hechos de los que partir: ninguna regla se pudo aplicar.")
    for i, (nombre, f, usados, letra, valor, regla) in enumerate(pasos, start=1):
        premisa = formato(f) + (f"  con {condicion(usados)}" if usados else "")
        print(f"  Paso {i}: [{nombre}] {regla}: {premisa}")
        print(f"          ⇒  {letra} = {'VERDADERO' if valor else 'FALSO'}"
              f"   ({atomos.frases[letra]})")
    if conflicto:
        print(f"  ✗ {conflicto} ya no puede cumplirse con lo deducido: hay contradicción.")
        return

    print("\n  Conclusiones:")
    filas = []
    for letra, frase in atomos.items():
        if letra in conocidos:
            valor = ("VERDADERO" if conocidos[letra] else "FALSO") + " (deducido paso a paso)"
        else:
            r = se_deduce(formulas, ("atomo", letra))
            if r is None:
                valor = "no se puede deducir"
            else:
                valor = ("VERDADERO" if r else "FALSO") + " (por el árbol semántico)"
        filas.append((letra, frase, valor))
    tabla_simple(["Átomo", "Significado", "Valor"], filas)


def mostrar_arbol(registros, atomos):
    """Base de conocimiento -> árbol semántico -> resultado -> inferencia."""
    base = base_valida(registros)
    if not base:
        print("\n  ⚠ Primero escribe al menos una oración válida.")
        return

    # 04 - Base de conocimiento
    print()
    print(titulo("04 Base de conocimiento"))
    ancho = max(len(formato(r["ast"])) for r in base)
    for r in base:
        tipo = "HECHO" if es_literal(r["ast"]) else "REGLA"
        print(f"  R{r['n']:<2} {tipo:<6} {formato(r['ast']):<{ancho}}   «{r['oracion']}»")
    print("\n  Átomos:")
    for letra, frase in atomos.items():
        print(f"    {letra} = {frase}")

    # 05 - Árbol semántico
    print()
    print(titulo("05 Árbol semántico"))
    print("  1. Suponer todas las reglas verdaderas.")
    print("  2. Descomponer: A ⇒ B  se divide en  ~A | B.")
    print("  3. Si una rama tiene X y ~X, se cierra ✗.")
    print("  4. Las ramas abiertas ✓ son las condiciones válidas.")
    print()
    raiz = Nodo("  |  ".join(f"R{r['n']}: {formato(r['ast'])}" for r in base))
    modelos = []
    expandir(raiz, [(r["ast"], f"R{r['n']}") for r in base], {}, modelos)
    print(f"  Raíz: {raiz.etiqueta}")
    for nota in raiz.notas:
        print(f"    · {nota}")
    if raiz.estado == "cerrada":
        print(f"    ✗ CERRADA ({raiz.detalle})")
    elif raiz.estado == "abierta":      # solo hechos: la raíz misma es la rama
        print("    ✓ ABIERTA")
    dibujar_arbol(raiz)

    # 06 - Resultado
    print()
    print(titulo("06 Resultado"))
    if not modelos:
        print("  ✗ BASE DE CONOCIMIENTO INCONSISTENTE")
        print("    Todas las ramas se cerraron: las oraciones no pueden ser")
        print("    verdaderas al mismo tiempo.")
        return
    print(f"  ✓ MODELO ENCONTRADO · SATISFACIBLE  ({len(modelos)} "
          f"{'modelo' if len(modelos) == 1 else 'modelos'})")
    for i, modelo in enumerate(modelos, start=1):
        print(f"\n  Modelo {i} (rama abierta): todas las reglas se cumplen con")
        filas = []
        for letra, frase in atomos.items():
            if letra in modelo:
                valor = "VERDADERO" if modelo[letra] else "FALSO"
            else:
                valor = "indiferente (V o F)"
            filas.append((letra, frase, valor))
        tabla_simple(["Átomo", "Significado", "Valor"], filas)

    # 07 - Inferencia
    mostrar_inferencia(base, atomos)


def comando_inferir(registros, atomos):
    base = base_valida(registros)
    if not base:
        print("\n  ⚠ Primero escribe al menos una oración válida.")
    elif not modelos_de([r["ast"] for r in base]):
        print("\n  ✗ La base de conocimiento es inconsistente: no se puede inferir.")
    else:
        mostrar_inferencia(base, atomos)


def es_pregunta(entrada):
    return entrada.endswith("?") or entrada.startswith("¿")


def consultar(pregunta, registros, atomos):
    """Responde una pregunta con la base de conocimiento (no la agrega)."""
    tokens, avisos = tokenizar(pregunta)
    print()
    print(titulo("Pregunta"))
    copia = atomos.copia()   # los átomos nuevos de la pregunta no se guardan
    try:
        f = parsear(tokens, copia)
    except ValueError as error:
        print("  ⚠ No se pudo construir la fórmula:", error)
        return
    for aviso in avisos:
        print("  ⚠", aviso)
    for letra in atomos_en(f):
        nuevo = "" if letra in atomos.frases else "   (no aparece en la base)"
        print(f"  Átomo {letra:<3}  : {copia.frases[letra]}{nuevo}")
    print("  Fórmula    :", formato(f))

    base = [r["ast"] for r in base_valida(registros)]
    if not base:
        print("  ⚠ La base de conocimiento está vacía; escribe primero algunas oraciones.")
        return
    if not modelos_de(base):
        print("  ✗ La base es inconsistente: de ella se deduce cualquier cosa.")
        return
    r = se_deduce(base, f)
    if r is True:
        print("  ✓ SÍ. Es VERDADERO: se deduce de la base de conocimiento.")
    elif r is False:
        print("  ✗ NO. Es FALSO: la base de conocimiento implica lo contrario.")
    else:
        print("  ? NO SE SABE: la base no alcanza para decidirlo (puede ser V o F).")


def main():
    mostrar_bienvenida()
    registros = []      # oraciones digitadas (tabla y base de conocimiento)
    atomos = Atomos()   # frase -> letra, compartido por todas las oraciones

    while True:
        try:
            entrada = input(f"\nOración #{len(registros) + 1} ➜ ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        comando = sin_acentos(entrada.lower())
        if comando == "salir":
            break
        if comando == "ayuda":
            mostrar_ayuda()
            continue
        if comando == "historial":
            mostrar_historial(registros)
            continue
        if comando == "arbol":
            mostrar_arbol(registros, atomos)
            continue
        if comando == "inferir":
            comando_inferir(registros, atomos)
            continue
        if comando == "reiniciar":
            registros.clear()
            atomos.clear()
            print("  ✓ Se borraron todas las oraciones y átomos.")
            continue
        if not tokenizar(entrada)[0]:
            print("  ⚠ Escribe una oración para analizar.")
            continue
        if es_pregunta(entrada):
            consultar(entrada, registros, atomos)
            continue

        reg = analizar(entrada, atomos, len(registros) + 1)
        if reg["error"]:
            # En la consola no hay forma de quitarla después: no se guarda
            print("  La oración no se agregó; corrígela y vuelve a escribirla.")
            continue
        registros.append(reg)
        mostrar_historial(registros)
        print("\n  Tip: escribe 'arbol' para ver el árbol semántico.")

    print("\nResumen final")
    mostrar_historial(registros)
    print("\n¡Hasta luego!")


if __name__ == "__main__":
    main()
