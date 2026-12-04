#  Nexa — Asistente de Viaje Interactivo y Multimodal

## 👥 Autores

* **Alonso De Miguel Herencia**
* **Hugo Arévalo Llamosas**

**Nexa** es un asistente de viaje inteligente diseñado bajo un enfoque de **Diseño Centrado en el Usuario** para unificar en una sola interfaz *mobile-first* la planificación dinámica de itinerarios, el descubrimiento contextual del entorno y la asistencia conversacional en tiempo real.

Desarrollado como proyecto de la asignatura **Diseño de Sistemas Interactivos (2026/27)** — Grado en Ingeniería Informática (UCLM).

---

##  Funcionalidades Principales

* **🗺️ Rutas Dinámicas en Grafo Interactivo:** Genera itinerarios estructurados en JSON mediante lenguaje natural (texto o voz) y los renderiza como un grafo vertical navegable por días con seguimiento de progreso porcentual y paradas completadas.
* **🎙️ Interacción Conversacional Full-Duplex (STT + TTS):**
  * **Entrada por voz:** Transcripción de ultra baja latencia con **Whisper** (`whisper-large-v3-turbo`) vía API de Groq.
  * **Enrutador Híbrido de Intenciones:** Clasifica automáticamente si el usuario desea *crear ruta*, *modificar ruta*, *buscar lugares cercanos* o *consultar su itinerario*.
  * **Salida por voz:** Síntesis neuronal en español mediante **Google Cloud Text-to-Speech** con reproducción asíncrona y botón de interrupción inmediata.
* **🧠 Memoria Conversacional Contextual:** Ventana deslizante de historial compartida entre texto, voz e imagen que permite encadenar peticiones naturales (por ejemplo: *"añade la primera cafetería al Día 1"* o *"incluye este monumento en mi ruta"*).
* **📍 Geolocalización Híbrida (Simulada + GPS Real):**
  * **Modo Simulado:** Selector de nodos del itinerario para realizar demostraciones reproducibles en cualquier ciudad del mundo.
  * **Modo GPS Real:** Captura de coordenadas reales mediante `flet-geolocator`, geocodificación inversa legible con **OpenStreetMap (Nominatim)**, cálculo de distancia hasta la siguiente parada (fórmula de Haversine) y búsquedas de proximidad con `locationBias` en **Google Places API (New)**.
* **📸 Descubrimiento Visual (RAG Multimodal):** Identificación de monumentos y elementos del entorno mediante **Google Cloud Vision** (*Landmark* y *Label Detection*), combinada con el LLM para generar explicaciones breves estilo guía turístico.
* **🎨 Interfaz Minimalista *Forest & Mint*:** Diseño limpio en **Flet** con soporte para modo oscuro y modo claro, adaptable a escritorio y dispositivos móviles.

---

## 🛠️ Stack Tecnológico

| Capa | Tecnología | Rol en Nexa |
| :--- | :--- | :--- |
| **Frontend / GUI** | **Flet** (Flutter para Python) | Interfaz *mobile-first*, navegación, tema claro/oscuro y ejecución en móvil. |
| **Motor Backend** | **Python 3.10+** (`asyncio`, `httpx`) | Orquestación asíncrona, gestión de estado y comunicación REST con APIs. |
| **LLM & STT** | **Groq API** (`gpt-oss-120b`, `whisper-large-v3-turbo`) | Generación/edición de rutas JSON, clasificación de intenciones, RAG y transcripción de voz. |
| **Geolocalización** | **Google Places API (New)**, `flet-geolocator`, **Nominatim** | Búsqueda contextual con `locationBias`, GPS real y geocodificación inversa. |
| **Visión Artificial** | **Google Cloud Vision API** | Detección de monumentos y etiquetas a partir de fotografías. |
| **Síntesis de Voz** | **Google Cloud Text-to-Speech** + `sounddevice` | Captura de audio local y locución neuronal en español. |

---

## 📂 Estructura del Proyecto

```text
nexa/
├── main.py              # Interfaz Flet, gestión de estado, flujo asíncrono de voz, GPS y visión
├── llm_service.py       # Integración con Groq (rutas JSON, enrutador de intenciones, RAG y memoria)
├── maps_service.py      # Google Places (locationBias), Nominatim (geocodificación inversa) y Haversine
├── audio_service.py     # Grabación de audio local, Groq Whisper (STT) y Google Cloud TTS
├── vision_service.py    # Análisis de imágenes con Google Cloud Vision API (REST)
├── requirements.txt     # Dependencias del proyecto
├── .env.example         # Plantilla de variables de entorno
└── README.md            # Documentación del repositorio
```

---

## ⚙️ Instalación y Configuración

### 1. Clonar el repositorio y crear el entorno virtual
```bash
git clone <https://github.com/alonsomiguel27/nexa.git>
cd nexa
python3 -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configurar las variables de entorno
Crea un archivo `.env` en la raíz del proyecto a partir de `.env.example`:

```env
GROQ_API_KEY=tu_clave_de_groq
GOOGLE_MAPS_API_KEY=tu_clave_de_google_cloud
```

> **Importante (Google Cloud Console):** Asegúrate de tener habilitadas las siguientes APIs y asociadas a tu clave `GOOGLE_MAPS_API_KEY`:
> * **Places API (New)**
> * **Cloud Text-to-Speech API**
> * **Cloud Vision API**

---

## 🚀 Ejecución

### En escritorio (macOS / Windows / Linux)
```bash
python3 main.py
```

### En dispositivo móvil (iOS / Android)
1. Instala la aplicación oficial **Flet** desde la App Store o Google Play.
2. Conecta el ordenador y el móvil a la misma red Wi-Fi *(nota: si la red universitaria bloquea la comunicación local entre dispositivos, comparte internet desde el móvil al ordenador)*.
3. Ejecuta en la terminal y escanea el código QR:
```bash
flet run --ios main.py      # Para iPhone
flet run --android main.py  # Para Android
```
> *Nota arquitectónica:* Al ejecutarse con `flet run --ios/--android`, la interfaz táctil, la selección de imágenes y el sensor **GPS real** operan directamente en el móvil, mientras que el backend de Python y el servicio de audio (`sounddevice`) corren de forma centralizada en el ordenador anfitrión.

---

