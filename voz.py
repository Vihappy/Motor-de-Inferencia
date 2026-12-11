"""
Sistemas Expertos - Interfaz de voz del motor de inferencia
  · escuchar(): graba del micrófono y lo pasa a texto (SpeechRecognition).
  · Locutor: lee las respuestas en voz alta (pyttsx3).
  · interpretar_dictado(): decide si lo dictado es una oración, una pregunta
    (meta) o un comando, porque al hablar no se escriben '¿?'.

Paquetes:  python -m pip install SpeechRecognition pyttsx3 sounddevice
(PyAudio no tiene versión para Python 3.15, por eso el micrófono se graba con
sounddevice y el audio se le entrega a SpeechRecognition.)
El reconocimiento usa el servicio gratuito de Google: necesita internet.
"""
import array
import math
import queue
import threading
import time
import unicodedata

IDIOMA = "es-MX"
FRECUENCIA = 16000          # muestras por segundo (lo que pide el reconocedor)
BLOQUE = 0.05               # segundos por bloque leído del micrófono


class ErrorVoz(Exception):
    """Un problema con el micrófono, el reconocimiento o los paquetes."""


def disponible():
    """(True, '') si están los paquetes de voz; si no, (False, motivo)."""
    faltan = []
    for modulo, paquete in (("speech_recognition", "SpeechRecognition"),
                            ("sounddevice", "sounddevice"), ("pyttsx3", "pyttsx3")):
        try:
            __import__(modulo)
        except Exception:
            faltan.append(paquete)
    if faltan:
        return False, ("Faltan paquetes de voz. Instálalos con:\n"
                       "python -m pip install " + " ".join(faltan))
    try:
        from importlib.metadata import version
        if version("pyttsx3").startswith("2.99"):
            return False, ("pyttsx3 2.99 se queda colgado al hablar por segunda vez en "
                           "Windows. Instala la 2.91:\npython -m pip install pyttsx3==2.91")
    except Exception:
        pass
    return True, ""


# ─────────────────────────── VOZ → TEXTO ───────────────────────────

def _volumen(datos):
    muestras = array.array("h", datos)
    if not muestras:
        return 0.0
    return math.sqrt(sum(m * m for m in muestras) / len(muestras))


def grabar(max_segundos=10, silencio_final=1.2, espera_inicio=8, al_oir=None,
           al_nivel=None):
    """Graba hasta que la persona deja de hablar. Devuelve bytes PCM de 16 bits.
    Primero mide el ruido del cuarto para saber qué cuenta como voz.
    al_nivel(0..1) recibe el volumen de cada bloque (para un medidor)."""
    import sounddevice as sd

    por_bloque = int(FRECUENCIA * BLOQUE)
    audio, hablando, silencio, inicio = [], False, 0.0, time.time()
    previo = []                     # lo último antes de detectar voz (no cortar la 1ª sílaba)
    try:
        with sd.RawInputStream(samplerate=FRECUENCIA, channels=1, dtype="int16",
                               blocksize=por_bloque) as microfono:
            ruido = [_volumen(bytes(microfono.read(por_bloque)[0])) for _ in range(6)]
            # Umbral relativo al ruido del cuarto: los micrófonos de laptop captan bajo
            umbral = max(120.0, 4.0 * (sum(ruido) / len(ruido)))
            while True:
                datos = bytes(microfono.read(por_bloque)[0])
                nivel = _volumen(datos)
                if al_nivel:
                    al_nivel(min(1.0, nivel / (umbral * 6)))
                fuerte = nivel > umbral
                if fuerte and not hablando:
                    hablando = True
                    audio.extend(previo)
                    if al_oir:
                        al_oir()
                if not hablando:
                    previo = (previo + [datos])[-6:]
                if hablando:
                    audio.append(datos)
                    silencio = 0.0 if fuerte else silencio + BLOQUE
                    if silencio >= silencio_final:
                        break
                    if len(audio) * BLOQUE >= max_segundos:
                        break
                elif time.time() - inicio > espera_inicio:
                    raise ErrorVoz("No escuché nada. Revisa el micrófono e inténtalo otra vez.")
    except ErrorVoz:
        raise
    except Exception as error:
        raise ErrorVoz(f"No se pudo usar el micrófono: {error}") from error
    return b"".join(audio)


def escuchar(al_oir=None, al_nivel=None):
    """Escucha una frase por el micrófono y la devuelve como texto."""
    ok, motivo = disponible()
    if not ok:
        raise ErrorVoz(motivo)
    import speech_recognition as sr

    datos = grabar(al_oir=al_oir, al_nivel=al_nivel)
    reconocedor = sr.Recognizer()
    try:
        return reconocedor.recognize_google(sr.AudioData(datos, FRECUENCIA, 2),
                                            language=IDIOMA)
    except sr.UnknownValueError:
        raise ErrorVoz("No entendí lo que dijiste. Habla claro y cerca del micrófono.")
    except sr.RequestError as error:
        raise ErrorVoz("No se pudo conectar al reconocimiento de voz "
                       f"(¿hay internet?): {error}") from error


# ─────────────────────────── TEXTO → VOZ ───────────────────────────

class Locutor:
    """Habla en un hilo aparte para no congelar la ventana. Las frases se
    dicen en orden; decir() regresa de inmediato."""

    def __init__(self):
        self._cola = queue.Queue()
        self._hilo = None

    def decir(self, texto):
        if not texto:
            return
        if self._hilo is None or not self._hilo.is_alive():
            self._hilo = threading.Thread(target=self._trabajar, daemon=True)
            self._hilo.start()
        self._cola.put(limpiar_para_voz(texto))

    def _trabajar(self):
        try:
            import comtypes                 # pyttsx3 usa COM de Windows en este hilo
            comtypes.CoInitialize()
        except Exception:
            pass
        while True:
            texto = self._cola.get()
            try:
                hablar_ahora(texto)
            except Exception:
                pass                        # sin bocinas o sin voz: no detiene el programa


def hablar_ahora(texto):
    """Dice el texto y espera a que termine (para la consola)."""
    import pyttsx3

    motor = pyttsx3.init()
    for voz in motor.getProperty("voices"):
        if "spanish" in voz.name.lower() or any("es" in str(l).lower()
                                                 for l in (voz.languages or [])):
            motor.setProperty("voice", voz.id)
            if "mexico" in voz.name.lower():
                break
    motor.setProperty("rate", 175)
    motor.say(limpiar_para_voz(texto))
    motor.runAndWait()
    motor.stop()


SIMBOLOS_HABLADOS = {"∧": " y ", "∨": " o ", "⇒": " implica ", "↔": " si y solo si ",
                     "Δ": " o exclusivo ", "~": " no ", "✓": "", "✗": "", "→": ", "}


def limpiar_para_voz(texto):
    for simbolo, palabra in SIMBOLOS_HABLADOS.items():
        texto = texto.replace(simbolo, palabra)
    return " ".join(texto.split())


# ─────────────────────────── ¿QUÉ SE DICTÓ? ───────────────────────────

def _simple(texto):
    sin = "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                  if unicodedata.category(c) != "Mn")
    return " ".join(sin.replace(",", " ").replace(".", " ").split())


COMANDOS = {
    "arbol": "arbol", "arbol semantico": "arbol", "muestra el arbol": "arbol",
    "adelante": "adelante", "hacia adelante": "adelante", "inferir": "adelante",
    "encadenamiento hacia adelante": "adelante", "que puedes deducir": "adelante",
    "que se deduce": "adelante",
    "reiniciar": "reiniciar", "borrar todo": "reiniciar",
    "historial": "historial", "ayuda": "ayuda",
}
# Formas de empezar una META por voz. Google a veces junta «pregunta me …» en
# «pregúntame …», por eso también se aceptan las formas pegadas.
INICIO_PREGUNTA = ("demuestra que", "demostrar que", "preguntame", "preguntale",
                   "preguntar", "pregunta", "consulta", "meta")
NEXOS = ("que", "si")            # «pregunta si llueve», «pregunta que …»


def interpretar_dictado(texto, frases=()):
    """Devuelve (tipo, contenido): ('comando', nombre), ('pregunta', texto?)
    u ('oracion', texto). Para preguntar en voz se dice «pregunta …»
    (por ejemplo «pregunta si me resbalo» o «pregunta me resbalo»).
    'frases' son los átomos ya conocidos; sirven para saber si el «me» de
    «pregúntame …» es parte de la meta («me resbalo») o no."""
    texto = texto.strip()
    simple = _simple(texto)
    if simple in COMANDOS:
        return "comando", COMANDOS[simple]
    if texto.startswith("¿") or texto.endswith("?"):
        return "pregunta", texto
    palabras = texto.split()
    for inicio in INICIO_PREGUNTA:
        n = len(inicio.split())
        if _simple(" ".join(palabras[:n])) != inicio or len(palabras) <= n:
            continue
        resto = palabras[n:]
        hubo_nexo = _simple(resto[0]) in NEXOS and len(resto) > 1
        if hubo_nexo:
            resto = resto[1:]
        meta = " ".join(resto)
        if inicio == "preguntame":
            # «pregúntame resbaló» viene de «pregunta me resbalo»: el «me» es de la
            # meta, salvo que diga «pregúntame si …» o que la meta ya se conozca así.
            conocidas = {_simple(f) for f in frases}
            con_me = "me " + meta
            if _simple(con_me) in conocidas or (not hubo_nexo
                                                 and _simple(meta) not in conocidas):
                meta = con_me
        return "pregunta", meta + "?"
    return "oracion", texto
