import asyncio
import flet as ft
from llm_service import (
    generar_itinerario,
    modificar_itinerario,
    generar_recomendacion_contextual,
    clasificar_intencion,
    responder_consulta_ruta
)
from maps_service import buscar_lugares_por_texto
from audio_service import GrabadorAudio, transcribir_audio, hablar, detener_audio

# ==========================================
# IDENTIDAD DE MARCA (Forest & Mint)
# ==========================================
NEXA_DARK_GREEN = "#102A26"
NEXA_GREEN = "#287C68"
NEXA_MINT = "#A7DCCB"
NEXA_CREAM = "#F1EFE6"

# ==========================================
# PALETAS NEUTRAS (Lienzo Minimalista)
# ==========================================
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

    estado_app = {
        "tema": "dark",
        "datos_json": None,
        "dia_actual": 1,
        "visitados": set(),
        "ultimo_resultado_descubrir": None,
        "grabando": False,
        "procesando_voz": False
    }

    def t(key: str) -> str:
        return THEMES[estado_app["tema"]][key]

    # ==========================================
    # BANNER DE ESTADO DE VOZ
    # ==========================================
    texto_banner_voz = ft.Text("", size=13, expand=True)

    def silenciar_nexa(e):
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

    # ==========================================
    # VISTAS (PANTALLAS)
    # ==========================================
    vista_ruta = ft.Column(expand=True, visible=True, scroll=ft.ScrollMode.AUTO, spacing=0)
    vista_descubrir = ft.Column(expand=True, visible=False, scroll=ft.ScrollMode.AUTO, spacing=15)

    campo_peticion_ruta = ft.TextField(
        label="Dime tu plan de viaje",
        hint_text="Ej: Voy 3 días a Roma, quiero ver Trastevere.",
        multiline=True,
        min_lines=2,
        border_radius=10
    )

    campo_busqueda_local = ft.TextField(
        label="¿Qué te apetece?",
        hint_text="Ej: Un restaurante italiano por Gran Vía",
        multiline=True,
        border_radius=10
    )

    contenedor_resultados = ft.Column(spacing=15)

    # ==========================================
    # FLUJO CONVERSACIONAL POR VOZ (FASE 4.4)
    # ==========================================
    def actualizar_boton_voz():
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
        try:
            # 1. Speech-to-Text (Groq Whisper) en segundo plano
            texto = await asyncio.to_thread(transcribir_audio, ruta_wav)
            if not texto:
                mostrar_banner_voz("No te he entendido bien. Inténtalo de nuevo.")
                return

            mostrar_banner_voz(f'"{texto}"')

            # 2. Enrutamiento híbrido por intención
            tiene_ruta = estado_app["datos_json"] is not None
            intencion = await asyncio.to_thread(clasificar_intencion, texto, tiene_ruta)
            print(f"[VOZ] Texto: '{texto}' -> Intención: {intencion}")
            respuesta_voz = ""

            if intencion == "crear_ruta":
                mostrar_banner_voz("Creando tu itinerario...")
                nuevo_json = await asyncio.to_thread(generar_itinerario, texto)
                if nuevo_json:
                    estado_app["datos_json"] = nuevo_json
                    estado_app["dia_actual"] = 1
                    estado_app["visitados"].clear()
                    renderizar_vista_ruta()
                    ir_a_pestana(0)
                    respuesta_voz = f"Listo, he organizado tu itinerario para {nuevo_json.get('destino', 'tu viaje')}."
                else:
                    respuesta_voz = "Lo siento, hubo un problema al generar la ruta."

            elif intencion == "modificar_ruta":
                mostrar_banner_voz("Ajustando tu ruta...")
                json_act = await asyncio.to_thread(modificar_itinerario, estado_app["datos_json"], texto)
                if json_act:
                    estado_app["datos_json"] = json_act
                    renderizar_vista_ruta()
                    ir_a_pestana(0)
                    respuesta_voz = "He actualizado tu ruta con los cambios que me has pedido."
                else:
                    respuesta_voz = "No he podido aplicar ese cambio sobre tu ruta."

            elif intencion == "buscar_lugar":
                mostrar_banner_voz("Buscando recomendaciones cercanas...")
                destino_actual = estado_app["datos_json"].get("destino", "Madrid") if estado_app["datos_json"] else "Madrid"
                lugares_crudos = await asyncio.to_thread(buscar_lugares_por_texto, f"{texto} en {destino_actual}")
                if lugares_crudos:
                    recomendacion = await asyncio.to_thread(generar_recomendacion_contextual, texto, lugares_crudos)
                    estado_app["ultimo_resultado_descubrir"] = recomendacion
                    renderizar_vista_descubrir()
                    ir_a_pestana(1)
                    respuesta_voz = recomendacion
                else:
                    respuesta_voz = "No he encontrado sitios cercanos para esa búsqueda."

            else:  # consulta_ruta
                mostrar_banner_voz("Consultando tu itinerario...")
                respuesta_voz = await asyncio.to_thread(responder_consulta_ruta, texto, estado_app["datos_json"])
                mostrar_banner_voz(respuesta_voz)

            # 3. Actualizamos la UI en el hilo principal y cedemos el turno antes de hablar
            if respuesta_voz:
                if intencion != "consulta_ruta":
                    resumen = f'Nexa: {respuesta_voz[:90]}...' if len(respuesta_voz) > 90 else f'Nexa: {respuesta_voz}'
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

            # Ejecuta la corrutina en el bucle principal de Flet
            page.run_task(procesar_audio_async, ruta_wav)

    # ==========================================
    # ACCIONES GLOBALES Y TEMA
    # ==========================================
    def reiniciar_viaje(e):
        estado_app["datos_json"] = None
        estado_app["dia_actual"] = 1
        estado_app["visitados"].clear()
        campo_peticion_ruta.value = ""
        banner_voz.visible = False
        renderizar_vista_ruta()

    def alternar_tema(e):
        estado_app["tema"] = "light" if estado_app["tema"] == "dark" else "dark"
        aplicar_tema()

    def cambiar_pestana(e):
        idx = e.control.selected_index
        vista_ruta.visible = (idx == 0)
        vista_descubrir.visible = (idx == 1)
        page.update()
    
    def ir_a_pestana(idx: int):
        vista_ruta.visible = (idx == 0)
        vista_descubrir.visible = (idx == 1)
        page.navigation_bar.selected_index = idx
        page.update()

    def aplicar_tema():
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

    # ==========================================
    # PESTAÑA 1: RUTA DINÁMICA
    # ==========================================
    def toggle_parada(e, nombre_parada):
        if nombre_parada in estado_app["visitados"]:
            estado_app["visitados"].remove(nombre_parada)
        else:
            estado_app["visitados"].add(nombre_parada)
        renderizar_vista_ruta()

    def seleccionar_dia(e, dia):
        estado_app["dia_actual"] = dia
        renderizar_vista_ruta()

    def procesar_peticion_ruta(e):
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
                campo_peticion_ruta.value = ""
        else:
            json_actualizado = modificar_itinerario(estado_app["datos_json"], peticion)
            if json_actualizado:
                estado_app["datos_json"] = json_actualizado
                campo_peticion_ruta.value = ""

        renderizar_vista_ruta()

    def renderizar_vista_ruta():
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
        vista_ruta.controls.append(ft.Container(height=20))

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

    # ==========================================
    # PESTAÑA 2: DESCUBRIR (RAG Google Maps)
    # ==========================================
    def solicitar_recomendacion(e):
        peticion = campo_busqueda_local.value.strip()
        if not peticion:
            return

        contenedor_resultados.controls.clear()
        contenedor_resultados.controls.append(
            ft.Container(content=ft.ProgressRing(color=t("brand_highlight")), alignment=ft.alignment.Alignment(0, 0), padding=50)
        )
        page.update()

        destino_actual = estado_app["datos_json"].get("destino", "Madrid") if estado_app["datos_json"] else "Madrid"
        lugares_crudos = buscar_lugares_por_texto(f"{peticion} en {destino_actual}")

        if lugares_crudos:
            estado_app["ultimo_resultado_descubrir"] = generar_recomendacion_contextual(peticion, lugares_crudos)
        else:
            estado_app["ultimo_resultado_descubrir"] = "No se encontraron sitios o falló la conexión con Google."

        renderizar_vista_descubrir()

    def renderizar_vista_descubrir():
        vista_descubrir.controls.clear()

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
            on_click=solicitar_recomendacion,
            ink=True
        )

        contenedor_resultados.controls.clear()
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
            campo_busqueda_local,
            boton_buscar_local,
            ft.Divider(color=t("border")),
            contenedor_resultados
        ])
        page.update()

    page.add(banner_voz, vista_ruta, vista_descubrir)
    aplicar_tema()

if __name__ == "__main__":
    ft.run(main)