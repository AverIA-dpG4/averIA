import flet as ft

def crear_vista_login(evento_entrar=None):
    
    usuario_input = ft.TextField(label="Usuario", width=300, border_radius=15)
    password_input = ft.TextField(label="Contraseña", password=True, can_reveal_password=True, width=300, border_radius=15)

    def validar_y_entrar(e):
        # Comprobamos la longitud de la contraseña (usamos "or ''" por si está vacío)
        if len(password_input.value or "") < 5:
            password_input.error_text = "Es necesario tener al menos 5 caracteres"
            password_input.update()
        else:
            password_input.error_text = None
            password_input.update()
            if evento_entrar:
                evento_entrar(e)

    return ft.View(
        "/",
        controls=[
            ft.Column(
                controls=[
                    ft.Icon(ft.icons.ENGINEERING, size=80, color=ft.colors.PRIMARY),
                    ft.Text("AverIA", size=30, weight="bold"),
                    usuario_input,
                    password_input,
                    ft.Container(height=20),
                    ft.ElevatedButton(
                        text="Iniciar Sesión", 
                        width=300, 
                        height=50,
                        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=15)),
                        on_click=validar_y_entrar # Ahora sí valida antes de entrar
                    )
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                expand=True 
            )
        ]
    )

def crear_vista_chat(evento_enviar=None, evento_foto=None, evento_audio=None, evento_ajustes=None, evento_subir_doc=None):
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
                ft.Icon(ft.icons.SMART_TOY, color=ft.colors.PRIMARY, size=30),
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
                ft.IconButton(icon=ft.icons.ATTACH_FILE, icon_color=ft.colors.GREY_400, tooltip="Subir documento", on_click=evento_subir_doc),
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
            actions=[ft.IconButton(icon=ft.icons.SETTINGS, on_click=evento_ajustes)]
        ),
        controls=[
            zona_chat,
            barra_inferior
        ]
    )
def crear_vista_ajustes(evento_volver, evento_cambiar_tema, evento_cambiar_color, es_oscuro):
    def crear_boton_color(color_hex, nombre):
        return ft.ElevatedButton(text=nombre, bgcolor=color_hex, color=ft.colors.WHITE, on_click=lambda e: evento_cambiar_color(color_hex))

    return ft.View(
        "/ajustes",
        appbar=ft.AppBar(title=ft.Text("Perfil y Ajustes", weight="bold"), leading=ft.IconButton(icon=ft.icons.ARROW_BACK, on_click=evento_volver)),
        padding=20,
        controls=[
            ft.ListTile(leading=ft.CircleAvatar(content=ft.Icon(ft.icons.PERSON), width=60, height=60), title=ft.Text("Mecánico Experto", weight="bold"), subtitle=ft.Text("ID: TALLER-001")),
            ft.Divider(height=40, thickness=1),
            ft.Text("Apariencia", weight="bold", color=ft.colors.PRIMARY),
            ft.Switch(label="Modo Oscuro", value=es_oscuro, on_change=evento_cambiar_tema, active_color=ft.colors.PRIMARY),
            ft.Divider(height=40, thickness=1),
            ft.Text("Color Principal", weight="bold", color=ft.colors.PRIMARY),
            ft.Row(wrap=True, controls=[
                crear_boton_color(ft.colors.BLUE, "Azul"), crear_boton_color(ft.colors.RED, "Rojo"), 
                crear_boton_color(ft.colors.GREEN, "Verde"), crear_boton_color(ft.colors.ORANGE, "Naranja")
            ])
        ]
    )


def main(page: ft.Page):
    page.theme_mode = ft.ThemeMode.DARK
    page.theme = ft.Theme(color_scheme_seed=ft.colors.BLUE)
    def cambiar_tema(e):
        page.theme_mode = ft.ThemeMode.LIGHT if page.theme_mode == ft.ThemeMode.DARK else ft.ThemeMode.DARK
        page.update()
    def al_seleccionar_archivo(e: ft.FilePickerResultEvent):
        if e.files:
            print(f"Archivo seleccionado: {e.files[0].name}")
    selector_archivos = ft.FilePicker(on_result=al_seleccionar_archivo)
    page.overlay.append(selector_archivos)
    def cambiar_color(color_hex):
        page.theme = ft.Theme(color_scheme_seed=color_hex)
        page.update()
    def cambiar_ruta(ruta):
        page.views.clear()
        
        if page.route == "/":
            page.views.append(crear_vista_login(evento_entrar=lambda e: page.go("/chat")))
            
        elif page.route == "/chat":
             page.views.append(crear_vista_chat(evento_ajustes=lambda e: page.go("/ajustes")))
        elif page.route == "/ajustes": 
            page.views.append(crear_vista_ajustes(
                evento_volver=lambda e: page.go("/chat"),
                evento_cambiar_tema=cambiar_tema,
                evento_cambiar_color=cambiar_color,
                es_oscuro=(page.theme_mode == ft.ThemeMode.DARK)
            ))
        page.update()
    page.on_route_change = cambiar_ruta
    page.go("/")
if __name__ == "__main__":
    ft.app(target=main)