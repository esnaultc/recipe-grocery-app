# run with source .venv/bin/activate then flet run --web main.py

import traceback
import flet as ft
import helper
import json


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

        def confirm_action(title: str, message: str, on_confirm):
            def close_confirm(e=None):
                confirm_dialog.open = False
                page.update()

            def handle_confirm(e):
                close_confirm()
                on_confirm()

            confirm_dialog = ft.AlertDialog(
                title=ft.Text(title),
                content=ft.Text(message),
                actions=[
                    ft.TextButton("Cancel", on_click=close_confirm),
                    ft.FilledButton(
                        "Confirm",
                        on_click=handle_confirm,
                        style=ft.ButtonStyle(bgcolor=ft.Colors.RED_600, color=ft.Colors.WHITE),
                    ),
                ],
            )
            show_dialog(confirm_dialog)

        recipes_column = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)
        grocery_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

        quick_item_name = ft.TextField(label="Add grocery item...", expand=True, dense=True)
        quick_item_qty = ft.TextField(label="Qty", width=90, dense=True)

        def refresh_groceries():
            grocery_column.controls.clear()
            items = helper.get_grocery_items()
            if not items:
                grocery_column.controls.append(
                    ft.Text("Your grocery list is empty.", color=ft.Colors.GREY_600)
                )
            for item_id, name, qty, is_checked in items:
                label = f"{name} ({qty})" if qty else name
                grocery_column.controls.append(
                    ft.Checkbox(
                        label=label,
                        value=bool(is_checked),
                        on_change=lambda e, iid=item_id: on_toggle_grocery(iid, e.control.value),
                    )
                )
            page.update()

        def on_toggle_grocery(item_id: int, checked: bool):
            helper.toggle_grocery_item(item_id, checked)
            refresh_groceries()

        def on_quick_add(e):
            name = quick_item_name.value.strip()
            if not name:
                return
            helper.add_grocery_items([(name, quick_item_qty.value.strip())])
            quick_item_name.value = ""
            quick_item_qty.value = ""
            refresh_groceries()

        def on_clear_checked(e):
            helper.clear_checked_groceries()
            refresh_groceries()
            notify("Cleared checked items.")

        def on_clear_all(e):
            def do_clear():
                helper.clear_all_groceries()
                refresh_groceries()
                notify("Cleared entire grocery list.")

            confirm_action(
                "Clear Grocery List?",
                "Remove all items (checked and unchecked) from your grocery list?",
                do_clear,
            )

        async def on_copy_groceries(e):
            text = helper.format_grocery_list_for_clipboard()
            if not text:
                notify("No unchecked items to copy.")
                return
            await ft.Clipboard().set(text)
            notify("Copied grocery list to clipboard.")

        grocery_view = ft.Column(
            expand=True,
            visible=False,
            controls=[
                ft.Row(
                    controls=[
                        quick_item_name,
                        quick_item_qty,
                        ft.IconButton(icon=ft.Icons.ADD_CIRCLE, on_click=on_quick_add, tooltip="Add item"),
                    ]
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("Shopping Checklist", weight=ft.FontWeight.BOLD, size=16),
                        ft.Row(
                            spacing=4,
                            controls=[
                                ft.IconButton(
                                    icon=ft.Icons.COPY,
                                    on_click=on_copy_groceries,
                                    tooltip="Copy list",
                                ),
                                ft.TextButton("Clear Checked", on_click=on_clear_checked),
                                ft.TextButton(
                                    "Clear All",
                                    on_click=on_clear_all,
                                    style=ft.ButtonStyle(color=ft.Colors.RED_600),
                                ),
                            ],
                        ),
                    ],
                ),
                ft.Divider(),
                grocery_column,
            ],
        )

        def open_recipe_form(recipe_id=None, title="", instructions=""):
            ing_text = ""
            if recipe_id is not None:
                ing_text = helper.format_ingredients(helper.get_recipe_ingredients(recipe_id))

            title_field = ft.TextField(label="Recipe Title", value=title)
            ing_field = ft.TextField(
                label="Ingredients (one per line: Name, Qty)",
                hint_text="Chicken breast, 1 lb\nOlive oil, 2 tbsp",
                value=ing_text,
                multiline=True,
                min_lines=4,
            )
            inst_field = ft.TextField(
                label="Instructions",
                value=instructions or "",
                multiline=True,
                min_lines=2,
            )

            def close(e=None):
                dialog.open = False
                page.update()

            def save(e):
                new_title = title_field.value.strip()
                if not new_title:
                    return
                parsed = helper.parse_ingredients(ing_field.value)
                if recipe_id is None:
                    helper.add_recipe_to_db(new_title, inst_field.value.strip(), parsed)
                else:
                    helper.update_recipe(recipe_id, new_title, inst_field.value.strip(), parsed)
                refresh_recipes()
                close()
                notify(f"Saved '{new_title}'!")

            dialog = ft.AlertDialog(
                title=ft.Text("New Recipe" if recipe_id is None else "Edit Recipe"),
                content=ft.Column(
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[title_field, ing_field, inst_field],
                ),
                actions=[
                    ft.TextButton("Cancel", on_click=close),
                    ft.FilledButton("Save", on_click=save),
                ],
            )
            show_dialog(dialog)

        def open_recipe_dialog(recipe_id: int, title: str, instructions: str):
            checkboxes = [
                ft.Checkbox(
                    label=f"{name} ({qty})" if qty else name,
                    value=True,
                    data=(name, qty),
                )
                for _, name, qty in helper.get_recipe_ingredients(recipe_id)
            ]

            def close_dialog(e=None):
                dialog.open = False
                page.update()

            def on_delete_recipe(e):
                def do_delete():
                    helper.delete_recipe(recipe_id)
                    refresh_recipes()
                    close_dialog()
                    notify(f"Deleted '{title}'.")

                confirm_action(
                    "Delete Recipe?",
                    f"Are you sure you want to delete '{title}'?",
                    do_delete,
                )

            def on_edit_recipe(e):
                close_dialog()
                open_recipe_form(recipe_id, title, instructions)

            def send_selected_to_list(e):
                selected = [cb.data for cb in checkboxes if cb.value]
                if selected:
                    helper.add_grocery_items(selected)
                    refresh_groceries()
                    notify(f"Added {len(selected)} item(s) to grocery list!")
                close_dialog()

            dialog = ft.AlertDialog(
                title=ft.Text(title),
                content=ft.Column(
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        ft.Text("Uncheck items you already have:", weight=ft.FontWeight.BOLD),
                        *checkboxes,
                        ft.Divider(),
                        ft.Text("Instructions:", weight=ft.FontWeight.BOLD),
                        ft.Text(instructions or "No instructions provided."),
                    ],
                ),
                actions=[
                    ft.TextButton(
                        "Delete",
                        on_click=on_delete_recipe,
                        style=ft.ButtonStyle(color=ft.Colors.RED_600),
                    ),
                    ft.TextButton("Edit", on_click=on_edit_recipe),
                    ft.TextButton("Cancel", on_click=close_dialog),
                    ft.FilledButton("Add Selected to List", on_click=send_selected_to_list),
                ],
            )
            show_dialog(dialog)

        def refresh_recipes():
            recipes_column.controls.clear()
            for r_id, title, instructions in helper.get_recipes():
                recipes_column.controls.append(
                    ft.Card(
                        content=ft.ListTile(
                            title=ft.Text(title, weight=ft.FontWeight.W_600),
                            subtitle=ft.Text("Tap to select ingredients & view steps"),
                            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
                            on_click=lambda e, rid=r_id, t=title, ins=instructions: open_recipe_dialog(rid, t, ins),
                        )
                    )
                )
            page.update()

        async def on_export_recipes(e):
            payload = helper.export_recipes_to_json()
            await ft.Clipboard().set(payload)
            notify("Copied recipes JSON to clipboard.")

        def open_import_dialog(e):
            json_field = ft.TextField(
                label="Paste recipes JSON",
                multiline=True,
                min_lines=6,
                max_lines=12,
            )
            dup_mode = ft.RadioGroup(
                value="skip",
                content=ft.Row(
                    controls=[
                        ft.Radio(value="skip", label="Skip duplicates"),
                        ft.Radio(value="overwrite", label="Overwrite"),
                    ]
                ),
            )

            def close(e=None):
                dialog.open = False
                page.update()

            def do_import(e):
                raw = json_field.value.strip()
                if not raw:
                    return
                try:
                    added, updated, skipped = helper.import_recipes_from_json(
                        raw,
                        on_duplicate=dup_mode.value or "skip",
                    )
                except (json.JSONDecodeError, ValueError) as err:
                    notify(f"Invalid JSON: {err}")
                    return
                refresh_recipes()
                close()
                notify(f"Added {added}, updated {updated}, skipped {skipped}.")

            dialog = ft.AlertDialog(
                title=ft.Text("Import Recipes"),
                content=ft.Column(
                    tight=True,
                    controls=[dup_mode, json_field],
                ),
                actions=[
                    ft.TextButton("Cancel", on_click=close),
                    ft.FilledButton("Import", on_click=do_import),
                ],
            )
            show_dialog(dialog)

        recipes_view = ft.Column(
            expand=True,
            visible=True,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("My Recipes", weight=ft.FontWeight.BOLD, size=18),
                        ft.Row(
                            spacing=4,
                            controls=[
                                ft.IconButton(
                                    icon=ft.Icons.UPLOAD,
                                    on_click=open_import_dialog,
                                    tooltip="Import JSON",
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.DOWNLOAD,
                                    on_click=on_export_recipes,
                                    tooltip="Export JSON",
                                ),
                                ft.FilledButton(
                                    "New Recipe",
                                    icon=ft.Icons.ADD,
                                    on_click=lambda e: open_recipe_form(),
                                ),
                            ],
                        ),
                    ],
                ),
                recipes_column,
            ],
        )

        def on_nav_change(e):
            is_recipes = e.control.selected_index == 0
            recipes_view.visible = is_recipes
            grocery_view.visible = not is_recipes
            if is_recipes:
                refresh_recipes()
            else:
                refresh_groceries()
            page.update()

        page.navigation_bar = ft.NavigationBar(
            selected_index=0,
            on_change=on_nav_change,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.MENU_BOOK, label="Recipes"),
                ft.NavigationBarDestination(icon=ft.Icons.SHOPPING_CART, label="Grocery List"),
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
                        controls=[recipes_view, grocery_view],
                    ),
                ),
            )
        )
        refresh_recipes()
        refresh_groceries()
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
