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
| `voz.py` | **Interfaz de voz**: dictar por micrófono y escuchar las respuestas |
| `requirements.txt` | Paquetes de voz |

> **3er parcial** (rama `3er-parcial`): encadenamiento **hacia adelante** con el orden en
> que se dispara cada regla, encadenamiento **hacia atrás** a partir de una META e
> **interfaz de voz**.
>
> - Guía rápida: [Cómo usar los dos encadenamientos y la voz](#guía-rápida-del-3er-parcial)
> - Detalle: [Extensiones del 3er parcial](#extensiones-del-3er-parcial)
> - 🎥 **Video de demostración:** _(pegar aquí el enlace del video)_

---

## Instalación

1. Instala **Python 3.8 o superior** desde [python.org](https://www.python.org/downloads/). Se probó con Python 3.15 en Windows 11.
2. Descarga el proyecto en la rama del 3er parcial:

```powershell
git clone --branch 3er-parcial https://github.com/Vihappy/Motor-de-Inferencia.git
cd Motor-de-Inferencia
```

3. Instala los paquetes de voz. Solo hacen falta para la voz; sin ellos todo lo demás funciona:

```powershell
python -m pip install -r requirements.txt
```

4. Ejecuta la interfaz gráfica:

```powershell
python Interfaz.py
```

> Si al pulsar **🎤 Dictar** aparece *"Faltan paquetes de voz"*, los paquetes se
> instalaron en otro Python. Instálalos con el mismo `python` con el que abres el
> programa (`python -m pip install -r requirements.txt`).

## Requisitos

- **Python 3.8 o superior**.
- El motor no necesita librerías: solo usa la biblioteca estándar (`tkinter` ya viene incluido con Python en Windows).
- La **voz** es opcional y necesita estos paquetes (si faltan, todo lo demás funciona igual):

```powershell
python -m pip install -r requirements.txt
```

  - `SpeechRecognition` pasa la voz a texto con el servicio gratuito de Google (**necesita internet**).
  - `sounddevice` graba el micrófono. Se usa en lugar de PyAudio porque PyAudio no tiene versión para Python 3.15.
  - `pyttsx3` **2.91** lee las respuestas con las voces de Windows. La 2.99 se queda colgada al hablar por segunda vez.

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
8. **Preguntas (metas):** una oración que termina en `?` (o empieza con `¿`) no se agrega a la base; se responde con **encadenamiento hacia atrás**: **SÍ**, **NO** o **NO SE PUEDE DEMOSTRAR**.

---

## Interfaz gráfica

Al escribir una oración y presionar **Enter**, la ventana muestra:

- **Análisis de la oración:** tokens, conectores, átomos, fórmula y valor lógico (o la respuesta a una pregunta).
- **Tabla de equivalencias:** cada oración con sus átomos, operación lógica, esquema y significado.
- **Fórmulas (base de conocimiento)** y tabla de **átomos**.
- **Árbol semántico** dibujado: ramas cerradas en rojo ✗ (con el motivo) y abiertas en verde ✓, numeradas. Tiene desplazamiento y botones **A− / A+** para el tamaño.
- **Resultado:** total de ramas, abiertas y cerradas, y el veredicto. Tiene cuatro pestañas:
  - **Ramas:** camino y estado de cada una.
  - **Modelos:** valores V/F de cada rama abierta.
  - **Hacia adelante ⟶:** el orden en que se dispara cada regla.
  - **Hacia atrás ⟵:** la meta con sus submetas.

Botones: **Analizar**, **Demostrar meta ⟵** (toma lo escrito como meta aunque no lleve `?`), **🎤 Dictar**, la casilla **🔊 Responder en voz**, **Quitar seleccionada**, **Reiniciar** y **Cargar ejemplo**.

## Comandos de la consola

| Comando | Acción |
|---|---|
| `arbol` | Base de conocimiento, árbol semántico, resultado e inferencia |
| `adelante` | Encadenamiento hacia adelante (también `inferir`) |
| `atras META` | Encadenamiento hacia atrás; igual que escribir `¿META?` |
| `voz` | Dictar una oración, meta o comando; la respuesta se dice en voz |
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

Encadenamiento hacia adelante:

```
1. R2 se dispara porque es un hecho → p = V   [Hecho]          (llueve)
2. R1 se dispara porque p es V → q = V        [Modus ponens]   (el piso está mojado)
3. R3 se dispara porque q es V → r = V        [Modus ponens]   (me resbalo)
```

Pregunta `¿me resbalo?` → **SÍ, es verdadero**. Si además se agrega `el piso no está mojado`, todas las ramas se cierran y la base queda **INCONSISTENTE**.

---

## Guía rápida del 3er parcial

Un ejemplo completo para probar todo. Pulsa **Reiniciar** y escribe cada línea (o díctala con **🎤 Dictar**):

```
si suena la alarma entonces me despierto
si me despierto y hay transporte entonces llego a tiempo
si llego a tiempo entonces voy a trabajar
si llueve entonces no hay transporte
suena la alarma
hay transporte
```

**Encadenamiento hacia adelante.** Pestaña **Hacia adelante ⟶** (consola: `adelante`; voz: *"hacia adelante"*):

```
1. R5 se dispara porque es un hecho → p = V          [Hecho]          (suena la alarma)
2. R6 se dispara porque es un hecho → r = V          [Hecho]          (hay transporte)
3. R1 se dispara porque p es V → q = V               [Modus ponens]   (me despierto)
4. R2 se dispara porque q es V y r es V → s = V      [Modus ponens]   (llego a tiempo)
5. R3 se dispara porque s es V → t = V               [Modus ponens]   (voy a trabajar)
6. R4 se dispara porque r es V → u = F               [Modus tollens]  (llueve)
```

**Encadenamiento hacia atrás.** Meta `¿voy a trabajar?` (voz: *"pregunta si voy a trabajar"*). Resultado en la pestaña **Hacia atrás ⟵**:

```
✓ t = V  (voy a trabajar)   ← R3: s ⇒ t   (submeta: s = V)
   ✓ s = V  (llego a tiempo)   ← R2: (q ∧ r) ⇒ s   (submeta: q = V, r = V)
      ✓ q = V  (me despierto)   ← R1: p ⇒ q   (submeta: p = V)
         ✓ p = V  (suena la alarma)   ← R5: p   [HECHO]
      ✓ r = V  (hay transporte)   ← R6: r   [HECHO]
✓ SÍ. Es VERDADERO: se demuestra con una cadena de reglas.
```

| Meta | Escrita | Por voz | Respuesta |
|---|---|---|---|
| ¿Voy a trabajar? | `¿voy a trabajar?` | *"pregunta si voy a trabajar"* | **SÍ**: alarma → me despierto → (+ transporte) llego a tiempo → voy a trabajar |
| ¿Llueve? | `¿llueve?` | *"pregunta si llueve"* | **NO**, por *modus tollens*: hay transporte, así que no llueve |
| Meta compuesta | `¿me despierto y llego a tiempo?` | *"pregunta si me despierto y llego a tiempo"* | **SÍ**: demuestra las dos partes |

**Voz.** Con **🔊 Responder en voz** activado, la respuesta se escucha, por ejemplo:

> "Sí. Suena la alarma es un hecho; por la regla 1, me despierto; hay transporte es un hecho; por la regla 2, llego a tiempo; por la regla 3, voy a trabajar."

**Contradicción.** Si agregas `llueve`, todas las ramas del árbol se cierran y la base queda **INCONSISTENTE**.

## Extensiones del 3er parcial

### 1. Encadenamiento hacia ADELANTE

A partir de los **hechos**, se recorren las reglas una y otra vez; cada vez que una regla
permite fijar el valor de un átomo, **se dispara**. Se repite hasta que ya no se deduce nada
nuevo, y se muestra el orden:

```
1. R2 se dispara porque es un hecho → p = V   [Hecho]           (llueve)
2. R1 se dispara porque p es V → q = V        [Modus ponens]    (el piso está mojado)
3. R3 se dispara porque q es V → r = V        [Modus ponens]    (me resbalo)
4. R5 se dispara porque r es V → t = F        [Modus ponens]    (voy a trabajar)

Reglas que no se dispararon:
  R4: p ∨ s   ya se cumple con lo deducido; no aporta nada nuevo
```

Además de *modus ponens* reconoce *modus tollens*, *silogismo disyuntivo*, *simplificación*,
bicondicional y disyunción exclusiva. Consola: `adelante`. Ventana: pestaña **Hacia adelante**.

### 2. Encadenamiento hacia ATRÁS

El usuario da una **META** (`¿voy a trabajar?`). El sistema busca una regla que la concluya;
lo que esa regla necesita se vuelve una **submeta**, y así hasta llegar a los hechos:

```
Meta: ¿me resbalo?   r

✓ r = V  (me resbalo)   ← R3: q ⇒ r   (submeta: q = V)
   ✓ q = V  (el piso está mojado)   ← R1: p ⇒ q   (submeta: p = V)
      ✓ p = V  (llueve)   ← R2: p   [HECHO]

✓ SÍ. Es VERDADERO: se demuestra con una cadena de reglas.
```

- Cada regla se pasa a **cláusulas**. Por ejemplo, `p ⇒ q` es `~p ∨ q`: para demostrar `q` hace falta `p` (*modus ponens*), y para demostrar `~p` hace falta `~q` (*modus tollens*).
- Si la meta no se demuestra, se intenta demostrar **lo contrario**. Con la regla `si me resbalo, no voy a trabajar`, la meta `¿voy a trabajar?` se responde **NO** y se muestra la cadena que lo justifica.
- Si no hay cadena, se muestran los intentos fallidos (✗) y por qué fallaron.
- Las metas compuestas también funcionan: `¿llueve y me resbalo?` exige demostrar las dos partes, y `¿llueve o nieva?` basta con una.
- Hay casos que se deducen **por casos** y no con una cadena, por ejemplo `p ∨ q`, `p ⇒ r`, `q ⇒ r` ⊢ `r`. Ahí lo confirma el árbol semántico y la respuesta lo dice.
- Se detectan los ciclos (`p ⇒ q`, `q ⇒ p`) para no buscar sin fin.

Consola: `¿META?` o `atras META`. Ventana: escribir `¿META?` o usar **Demostrar meta ⟵**; la cadena aparece en la pestaña **Hacia atrás**.

### 3. Interfaz de VOZ

- **Ventana:** botón **🎤 Dictar**. Escucha en segundo plano y la ventana no se congela. Con **🔊 Responder en voz** activado, dice la respuesta.
- **Consola:** comando `voz`.

| Lo que se dice | Qué hace |
|---|---|
| `si llueve entonces el piso está mojado` | Agrega la regla y lo confirma en voz |
| `llueve` | Agrega el hecho |
| `pregunta si me resbalo` (o `pregúntame …`, `meta …`, `demuestra que …`) | Meta: encadenamiento hacia atrás |
| `hacia adelante` | Dice todo lo que se deduce de los hechos |
| `reiniciar` | Borra la base |

Respuesta hablada de una meta, de los hechos a la conclusión:

> "Sí. Llueve es un hecho; por la regla 1, el piso está mojado; por la regla 3, me resbalo."

Al hablar no se dicen comas, así que las reglas se dictan con **«entonces»**: `si llueve entonces me mojo`.
Para preguntar se empieza con **«pregunta si …»**, porque en voz no hay signos `¿?`.

Cómo funciona la voz por dentro:
1. `sounddevice` graba el micrófono. Primero mide el ruido del cuarto y deja de grabar cuando te callas un segundo.
2. `SpeechRecognition` envía el audio a Google (`es-MX`) y recibe el texto.
3. `voz.interpretar_dictado()` decide si es una oración, una meta o un comando.
4. El motor responde y `pyttsx3` lo lee con la voz de Windows en español.

## Limitaciones conocidas

- Sujetos compuestos con sustantivos comunes (`padre e hijo trabajan`) se dividen en dos átomos; usa comillas para mantenerlos juntos.
- Como la primera palabra siempre lleva mayúscula, `Llueve y Pedro corre` se toma como dos nombres propios; usa coma: `Llueve, y Pedro corre`.
- `si p q` sin coma ni "entonces" se marca como error, porque no se sabe dónde termina la condición.
- El árbol semántico crece de forma exponencial con muchas disyunciones o condicionales.
- El reconocimiento de voz necesita internet, porque usa el servicio gratuito de Google.
