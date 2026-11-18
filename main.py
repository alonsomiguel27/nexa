import flet as ft
from llm_service import generar_itinerario, modificar_itinerario, generar_recomendacion_contextual
from maps_service import buscar_lugares_por_texto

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
        "bg": "#0F1111",            # Negro carbón suave
        "surface": "#181B1B",       # Tarjetas y barras
        "border": "#2A2E2E",        # Bordes sutiles
        "text": "#F1EFE6",          # Crema muy legible
        "text_muted": "#8E9694",    # Gris neutro
        "brand_highlight": NEXA_MINT,   # Menta brilla mejor sobre oscuro
        "brand_on_highlight": NEXA_DARK_GREEN,
        "btn_bg": "#1F2423",        # Botón neutro elegante
        "btn_text": "#F1EFE6",
    },
    "light": {
        "bg": "#F7F8F7",            # Blanco roto minimalista
        "surface": "#FFFFFF",       # Tarjetas y barras blancas
        "border": "#E2E6E5",        # Bordes suaves
        "text": "#121716",          # Casi negro
        "text_muted": "#646E6C",    # Gris medio
        "brand_highlight": NEXA_GREEN,  # Verde bosque contrasta mejor sobre claro
        "brand_on_highlight": "#FFFFFF",
        "btn_bg": "#121716",        # Botón oscuro minimalista
        "btn_text": "#FFFFFF",
    }
}

def main(page: ft.Page):
    page.title = "Nexa - Asistente de Viaje"
    page.window.width = 400
    page.window.height = 800
    page.window.resizable = False
    page.padding = 20

    estado_app = {
        "tema": "dark",
        "datos_json": None,
        "dia_actual": 1,
        "visitados": set(),
        "ultimo_resultado_descubrir": None
    }

    def t(key: str) -> str:
        """Devuelve el color correspondiente al tema activo."""
        return THEMES[estado_app["tema"]][key]

    # ==========================================
    # VISTAS (PANTALLAS)
    # ==========================================
    vista_ruta = ft.Column(expand=True, visible=True, scroll=ft.ScrollMode.AUTO, spacing=0)
    vista_descubrir = ft.Column(expand=True, visible=False, scroll=ft.ScrollMode.AUTO, spacing=15)

    # ==========================================
    # CAMPOS DE TEXTO (Se actualizan al cambiar tema)
    # ==========================================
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
    # ACCIONES GLOBALES Y TEMA
    # ==========================================
    def reiniciar_viaje(e):
        estado_app["datos_json"] = None
        estado_app["dia_actual"] = 1
        estado_app["visitados"].clear()
        campo_peticion_ruta.value = ""
        renderizar_vista_ruta()

    def alternar_tema(e):
        estado_app["tema"] = "light" if estado_app["tema"] == "dark" else "dark"
        aplicar_tema()

    def cambiar_pestana(e):
        idx = e.control.selected_index
        vista_ruta.visible = (idx == 0)
        vista_descubrir.visible = (idx == 1)
        page.update()

    def aplicar_tema():
        es_oscuro = (estado_app["tema"] == "dark")
        page.theme_mode = ft.ThemeMode.DARK if es_oscuro else ft.ThemeMode.LIGHT
        page.bgcolor = t("bg")

        # AppBar neutra con acento Nexa solo en iconos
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

        # Barra de navegación minimalista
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

        # Botón flotante de voz con identidad Nexa
        page.floating_action_button = ft.FloatingActionButton(
            icon=ft.Icons.MIC,
            bgcolor=t("brand_highlight"),
            foreground_color=t("brand_on_highlight"),
            on_click=lambda e: print("Micrófono pulsado - Fase 4 pendiente")
        )

        # Estilos de inputs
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

        # ESTADO A: Formulario inicial
        if not datos or "ruta" not in datos:
            campo_peticion_ruta.label = "Dime tu plan de viaje"
            campo_peticion_ruta.hint_text = "Ej: Voy 3 días a Roma, quiero ver Trastevere."

            boton_generar = ft.Container(
                content=ft.Row(
                    [
                        # Icono de IA con color distintivo Nexa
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

        # ESTADO B: Ruta activa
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

        # Selector horizontal libre de días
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

        # Nodos de la ruta (Aquí vive la paleta Forest & Mint)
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

        # Panel inferior de ajuste conversacional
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

    page.add(vista_ruta, vista_descubrir)
    aplicar_tema()

if __name__ == "__main__":
    ft.run(main)