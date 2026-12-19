import flet as ft
import helper
from dialogs import (
    confirm_action,
    open_import_dialog,
    open_grocery_tag_dialog,
    open_recipe_dialog,
    open_recipe_form,
)
from datetime import date
import flet as ft
import helper
from dialogs import (
    confirm_action,
    open_import_dialog,
    open_grocery_tag_dialog,
    open_recipe_dialog,
    open_recipe_form,
    open_task_form,
    open_task_import_dialog,
)




def build_recipes_tab(ctx, on_groceries_changed):
    page = ctx["page"]
    recipes_column = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)
    selected_tag = {"value": ""}
    tags_row = ft.Row(spacing=6, scroll=ft.ScrollMode.AUTO)
    search_field = ft.TextField(
        label="Search title or ingredient",
        dense=True,
        prefix_icon=ft.Icons.SEARCH,
        on_change=lambda e: refresh(),
    )

    def pick_tag(tag: str):
        selected_tag["value"] = "" if selected_tag["value"] == tag else tag
        refresh()

    def rebuild_tag_chips():
        tags_row.controls.clear()
        all_tags = helper.get_all_tags()
        if selected_tag["value"] and selected_tag["value"] not in all_tags:
            selected_tag["value"] = ""
        for tag in ["", *all_tags]:
            tags_row.controls.append(
                ft.Chip(
                    label=ft.Text("All" if tag == "" else tag),
                    selected=selected_tag["value"] == tag,
                    on_select=lambda e, t=tag: pick_tag(t),
                )
            )

    def refresh():
        rebuild_tag_chips()
        recipes_column.controls.clear()
        rows = helper.get_recipes(search_field.value or "", selected_tag["value"])
        if not rows:
            recipes_column.controls.append(
                ft.Text("No matching recipes.", color=ft.Colors.GREY_600)
            )
        for r_id, title, instructions, tags in rows:
            sub = tags if tags else "Tap to select ingredients & view steps"
            recipes_column.controls.append(
                ft.Card(
                    content=ft.ListTile(
                        title=ft.Text(title, weight=ft.FontWeight.W_600),
                        subtitle=ft.Text(sub),
                        trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
                        on_click=lambda e, rid=r_id, t=title, ins=instructions, tg=tags: open_recipe_dialog(
                            ctx, rid, t, ins, refresh, on_groceries_changed, tg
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
            search_field,
            tags_row,
            recipes_column,
        ],
    )
    return view, refresh

def build_grocery_tab(ctx):
    page = ctx["page"]
    grocery_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)
    selected_tag = {"value": ""}
    tags_row = ft.Row(spacing=6, scroll=ft.ScrollMode.AUTO)

    quick_name = ft.TextField(label="Add grocery item...", expand=True, dense=True)
    quick_qty = ft.TextField(label="Qty", width=80, dense=True)
    quick_tags = ft.TextField(label="Tags (optional)", hint_text="costco, later", dense=True)

    def pick_tag(tag: str):
        selected_tag["value"] = "" if selected_tag["value"] == tag else tag
        refresh()

    def rebuild_tag_chips():
        tags_row.controls.clear()
        all_tags = helper.get_all_grocery_tags()
        if selected_tag["value"] and selected_tag["value"] not in all_tags:
            selected_tag["value"] = ""
        for tag in ["", *all_tags]:
            tags_row.controls.append(
                ft.Chip(
                    label=ft.Text("All" if tag == "" else tag),
                    selected=selected_tag["value"] == tag,
                    on_select=lambda e, t=tag: pick_tag(t),
                )
            )

    def refresh():
        rebuild_tag_chips()
        grocery_column.controls.clear()
        items = helper.get_grocery_items(selected_tag["value"])
        if not items:
            grocery_column.controls.append(
                ft.Text("No matching grocery items.", color=ft.Colors.GREY_600)
            )
        for item_id, name, qty, is_checked, item_tags in items:
            label = f"{name} ({qty})" if qty else name
            tag_badge = (
                ft.Text(item_tags, size=12, color=ft.Colors.BLUE_700)
                if item_tags
                else ft.Container()
            )
            grocery_column.controls.append(
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Checkbox(
                            label=label,
                            value=bool(is_checked),
                            expand=True,
                            on_change=lambda e, iid=item_id: on_toggle(iid, e.control.value),
                        ),
                        tag_badge,
                        ft.IconButton(
                            icon=ft.Icons.LABEL_OUTLINE,
                            icon_size=20,
                            tooltip="Edit tags",
                            on_click=lambda e, iid=item_id, n=name, tg=item_tags: open_grocery_tag_dialog(
                                ctx, iid, n, tg, refresh
                            ),
                        ),
                    ],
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
        initial_tags = quick_tags.value.strip() or selected_tag["value"]
        helper.add_grocery_items([(name, quick_qty.value.strip())], tags=initial_tags)
        quick_name.value = ""
        quick_qty.value = ""
        quick_tags.value = ""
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
        text = helper.format_grocery_list_for_clipboard(selected_tag["value"])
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
            quick_tags,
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
            tags_row,
            ft.Divider(),
            grocery_column,
        ],
    )
    return view, refresh

# recurring tasks tab
def build_tasks_tab(ctx):
    page = ctx["page"]
    tasks_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

    def refresh():
        tasks_column.controls.clear()
        rows = helper.get_tasks()
        today_str = date.today().isoformat()

        if not rows:
            tasks_column.controls.append(
                ft.Text("No recurring tasks yet.", color=ft.Colors.GREY_600)
            )

        for t_id, name, desc, freq_days, due_str, is_completed in rows:
            done = bool(is_completed)

            if done:
                due_color = ft.Colors.GREY_500
                due_label = f"Completed (was due {due_str})"
                title_style = ft.TextStyle(
                    decoration=ft.TextDecoration.LINE_THROUGH,
                    color=ft.Colors.GREY_500,
                )
            else:
                title_style = None
                if due_str < today_str:
                    due_color = ft.Colors.RED_700
                    due_label = f"Overdue ({due_str})"
                elif due_str == today_str:
                    due_color = ft.Colors.ORANGE_800
                    due_label = f"Due today ({due_str})"
                else:
                    due_color = ft.Colors.GREY_700
                    due_label = f"Due {due_str}"

            subtitle_parts = [f"{due_label} • Every {freq_days}d"]
            if desc:
                subtitle_parts.append(desc)

            tasks_column.controls.append(
                ft.Card(
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Checkbox(
                                value=done,
                                disabled=done,
                                on_change=lambda e, tid=t_id, n=name: on_complete(tid, n),
                            ),
                            ft.Column(
                                expand=True,
                                spacing=2,
                                controls=[
                                    ft.Text(
                                        name,
                                        weight=ft.FontWeight.W_600,
                                        style=title_style,
                                    ),
                                    ft.Text(
                                        "\n".join(subtitle_parts),
                                        size=12,
                                        color=due_color,
                                        style=title_style,
                                    ),
                                ],
                            ),
                            ft.IconButton(
                                icon=ft.Icons.EDIT_OUTLINED,
                                icon_size=20,
                                tooltip="Edit task",
                                visible=not done,
                                on_click=lambda e, tid=t_id, n=name, d=desc, f=freq_days, due=due_str: open_task_form(
                                    ctx, refresh, tid, n, d, f, due
                                ),
                            ),
                            ft.IconButton(
                                icon=ft.Icons.DELETE_OUTLINE,
                                icon_size=20,
                                icon_color=ft.Colors.RED_600,
                                tooltip="Delete task",
                                on_click=lambda e, tid=t_id, n=name: on_delete(tid, n),
                            ),
                        ],
                    )
                )
            )
        page.update()

    def on_complete(task_id: int, name: str):
        new_due = helper.complete_recurring_task(task_id)
        refresh()
        ctx["notify"](f"Completed '{name}'. New task created ({new_due}).")

    def on_clear_completed(e):
        helper.clear_completed_tasks()
        refresh()
        ctx["notify"]("Cleared completed tasks.")

    def on_delete(task_id: int, name: str):
        def do_delete():
            helper.delete_task(task_id)
            refresh()
            ctx["notify"](f"Deleted '{name}'.")

        confirm_action(
            ctx,
            "Delete Task?",
            f"Are you sure you want to delete '{name}'?",
            do_delete,
        )

    async def on_export(e):
        await ft.Clipboard().set(helper.export_tasks_to_json())
        ctx["notify"]("Copied tasks JSON to clipboard.")

    view = ft.Column(
        expand=True,
        visible=False,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text("Tasks", weight=ft.FontWeight.BOLD, size=18),
                    ft.Row(
                        spacing=4,
                        controls=[
                            ft.TextButton("Clear Done", on_click=on_clear_completed),
                            ft.IconButton(
                                icon=ft.Icons.UPLOAD,
                                on_click=lambda e: open_task_import_dialog(ctx, refresh),
                                tooltip="Import JSON",
                            ),
                            ft.IconButton(
                                icon=ft.Icons.DOWNLOAD,
                                on_click=on_export,
                                tooltip="Export JSON",
                            ),
                            ft.FilledButton(
                                "New Task",
                                icon=ft.Icons.ADD,
                                on_click=lambda e: open_task_form(ctx, refresh),
                            ),
                        ],
                    ),
                ],
            ),
            ft.Divider(),
            tasks_column,
        ],
    )
    return view, refresh

