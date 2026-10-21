import flet as ft

def crear_vista_login(evento_entrar=None):
    return ft.View(
        "/",
        controls=[
            ft.Column(
                controls=[
                    ft.Icon(ft.icons.ENGINEERING, size=80, color=ft.colors.BLUE_400),
                    ft.Text("AverIA", size=30, weight="bold"),
                    ft.TextField(label="Usuario", width=300, border_radius=15),
                    ft.TextField(label="Contraseña", password=True, can_reveal_password=True, width=300, border_radius=15),
                    ft.Container(height=20),
                    ft.ElevatedButton(
                        text="Iniciar Sesión", 
                        width=300, 
                        height=50,
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=15)),
                        on_click=evento_entrar
                    )
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                expand=True 
            )
        ]
    )

def crear_vista_chat(evento_enviar=None, evento_foto=None, evento_audio=None):
    menu_lateral = ft.NavigationDrawer(
        controls=[
            ft.Container(height=20),
            ft.Text("   Historial de Diagnósticos", weight=ft.FontWeight.BOLD, size=16),
            ft.Divider(thickness=1),
            ft.ListTile(leading=ft.Icon(ft.icons.BUILD), title=ft.Text("Fallo Motor Audi A4")),
            ft.ListTile(leading=ft.Icon(ft.icons.CAR_REPAIR), title=ft.Text("Transmisión BMW")),
            ft.ListTile(leading=ft.Icon(ft.icons.WARNING), title=ft.Text("Código OBD2 P0420")),
        ]
    )
    zona_chat = ft.ListView(
        expand=True,
        spacing=15,
        padding=20,
        auto_scroll=True,
        controls=[
            ft.Row([
                ft.Icon(ft.icons.SMART_TOY, color=ft.colors.BLUE_400, size=30),
                ft.Container(
                    content=ft.Text("¡Hola! Soy tu asistente de taller. Sube una foto del manual, usa el micrófono o escribe un código de error."),
                    bgcolor=ft.colors.SURFACE_VARIANT,
                    padding=15,
                    border_radius=ft.border_radius.only(top_left=20, top_right=20, bottom_right=20),
                    expand=True
                )
            ]),
        ]
    )
    campo_texto = ft.TextField(
        hint_text="Escribe el código...",
        expand=True,
        border_radius=30,
        content_padding=15,
        filled=True,
    )
    
    barra_inferior = ft.Container(
        padding=ft.padding.only(left=5, right=5, bottom=10, top=5),
        content=ft.Row(
            controls=[
                ft.IconButton(icon=ft.icons.CAMERA_ALT, icon_color=ft.colors.GREY_400, on_click=evento_foto),
                ft.IconButton(icon=ft.icons.MIC, icon_color=ft.colors.GREY_400, on_click=evento_audio),
                campo_texto,
                ft.IconButton(
                    icon=ft.icons.SEND, 
                    icon_color=ft.colors.WHITE, 
                    bgcolor=ft.colors.BLUE_500,
                    on_click=evento_enviar
                ),
            ]
        )
    )

    return ft.View(
        "/chat",
        drawer=menu_lateral,
        appbar=ft.AppBar(
            title=ft.Text("AverIA", weight="bold"),
            center_title=True,
            bgcolor=ft.colors.BACKGROUND,
        ),
        controls=[
            zona_chat,
            barra_inferior
        ]
    )

def main(page: ft.Page):
    page.theme_mode = ft.ThemeMode.DARK
    
    def cambiar_ruta(ruta):
        page.views.clear()
        
        if page.route == "/":
            page.views.append(crear_vista_login(evento_entrar=lambda e: page.go("/chat")))
            
        elif page.route == "/chat":
            page.views.append(crear_vista_chat())
            
        page.update()

    page.on_route_change = cambiar_ruta
    page.go("/")
if __name__ == "__main__":
    ft.app(target=main)