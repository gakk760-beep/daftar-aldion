import flet as ft

def main(page: ft.Page):
    page.rtl = True
    page.title = "أول تطبيق"
    page.add(
        ft.Text("مرحباً! هذا أول تطبيق لي بـ Flet", size=24),
        ft.Button("اضغط هنا", on_click=lambda e: page.add(ft.Text("تم الضغط!")))
    )

ft.run(main)
