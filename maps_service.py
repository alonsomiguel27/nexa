import os
import httpx
from dotenv import load_dotenv

# Cargamos la clave desde el .env
load_dotenv()
MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY")

def buscar_lugares_por_texto(consulta: str) -> list:
    """
    Realiza una petición REST a la Places API (New) usando Text Search.
    Ideal para consultas de lenguaje natural como "comida italiana en Gran Vía".
    """
    if not MAPS_API_KEY:
        print("Error: No se ha encontrado GOOGLE_MAPS_API_KEY")
        return []

    url = "https://places.googleapis.com/v1/places:searchText"
    
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": MAPS_API_KEY,
        "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.rating,places.userRatingCount"
    }
    
    payload = {
        "textQuery": consulta,
        "maxResultCount": 3
    }

    try:
        with httpx.Client() as client:
            respuesta = client.post(url, headers=headers, json=payload)
            respuesta.raise_for_status() 
            return respuesta.json().get("places", [])
            
    except Exception as e:
        print(f"Error de conexión con Google Maps Text Search: {e}")
        return []
    

# === BLOQUE DE PRUEBA LOCAL ===
if __name__ == "__main__":
    from llm_service import generar_recomendacion_contextual
    
    lat_prueba = 40.416729
    lng_prueba = -3.703339
    
    print("1. Consultando a Google Maps...")
    resultados_google = buscar_lugares_por_texto("Osteria Fortunata Roma")
    #resultados_google = buscar_lugares_cercanos(lat_prueba, lng_prueba, tipo_lugar="restaurant", radio_metros=300)
    
    if resultados_google:
        print("2. Google Maps respondió con éxito. Pasando datos a Nexa (Groq)...\n")
        
        # Simulamos la entrada libre del usuario
        peticion_usuario = "Estoy en Roma y tengo escuchado que Osteria Fortunata es un buen lugar para cenar. Sin embargo, quiero que me recomiendes cuales serían los 3 mejores sitios para comer una buena carbonara para los locales"
        
        respuesta_nexa = generar_recomendacion_contextual(peticion_usuario, resultados_google)
        
        print("=== RESPUESTA DE NEXA ===")
        print(respuesta_nexa)
        print("=========================")
    else:
        print("No se encontraron resultados o hubo un error de API.")
