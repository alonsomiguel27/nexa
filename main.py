import asyncio
import flet as ft
import flet_geolocator as ftg
from llm_service import (
    generar_itinerario,
    modificar_itinerario,
    generar_recomendacion_contextual,
    clasificar_intencion,
    responder_consulta_ruta,
    generar_explicacion_monumento
)
from maps_service import buscar_lugares_por_texto, obtener_nombre_ubicacion, obtener_coordenadas_lugar, calcular_distancia_texto
from audio_service import GrabadorAudio, transcribir_audio, hablar, detener_audio
from vision_service import analizar_imagen_monumento


#paleta de colores propia de Nexa (Forest & Mint)

NEXA_DARK_GREEN = "#102A26"
NEXA_GREEN = "#287C68"
NEXA_MINT = "#A7DCCB"
NEXA_CREAM = "#F1EFE6"


# paletas de colores para modo oscuro y modo claro, con colores de fondo, superficie, borde, texto y botones adaptados a cada tema.

THEMES = {
    "dark": {
        "bg": "#0F1111",
        "surface": "#181B1B",
        "border": "#2A2E2E",
        "text": "#F1EFE6",
        "text_muted": "#8E9694",
        "brand_highlight": NEXA_MINT,
        "brand_on_highlight": NEXA_DARK_GREEN,
        "btn_bg": "#1F2423",
        "btn_text": "#F1EFE6",
    },
    "light": {
        "bg": "#F7F8F7",
        "surface": "#FFFFFF",
        "border": "#E2E6E5",
        "text": "#121716",
        "text_muted": "#646E6C",
        "brand_highlight": NEXA_GREEN,
        "brand_on_highlight": "#FFFFFF",
        "btn_bg": "#121716",
        "btn_text": "#FFFFFF",
    }
}

def main(page: ft.Page):
    page.title = "Nexa - Asistente de Viaje"
    page.window.width = 400
    page.window.height = 800
    page.window.resizable = False
    page.padding = 20

    grabador = GrabadorAudio()
    file_picker = ft.FilePicker()
    geolocator = ftg.Geolocator()
    page.services.extend([file_picker, geolocator])

    estado_app = {
        "tema": "dark",
        "datos_json": None,
        "dia_actual": 1,
        "visitados": set(),
        "ubicacion_gps": None,          #nodo simulado
        "coordenadas_reales": None,     #tupla (lat, lon) del GPS real
        "nombre_ubicacion_real": None,  #nombre legible de la ubicación real
        "distancia_siguiente": None,      #distancia al siguiente punto de interés
        "ultimo_resultado_descubrir": None,
        "ultima_imagen_descubrir": None,
        "historial": [],
        "grabando": False,
        "procesando_voz": False
    }

    def t(key: str) -> str:
        return THEMES[estado_app["tema"]][key]

    def registrar_historial(rol: str, contenido: str):
        
#registra un mensaje en el historial de la conversación, manteniendo solo los últimos 8 mensajes para no saturar la memoria y el contexto del modelo de lenguaje.
        
        if not contenido:
            return
        estado_app["historial"].append({"role": rol, "content": contenido})
        if len(estado_app["historial"]) > 8:
            estado_app["historial"] = estado_app["historial"][-8:]

    def obtener_contexto_ubicacion() -> str:
        
#devuelve un texto descriptivo de la ubicación actual del usuario, ya sea usando coordenadas GPS reales si están disponibles, o la ubicación simulada basada en la ruta activa y el destino del viaje.
        
        if estado_app["coordenadas_reales"]:
            nombre = estado_app["nombre_ubicacion_real"] or "tu ubicación actual"
            return f"cerca de {nombre}"
        destino = estado_app["datos_json"].get("destino", "Madrid") if estado_app["datos_json"] else "Madrid"
        gps = estado_app["ubicacion_gps"]
        return f"cerca de {gps}, {destino}" if gps else f"en {destino}"

    def ejecutar_busqueda_places(peticion: str) -> list:
        
#lanza búsqueda mediante Google Places APi usando locationBias reales si hay GPS activo, o texto simulado basado en la ubicación de la ruta activa y el destino del viaje.

        if estado_app["coordenadas_reales"]:
            lat, lon = estado_app["coordenadas_reales"]
            return buscar_lugares_por_texto(peticion, lat=lat, lon=lon)
        return buscar_lugares_por_texto(f"{peticion} {obtener_contexto_ubicacion()}")

    def cambiar_ubicacion_gps(e):
        
#cambia la ubicación simulada de GPS a la seleccionada por el usuario en la ruta activa, y reinicia las coordenadas reales y la distancia al siguiente punto de interés para reflejar el cambio de contexto.
        
        estado_app["ubicacion_gps"] = e.control.value
        estado_app["coordenadas_reales"] = None
        estado_app["nombre_ubicacion_real"] = None
        estado_app["distancia_siguiente"] = None
        renderizar_vista_ruta()
        renderizar_vista_descubrir()

    async def activar_gps_real(e):
        
#obtiene la ubicación GPS real del usuario mediante permisos de geolocalización
        
        try:
            mostrar_banner_voz("Obteniendo ubicación GPS")
            await geolocator.request_permission()
            pos = await geolocator.get_current_position()
            estado_app["coordenadas_reales"] = (pos.latitude, pos.longitude)

            nombre = await asyncio.to_thread(obtener_nombre_ubicacion, pos.latitude, pos.longitude)
            estado_app["nombre_ubicacion_real"] = nombre
            estado_app["distancia_siguiente"] = None

            #si hay ruta activa, calculamos la distancia a la primera parada pendiente del día
            if estado_app["datos_json"] and "ruta" in estado_app["datos_json"]:
                destino = estado_app["datos_json"].get("destino", "")
                ruta_dia = [
                    p for p in estado_app["datos_json"]["ruta"]
                    if p.get("dia_asignado") == estado_app["dia_actual"]
                ]
                siguiente = next(
                    (p["nombre"] for p in ruta_dia if p["nombre"] not in estado_app["visitados"]),
                    None
                )
                if siguiente:
                    coords_dest = await asyncio.to_thread(obtener_coordenadas_lugar, f"{siguiente}, {destino}")
                    if coords_dest:
                        estado_app["distancia_siguiente"] = calcular_distancia_texto(
                            pos.latitude, pos.longitude, coords_dest[0], coords_dest[1]
                        )

            mostrar_banner_voz(f"Ubicación GPS: {nombre}")
            renderizar_vista_ruta()
            renderizar_vista_descubrir()
        except Exception as ex:
            print(f"[ERROR GPS] {ex}")
            mostrar_banner_voz("No se pudo obtener la ubicacion GPS. Revisa los permisos de ubicación.")

    #banner de estado de voz

    texto_banner_voz = ft.Text("", size=13, expand=True)

    def silenciar_nexa(e):
        
#detiene la reproducción de voz de Nexa y oculta el banner de estado de voz.
        
        detener_audio()
        boton_silenciar.visible = False
        page.update()

    boton_silenciar = ft.IconButton(
        icon=ft.Icons.STOP_CIRCLE_OUTLINED,
        icon_color=ft.Colors.RED_400,
        icon_size=22,
        tooltip="Detener voz",
        visible=False,
        on_click=silenciar_nexa
    )

    banner_voz = ft.Container(
        content=ft.Row(
            controls=[
                ft.Icon(ft.Icons.GRAPHIC_EQ, size=18, color=NEXA_MINT),
                texto_banner_voz,
                boton_silenciar
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER
        ),
        padding=ft.padding.Padding(left=12, right=6, top=6, bottom=6),
        border_radius=10,
        margin=ft.margin.Margin(bottom=12, top=0, left=0, right=0),
        visible=False
    )

    def mostrar_banner_voz(mensaje: str, visible: bool = True, mostrando_audio: bool = False):
        
#muestra un banner de estado de voz con el mensaje dado, y opcionalmente muestra un icono de audio si Nexa está hablando
        
        texto_banner_voz.value = mensaje
        texto_banner_voz.color = t("text")
        boton_silenciar.visible = mostrando_audio
        banner_voz.bgcolor = t("surface")
        banner_voz.border = ft.border.Border(
            top=ft.border.BorderSide(1, t("brand_highlight")),
            right=ft.border.BorderSide(1, t("brand_highlight")),
            bottom=ft.border.BorderSide(1, t("brand_highlight")),
            left=ft.border.BorderSide(1, t("brand_highlight"))
        )
        banner_voz.visible = visible
        page.update()

    #diferentes pantallas de la interfaz: vista de ruta y vista de descubrimiento, que se muestran u ocultan según la pestaña activa.

    vista_ruta = ft.Column(expand=True, visible=True, scroll=ft.ScrollMode.AUTO, spacing=0)
    vista_descubrir = ft.Column(expand=True, visible=False, scroll=ft.ScrollMode.AUTO, spacing=15)

    campo_peticion_ruta = ft.TextField(
        label="Dime tu plan de viaje",
        hint_text="Ej: Voy 3 días a Roma, quiero ver Trastevere.",
        multiline=False,
        min_lines=2,
        border_radius=10,
        on_submit=lambda e: procesar_peticion_ruta(e)
    )

    campo_busqueda_local = ft.TextField(
        label="¿Qué te apetece?",
        hint_text="Ej: Una cafetería cerca",
        multiline=False,
        border_radius=10,
        on_submit=lambda e: solicitar_recomendacion(e)
    )

    contenedor_resultados = ft.Column(spacing=15)

#flujo por voz: grabación, transcripción, clasificación de intención, generación de respuesta y síntesis de voz.

    def actualizar_boton_voz():
        
#actualiza el estado visual del botón de voz según si se está grabando, procesando o inactivo, cambiando el icono y los colores para reflejar la acción actual.
        
        if estado_app["grabando"]:
            page.floating_action_button.icon = ft.Icons.STOP
            page.floating_action_button.bgcolor = ft.Colors.RED_400
            page.floating_action_button.foreground_color = ft.Colors.WHITE
        elif estado_app["procesando_voz"]:
            page.floating_action_button.icon = ft.Icons.HOURGLASS_TOP
            page.floating_action_button.bgcolor = t("surface")
            page.floating_action_button.foreground_color = t("brand_highlight")
        else:
            page.floating_action_button.icon = ft.Icons.MIC
            page.floating_action_button.bgcolor = t("brand_highlight")
            page.floating_action_button.foreground_color = t("brand_on_highlight")
        page.update()

    async def procesar_audio_async(ruta_wav: str):
        
#de manera asíncrona para no bloquear la interfaz y permite que el usuario siga interactuando mientras se realiza todo el flujo de voz
        
        try:
            texto = await asyncio.to_thread(transcribir_audio, ruta_wav)
            if not texto:
                mostrar_banner_voz("No te he entendido bien. Inténtalo de nuevo.")
                return

            mostrar_banner_voz(f'"{texto}"')

            tiene_ruta = estado_app["datos_json"] is not None
            historial_actual = list(estado_app["historial"])
            intencion = await asyncio.to_thread(clasificar_intencion, texto, tiene_ruta, historial_actual)
            print(f"[VOZ] Texto: '{texto}' -> Intención: {intencion}")
            respuesta_voz = ""

            if intencion == "crear_ruta":
                mostrar_banner_voz("Creando itinerario ajustado a tu plan")
                nuevo_json = await asyncio.to_thread(generar_itinerario, texto)
                if nuevo_json:
                    estado_app["datos_json"] = nuevo_json
                    estado_app["dia_actual"] = 1
                    estado_app["visitados"].clear()
                    estado_app["historial"].clear()
                    estado_app["coordenadas_reales"] = None
                    ruta_lista = nuevo_json.get("ruta", [])
                    estado_app["ubicacion_gps"] = ruta_lista[0]["nombre"] if ruta_lista else None
                    renderizar_vista_ruta()
                    renderizar_vista_descubrir()
                    ir_a_pestana(0)
                    respuesta_voz = f"Listo, he organizado tu itinerario para {nuevo_json.get('destino', 'tu viaje')}."
                else:
                    respuesta_voz = "Lo siento, hubo un problema al generar la ruta."

            elif intencion == "modificar_ruta":
                mostrar_banner_voz("Ajustando tu ruta para adaptarla a tus cambios")
                json_act = await asyncio.to_thread(
                    modificar_itinerario, estado_app["datos_json"], texto, historial_actual
                )
                if json_act:
                    estado_app["datos_json"] = json_act
                    renderizar_vista_ruta()
                    renderizar_vista_descubrir()
                    ir_a_pestana(0)
                    respuesta_voz = "He actualizado tu ruta con los cambios que me has pedido."
                else:
                    respuesta_voz = "No he podido aplicar ese cambio sobre tu ruta."

            elif intencion == "buscar_lugar":
                mostrar_banner_voz("Buscando recomendaciones cercanas")
                lugares_crudos = await asyncio.to_thread(ejecutar_busqueda_places, texto)
                if lugares_crudos:
                    recomendacion = await asyncio.to_thread(
                        generar_recomendacion_contextual, texto, lugares_crudos, historial_actual
                    )
                    estado_app["ultima_imagen_descubrir"] = None
                    estado_app["ultimo_resultado_descubrir"] = recomendacion
                    renderizar_vista_descubrir()
                    ir_a_pestana(1)
                    respuesta_voz = recomendacion
                else:
                    respuesta_voz = "No he encontrado sitios cercanos para esa búsqueda."

            else:  #consulta_ruta
                mostrar_banner_voz("Consultando tu itinerario")
                ubicacion_texto = (
                    f"Coordenadas reales {estado_app['coordenadas_reales']}"
                    if estado_app["coordenadas_reales"]
                    else estado_app["ubicacion_gps"]
                )
                respuesta_voz = await asyncio.to_thread(
                    responder_consulta_ruta,
                    texto,
                    estado_app["datos_json"],
                    ubicacion_texto,
                    historial_actual
                )
                mostrar_banner_voz(respuesta_voz)

            registrar_historial("user", texto)
            registrar_historial("assistant", respuesta_voz)

            if respuesta_voz:
                if intencion != "consulta_ruta":
                    resumen = f'Nexa: {respuesta_voz[:90]}' if len(respuesta_voz) > 90 else f'Nexa: {respuesta_voz}'
                    mostrar_banner_voz(resumen, mostrando_audio=True)
                else:
                    mostrar_banner_voz(respuesta_voz, mostrando_audio=True)
                await asyncio.sleep(0.05)
                await asyncio.to_thread(hablar, respuesta_voz)

        except Exception as ex:
            print(f"[ERROR VOZ] {ex}")
            mostrar_banner_voz("Ocurrió un error al procesar la voz.")
        finally:
            boton_silenciar.visible = False
            estado_app["procesando_voz"] = False
            actualizar_boton_voz()

    def toggle_microfono(e):
        
#inicia o detiene la grabación de voz del usuario, y si se detiene, inicia el procesamiento asíncrono del audio para transcripción, clasificación de intención y generación de respuesta.
        
        if estado_app["procesando_voz"]:
            return

        if not estado_app["grabando"]:
            estado_app["grabando"] = True
            grabador.iniciar()
            actualizar_boton_voz()
            mostrar_banner_voz("Escuchando... Pulsa el botón rojo al terminar.")
        else:
            estado_app["grabando"] = False
            estado_app["procesando_voz"] = True
            ruta_wav = grabador.detener_y_guardar()
            actualizar_boton_voz()
            mostrar_banner_voz("Procesando audio...")

            page.run_task(procesar_audio_async, ruta_wav)


#funciones de la interfaz y eventos de usuario

    def reiniciar_viaje(e):
        
#reinicia el estado de la aplicación, borrando la ruta activa, el historial y las coordenadas GPS, y vuelve a la vista inicial para que el usuario pueda crear un nuevo itinerario desde cero.
        
        estado_app["datos_json"] = None
        estado_app["ubicacion_gps"] = None
        estado_app["coordenadas_reales"] = None
        estado_app["dia_actual"] = 1
        estado_app["nombre_ubicacion_real"] = None
        estado_app["distancia_siguiente"] = None
        estado_app["visitados"].clear()
        estado_app["historial"].clear()
        estado_app["ultimo_resultado_descubrir"] = None
        estado_app["ultima_imagen_descubrir"] = None
        campo_peticion_ruta.value = ""
        banner_voz.visible = False
        renderizar_vista_ruta()
        renderizar_vista_descubrir()

    def alternar_tema(e):
        
#cambia entre el tema oscuro y el tema claro de la aplicación, actualizando los colores de fondo, superficie, texto y botones para reflejar la elección del usuario.
        
        estado_app["tema"] = "light" if estado_app["tema"] == "dark" else "dark"
        aplicar_tema()

    def cambiar_pestana(e):
        
#cambia la pestaña activa de la interfaz entre la vista de ruta y la vista de descubrimiento según la selección del usuario en la barra de navegación inferior.
        
        idx = e.control.selected_index
        vista_ruta.visible = (idx == 0)
        vista_descubrir.visible = (idx == 1)
        page.update()

    def ir_a_pestana(idx: int):
        
#cambia la pestaña activa de la interfaz a la indicada por el índice, mostrando la vista correspondiente y actualizando la barra de navegación inferior para reflejar la selección.
        
        vista_ruta.visible = (idx == 0)
        vista_descubrir.visible = (idx == 1)
        page.navigation_bar.selected_index = idx
        page.update()

    def aplicar_tema():
        
#aplica los colores del tema actual a toda la interfaz
        
        es_oscuro = (estado_app["tema"] == "dark")
        page.theme_mode = ft.ThemeMode.DARK if es_oscuro else ft.ThemeMode.LIGHT
        page.bgcolor = t("bg")

        page.appbar = ft.AppBar(
            title=ft.Text("Nexa", weight=ft.FontWeight.BOLD, color=t("text")),
            center_title=True,
            bgcolor=t("surface"),
            actions=[
                ft.IconButton(
                    icon=ft.Icons.LIGHT_MODE if es_oscuro else ft.Icons.DARK_MODE,
                    icon_color=t("text_muted"),
                    tooltip="Cambiar tema",
                    on_click=alternar_tema
                ),
                ft.IconButton(
                    icon=ft.Icons.REFRESH,
                    icon_color=t("brand_highlight"),
                    tooltip="Nuevo viaje",
                    on_click=reiniciar_viaje
                )
            ]
        )

        page.navigation_bar = ft.NavigationBar(
            selected_index=0 if vista_ruta.visible else 1,
            bgcolor=t("surface"),
            indicator_color=NEXA_GREEN if es_oscuro else NEXA_MINT,
            on_change=cambiar_pestana,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.MAP_OUTLINED, selected_icon=ft.Icons.MAP, label="Ruta"),
                ft.NavigationBarDestination(icon=ft.Icons.CAMERA_ALT_OUTLINED, selected_icon=ft.Icons.CAMERA_ALT, label="Descubrir"),
            ]
        )

        page.floating_action_button = ft.FloatingActionButton(
            icon=ft.Icons.MIC,
            bgcolor=t("brand_highlight"),
            foreground_color=t("brand_on_highlight"),
            on_click=toggle_microfono
        )

        for campo in (campo_peticion_ruta, campo_busqueda_local):
            campo.border_color = t("border")
            campo.focused_border_color = t("brand_highlight")
            campo.color = t("text")
            campo.bgcolor = t("surface")
            campo.label_style = ft.TextStyle(color=t("text_muted"))

        renderizar_vista_ruta()
        renderizar_vista_descubrir()


#ventana 1: vista de ruta, donde se muestra el itinerario generado, los días del viaje, las paradas y la posibilidad de marcar paradas como visitadas.

    def toggle_parada(e, nombre_parada):
        
#marca o desmarca una parada como visitada en la ruta activa, actualizando el estado de la aplicación y recalculando el porcentaje de paradas completadas para reflejar el progreso del viaje
        
        if nombre_parada in estado_app["visitados"]:
            estado_app["visitados"].remove(nombre_parada)
        else:
            estado_app["visitados"].add(nombre_parada)
        renderizar_vista_ruta()

    def seleccionar_dia(e, dia):
        
#cambia el día activo de la ruta, mostrando las paradas correspondientes a ese día y actualizando el estado de la aplicación para reflejar la selección del usuario.
        
        estado_app["dia_actual"] = dia
        renderizar_vista_ruta()

    def procesar_peticion_ruta(e):
        
#procesa la petición del usuario para crear o modificar un itinerario turístico, generando un nuevo JSON de ruta o actualizando el existente según la solicitud, y actualizando la interfaz para reflejar los cambios.
        
        peticion = campo_peticion_ruta.value.strip()
        if not peticion:
            return

        vista_ruta.controls.clear()
        vista_ruta.controls.append(
            ft.Container(
                content=ft.Column(
                    [
                        ft.ProgressRing(color=t("brand_highlight")),
                        ft.Text("Organizando tu ruta...", color=t("text_muted"))
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=15
                ),
                alignment=ft.alignment.Alignment(0, 0),
                padding=50
            )
        )
        page.update()

        if estado_app["datos_json"] is None:
            nuevo_json = generar_itinerario(peticion)
            if nuevo_json:
                estado_app["datos_json"] = nuevo_json
                estado_app["dia_actual"] = 1
                estado_app["visitados"].clear()
                estado_app["historial"].clear()
                estado_app["coordenadas_reales"] = None
                ruta_lista = nuevo_json.get("ruta", [])
                estado_app["ubicacion_gps"] = ruta_lista[0]["nombre"] if ruta_lista else None
                registrar_historial("user", peticion)
                registrar_historial("assistant", f"Itinerario creado para {nuevo_json.get('destino', 'tu viaje')}.")
                campo_peticion_ruta.value = ""
                renderizar_vista_descubrir()
        else:
            json_actualizado = modificar_itinerario(
                estado_app["datos_json"], peticion, estado_app["historial"]
            )
            if json_actualizado:
                estado_app["datos_json"] = json_actualizado
                registrar_historial("user", peticion)
                registrar_historial("assistant", "Ruta actualizada con los cambios solicitados.")
                campo_peticion_ruta.value = ""
                renderizar_vista_descubrir()

        renderizar_vista_ruta()

    def renderizar_vista_ruta():
        
#renderiza la vista de ruta, mostrando el itinerario actual, los días del viaje, las paradas y el progreso del usuario, o bien un formulario para crear un nuevo itinerario si no hay datos disponibles.
        
        vista_ruta.controls.clear()
        datos = estado_app["datos_json"]

        if not datos or "ruta" not in datos:
            campo_peticion_ruta.label = "Dime tu plan de viaje"
            campo_peticion_ruta.hint_text = "Ej: Voy 3 días a Roma, quiero ver Trastevere."

            boton_generar = ft.Container(
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.AUTO_AWESOME, color=NEXA_MINT),
                        ft.Text("Generar Ruta", color=t("btn_text"), weight=ft.FontWeight.BOLD)
                    ],
                    alignment=ft.MainAxisAlignment.CENTER
                ),
                bgcolor=t("btn_bg"),
                border=ft.border.Border(
                    top=ft.border.BorderSide(1, t("border")),
                    right=ft.border.BorderSide(1, t("border")),
                    bottom=ft.border.BorderSide(1, t("border")),
                    left=ft.border.BorderSide(1, t("border"))
                ),
                padding=15,
                border_radius=10,
                on_click=procesar_peticion_ruta,
                ink=True
            )

            vista_ruta.controls.extend([
                ft.Container(height=20),
                ft.Text("Planifica tu próximo viaje", size=24, weight=ft.FontWeight.BOLD, color=t("text")),
                ft.Container(height=15),
                campo_peticion_ruta,
                ft.Container(height=15),
                boton_generar
            ])
            page.update()
            return

        ruta_completa = datos["ruta"]
        total_dias = datos.get("duracion_dias", 1)
        destino = datos.get("destino", "Tu destino")

        total_paradas = len(ruta_completa)
        completadas = sum(1 for p in ruta_completa if p["nombre"] in estado_app["visitados"])
        porcentaje = int((completadas / total_paradas) * 100) if total_paradas > 0 else 0

        vista_ruta.controls.append(
            ft.Row(
                controls=[
                    ft.Text(destino, size=24, weight=ft.FontWeight.BOLD, color=t("text")),
                    ft.Container(
                        content=ft.Text(f"{porcentaje}%", size=12, weight=ft.FontWeight.BOLD, color=t("brand_on_highlight")),
                        bgcolor=t("brand_highlight"),
                        padding=ft.padding.Padding(left=10, right=10, top=4, bottom=4),
                        border_radius=12
                    )
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN
            )
        )
        vista_ruta.controls.append(ft.Container(height=12))

        chips_dias = []
        for d in range(1, total_dias + 1):
            es_activo = (d == estado_app["dia_actual"])
            chips_dias.append(
                ft.Container(
                    content=ft.Text(
                        f"Día {d}",
                        color=t("brand_on_highlight") if es_activo else t("text"),
                        weight=ft.FontWeight.BOLD,
                        size=13
                    ),
                    bgcolor=t("brand_highlight") if es_activo else t("surface"),
                    border=ft.border.Border(
                        top=ft.border.BorderSide(1, t("border")),
                        right=ft.border.BorderSide(1, t("border")),
                        bottom=ft.border.BorderSide(1, t("border")),
                        left=ft.border.BorderSide(1, t("border"))
                    ) if not es_activo else None,
                    padding=ft.padding.Padding(left=16, right=16, top=8, bottom=8),
                    border_radius=20,
                    on_click=lambda e, dia=d: seleccionar_dia(e, dia),
                    ink=True
                )
            )

        vista_ruta.controls.append(ft.Row(controls=chips_dias, scroll=ft.ScrollMode.AUTO, spacing=8))
        vista_ruta.controls.append(ft.Container(height=12))

        nombres_paradas = [p["nombre"] for p in ruta_completa]
        if estado_app["ubicacion_gps"] not in nombres_paradas:
            estado_app["ubicacion_gps"] = nombres_paradas[0] if nombres_paradas else None

        opciones_gps = [
            ft.dropdown.Option(key=p["nombre"], text=f"Día {p.get('dia_asignado', 1)} · {p['nombre']}")
            for p in ruta_completa
        ]
        selector_gps = ft.Dropdown(
            label=" Ubicación GPS",
            value=estado_app["ubicacion_gps"],
            options=opciones_gps,
            border_color=t("border"),
            focused_border_color=t("brand_highlight"),
            bgcolor=t("surface"),
            color=t("text"),
            text_size=13,
            border_radius=10,
            expand=True,
            on_select=cambiar_ubicacion_gps
        )

        gps_real_activo = estado_app["coordenadas_reales"] is not None
        boton_gps_real = ft.IconButton(
            icon=ft.Icons.MY_LOCATION,
            icon_color=t("brand_on_highlight") if gps_real_activo else t("brand_highlight"),
            bgcolor=t("brand_highlight") if gps_real_activo else t("surface"),
            tooltip="Usar mi ubicación GPS",
            on_click=activar_gps_real
        )

        vista_ruta.controls.append(
            ft.Row(controls=[selector_gps, boton_gps_real], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        )
        if gps_real_activo:
            nombre = estado_app["nombre_ubicacion_real"] or "tu ubicación actual"
            ruta_dia_tmp = [p for p in ruta_completa if p.get("dia_asignado") == estado_app["dia_actual"]]
            siguiente = next(
                (p["nombre"] for p in ruta_dia_tmp if p["nombre"] not in estado_app["visitados"]),
                None
            )
            if siguiente:
                verbo = "comenzar" if len(estado_app["visitados"]) == 0 else "continuar"
                dist = f" (a {estado_app['distancia_siguiente']})" if estado_app["distancia_siguiente"] else ""
                msg_gps = f"Estás en {nombre}. Dirígete hacia {siguiente}{dist} para {verbo} el itinerario."
            else:
                msg_gps = f"Estás en {nombre}. ¡Has completado todas las paradas de hoy!"

            vista_ruta.controls.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Icon(ft.Icons.NAVIGATION_ROUNDED, size=16, color=t("brand_highlight")),
                            ft.Text(msg_gps, size=12, color=t("text"), expand=True)
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.START
                    ),
                    bgcolor=t("surface"),
                    border=ft.border.Border(
                        top=ft.border.BorderSide(1, t("brand_highlight")),
                        right=ft.border.BorderSide(1, t("brand_highlight")),
                        bottom=ft.border.BorderSide(1, t("brand_highlight")),
                        left=ft.border.BorderSide(1, t("brand_highlight"))
                    ),
                    padding=10,
                    border_radius=10,
                    margin=ft.margin.Margin(top=8, bottom=0, left=0, right=0)
                )
            )
        vista_ruta.controls.append(ft.Container(height=16))

        ruta_dia = [p for p in ruta_completa if p.get("dia_asignado") == estado_app["dia_actual"]]
        primera_pendiente_idx = next(
            (i for i, p in enumerate(ruta_dia) if p["nombre"] not in estado_app["visitados"]),
            None
        )

        for i, parada in enumerate(ruta_dia):
            es_ultimo = (i == len(ruta_dia) - 1)
            esta_visitado = parada["nombre"] in estado_app["visitados"]
            es_siguiente = (i == primera_pendiente_idx)

            if esta_visitado:
                color_fondo = NEXA_GREEN
                borde = None
                icono_centro = ft.Icon(ft.Icons.CHECK, size=16, color=NEXA_CREAM)
                color_titulo = t("text_muted")
                color_desc = t("text_muted")
                color_linea = NEXA_GREEN
                etiqueta = None
            elif es_siguiente:
                color_fondo = t("brand_highlight")
                borde = None
                icono_centro = ft.Container(width=8, height=8, border_radius=4, bgcolor=t("brand_on_highlight"))
                color_titulo = t("text")
                color_desc = t("text_muted")
                color_linea = t("brand_highlight")
                etiqueta = ft.Text("AHORA", size=10, color=t("brand_highlight"), weight=ft.FontWeight.BOLD)
            else:
                color_fondo = ft.Colors.TRANSPARENT
                borde = ft.border.Border(
                    top=ft.border.BorderSide(2, t("border")),
                    right=ft.border.BorderSide(2, t("border")),
                    bottom=ft.border.BorderSide(2, t("border")),
                    left=ft.border.BorderSide(2, t("border"))
                )
                icono_centro = None
                color_titulo = t("text")
                color_desc = t("text_muted")
                color_linea = t("border")
                etiqueta = None

            textos = [ft.Text(parada["nombre"], weight=ft.FontWeight.BOLD, size=16, color=color_titulo)]
            if not gps_real_activo and parada["nombre"] == estado_app["ubicacion_gps"]:
                textos.append(ft.Text(" ESTÁS AQUÍ (GPS)", size=10, color=NEXA_MINT, weight=ft.FontWeight.BOLD))
            if etiqueta:
                textos.append(etiqueta)
            textos.append(ft.Text(parada["descripcion_corta"], size=13, color=color_desc))

            vista_ruta.controls.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Container(
                                content=icono_centro,
                                bgcolor=color_fondo,
                                border=borde,
                                width=30,
                                height=30,
                                border_radius=15,
                                alignment=ft.alignment.Alignment(0, 0)
                            ),
                            ft.Column(controls=textos, spacing=2, expand=True)
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        spacing=12
                    ),
                    on_click=lambda e, nombre=parada["nombre"]: toggle_parada(e, nombre),
                    padding=ft.padding.Padding(top=6, bottom=6, left=4, right=4),
                    border_radius=8,
                    ink=True
                )
            )

            if not es_ultimo:
                vista_ruta.controls.append(
                    ft.Container(
                        width=2,
                        height=30,
                        bgcolor=color_linea,
                        margin=ft.margin.Margin(left=18, top=0, right=0, bottom=0)
                    )
                )

        vista_ruta.controls.append(ft.Container(height=20))
        vista_ruta.controls.append(ft.Divider(color=t("border")))
        vista_ruta.controls.append(ft.Container(height=10))

        campo_peticion_ruta.label = "¿Quieres ajustar la ruta?"
        campo_peticion_ruta.hint_text = "Ej: Añade una parada en un café en el Día 1"

        boton_ajustar = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.AUTO_AWESOME, color=NEXA_MINT),
                    ft.Text("Actualizar Ruta", color=t("btn_text"), weight=ft.FontWeight.BOLD)
                ],
                alignment=ft.MainAxisAlignment.CENTER
            ),
            bgcolor=t("btn_bg"),
            border=ft.border.Border(
                top=ft.border.BorderSide(1, t("border")),
                right=ft.border.BorderSide(1, t("border")),
                bottom=ft.border.BorderSide(1, t("border")),
                left=ft.border.BorderSide(1, t("border"))
            ),
            padding=12,
            border_radius=10,
            on_click=procesar_peticion_ruta,
            ink=True
        )

        vista_ruta.controls.extend([
            campo_peticion_ruta,
            ft.Container(height=10),
            boton_ajustar,
            ft.Container(height=70)
        ])

        page.update()


#ventana 2: vista de descubrimiento, donde se pueden buscar recomendaciones de lugares cercanos o analizar fotos de monumentos para obtener información contextual.

    def solicitar_recomendacion(e):
        
#solicita una recomendación de lugares cercanos según la petición del usuario
        
        peticion = campo_busqueda_local.value.strip()
        if not peticion:
            return

        campo_busqueda_local.visible = False  
        contenedor_resultados.controls.clear()
        contenedor_resultados.controls.append(
            ft.Container(content=ft.ProgressRing(color=t("brand_highlight")), alignment=ft.alignment.Alignment(0, 0), padding=50)
        )
        page.update() #muestra un indicador de progreso mientras se realiza la búsqueda

        try:
            lugares_crudos = ejecutar_busqueda_places(peticion)

            if lugares_crudos:
                recomendacion = generar_recomendacion_contextual(
                    peticion, lugares_crudos, estado_app["historial"]
                )
                estado_app["ultima_imagen_descubrir"] = None
                estado_app["ultimo_resultado_descubrir"] = recomendacion
                registrar_historial("user", peticion)
                registrar_historial("assistant", recomendacion)
            else:
                estado_app["ultimo_resultado_descubrir"] = "No se encontraron sitios o falló la conexión con Google."
        finally:
            campo_busqueda_local.value = ""
            campo_busqueda_local.visible = True
            renderizar_vista_descubrir()

    async def analizar_foto_click(e):
        
#de manera asíncrona para no bloquear la interfaz, permite al usuario seleccionar una foto de un monumento y luego analiza la imagen usando la API de Cloud Vision para obtener información contextual sobre el monumento detectado
        
        try:
            archivos = await file_picker.pick_files(
                dialog_title="Muestra el monumento que quieres descubrir",
                file_type=ft.FilePickerFileType.IMAGE,
                allow_multiple=False
            )
            if not archivos:
                return

            ruta_imagen = archivos[0].path
            if not ruta_imagen:
                return

            contenedor_resultados.controls.clear()
            contenedor_resultados.controls.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.ProgressRing(color=t("brand_highlight")),
                            ft.Text("Analizando imagen y obteniendo información", color=t("text_muted"))
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12
                    ),
                    alignment=ft.alignment.Alignment(0, 0),
                    padding=40
                )
            )
            page.update()

            datos_vision = await asyncio.to_thread(analizar_imagen_monumento, ruta_imagen)
            destino_actual = estado_app["datos_json"].get("destino") if estado_app["datos_json"] else None
            explicacion = await asyncio.to_thread(generar_explicacion_monumento, datos_vision, destino_actual)

            estado_app["ultima_imagen_descubrir"] = ruta_imagen
            estado_app["ultimo_resultado_descubrir"] = explicacion

            monumentos = datos_vision.get("monumentos", []) if datos_vision else []
            nombre_detectado = monumentos[0] if monumentos else "una imagen de viaje"
            registrar_historial("user", f"He analizado una foto de {nombre_detectado}.")
            registrar_historial("assistant", explicacion)

            renderizar_vista_descubrir()

        except Exception as ex:
            print(f"[ERROR VISION] {ex}")
            estado_app["ultimo_resultado_descubrir"] = "No se pudo analizar la imagen seleccionada."
            renderizar_vista_descubrir()

    def renderizar_vista_descubrir():
        
#renderiza la vista de descubrimiento, mostrando el campo de búsqueda, los botones para buscar o analizar fotos, y los resultados obtenidos de la última búsqueda o análisis de imagen, incluyendo texto e imágenes si están disponibles.
        
        vista_descubrir.controls.clear()

        gps_real_activo = estado_app["coordenadas_reales"] is not None
        fila_ubicacion = ft.Row(
            controls=[
                ft.Text(f" Buscando {obtener_contexto_ubicacion()}", size=12, color=t("brand_highlight"), expand=True),
                ft.IconButton(
                    icon=ft.Icons.MY_LOCATION,
                    icon_size=18,
                    icon_color=t("brand_on_highlight") if gps_real_activo else t("brand_highlight"),
                    bgcolor=t("brand_highlight") if gps_real_activo else t("surface"),
                    tooltip="Usar mi ubicación GPS real",
                    on_click=activar_gps_real
                )
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER
        )

        boton_buscar_local = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.SEARCH, color=NEXA_MINT),
                    ft.Text("Descubrir", color=t("btn_text"), weight=ft.FontWeight.BOLD)
                ],
                alignment=ft.MainAxisAlignment.CENTER
            ),
            bgcolor=t("btn_bg"),
            border=ft.border.Border(
                top=ft.border.BorderSide(1, t("border")),
                right=ft.border.BorderSide(1, t("border")),
                bottom=ft.border.BorderSide(1, t("border")),
                left=ft.border.BorderSide(1, t("border"))
            ),
            padding=15,
            border_radius=10,
            expand=True,
            on_click=solicitar_recomendacion,
            ink=True
        )

        boton_foto = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.CAMERA_ALT, color=NEXA_MINT),
                    ft.Text("Foto", color=t("btn_text"), weight=ft.FontWeight.BOLD)
                ],
                alignment=ft.MainAxisAlignment.CENTER
            ),
            bgcolor=t("btn_bg"),
            border=ft.border.Border(
                top=ft.border.BorderSide(1, t("border")),
                right=ft.border.BorderSide(1, t("border")),
                bottom=ft.border.BorderSide(1, t("border")),
                left=ft.border.BorderSide(1, t("border"))
            ),
            padding=15,
            border_radius=10,
            on_click=analizar_foto_click,
            ink=True
        )

        contenedor_resultados.controls.clear()
        if estado_app["ultima_imagen_descubrir"]:
            contenedor_resultados.controls.append(
                ft.Image(
                    src=estado_app["ultima_imagen_descubrir"],
                    width=360,
                    height=180,
                    border_radius=10
                )
            )

        if estado_app["ultimo_resultado_descubrir"]:
            contenedor_resultados.controls.append(
                ft.Container(
                    content=ft.Text(estado_app["ultimo_resultado_descubrir"], color=t("text"), size=14),
                    bgcolor=t("surface"),
                    border=ft.border.Border(
                        top=ft.border.BorderSide(1, t("border")),
                        right=ft.border.BorderSide(1, t("border")),
                        bottom=ft.border.BorderSide(1, t("border")),
                        left=ft.border.BorderSide(1, t("border"))
                    ),
                    padding=15,
                    border_radius=10
                )
            )

        vista_descubrir.controls.extend([
            ft.Text("Explora tu alrededor", size=24, weight=ft.FontWeight.BOLD, color=t("text")),
            fila_ubicacion,
            campo_busqueda_local,
            ft.Row(controls=[boton_buscar_local, boton_foto], spacing=10),
            ft.Divider(color=t("border")),
            contenedor_resultados,
            ft.Container(height=70)
        ])
        page.update()

    page.add(banner_voz, vista_ruta, vista_descubrir)
    aplicar_tema()

if __name__ == "__main__":
    ft.run(main)