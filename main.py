# run with source .venv/bin/activate then flet run --web main.py

import traceback
import flet as ft
import helper
from views import build_grocery_tab, build_recipes_tab
from views import build_grocery_tab, build_recipes_tab, build_tasks_tab


def main(page: ft.Page):
    try:
        helper.init_db()
        page.title = "Recipe & Grocery List"
        page.theme_mode = ft.ThemeMode.LIGHT
        page.padding = 16

        snack_bar = ft.SnackBar(content=ft.Text(""))
        page.overlay.append(snack_bar)

        def notify(msg: str):
            snack_bar.content = ft.Text(msg)
            snack_bar.open = True
            page.update()

        def show_dialog(dialog):
            page.overlay.append(dialog)
            dialog.open = True
            page.update()

        ctx = {
            "page": page,
            "notify": notify,
            "show_dialog": show_dialog,
        }

        grocery_view, refresh_groceries = build_grocery_tab(ctx)
        recipes_view, refresh_recipes = build_recipes_tab(ctx, refresh_groceries)
        tasks_view, refresh_tasks = build_tasks_tab(ctx)

        def on_nav_change(e):
            idx = e.control.selected_index
            recipes_view.visible = idx == 0
            grocery_view.visible = idx == 1
            tasks_view.visible = idx == 2

            if idx == 0:
                refresh_recipes()
            elif idx == 1:
                refresh_groceries()
            else:
                refresh_tasks()
            page.update()

        page.navigation_bar = ft.NavigationBar(
            selected_index=0,
            on_change=on_nav_change,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.MENU_BOOK, label="Recipes"),
                ft.NavigationBarDestination(icon=ft.Icons.SHOPPING_CART, label="Grocery List"),
                ft.NavigationBarDestination(icon=ft.Icons.EVENT_REPEAT, label="Tasks"),
            ],
        )

        page.add(
            ft.SafeArea(
                expand=True,
                content=ft.Container(
                    expand=True,
                    padding=ft.Padding.only(top=28),
                    content=ft.Stack(
                        expand=True,
                        controls=[recipes_view, grocery_view, tasks_view],
                    ),
                ),
            )
        )
        refresh_recipes()
        refresh_groceries()
        refresh_tasks()


    except Exception:
        page.controls.clear()
        page.add(
            ft.SafeArea(
                ft.Column(
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        ft.Text("Startup Error:", color=ft.Colors.RED_600, weight=ft.FontWeight.BOLD),
                        ft.Text(traceback.format_exc(), selectable=True),
                    ],
                )
            )
        )
        page.update()


if __name__ == "__main__":
    ft.run(main)
