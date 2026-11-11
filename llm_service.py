import os
import json
from dotenv import load_dotenv
from groq import Groq
from prompts import SYSTEM_PROMPT_ITINERARIO

# Cargar las variables de entorno desde el archivo .env
load_dotenv()
groq_key = os.getenv("GROQ_API_KEY")

if not groq_key:
    raise ValueError("¡No se ha podido leer GROQ_API_KEY! Comprueba el archivo .env")

# Inicializar el cliente pasándole la clave explícitamente
client = Groq(api_key=groq_key)

def generar_itinerario(destino: str, dias: int) -> dict:
    """
    Se conecta a Groq para generar una ruta y devuelve un diccionario validado.
    """
    mensaje_usuario = f"Quiero un itinerario de {dias} días para visitar {destino}."
    
    try:
        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT_ITINERARIO
                },
                {
                    "role": "user",
                    "content": mensaje_usuario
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

# --- Bloque de prueba (solo se ejecuta si lanzas este script directamente) ---
if __name__ == "__main__":
    print("Conectando con Groq y generando ruta para Madrid (2 días)...")
    resultado = generar_itinerario("Madrid", 2)
    
    if resultado:
        print("\n¡Ruta generada y validada con éxito!")
        # Imprimimos el resultado formateado para comprobarlo
        print(json.dumps(resultado, indent=2, ensure_ascii=False))