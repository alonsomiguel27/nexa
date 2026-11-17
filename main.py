import flet as ft
from llm_service import generar_itinerario, generar_recomendacion_contextual
from maps_service import buscar_lugares_por_texto # Importamos la nueva función

def main(page: ft.Page):
    page.title = "Nexa - Asistente de Viaje"
    page.window.width = 400
    page.window.height = 800
    page.window.resizable = False
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = ft.Colors.BLACK
    page.padding = 20

    page.appbar = ft.AppBar(
        title=ft.Text("Nexa", weight=ft.FontWeight.BOLD),
        center_title=True,
        bgcolor=ft.Colors.GREY_900,
    )

    # BOTÓN FLOTANTE OMNIPRESENTE (Para la Fase 4 de Voz)
    page.floating_action_button = ft.FloatingActionButton(
        icon=ft.Icons.MIC,
        bgcolor=ft.Colors.AMBER,
        on_click=lambda e: print("Micrófono pulsado - Fase 4 pendiente")
    )

    estado_app = {
        "datos_json": None,
        "dia_actual": 1,
        "nodo_actual_idx": 0,
    }

    # ==========================================
    # VISTAS (PANTALLAS)
    # ==========================================
    vista_ruta = ft.Column(expand=True, visible=True, scroll=ft.ScrollMode.AUTO, spacing=0)
    vista_descubrir = ft.Column(expand=True, visible=False, scroll=ft.ScrollMode.AUTO, spacing=15)

    def cambiar_pestana(e):
        idx = e.control.selected_index
        vista_ruta.visible = (idx == 0)
        vista_descubrir.visible = (idx == 1)
        page.update()

    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        bgcolor=ft.Colors.GREY_900,
        on_change=cambiar_pestana,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.MAP_OUTLINED, selected_icon=ft.Icons.MAP, label="Ruta"),
            ft.NavigationBarDestination(icon=ft.Icons.CAMERA_ALT_OUTLINED, selected_icon=ft.Icons.CAMERA_ALT, label="Descubrir"),
        ]
    )

    # ==========================================
    # PESTAÑA 1: RUTA
    # ==========================================
    campo_peticion_ruta = ft.TextField(
        label="Dime tu plan de viaje", 
        hint_text="Ej: Voy 3 días a Roma, quiero ver Trastevere.", 
        border_color=ft.Colors.GREY_700,
        color=ft.Colors.WHITE,
        multiline=True,
        min_lines=2
    )

    def avanzar_parada(e, index_pulsado):
        if index_pulsado == estado_app["nodo_actual_idx"] + 1:
            estado_app["nodo_actual_idx"] = index_pulsado
            renderizar_nodos()
        elif index_pulsado == estado_app["nodo_actual_idx"]:
            estado_app["nodo_actual_idx"] += 1
            renderizar_nodos()

    def avanzar_dia(e):
        estado_app["dia_actual"] += 1
        estado_app["nodo_actual_idx"] = 0
        renderizar_nodos()

    def renderizar_nodos():
        controles_mantener = vista_ruta.controls[:5]
        vista_ruta.controls.clear()
        vista_ruta.controls.extend(controles_mantener)
        
        datos = estado_app["datos_json"]
        if datos and "ruta" in datos:
            ruta_dia = [p for p in datos["ruta"] if p.get("dia_asignado") == estado_app["dia_actual"]]
            total_dias = datos.get("duracion_dias", 1)
            
            vista_ruta.controls.append(ft.Container(height=20))
            vista_ruta.controls.append(ft.Text(f"Día {estado_app['dia_actual']} en {datos.get('destino', 'Destino')}", weight=ft.FontWeight.BOLD, size=20))
            vista_ruta.controls.append(ft.Container(height=20))

            nodo_idx = estado_app["nodo_actual_idx"]

            if nodo_idx >= len(ruta_dia):
                porcentaje = int((estado_app["dia_actual"] / total_dias) * 100)
                vista_ruta.controls.append(
                    ft.Column(
                        controls=[
                            ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, color=ft.Colors.GREEN_400, size=50),
                            ft.Text(f"¡Día {estado_app['dia_actual']} completado!", size=22, weight=ft.FontWeight.BOLD),
                            ft.Text(f"Has completado el {porcentaje}% de tu viaje.", color=ft.Colors.GREY_400),
                            ft.Container(height=20)
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER
                    )
                )
                if estado_app["dia_actual"] < total_dias:
                    vista_ruta.controls.append(
                        ft.Container(
                            content=ft.Text(f"Vamos con el Día {estado_app['dia_actual'] + 1}", color=ft.Colors.BLACK, weight=ft.FontWeight.BOLD),
                            bgcolor=ft.Colors.AMBER, padding=15, border_radius=8, alignment=ft.alignment.Alignment(0,0), on_click=avanzar_dia, ink=True
                        )
                    )
                else:
                    vista_ruta.controls.append(ft.Text("¡Viaje finalizado!", color=ft.Colors.AMBER, text_align=ft.TextAlign.CENTER))
                page.update()
                return

            for i, parada in enumerate(ruta_dia):
                es_ultimo = (i == len(ruta_dia) - 1)
                
                if i < nodo_idx:
                    color_fondo, borde, icono_centro, color_linea = ft.Colors.TRANSPARENT, ft.border.Border(top=ft.border.BorderSide(2, ft.Colors.GREY_700), right=ft.border.BorderSide(2, ft.Colors.GREY_700), bottom=ft.border.BorderSide(2, ft.Colors.GREY_700), left=ft.border.BorderSide(2, ft.Colors.GREY_700)), ft.Icon(ft.Icons.CHECK, size=14, color=ft.Colors.GREY_500), ft.Colors.GREY_800
                elif i == nodo_idx:
                    color_fondo, borde, icono_centro, color_linea = ft.Colors.AMBER_700, None, ft.Container(width=8, height=8, border_radius=4, bgcolor=ft.Colors.BLACK), ft.Colors.AMBER_700
                else:
                    color_fondo, borde, icono_centro, color_linea = ft.Colors.TRANSPARENT, ft.border.Border(top=ft.border.BorderSide(2, ft.Colors.GREY_800), right=ft.border.BorderSide(2, ft.Colors.GREY_800), bottom=ft.border.BorderSide(2, ft.Colors.GREY_800), left=ft.border.BorderSide(2, ft.Colors.GREY_800)), None, ft.Colors.GREY_900

                textos = [ft.Text(parada["nombre"], weight=ft.FontWeight.BOLD, size=16, color=ft.Colors.WHITE if i == nodo_idx else ft.Colors.GREY_500)]
                if i == nodo_idx: textos.append(ft.Text("AHORA", size=10, color=ft.Colors.AMBER_700, weight=ft.FontWeight.BOLD))
                textos.append(ft.Text(parada["descripcion_corta"], size=13, color=ft.Colors.GREY_400 if i == nodo_idx else ft.Colors.GREY_600))
                
                vista_ruta.controls.append(
                    ft.Container(
                        content=ft.Row(
                            controls=[
                                ft.Container(content=icono_centro, bgcolor=color_fondo, border=borde, width=30, height=30, border_radius=15, alignment=ft.alignment.Alignment(0, 0)),
                                ft.Column(controls=textos, spacing=2, expand=True)
                            ],
                            vertical_alignment=ft.CrossAxisAlignment.START
                        ),
                        on_click=lambda e, index=i: avanzar_parada(e, index), padding=ft.padding.Padding(top=5, bottom=5, left=0, right=0), border_radius=8, ink=True 
                    )
                )
                if not es_ultimo:
                    vista_ruta.controls.append(ft.Container(width=2, height=35, bgcolor=color_linea, margin=ft.margin.Margin(left=14, top=0, right=0, bottom=0)))
        page.update()

    def solicitar_ruta(e):
        peticion = campo_peticion_ruta.value
        if not peticion: return

        vista_ruta.controls[:] = vista_ruta.controls[:5]
        vista_ruta.controls.append(ft.Container(content=ft.ProgressRing(color=ft.Colors.AMBER), alignment=ft.alignment.Alignment(0, 0), padding=50))
        page.update()

        datos_json = generar_itinerario(peticion)
        if datos_json:
            estado_app["datos_json"] = datos_json
            estado_app["dia_actual"] = 1
            estado_app["nodo_actual_idx"] = 0
            renderizar_nodos()
        else:
            vista_ruta.controls[:] = vista_ruta.controls[:5]
            vista_ruta.controls.append(ft.Text("Error al generar la ruta.", color=ft.Colors.RED))
            page.update()

    boton_generar_ruta = ft.Container(
        content=ft.Row([ft.Icon(ft.Icons.AUTO_AWESOME, color=ft.Colors.WHITE), ft.Text("Generar Ruta", color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD)], alignment=ft.MainAxisAlignment.CENTER),
        bgcolor=ft.Colors.BLUE_900, padding=15, border_radius=8, on_click=solicitar_ruta, ink=True
    )

    vista_ruta.controls.extend([
        ft.Text("Planifica tu próximo viaje", size=24, weight=ft.FontWeight.BOLD),
        campo_peticion_ruta,
        ft.Container(height=10),
        boton_generar_ruta,
        ft.Divider(color=ft.Colors.TRANSPARENT)
    ])

    # ==========================================
    # PESTAÑA 2: DESCUBRIR (RAG Google Maps)
    # ==========================================
    campo_busqueda_local = ft.TextField(
        label="¿Qué te apetece?", 
        hint_text="Ej: Un restaurante italiano por Gran Vía",
        border_color=ft.Colors.GREY_700,
        color=ft.Colors.WHITE,
        multiline=True
    )
    
    contenedor_resultados = ft.Column(spacing=15)

    def solicitar_recomendacion(e):
        peticion = campo_busqueda_local.value
        if not peticion: return

        contenedor_resultados.controls.clear()
        contenedor_resultados.controls.append(ft.Container(content=ft.ProgressRing(color=ft.Colors.AMBER), alignment=ft.alignment.Alignment(0, 0), padding=50))
        page.update()

        # AQUÍ ESTÁ LA MAGIA: Le pasamos tu frase LITERAL a Google Maps
        # Google extraerá "italiano" y "gran vía" por su cuenta
        lugares_crudos = buscar_lugares_por_texto(peticion + " en Madrid") 
        
        if lugares_crudos:
            respuesta_llm = generar_recomendacion_contextual(peticion, lugares_crudos)
            contenedor_resultados.controls.clear()
            contenedor_resultados.controls.append(
                ft.Container(
                    content=ft.Text(respuesta_llm, color=ft.Colors.WHITE, size=14),
                    bgcolor=ft.Colors.GREY_900, padding=15, border_radius=8
                )
            )
        else:
            contenedor_resultados.controls.clear()
            contenedor_resultados.controls.append(ft.Text("No se encontraron sitios o falló la conexión con Google.", color=ft.Colors.RED))
        
        page.update()

    boton_buscar_local = ft.Container(
        content=ft.Row([ft.Icon(ft.Icons.SEARCH, color=ft.Colors.BLACK), ft.Text("Descubrir", color=ft.Colors.BLACK, weight=ft.FontWeight.BOLD)], alignment=ft.MainAxisAlignment.CENTER),
        bgcolor=ft.Colors.AMBER, padding=15, border_radius=8, on_click=solicitar_recomendacion, ink=True
    )

    vista_descubrir.controls.extend([
        ft.Text("Explora tu alrededor", size=24, weight=ft.FontWeight.BOLD),
        campo_busqueda_local,
        boton_buscar_local,
        ft.Divider(color=ft.Colors.GREY_800),
        contenedor_resultados
    ])

    page.add(vista_ruta, vista_descubrir)

if __name__ == "__main__":
    ft.run(main)