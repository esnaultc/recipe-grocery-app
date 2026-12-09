import flet as ft
import helper
from dialogs import (
    confirm_action,
    open_import_dialog,
    open_recipe_dialog,
    open_recipe_form,
)


def build_grocery_tab(ctx):
    page = ctx["page"]
    grocery_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)
    quick_name = ft.TextField(label="Add grocery item...", expand=True, dense=True)
    quick_qty = ft.TextField(label="Qty", width=90, dense=True)

    def refresh():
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
                    on_change=lambda e, iid=item_id: on_toggle(iid, e.control.value),
                )
            )
        page.update()

    def on_toggle(item_id: int, checked: bool):
        helper.toggle_grocery_item(item_id, checked)
        refresh()

    def on_quick_add(e):
        name = quick_name.value.strip()
        if not name:
            return
        helper.add_grocery_items([(name, quick_qty.value.strip())])
        quick_name.value = ""
        quick_qty.value = ""
        refresh()

    def on_clear_checked(e):
        helper.clear_checked_groceries()
        refresh()
        ctx["notify"]("Cleared checked items.")

    def on_clear_all(e):
        def do_clear():
            helper.clear_all_groceries()
            refresh()
            ctx["notify"]("Cleared entire grocery list.")

        confirm_action(
            ctx,
            "Clear Grocery List?",
            "Remove all items (checked and unchecked) from your grocery list?",
            do_clear,
        )

    async def on_copy(e):
        text = helper.format_grocery_list_for_clipboard()
        if not text:
            ctx["notify"]("No unchecked items to copy.")
            return
        await ft.Clipboard().set(text)
        ctx["notify"]("Copied grocery list to clipboard.")

    view = ft.Column(
        expand=True,
        visible=False,
        controls=[
            ft.Row(
                controls=[
                    quick_name,
                    quick_qty,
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
                            ft.IconButton(icon=ft.Icons.COPY, on_click=on_copy, tooltip="Copy list"),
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
    return view, refresh


def build_recipes_tab(ctx, on_groceries_changed):
    page = ctx["page"]
    recipes_column = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)

    def refresh():
        recipes_column.controls.clear()
        for r_id, title, instructions in helper.get_recipes():
            recipes_column.controls.append(
                ft.Card(
                    content=ft.ListTile(
                        title=ft.Text(title, weight=ft.FontWeight.W_600),
                        subtitle=ft.Text("Tap to select ingredients & view steps"),
                        trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
                        on_click=lambda e, rid=r_id, t=title, ins=instructions: open_recipe_dialog(
                            ctx, rid, t, ins, refresh, on_groceries_changed
                        ),
                    )
                )
            )
        page.update()

    async def on_export(e):
        await ft.Clipboard().set(helper.export_recipes_to_json())
        ctx["notify"]("Copied recipes JSON to clipboard.")

    view = ft.Column(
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
                                on_click=lambda e: open_import_dialog(ctx, refresh),
                                tooltip="Import JSON",
                            ),
                            ft.IconButton(
                                icon=ft.Icons.DOWNLOAD,
                                on_click=on_export,
                                tooltip="Export JSON",
                            ),
                            ft.FilledButton(
                                "New Recipe",
                                icon=ft.Icons.ADD,
                                on_click=lambda e: open_recipe_form(ctx, refresh),
                            ),
                        ],
                    ),
                ],
            ),
            recipes_column,
        ],
    )
    return view, refresh
