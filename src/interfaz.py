import flet as ft
import baseDatos

NEGRITA = ft.FontWeight.BOLD

def paleta(es_oscuro):
    if es_oscuro:
        return {
            "degradado": [ft.colors.BLACK, ft.colors.BLUE_900],
            "barra": ft.colors.BLACK,
            "texto": ft.colors.WHITE,
            "burbuja": ft.colors.BLUE_GREY_900,
            "campo": ft.colors.BLUE_GREY_900,
            "iconos": ft.colors.GREY_400,
        }
    return {
        "degradado": [ft.colors.BLUE_100, ft.colors.BLUE_300],
        "barra": ft.colors.BLUE_100,
        "texto": ft.colors.BLACK,
        "burbuja": ft.colors.WHITE,
        "campo": ft.colors.WHITE,
        "iconos": ft.colors.GREY_700,
    }

def boton_degradado(texto, evento):
    return ft.Container(
        content=ft.Text(texto, weight=NEGRITA, color=ft.colors.WHITE, size=16),
        width=300,
        height=50,
        alignment=ft.alignment.center,
        border_radius=15,
        gradient=ft.LinearGradient(
            begin=ft.alignment.top_left,
            end=ft.alignment.bottom_right,
            colors=[ft.colors.BLUE_400, ft.colors.PURPLE_500],
        ),
        ink=True,
        on_click=evento,
    )

def campo(label, password=False):
    return ft.TextField(
        label=label,
        password=password,
        can_reveal_password=password,
        width=300,
        border_radius=15,
        filled=True,
        border_color=ft.colors.TRANSPARENT,
    )

def fondo_degradado(contenido, colores, padding=20):
    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(
            begin=ft.alignment.top_center,
            end=ft.alignment.bottom_center,
            colors=colores,
        ),
        content=contenido,
        padding=padding,
    )

def crear_vista_login(evento_entrar=None, evento_ir_registro=None, es_oscuro=True):
    p = paleta(es_oscuro)
    campo_usuario = campo("Usuario")
    campo_password = campo("Contraseña", password=True)

    def procesar_login(e):
        if evento_entrar:
            evento_entrar(campo_usuario.value, campo_password.value)

    return ft.View(
        route="/",
        padding=0,
        controls=[
            fondo_degradado(
                ft.Column(
                    controls=[
                        ft.Icon(ft.icons.ENGINEERING, size=80, color=ft.colors.BLUE_400),
                        ft.Text("AverIA", size=36, weight=NEGRITA, color=p["texto"]),
                        ft.Container(height=20),
                        campo_usuario,
                        campo_password,
                        ft.Container(height=20),
                        boton_degradado("Iniciar Sesión", procesar_login),
                        ft.TextButton("¿No tienes cuenta? Regístrate", on_click=evento_ir_registro),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    scroll=ft.ScrollMode.AUTO,
                ),
                p["degradado"],
            )
        ],
    )

def crear_vista_registro(evento_registrar=None, evento_volver=None, es_oscuro=True):
    p = paleta(es_oscuro)
    campo_nombre = campo("Nombre completo")
    campo_usuario = campo("Usuario")
    campo_pass = campo("Contraseña", password=True)
    campo_rep_pass = campo("Repetir Contraseña", password=True)

    def procesar_registro(e):
        if evento_registrar:
            evento_registrar(campo_nombre.value, campo_usuario.value, campo_pass.value, campo_rep_pass.value)

    return ft.View(
        route="/registro",
        padding=0,
        controls=[
            fondo_degradado(
                ft.Column(
                    controls=[
                        ft.Container(height=30),
                        ft.Icon(ft.icons.PERSON_ADD, size=80, color=ft.colors.BLUE_400),
                        ft.Text("Crear Cuenta", size=32, weight=NEGRITA, color=p["texto"]),
                        ft.Container(height=10),
                        campo_nombre,
                        campo_usuario,
                        campo_pass,
                        campo_rep_pass,
                        ft.Container(height=20),
                        boton_degradado("Registrarse", procesar_registro),
                        ft.TextButton("Volver al Login", on_click=evento_volver),
                        ft.Container(height=30),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    scroll=ft.ScrollMode.AUTO,
                ),
                p["degradado"],
            )
        ],
    )

def crear_vista_chat(evento_enviar=None, evento_foto=None, evento_audio=None, evento_ajustes=None, evento_subir_doc=None, es_oscuro=True):
    p = paleta(es_oscuro)

    menu_lateral = ft.NavigationDrawer(
        controls=[
            ft.Container(height=20),
            ft.Text("   Historial de Diagnósticos", weight=NEGRITA, size=16),
            ft.Divider(thickness=1),
            ft.ListTile(leading=ft.Icon(ft.icons.BUILD), title=ft.Text("Fallo Motor Audi A4")),
            ft.ListTile(leading=ft.Icon(ft.icons.DIRECTIONS_CAR), title=ft.Text("Transmisión BMW")),
            ft.ListTile(leading=ft.Icon(ft.icons.WARNING), title=ft.Text("Código OBD2 P0420")),
        ]
    )

    zona_chat = ft.ListView(
        expand=True,
        spacing=15,
        padding=20,
        auto_scroll=True,
        controls=[
            ft.Row(
                [
                    ft.Icon(ft.icons.SMART_TOY, color=ft.colors.BLUE_400, size=30),
                    ft.Container(
                        content=ft.Text(
                            "¡Hola! Soy tu asistente de taller. Sube una foto del manual, usa el micrófono o escribe un código de error.",
                            color=p["texto"],
                        ),
                        bgcolor=p["burbuja"],
                        padding=15,
                        border_radius=ft.border_radius.only(top_left=20, top_right=20, bottom_right=20, bottom_left=0),
                        expand=True,
                    ),
                ]
            ),
        ],
    )

    campo_texto = ft.TextField(
        hint_text="Escribe el código...",
        expand=True,
        border_radius=30,
        content_padding=15,
        filled=True,
        bgcolor=p["campo"],
        border_color=ft.colors.TRANSPARENT,
    )

    barra_inferior = ft.Container(
        padding=ft.padding.only(left=5, top=5, right=5, bottom=10),
        content=ft.Row(
            controls=[
                ft.IconButton(icon=ft.icons.ATTACH_FILE, icon_color=p["iconos"], tooltip="Subir documento", on_click=evento_subir_doc),
                ft.IconButton(icon=ft.icons.CAMERA_ALT, icon_color=p["iconos"], on_click=evento_foto),
                ft.IconButton(icon=ft.icons.MIC, icon_color=p["iconos"], on_click=evento_audio),
                campo_texto,
                ft.IconButton(
                    icon=ft.icons.SEND,
                    icon_color=ft.colors.WHITE,
                    bgcolor=ft.colors.BLUE_500,
                    on_click=evento_enviar,
                ),
            ]
        ),
    )

    return ft.View(
        route="/chat",
        padding=0,
        drawer=menu_lateral,
        appbar=ft.AppBar(
            title=ft.Text("AverIA", weight=NEGRITA, color=p["texto"]),
            center_title=True,
            bgcolor=p["barra"],
            color=p["texto"],
            actions=[ft.IconButton(icon=ft.icons.SETTINGS, icon_color=p["texto"], on_click=evento_ajustes)],
        ),
        controls=[
            fondo_degradado(
                ft.Column(expand=True, spacing=0, controls=[zona_chat, barra_inferior]),
                p["degradado"],
                padding=0,
            )
        ],
    )

def crear_vista_ajustes(evento_volver, evento_cambiar_tema, evento_cambiar_color, es_oscuro, nombre_usuario="Usuario", id_usuario=0, evento_cerrar_sesion=None):
    def crear_boton_color(color_hex, nombre):
        return ft.FilledButton(
            content=ft.Text(nombre),
            bgcolor=color_hex,
            color=ft.colors.WHITE,
            on_click=lambda e: evento_cambiar_color(color_hex),
        )

    return ft.View(
        route="/ajustes",
        appbar=ft.AppBar(
            title=ft.Text("Perfil y Ajustes", weight=NEGRITA),
            leading=ft.IconButton(icon=ft.icons.ARROW_BACK, on_click=evento_volver),
        ),
        padding=20,
        controls=[
            ft.ListTile(
                leading=ft.CircleAvatar(content=ft.Icon(ft.icons.PERSON), radius=30),
                title=ft.Text(nombre_usuario, weight=NEGRITA),
                subtitle=ft.Text(f"ID: TALLER-{id_usuario:03d}"),
            ),
            ft.Divider(height=40, thickness=1),
            ft.Text("Apariencia", weight=NEGRITA, color=ft.colors.PRIMARY),
            ft.Switch(label="Modo Oscuro", value=es_oscuro, on_change=evento_cambiar_tema),
            ft.Divider(height=40, thickness=1),
            ft.Text("Color Principal", weight=NEGRITA, color=ft.colors.PRIMARY),
            ft.Row(
                wrap=True,
                controls=[
                    crear_boton_color(ft.colors.BLUE, "Azul"),
                    crear_boton_color(ft.colors.RED, "Rojo"),
                    crear_boton_color(ft.colors.GREEN, "Verde"),
                    crear_boton_color(ft.colors.ORANGE, "Naranja"),
                ],
            ),
            ft.Divider(height=40, thickness=1),
            ft.FilledButton(
                content=ft.Text("Cerrar Sesión"),
                icon=ft.icons.LOGOUT,
                color=ft.colors.ERROR,
                on_click=evento_cerrar_sesion,
            ),
        ],
    )

def main(page: ft.Page):
    baseDatos.inicializar_db()

    page.theme_mode = ft.ThemeMode.DARK
    page.theme = ft.Theme(color_scheme_seed=ft.colors.BLUE)

    sesion = {}

    def es_oscuro():
        return page.theme_mode == ft.ThemeMode.DARK

    def mostrar_mensaje(texto):
        page.snack_bar = ft.SnackBar(ft.Text(texto))
        page.snack_bar.open = True
        page.update()

    def navegar(ruta):
        page.route = ruta
        cambiar_ruta(None)

    def cambiar_tema(e):
        page.theme_mode = ft.ThemeMode.LIGHT if page.theme_mode == ft.ThemeMode.DARK else ft.ThemeMode.DARK
        page.update()
        navegar(page.route)

    def cambiar_color(color_hex):
        page.theme = ft.Theme(color_scheme_seed=color_hex)
        page.update()

    def validar_e_iniciar_sesion(usuario, password):
        if not usuario or not password:
            mostrar_mensaje("Introduce usuario y contraseña")
            return
            
        datos_usuario = baseDatos.verificar_credenciales(usuario, password)

        if datos_usuario:
            id_db, nombre_db, usuario_db = datos_usuario
            sesion["id_actual"] = id_db
            sesion["nombre_actual"] = nombre_db

            baseDatos.registrar_intento_login(usuario, "EXITO")
            navegar("/chat")
        else:
            baseDatos.registrar_intento_login(usuario, "FALLO_CONTRASENA")
            mostrar_mensaje("Usuario o contraseña incorrectos")

    def procesar_nuevo_registro(nombre, usuario, password, rep_password):
        if not nombre or not usuario or not password:
            mostrar_mensaje("Rellena todos los campos")
            return

        if password != rep_password:
            mostrar_mensaje("Las contraseñas no coinciden")
            return

        exito = baseDatos.registrar_usuario_db(nombre, usuario, password)
        if exito:
            mostrar_mensaje("¡Cuenta creada! Ya puedes iniciar sesión.")
            navegar("/")
        else:
            mostrar_mensaje("El nombre de usuario ya existe")

    def procesar_cierre_sesion(e):
        sesion.clear()
        navegar("/")

    def al_seleccionar_archivo(e: ft.FilePickerResultEvent):
        if e.files:
            mostrar_mensaje(f"Archivo seleccionado: {e.files[0].name}")
            
    selector_archivos = ft.FilePicker(on_result=al_seleccionar_archivo)
    page.overlay.append(selector_archivos)

    def cambiar_ruta(route):
        page.views.clear()

        if page.route == "/":
            page.views.append(crear_vista_login(
                evento_entrar=validar_e_iniciar_sesion,
                evento_ir_registro=lambda e: navegar("/registro"),
                es_oscuro=es_oscuro(),
            ))
        elif page.route == "/registro":
            page.views.append(crear_vista_registro(
                evento_registrar=procesar_nuevo_registro,
                evento_volver=lambda e: navegar("/"),
                es_oscuro=es_oscuro(),
            ))
        elif page.route == "/chat":
            page.views.append(crear_vista_chat(
                evento_ajustes=lambda e: navegar("/ajustes"),
                evento_subir_doc=lambda e: selector_archivos.pick_files(),
                es_oscuro=es_oscuro(),
            ))
        elif page.route == "/ajustes":
            nombre = sesion.get("nombre_actual") or "Mecánico"
            id_user = sesion.get("id_actual") or 0
            page.views.append(crear_vista_ajustes(
                evento_volver=lambda e: navegar("/chat"),
                evento_cambiar_tema=cambiar_tema,
                evento_cambiar_color=cambiar_color,
                es_oscuro=es_oscuro(),
                nombre_usuario=nombre,
                id_usuario=id_user,
                evento_cerrar_sesion=procesar_cierre_sesion,
            ))
        page.update()

    page.on_route_change = cambiar_ruta
    navegar("/")

if __name__ == "__main__":
    ft.app(target=main)