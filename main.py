import flet as ft
from llm_service import generar_itinerario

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

    contenedor_ruta = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=0)

    # DICCIONARIO DE ESTADO (Para recordar por dónde vamos)
    estado_app = {
        "datos_json": None,
        "dia_actual": 1,
        "nodo_actual_idx": 0
    }

    def avanzar_parada(e, index_pulsado):
        # Avanzar si pulsan la SIGUIENTE parada pendiente
        if index_pulsado == estado_app["nodo_actual_idx"] + 1:
            estado_app["nodo_actual_idx"] = index_pulsado
            renderizar_ruta()
        # Completar la parada ACTUAL si pulsan sobre ella (necesario para terminar el último nodo del día)
        elif index_pulsado == estado_app["nodo_actual_idx"]:
            estado_app["nodo_actual_idx"] += 1
            renderizar_ruta()

    def avanzar_dia(e):
        estado_app["dia_actual"] += 1
        estado_app["nodo_actual_idx"] = 0
        renderizar_ruta()

    def renderizar_ruta():
        contenedor_ruta.controls.clear()
        datos = estado_app["datos_json"]

        if datos and "ruta" in datos:
            ruta_completa = datos["ruta"]
            ruta_dia = [p for p in ruta_completa if p.get("dia_asignado") == estado_app["dia_actual"]]
            total_dias = datos.get("duracion_dias", 1)
            
            contenedor_ruta.controls.append(
                ft.Text(f"Día {estado_app['dia_actual']} en {datos.get('destino', 'Madrid')}", weight=ft.FontWeight.BOLD, size=20, color=ft.Colors.WHITE)
            )
            contenedor_ruta.controls.append(ft.Container(height=20))

            nodo_idx = estado_app["nodo_actual_idx"]

            # LÓGICA DE FIN DE DÍA (UX Mejorada)
            if nodo_idx >= len(ruta_dia):
                porcentaje = int((estado_app["dia_actual"] / total_dias) * 100)
                
                contenedor_ruta.controls.append(ft.Container(height=30))
                contenedor_ruta.controls.append(
                    ft.Column(
                        controls=[
                            ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, color=ft.Colors.GREEN_400, size=50),
                            ft.Text(f"¡Día {estado_app['dia_actual']} completado!", size=22, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                            ft.Text(f"Has completado el {porcentaje}% de tu viaje.", size=16, color=ft.Colors.GREY_400),
                            ft.Container(height=20)
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER
                    )
                )

                # Si aún quedan días, mostramos el botón para avanzar
                if estado_app["dia_actual"] < total_dias:
                    boton_siguiente = ft.Container(
                        content=ft.Text(f"Vamos con el Día {estado_app['dia_actual'] + 1}", color=ft.Colors.BLACK, weight=ft.FontWeight.BOLD),
                        bgcolor=ft.Colors.AMBER,
                        padding=15,
                        border_radius=8,
                        alignment=ft.alignment.Alignment(0,0),
                        on_click=avanzar_dia,
                        ink=True
                    )
                    contenedor_ruta.controls.append(boton_siguiente)
                else:
                    contenedor_ruta.controls.append(
                        ft.Text("¡Viaje finalizado! Esperamos que lo hayas disfrutado.", color=ft.Colors.AMBER, text_align=ft.TextAlign.CENTER)
                    )
                
                page.update()
                return

            for i, parada in enumerate(ruta_dia):
                es_ultimo = (i == len(ruta_dia) - 1)
                
                if i < nodo_idx:
                    color_fondo = ft.Colors.TRANSPARENT
                    borde = ft.border.Border(
                        top=ft.border.BorderSide(2, ft.Colors.GREY_700),
                        right=ft.border.BorderSide(2, ft.Colors.GREY_700),
                        bottom=ft.border.BorderSide(2, ft.Colors.GREY_700),
                        left=ft.border.BorderSide(2, ft.Colors.GREY_700)
                    )
                    icono_centro = ft.Icon(ft.Icons.CHECK, size=14, color=ft.Colors.GREY_500)
                    color_titulo = ft.Colors.GREY_600
                    color_desc = ft.Colors.GREY_700
                    color_linea = ft.Colors.GREY_800
                    etiqueta_ahora = None
                elif i == nodo_idx:
                    color_fondo = ft.Colors.AMBER_700
                    borde = None
                    icono_centro = ft.Container(width=8, height=8, border_radius=4, bgcolor=ft.Colors.BLACK)
                    color_titulo = ft.Colors.WHITE
                    color_desc = ft.Colors.GREY_400
                    color_linea = ft.Colors.AMBER_700 
                    etiqueta_ahora = ft.Text("AHORA", size=10, color=ft.Colors.AMBER_700, weight=ft.FontWeight.BOLD)
                else:
                    color_fondo = ft.Colors.TRANSPARENT
                    borde = ft.border.Border(
                        top=ft.border.BorderSide(2, ft.Colors.GREY_800),
                        right=ft.border.BorderSide(2, ft.Colors.GREY_800),
                        bottom=ft.border.BorderSide(2, ft.Colors.GREY_800),
                        left=ft.border.BorderSide(2, ft.Colors.GREY_800)
                    )
                    
                    icono_centro = None
                    color_titulo = ft.Colors.GREY_500
                    color_desc = ft.Colors.GREY_600
                    color_linea = ft.Colors.GREY_900
                    etiqueta_ahora = None

                columna_textos = ft.Column(
                    controls=[ft.Text(parada["nombre"], weight=ft.FontWeight.BOLD, size=16, color=color_titulo)],
                    spacing=2,
                    expand=True
                )
                if etiqueta_ahora:
                    columna_textos.controls.append(etiqueta_ahora)
                columna_textos.controls.append(ft.Text(parada["descripcion_corta"], size=13, color=color_desc))
                
                nodo_clicable = ft.Container(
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
                            columna_textos
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.START
                    ),
                    on_click=lambda e, index=i: avanzar_parada(e, index),
                    padding=ft.padding.Padding(top=5, bottom=5, left=0, right=0),
                    border_radius=8,
                    ink=True 
                )
                contenedor_ruta.controls.append(nodo_clicable)

                if not es_ultimo:
                    linea = ft.Container(
                        width=2,
                        height=35,
                        bgcolor=color_linea,
                        margin=ft.margin.Margin(left=14, top=0, right=0, bottom=0)
                    )
                    contenedor_ruta.controls.append(linea)
        
        page.update()

    def solicitar_ruta(e):
        contenedor_ruta.controls.clear()
        contenedor_ruta.controls.append(
            ft.Container(content=ft.ProgressRing(color=ft.Colors.AMBER), alignment=ft.alignment.Alignment(0, 0), padding=50)
        )
        page.update()

        # Llamada a Groq y reinicio de estado
        datos_json = generar_itinerario("Madrid", 2)
        
        if datos_json:
            estado_app["datos_json"] = datos_json
            estado_app["dia_actual"] = 1
            estado_app["nodo_actual_idx"] = 0
            renderizar_ruta()
        else:
            contenedor_ruta.controls.clear()
            contenedor_ruta.controls.append(ft.Text("Error al generar la ruta.", color=ft.Colors.RED))
            page.update()

    # BOTÓN PRINCIPAL
    boton_generar = ft.Container(
        content=ft.Row(
            controls=[
                ft.Icon(ft.Icons.AUTO_AWESOME, color=ft.Colors.WHITE),
                ft.Text("Generar Ruta: Madrid", color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD)
            ],
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        bgcolor=ft.Colors.BLUE_900,
        padding=15,
        border_radius=8,
        on_click=solicitar_ruta,
        ink=True
    )

    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        bgcolor=ft.Colors.GREY_900,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.MAP_OUTLINED, selected_icon=ft.Icons.MAP, label="Ruta"),
            ft.NavigationBarDestination(icon=ft.Icons.MIC_NONE, selected_icon=ft.Icons.MIC, label="Asistente"),
            ft.NavigationBarDestination(icon=ft.Icons.CAMERA_ALT_OUTLINED, selected_icon=ft.Icons.CAMERA_ALT, label="Descubrir"),
        ]
    )

    page.add(boton_generar, ft.Divider(color=ft.Colors.TRANSPARENT), contenedor_ruta)

if __name__ == "__main__":
    ft.run(main)