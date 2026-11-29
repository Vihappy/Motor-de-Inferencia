# Motor de Inferencia · Conectores lógicos

Proyecto de **Sistemas Expertos**. El programa recibe oraciones escritas en lenguaje común (español), identifica sus **conectores lógicos** y sus **proposiciones simples (átomos)**, las traduce a **fórmulas de lógica proposicional** y, con el método del **árbol semántico (tableau)**, determina qué es verdadero o falso.

```
Texto → Tokens → Conectores → Átomos → Fórmula → Árbol semántico → Ramas abiertas/cerradas → Inferencia
```

Se puede usar de dos formas:

| Archivo | Qué es |
|---|---|
| `Motor Inferencia.py` | El motor y su versión de **consola** |
| `Interfaz.py` | **Interfaz gráfica** (ventana) que usa el mismo motor |

---

## Requisitos

- **Python 3.8 o superior**.
- No necesita instalar librerías: solo usa la biblioteca estándar (`tkinter` ya viene incluido con Python en Windows).

## Cómo ejecutarlo

**Interfaz gráfica:**

```powershell
python Interfaz.py
```

**Consola:**

```powershell
python "Motor Inferencia.py"
```

> `Interfaz.py` carga `Motor Inferencia.py`, así que ambos archivos deben estar en la misma carpeta.

---

## Conectores reconocidos

| Símbolo | Operación lógica | Esquema | En español |
|:---:|---|:---:|---|
| ∧ | Conjunción | p ∧ q | p **y** q · p **e** q |
| ∨ | Disyunción | p ∨ q | p **o** q · p **u** q |
| Δ | Disyunción exclusiva | p Δ q | **o** p **o** q |
| ⇒ | Condicional | p ⇒ q | **si** p **entonces** q · **si** p**,** q · q **si** p · p **solo si** q · p **implica** q · p **entonces** q · p **por lo tanto** q |
| ↔ | Bicondicional | p ↔ q | p **si y solo si** q |
| ~ | Negación | ~p | **no** p · el piso **no** está mojado · **es falso que** p · **no es cierto que** p |

### Agrupar ideas

| Escritura | Efecto | Ejemplo | Fórmula |
|---|---|---|---|
| `( … )` | Agrupa | `no (llueve y hace frío)` | ~(p ∧ q) |
| `, y` / `, o` | Separa con más fuerza | `llueve o nieva, y hace frío` | (p ∨ q) ∧ r |
| `"…"` o `«…»` | Texto literal, un solo átomo | `"Juan y María" llegan` | p |

- Los **átomos** se comparten entre oraciones: la misma frase siempre recibe la misma letra (p, q, r…), sin importar mayúsculas ni acentos (`está` = `esta`).
- Dos **nombres propios** unidos por "y"/"o" se toman como un solo sujeto (`Juan y María llegan`). Si eran dos ideas, sepáralas con coma: `Llueve, y Pedro corre`.

---

## Qué hace con las oraciones

1. **Tokeniza:** pasa a minúsculas y separa en palabras, comas y paréntesis.
2. **Construye la fórmula** respetando la precedencia (de menor a mayor):
   `, y / , o` → `es falso que` → `↔` → `⇒` → `Δ` → `∨` → `∧` → `~`
3. **Clasifica cada oración** como *tautología*, *contradicción* o *contingente*, e indica con qué valores es verdadera y con cuáles es falsa.
4. **Base de conocimiento:** todas las oraciones válidas se guardan como reglas `R1, R2…` (HECHO si es un átomo o su negación, REGLA en otro caso).
5. **Árbol semántico:** supone verdaderas todas las reglas y las descompone:
   - Sin ramificar (α): `A ∧ B`, `~(A ∨ B)`, `~(A ⇒ B)`, `~~A`
   - Ramificando (β): `A ∨ B`, `A ⇒ B` (→ `~A | B`), `A ↔ B`, `A Δ B`, `~(A ∧ B)`…
   - Una rama con **X y ~X** se **cierra ✗**; las que quedan **abiertas ✓** son los modelos.
6. **Resultado:** si hay al menos una rama abierta la base es **SATISFACIBLE**; si todas se cierran es **INCONSISTENTE**.
7. **Inferencia (encadenamiento hacia adelante):** parte de los hechos y aplica *modus ponens*, *modus tollens*, *silogismo disyuntivo*, *simplificación*, etc., mostrando cada paso. Lo que no se alcanza paso a paso se completa con el árbol semántico.
8. **Preguntas:** una oración que termina en `?` (o empieza con `¿`) no se agrega a la base; se responde **SÍ**, **NO** o **NO SE SABE** según lo que se deduce.

---

## Interfaz gráfica

Al escribir una oración y presionar **Enter**, la ventana muestra:

- **Análisis de la oración:** tokens, conectores, átomos, fórmula y valor lógico (o la respuesta a una pregunta).
- **Tabla de equivalencias:** cada oración con sus átomos, operación lógica, esquema y significado.
- **Fórmulas (base de conocimiento)** y tabla de **átomos**.
- **Árbol semántico** dibujado: ramas cerradas en rojo ✗ (con el motivo) y abiertas en verde ✓, numeradas. Tiene desplazamiento y botones **A− / A+** para el tamaño.
- **Resultado:** total de ramas, abiertas y cerradas, y el veredicto. Pestañas de **Ramas** (camino y estado de cada una), **Modelos** (valores V/F por rama abierta) e **Inferencia paso a paso**.

Botones: **Analizar**, **Quitar seleccionada**, **Reiniciar** y **Cargar ejemplo**.

## Comandos de la consola

| Comando | Acción |
|---|---|
| `arbol` | Base de conocimiento, árbol semántico, resultado e inferencia |
| `inferir` | Solo el encadenamiento hacia adelante |
| `historial` | Tabla acumulada de oraciones |
| `reiniciar` | Borra todas las oraciones y átomos |
| `ayuda` | Muestra las instrucciones |
| `salir` | Termina el programa |

---

## Ejemplo

Oraciones:

```
si llueve entonces el piso está mojado
Llueve
si el piso está mojado, me resbalo
llueve o hace sol
```

Base de conocimiento:

```
R1  REGLA  p ⇒ q     p = llueve
R2  HECHO  p         q = el piso está mojado
R3  REGLA  q ⇒ r     r = me resbalo
R4  REGLA  p ∨ s     s = hace sol
```

Árbol semántico:

```
Raíz: R1: p ⇒ q | R2: p | R3: q ⇒ r | R4: p ∨ s
├─[R1] ~p   ✗ CERRADA (p y ~p)
└─[R1] q
   ├─[R3] ~q   ✗ CERRADA (q y ~q)
   └─[R3] r
      ├─[R4] p   ✓ ABIERTA
      └─[R4] s   ✓ ABIERTA
```

Resultado: **4 ramas · 2 abiertas · 2 cerradas → SATISFACIBLE**

Inferencia:

```
Paso 1: [R2] Hecho: p                     ⇒ p = VERDADERO  (llueve)
Paso 2: [R1] Modus ponens: p ⇒ q con p=V  ⇒ q = VERDADERO  (el piso está mojado)
Paso 3: [R3] Modus ponens: q ⇒ r con q=V  ⇒ r = VERDADERO  (me resbalo)
```

Pregunta `¿me resbalo?` → **SÍ, es verdadero**. Si además se agrega `el piso no está mojado`, todas las ramas se cierran y la base queda **INCONSISTENTE**.

---

## Limitaciones conocidas

- Sujetos compuestos con sustantivos comunes (`padre e hijo trabajan`) se dividen en dos átomos; usa comillas para mantenerlos juntos.
- Como la primera palabra siempre lleva mayúscula, `Llueve y Pedro corre` se toma como dos nombres propios; usa coma: `Llueve, y Pedro corre`.
- `si p q` sin coma ni "entonces" se marca como error, porque no se sabe dónde termina la condición.
- El árbol semántico crece de forma exponencial con muchas disyunciones o condicionales.
