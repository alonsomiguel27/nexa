import os
import wave
import tempfile
import numpy as np
import sounddevice as sd
from dotenv import load_dotenv
from groq import Groq
import io
import re
import base64
import httpx

load_dotenv()
groq_key = os.getenv("GROQ_API_KEY")
google_api_key = os.getenv("GOOGLE_MAPS_API_KEY")

if not groq_key:
    raise ValueError("¡No se ha podido leer GROQ_API_KEY! Comprueba el archivo .env")

if not google_api_key:
    raise ValueError("¡No se ha podido leer GOOGLE_API_KEY! Comprueba el archivo .env")

client = Groq(api_key=groq_key)


class GrabadorAudio:
    
# Gestiona la grabación de audio desde el micrófono de forma no bloqueante (se puede iniciar/detener)

    def __init__(self, frecuencia: int = 16000, canales: int = 1):
        self.frecuencia = frecuencia
        self.canales = canales
        self.frames = []
        self.stream = None
        self.grabando = False

    def _callback(self, indata, frames, time, status):
        if status:
            print(f"Aviso de audio: {status}")
        self.frames.append(indata.copy())

    def iniciar(self):
        self.frames = []
        self.grabando = True
        self.stream = sd.InputStream(
            samplerate=self.frecuencia,
            channels=self.canales,
            dtype="int16",
            callback=self._callback
        )
        self.stream.start()

    def detener_y_guardar(self) -> str:
        
#detiene la grabación y guarda un archivo .wav temporal para su posterior transcripción. Devuelve la ruta del archivo .wav generado.

        if not self.grabando:
            return None

        self.grabando = False
        self.stream.stop()
        self.stream.close()

        if not self.frames:
            return None

        audio_np = np.concatenate(self.frames, axis=0)
        ruta_temp = os.path.join(tempfile.gettempdir(), "nexa_input.wav")

        with wave.open(ruta_temp, "wb") as wf:
            wf.setnchannels(self.canales)
            wf.setsampwidth(2)  # 16 bits = 2 bytes
            wf.setframerate(self.frecuencia)
            wf.writeframes(audio_np.tobytes())

        return ruta_temp


def transcribir_audio(ruta_archivo: str) -> str:
    
#transcribe un archivo de audio .wav usando Groq Whisper y devuelve el texto en español

    if not ruta_archivo or not os.path.exists(ruta_archivo):
        return ""

    try:
        with open(ruta_archivo, "rb") as archivo_audio:
            transcripcion = client.audio.transcriptions.create(
                file=(os.path.basename(ruta_archivo), archivo_audio.read()),
                model="whisper-large-v3-turbo",
                language="es",
                temperature=0.0
            )
        return transcripcion.text.strip()
    except Exception as e:
        print(f"Error al transcribir con Groq Whisper: {e}")
        return ""

def limpiar_texto_para_voz(texto: str) -> str:
    
#limpia el texto eliminando símbolos de Markdown y caracteres especiales para que la síntesis de voz no los lea y producir una salida más limpia y natural

    texto = re.sub(r"[*_#`]", "", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto


def hablar(texto: str):
    
#sintetiza texto a voz usando Google Cloud Text-to-Speech y lo reproduce directamente mediante sounddevice.

    if not texto or not google_api_key:
        print("Error: Falta el texto o GOOGLE_MAPS_API_KEY en el .env")
        return

    texto_limpio = limpiar_texto_para_voz(texto)
    url = "https://texttospeech.googleapis.com/v1/text:synthesize"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": google_api_key
    }

    payload = {
        "input": {"text": texto_limpio},
        "voice": {
            "languageCode": "es-ES",
            "name": "es-ES-Neural2-A"  #voz en español
        },
        "audioConfig": {
            "audioEncoding": "LINEAR16"  #waw sin compresión que sounddevice puede reproducir directamente
        }
    }

    try:
        with httpx.Client() as http_client:
            respuesta = http_client.post(url, headers=headers, json=payload, timeout=15.0)
            respuesta.raise_for_status()
            audio_base64 = respuesta.json().get("audioContent")

        if not audio_base64:
            print("Google TTS no devolvió audio.")
            return

        #decodificar WAV temporal y reproducir con sounddevice
        audio_bytes = base64.b64decode(audio_base64)
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            frecuencia = wf.getframerate()
            frames = wf.readframes(wf.getnframes())
            audio_np = np.frombuffer(frames, dtype=np.int16)

        sd.play(audio_np, samplerate=frecuencia)
        sd.wait()

    except httpx.HTTPStatusError as e:
        print(f"Error HTTP en Google TTS: {e.response.status_code} - {e.response.text}")
    except Exception as e:
        print(f"Error al sintetizar o reproducir audio: {e}")

def detener_audio():

    sd.stop()



if __name__ == "__main__":
    
#prueba local para verificar módulo de grabación, transcripción y TTS con Groq Whisper y Google Cloud TTS
    
    """ 
    import time
    
        grabador = GrabadorAudio()
        print("Habla ahora (grabando durante 5 segundos)")
        grabador.iniciar()
        time.sleep(5)
        ruta = grabador.detener_y_guardar()
        print("Grabación finalizada. Enviando a Groq Whisper")
    
        texto = transcribir_audio(ruta)
        print(f"\nTranscripción: {texto}")
    """
    print("Probando Google Cloud Text-to-Speech...")
    hablar("Hola, soy Nexa. He añadido una parada en una cafetería para tu primer día en Roma.")
    