import os
import json
from dotenv import load_dotenv
from groq import Groq
from prompts import SYSTEM_PROMPT_ITINERARIO

load_dotenv()
groq_key = os.getenv("GROQ_API_KEY") #cargar desde .env

if not groq_key:
    raise ValueError("¡No se ha podido leer GROQ_API_KEY! Comprueba el archivo .env")

client = Groq(api_key=groq_key)

def generar_itinerario(peticion_libre: str) -> dict:
    """
    Se conecta a Groq para generar una ruta a partir de texto libre y devuelve un diccionario validado.
    """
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
            # Forzamos matemáticamente la salida en JSON
            response_format={"type": "json_object"},
            temperature=0.3 # Temperatura baja para que sea analítico y no alucine
        )
        
        # Extraer el texto de la respuesta
        respuesta_cruda = chat_completion.choices[0].message.content
        
        # Validar y convertir el string JSON a un diccionario de Python
        itinerario_json = json.loads(respuesta_cruda)
        
        return itinerario_json
        
    except json.JSONDecodeError:
        print("Error: Groq no devolvió un JSON válido.")
        return None
    except Exception as e:
        print(f"Error de conexión con Groq: {e}")
        return None
    
def modificar_itinerario(itinerario_actual: dict, peticion_cambio: str) -> dict:
    """
    Recibe el JSON de la ruta actual y una petición en lenguaje natural para ajustarla
    (añadir una cafetería, quitar una parada, mover algo de día, etc.).
    """
    try:
        itinerario_str = json.dumps(itinerario_actual, ensure_ascii=False)
        
        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Eres Nexa, un asistente de viajes experto. El usuario ya tiene un itinerario en formato JSON "
                        "y quiere realizar un ajuste sobre él (añadir una parada, cambiar un sitio, mover algo de día, etc.). "
                        "Modifica ÚNICAMENTE lo necesario según su petición y mantén intacto el resto del viaje.\n"
                        "Devuelve SIEMPRE el itinerario completo actualizado respetando estrictamente este esquema JSON:\n\n"
                        f"{SYSTEM_PROMPT_ITINERARIO}"
                    )
                },
                {
                    "role": "user",
                    "content": (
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
    
def generar_recomendacion_contextual(preferencia_usuario: str, datos_google_maps: list) -> str:
    """
    Patrón RAG: Toma los datos crudos de la API de Google y los pasa al LLM
    para que redacte una recomendación natural basada en los gustos del usuario.
    """
    if not groq_key:
        return "Error: API Key de Groq no configurada."

    cliente = Groq(api_key=groq_key)
    
    # Preparamos los datos crudos para que el LLM los pueda leer fácilmente
    contexto_lugares = ""
    for i, lugar in enumerate(datos_google_maps, 1):
        nombre = lugar.get("displayName", {}).get("text", "Desconocido")
        direccion = lugar.get("formattedAddress", "Sin dirección")
        puntuacion = lugar.get("rating", "N/A")
        opiniones = lugar.get("userRatingCount", 0)
        contexto_lugares += f"{i}. {nombre} (Valoración: {puntuacion} con {opiniones} reseñas). Dirección: {direccion}\n"

    # System Prompt diseñado para RAG
    mensajes = [
        {
            "role": "system",
            "content": (
                "Eres Nexa, un asistente de viaje inteligente y conversacional. "
                "Tu objetivo es recomendar lugares al usuario basándote ESTRICTAMENTE en los datos de Google Maps que se te proporcionan en el contexto. "
                "No inventes lugares ni direcciones. Relaciona los gustos del usuario con las opciones disponibles. "
                "Sé directo, amigable y estructurado. Usa un tono moderno y minimalista."
            )
        },
        {
            "role": "user",
            "content": f"Mis preferencias: {preferencia_usuario}\n\nOpciones reales encontradas en Google Maps cerca de mí:\n{contexto_lugares}\n\nPor favor, hazme una recomendación natural."
        }
    ]

    try:
        respuesta = cliente.chat.completions.create(
            # Usamos un modelo rápido y conversacional para las respuestas de texto
            model="openai/gpt-oss-120b",
            messages=mensajes,
            temperature=0.7,
            max_tokens=300
        )
        return respuesta.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error en la generación de recomendación: {e}")
        return "Lo siento, tuve un problema al procesar los datos de los lugares."

# --- Bloque de prueba (solo se ejecuta si lanzas este script directamente) ---
if __name__ == "__main__":
    print("Conectando con Groq y generando ruta mediante petición libre...")
    resultado = generar_itinerario("Voy 3 días a Roma y quiero ver el Trastevere")
    
    if resultado:
        print("\n¡Ruta generada y validada con éxito!")
        # Imprimimos el resultado formateado para comprobarlo
        print(json.dumps(resultado, indent=2, ensure_ascii=False))