import flet as ft
from llm_service import generar_itinerario

def main(page: ft.Page):
    # 1. Configuración de la ventana móvil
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

    contenedor_ruta = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )

    def solicitar_ruta(e):
        # Mostrar cargando
        contenedor_ruta.controls.clear()
        contenedor_ruta.controls.append(
            ft.Container(
                content=ft.ProgressRing(color=ft.Colors.AMBER), 
                alignment=ft.alignment.Alignment(0, 0),
                padding=50
            )
        )
        page.update()

        # Llamada a Groq
        datos_json = generar_itinerario("Madrid", 2)
        
        contenedor_ruta.controls.clear()

        # Renderizado del JSON
        if datos_json and "ruta" in datos_json:
            ruta_completa = datos_json["ruta"]
            ruta_dia_1 = [p for p in ruta_completa if p.get("dia_asignado") == 1]
            
            contenedor_ruta.controls.append(
                ft.Text(f"Día 1 en {datos_json.get('destino', 'Madrid')}", weight=ft.FontWeight.BOLD, size=20, color=ft.Colors.WHITE)
            )
            contenedor_ruta.controls.append(ft.Container(height=20))

            # SIMULACIÓN: Definimos que estamos físicamente en la parada 2 (índice 1)
            nodo_actual_idx = 1 

            for i, parada in enumerate(ruta_dia_1):
                es_ultimo = (i == len(ruta_dia_1) - 1)
                
                # 1. EVALUAR ESTADO DEL NODO
                if i < nodo_actual_idx:
                    # VISITADO (Check gris)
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
                elif i == nodo_actual_idx:
                    # ACTUAL (Ámbar iluminado)
                    color_fondo = ft.Colors.AMBER_700
                    borde = None
                    icono_centro = ft.Container(width=8, height=8, border_radius=4, bgcolor=ft.Colors.BLACK)
                    color_titulo = ft.Colors.WHITE
                    color_desc = ft.Colors.GREY_400
                    color_linea = ft.Colors.AMBER_700 # Iluminamos el camino al siguiente destino
                    etiqueta_ahora = ft.Text("AHORA", size=10, color=ft.Colors.AMBER_700, weight=ft.FontWeight.BOLD)
                else:
                    # PENDIENTE (Círculo hueco oscuro)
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

                # 2. CONSTRUIR TEXTOS (Añadiendo la etiqueta "AHORA" si aplica)
                columna_textos = ft.Column(
                    controls=[ft.Text(parada["nombre"], weight=ft.FontWeight.BOLD, size=16, color=color_titulo)],
                    spacing=2,
                    expand=True
                )
                if etiqueta_ahora:
                    columna_textos.controls.append(etiqueta_ahora)
                columna_textos.controls.append(
                    ft.Text(parada["descripcion_corta"], size=13, color=color_desc)
                )
                
                # 3. CONSTRUIR EL NODO COMPLETO
                nodo = ft.Row(
                    controls=[
                        # Círculo del icono
                        ft.Container(
                            content=icono_centro,
                            bgcolor=color_fondo,
                            border=borde,
                            width=30,  # Reducido un poco para hacer el diseño más sutil (Figma)
                            height=30,
                            border_radius=15,
                            alignment=ft.alignment.Alignment(0, 0)
                        ),
                        columna_textos
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.START # Alineamos arriba para que el círculo cuadre con el título
                )
                contenedor_ruta.controls.append(nodo)

                # 4. DIBUJAR LÍNEA CONECTORA
                if not es_ultimo:
                    linea = ft.Container(
                        width=2,
                        height=35,
                        bgcolor=color_linea,
                        margin=ft.margin.Margin(left=14, top=5, right=0, bottom=5) # left=14 centra la línea con el círculo de 30px
                    )
                    contenedor_ruta.controls.append(linea)
        else:
            contenedor_ruta.controls.append(ft.Text("Error al generar la ruta.", color=ft.Colors.RED))
        
        page.update()

    # BOTÓN PERSONALIZADO 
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
        ink=True # Efecto visual al pulsar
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