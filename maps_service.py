import os
import httpx
from dotenv import load_dotenv
import math

load_dotenv()
google_api_key = os.getenv("GOOGLE_MAPS_API_KEY")


def buscar_lugares_por_texto(consulta: str, lat: float = None, lon: float = None, radio_metros: float = 500.0) -> list:
    
#búsqueda de lugares por texto usando Google Places API (New)    

    if not google_api_key:
        print("Error: Falta GOOGLE_MAPS_API_KEY en el .env")
        return []

    url = "https://places.googleapis.com/v1/places:searchText"
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": google_api_key,
        "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.rating,places.userRatingCount"
    }

    payload = {
        "textQuery": consulta,
        "languageCode": "es",
        "maxResultCount": 5
    }

    if lat is not None and lon is not None: #si se dan coordenadas, locationBias se aplica para priorizar resultados cercanos
        payload["locationBias"] = {
            "circle": {
                "center": {
                    "latitude": lat,
                    "longitude": lon
                },
                "radius": radio_metros
            }
        }

    try:
        with httpx.Client() as client: #uso de cliente HTTP para hacer la solicitud y manejar errores
            respuesta = client.post(url, headers=headers, json=payload, timeout=10.0)
            respuesta.raise_for_status()
            datos = respuesta.json()
            return datos.get("places", [])
    except httpx.HTTPStatusError as e:
        print(f"Error HTTP en Google Places: {e.response.status_code} - {e.response.text}")
        return []
    except Exception as e:
        print(f"Error al conectar con Google Places: {e}")
        return []

def obtener_nombre_ubicacion(lat: float, lon: float) -> str:
    
#obtiene el nombre de una ubicación a partir de sus coordenadas (lat, lon) usando geocodificación inversa.

    url = "https://nominatim.openstreetmap.org/reverse"
    params = {
        "lat": lat,
        "lon": lon,
        "format": "json",
        "accept-language": "es"
    }
    headers = {
        "User-Agent": "NexaTravelAssistant/1.0"
    }

    try:
        with httpx.Client() as client:
            respuesta = client.get(url, params=params, headers=headers, timeout=5.0)
            respuesta.raise_for_status()
            datos = respuesta.json()

        direccion = datos.get("address", {})
        zona = (
            direccion.get("neighbourhood")
            or direccion.get("suburb")
            or direccion.get("road")
            or direccion.get("amenity")
        )
        ciudad = (
            direccion.get("city")
            or direccion.get("town")
            or direccion.get("village")
            or direccion.get("municipality")
        )

        if zona and ciudad:
            return f"{zona}, {ciudad}"
        if ciudad:
            return ciudad
        return f"{lat:.4f}, {lon:.4f}"
    except Exception as e:
        print(f"Error en geocodificación inversa: {e}")
        return f"{lat:.4f}, {lon:.4f}"
    
def obtener_coordenadas_lugar(consulta: str):
    """Obtiene (lat, lon) de un lugar concreto usando Google Places API."""
    if not google_api_key:
        return None

    url = "https://places.googleapis.com/v1/places:searchText"
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": google_api_key,
        "X-Goog-FieldMask": "places.location"
    }
    payload = {
        "textQuery": consulta,
        "languageCode": "es",
        "maxResultCount": 1
    }

    try:
        with httpx.Client() as client:
            respuesta = client.post(url, headers=headers, json=payload, timeout=8.0)
            respuesta.raise_for_status()
            lugares = respuesta.json().get("places", [])
            if lugares and "location" in lugares[0]:
                loc = lugares[0]["location"]
                return (loc["latitude"], loc["longitude"])
    except Exception as e:
        print(f"Error al obtener coordenadas del lugar: {e}")
    return None


def calcular_distancia_texto(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    
#cacula la distancia entre dos coordenadas geográficas y la devuelve en formato legible (m o km).
    
    R = 6371000  # Radio de la Tierra en metros
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    distancia_m = 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    if distancia_m < 1000:
        return f"{int(distancia_m)} m"
    elif distancia_m < 10000:
        return f"{distancia_m / 1000:.1f} km"
    else:
        return f"{int(distancia_m / 1000):,} km".replace(",", ".")
    


if __name__ == "__main__":
    
#prueba local para verificar módulo de búsqueda de lugares con Google Places API (New)
    
    from llm_service import generar_recomendacion_contextual
    
    lat_prueba = 40.416729
    lng_prueba = -3.703339
    
    print("1. Consultando a Google Maps")
    resultados_google = buscar_lugares_por_texto("Osteria Fortunata Roma")
    #resultados_google = buscar_lugares_cercanos(lat_prueba, lng_prueba, tipo_lugar="restaurant", radio_metros=300)
    
    if resultados_google:
        print("2. Google Maps respondió con éxito. Pasando datos a Nexa (Groq)\n")
        
        # Simulamos la entrada libre del usuario
        peticion_usuario = "Estoy en Roma y tengo escuchado que Osteria Fortunata es un buen lugar para cenar. Sin embargo, quiero que me recomiendes cuales serían los 3 mejores sitios para comer una buena carbonara para los locales"
        
        respuesta_nexa = generar_recomendacion_contextual(peticion_usuario, resultados_google)
        
        print("=== RESPUESTA DE NEXA ===")
        print(respuesta_nexa)
        print("=========================")
    else:
        print("No se encontraron resultados o hubo un error de API.")
