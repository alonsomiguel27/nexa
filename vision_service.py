import os
import base64
import httpx
from dotenv import load_dotenv

load_dotenv()
google_api_key = os.getenv("GOOGLE_MAPS_API_KEY")


def analizar_imagen_monumento(ruta_imagen: str) -> dict:
    
#analiza una imagen local para detectar monumentos (landmarks) y etiquetas (labels) usando Google Cloud Vision

    if not google_api_key:
        print("Error: Falta GOOGLE_MAPS_API_KEY en el .env")
        return None

    if not ruta_imagen or not os.path.exists(ruta_imagen):
        print("Error: La ruta de la imagen no existe.")
        return None

    try:
        with open(ruta_imagen, "rb") as img_file:
            imagen_b64 = base64.b64encode(img_file.read()).decode("utf-8")

        url = "https://vision.googleapis.com/v1/images:annotate"
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": google_api_key
        }
        payload = {
            "requests": [
                {
                    "image": {"content": imagen_b64},
                    "features": [
                        {"type": "LANDMARK_DETECTION", "maxResults": 3},
                        {"type": "LABEL_DETECTION", "maxResults": 5}
                    ]
                }
            ]
        }

        with httpx.Client() as http_client:
            respuesta = http_client.post(url, headers=headers, json=payload, timeout=15.0)
            respuesta.raise_for_status()
            datos = respuesta.json()

        resultado = datos.get("responses", [{}])[0]

        monumentos = [
            m.get("description")
            for m in resultado.get("landmarkAnnotations", [])
            if m.get("description")
        ]
        etiquetas = [
            e.get("description")
            for e in resultado.get("labelAnnotations", [])
            if e.get("description")
        ]

        return {
            "monumentos": monumentos,
            "etiquetas": etiquetas
        }

    except httpx.HTTPStatusError as e:
        print(f"Error HTTP en Cloud Vision: {e.response.status_code} - {e.response.text}")
        return None
    except Exception as e:
        print(f"Error al analizar imagen con Cloud Vision: {e}")
        return None


if __name__ == "__main__":

#prueba local para verificar módulo de análisis de imágenes con Google Cloud Vision

    ruta_prueba = "prueba_monumento.jpg"
    if os.path.exists(ruta_prueba):
        print("Analizando imagen con Google Cloud Vision")
        print(analizar_imagen_monumento(ruta_prueba))
    else:
        print(f"Coloca una imagen llamada '{ruta_prueba}' en esta carpeta para probar el módulo.")