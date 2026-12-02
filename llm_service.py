import os
import json
from dotenv import load_dotenv
from groq import Groq
from prompts import SYSTEM_PROMPT_ITINERARIO

load_dotenv()
groq_key = os.getenv("GROQ_API_KEY")

if not groq_key:
    raise ValueError("¡No se ha podido leer GROQ_API_KEY! Comprueba el archivo .env")

client = Groq(api_key=groq_key)


def _formatear_historial(historial: list) -> str: #texto leible para el LLM
 
    if not historial:
        return "Sin conversación previa."
    lineas = []
    for msg in historial[-8:]:
        rol = "Usuario" if msg["role"] == "user" else "Nexa"
        lineas.append(f"{rol}: {msg['content']}")
    return "\n".join(lineas)


def generar_itinerario(peticion_libre: str) -> dict: 

#genera un itinerario a partir de texto libre y devuelve un diccionario validado (Groq lo valida y devuelve un JSON, lo puede modificar el usuario con la función modificar_itinerario)

    try:
        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Eres un asistente de viajes experto. Genera un itinerario estructurado en JSON "
                        "a partir de la petición libre del usuario. Deduce el destino, los días y cualquier "
                        "preferencia explícita que mencione.\n\n"
                        f"{SYSTEM_PROMPT_ITINERARIO}"
                    )
                },
                {
                    "role": "user",
                    "content": peticion_libre
                }
            ],
            model="openai/gpt-oss-120b",
            response_format={"type": "json_object"},
            temperature=0.3
        )

        respuesta_cruda = chat_completion.choices[0].message.content
        return json.loads(respuesta_cruda)

    except json.JSONDecodeError:
        print("Error: Groq no devolvió un JSON válido.")
        return None
    except Exception as e:
        print(f"Error de conexión con Groq: {e}")
        return None


def modificar_itinerario(itinerario_actual: dict, peticion_cambio: str, historial: list = None) -> dict: 

#recibe JSON de la ruta actual, petición de cambio y el historial reciente para resolver referencias como 'añade el primer restaurante que me dijiste al Día 1'

    try:
        itinerario_str = json.dumps(itinerario_actual, ensure_ascii=False) #dumps convierte el diccionario en un string JSON
        bloque_historial = _formatear_historial(historial)

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Eres Nexa, un asistente de viajes experto. El usuario ya tiene un itinerario en formato JSON "
                        "y quiere realizar un ajuste sobre él (añadir una parada, cambiar un sitio, mover algo de día, etc.). "
                        "Usa el historial reciente de conversación si el usuario hace referencia a algún lugar mencionado antes "
                        "(por ejemplo, 'el primero', 'ese restaurante', 'la cafetería de antes'). "
                        "Modifica ÚNICAMENTE lo necesario según su petición y mantén intacto el resto del viaje.\n"
                        "Devuelve SIEMPRE el itinerario completo actualizado respetando estrictamente este esquema JSON:\n\n"
                        f"{SYSTEM_PROMPT_ITINERARIO}"
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Historial reciente:\n{bloque_historial}\n\n"
                        f"Itinerario actual:\n{itinerario_str}\n\n"
                        f"Ajuste solicitado por el usuario: {peticion_cambio}"
                    )
                }
            ],
            model="openai/gpt-oss-120b",
            response_format={"type": "json_object"},
            temperature=0.3
        )

        respuesta_cruda = chat_completion.choices[0].message.content
        return json.loads(respuesta_cruda)

    except json.JSONDecodeError:
        print("Error: Groq no devolvió un JSON válido al modificar la ruta.")
        return None
    except Exception as e:
        print(f"Error de conexión con Groq al modificar: {e}")
        return None

#RAG
def generar_recomendacion_contextual(preferencia_usuario: str, datos_google_maps: list, historial: list = None) -> str: 
    
#datos crudos de Google Maps y el historial reciente para redactar una recomendación natural y coherente con turnos anteriores

    if not groq_key:
        return "Error: API Key de Groq no configurada."

    contexto_lugares = ""
    for i, lugar in enumerate(datos_google_maps, 1):
        nombre = lugar.get("displayName", {}).get("text", "Desconocido")
        direccion = lugar.get("formattedAddress", "Sin dirección")
        puntuacion = lugar.get("rating", "N/A")
        opiniones = lugar.get("userRatingCount", 0)
        contexto_lugares += f"{i}. {nombre} (Valoración: {puntuacion} con {opiniones} reseñas). Dirección: {direccion}\n"

    bloque_historial = _formatear_historial(historial)

    mensajes = [
        {
            "role": "system",
            "content": (
                "Eres Nexa, un asistente de viaje inteligente y conversacional. "
                "Tu objetivo es recomendar lugares al usuario basándote ESTRICTAMENTE en los datos de Google Maps que se te proporcionan en el contexto. "
                "Ten en cuenta el historial reciente para responder con naturalidad si el usuario está refinando una búsqueda anterior. "
                "No inventes lugares ni direcciones. Sé directo, amigable y estructurado. Usa un tono moderno y minimalista."
            )
        },
        {
            "role": "user",
            "content": (
                f"Historial reciente:\n{bloque_historial}\n\n"
                f"Petición actual: {preferencia_usuario}\n\n"
                f"Opciones reales encontradas en Google Maps:\n{contexto_lugares}\n"
                "Por favor, hazme una recomendación natural."
            )
        }
    ]

    try:
        respuesta = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=mensajes,
            temperature=0.7,
            max_tokens=300
        )
        return respuesta.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error en la generación de recomendación: {e}")
        return "Lo siento, tuve un problema al procesar los datos de los lugares."


def clasificar_intencion(texto_usuario: str, tiene_ruta_activa: bool, historial: list = None) -> str: #clasifica la petición del usuario en una de las 4 intenciones

    estado_ruta = "El usuario YA tiene una ruta activa en pantalla." if tiene_ruta_activa else "El usuario NO tiene ninguna ruta creada todavía."
    bloque_historial = _formatear_historial(historial)

    try:
        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Eres el enrutador de intenciones de Nexa, un asistente de viajes. "
                        f"{estado_ruta}\n"
                        "Clasifica la frase del usuario en EXACTAMENTE una de estas cuatro categorías:\n"
                        "- 'crear_ruta': Quiere generar un itinerario nuevo desde cero (ej. 'Voy 3 días a Roma').\n"
                        "- 'modificar_ruta': Quiere añadir, quitar o cambiar paradas de la ruta activa (ej. 'Añade el primero al día 1', 'Quita el museo'). Si NO hay ruta activa, clasifícalo como 'crear_ruta'.\n"
                        "- 'buscar_lugar': Pide recomendaciones de sitios reales donde comer, tomar café o visitar cerca (ej. 'Busco un italiano auténtico', '¿Y alguno más barato?').\n"
                        "- 'consulta_ruta': Hace una pregunta informativa sobre su itinerario actual o sobre lo hablado antes sin pedir cambios.\n\n"
                        "Responde ÚNICAMENTE con un objeto JSON válido con la clave 'intencion'."
                    )
                },
                {
                    "role": "user",
                    "content": f"Historial reciente:\n{bloque_historial}\n\nFrase actual: {texto_usuario}"
                }
            ],
            model="openai/gpt-oss-120b",
            response_format={"type": "json_object"},
            temperature=0.0
        )

        resultado = json.loads(chat_completion.choices[0].message.content)
        return resultado.get("intencion", "buscar_lugar")

    except Exception as e:
        print(f"Error en el enrutador de intenciones: {e}")
        return "buscar_lugar"


def responder_consulta_ruta(pregunta: str, itinerario_actual: dict, ubicacion_actual: str = None, historial: list = None) -> str: 
    
#responde preguntas directas sobre el itinerario activo y la conversación reciente en lenguaje natural y breve (optimizado para ser sintetizado por voz)    

    if not itinerario_actual:
        return "Todavía no tienes ninguna ruta activa. Dime a dónde quieres viajar y te la preparo."

    try:
        itinerario_str = json.dumps(itinerario_actual, ensure_ascii=False)
        contexto_gps = f"Ubicación GPS actual del usuario: {ubicacion_actual}." if ubicacion_actual else "Ubicación GPS actual: desconocida."
        bloque_historial = _formatear_historial(historial)

        respuesta = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Eres Nexa, un asistente de viaje por voz. Responde a la pregunta del usuario "
                        "basándote estrictamente en el itinerario JSON, su ubicación GPS actual y el historial reciente. "
                        "Sé muy conciso, natural y directo (máximo 2 o 3 frases, sin tablas ni markdown), "
                        "ya que tu respuesta se leerá en voz alta."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"{contexto_gps}\n"
                        f"Historial reciente:\n{bloque_historial}\n\n"
                        f"Itinerario actual:\n{itinerario_str}\n\n"
                        f"Pregunta: {pregunta}"
                    )
                }
            ],
            model="openai/gpt-oss-120b",
            temperature=0.4,
            max_tokens=150
        )
        return respuesta.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error al responder consulta de ruta: {e}")
        return "Lo siento, no he podido consultar los detalles de tu ruta en este momento."

def generar_explicacion_monumento(datos_vision: dict, destino_actual: str = None) -> str: #explicación breve de monumentos y etiquetas detectados por Google Cloud Vision

    monumentos = datos_vision.get("monumentos", []) if datos_vision else []
    etiquetas = datos_vision.get("etiquetas", []) if datos_vision else []

    if not monumentos and not etiquetas:
        return "No he podido identificar ningún monumento ni elemento claro en esta imagen."

    contexto_destino = f"Destino del viaje actual: {destino_actual}." if destino_actual else ""

    try:
        respuesta = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Eres Nexa, un guía turístico inteligente y minimalista. "
                        "El usuario acaba de hacer una foto y Google Cloud Vision ha extraído monumentos y etiquetas. "
                        "Si hay un monumento identificado, preséntalo brevemente, cuenta un dato histórico o curioso "
                        "y da un consejo práctico para visitarlo (máximo 120 palabras, tono cercano y directo). "
                        "Si no hay monumento concreto, describe brevemente lo que aparece usando las etiquetas."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"{contexto_destino}\n"
                        f"Monumentos detectados por Cloud Vision: {monumentos}\n"
                        f"Etiquetas detectadas: {etiquetas}"
                    )
                }
            ],
            model="openai/gpt-oss-120b",
            temperature=0.5,
            max_tokens=250
        )
        return respuesta.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error al generar explicación del monumento: {e}")
        return "He detectado el lugar, pero tuve un problema al generar la explicación."