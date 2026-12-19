import json
import flet as ft
import helper
from datetime import date


def confirm_action(ctx, title: str, message: str, on_confirm):
    page = ctx["page"]

    def close(e=None):
        dialog.open = False
        page.update()

    def handle_confirm(e):
        close()
        on_confirm()

    dialog = ft.AlertDialog(
        title=ft.Text(title),
        content=ft.Text(message),
        actions=[
            ft.TextButton("Cancel", on_click=close),
            ft.FilledButton(
                "Confirm",
                on_click=handle_confirm,
                style=ft.ButtonStyle(bgcolor=ft.Colors.RED_600, color=ft.Colors.WHITE),
            ),
        ],
    )
    ctx["show_dialog"](dialog)


def open_recipe_form(ctx, on_saved, recipe_id=None, title="", instructions="", tags=""):
    page = ctx["page"]
    ing_text = ""
    if recipe_id is not None:
        ing_text = helper.format_ingredients(helper.get_recipe_ingredients(recipe_id))

    title_field = ft.TextField(label="Recipe Title", value=title)
    tags_field = ft.TextField(
        label="Tags (comma-separated)",
        hint_text="main dish, quick, vegetarian",
        value=tags or "",
    )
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
            helper.add_recipe_to_db(new_title, inst_field.value.strip(), parsed, tags_field.value)
        else:
            helper.update_recipe(recipe_id, new_title, inst_field.value.strip(), parsed, tags_field.value)
        on_saved()
        close()
        ctx["notify"](f"Saved '{new_title}'!")

    dialog = ft.AlertDialog(
        title=ft.Text("New Recipe" if recipe_id is None else "Edit Recipe"),
        content=ft.Column(
            tight=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[title_field, tags_field, ing_field, inst_field],
        ),
        actions=[
            ft.TextButton("Cancel", on_click=close),
            ft.FilledButton("Save", on_click=save),
        ],
    )
    ctx["show_dialog"](dialog)


def open_recipe_dialog(
    ctx,
    recipe_id: int,
    title: str,
    instructions: str,
    on_recipes_changed,
    on_groceries_changed,
    tags: str = "",):
    page = ctx["page"]
    checkboxes = [
        ft.Checkbox(
            label=f"{name} ({qty})" if qty else name,
            value=True,
            data=(name, qty),
        )
        for _, name, qty in helper.get_recipe_ingredients(recipe_id)
    ]

    def close(e=None):
        dialog.open = False
        page.update()

    def on_delete(e):
        def do_delete():
            helper.delete_recipe(recipe_id)
            on_recipes_changed()
            close()
            ctx["notify"](f"Deleted '{title}'.")

        confirm_action(
            ctx,
            "Delete Recipe?",
            f"Are you sure you want to delete '{title}'?",
            do_delete,
        )

    def on_edit(e):
        close()
        open_recipe_form(ctx, on_recipes_changed, recipe_id, title, instructions, tags)

    def send_selected(e):
        selected = [cb.data for cb in checkboxes if cb.value]
        if selected:
            helper.add_grocery_items(selected)
            on_groceries_changed()
            ctx["notify"](f"Added {len(selected)} item(s) to grocery list!")
        close()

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
                on_click=on_delete,
                style=ft.ButtonStyle(color=ft.Colors.RED_600),
            ),
            ft.TextButton("Edit", on_click=on_edit),
            ft.TextButton("Cancel", on_click=close),
            ft.FilledButton("Add Selected to List", on_click=send_selected),
        ],
    )
    ctx["show_dialog"](dialog)


def open_import_dialog(ctx, on_imported):
    page = ctx["page"]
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
            ctx["notify"](f"Invalid JSON: {err}")
            return
        on_imported()
        close()
        ctx["notify"](f"Added {added}, updated {updated}, skipped {skipped}.")

    dialog = ft.AlertDialog(
        title=ft.Text("Import Recipes"),
        content=ft.Column(tight=True, controls=[dup_mode, json_field]),
        actions=[
            ft.TextButton("Cancel", on_click=close),
            ft.FilledButton("Import", on_click=do_import),
        ],
    )
    ctx["show_dialog"](dialog)


def open_grocery_tag_dialog(ctx, item_id: int, name: str, current_tags: str, on_saved):
    page = ctx["page"]
    tag_field = ft.TextField(
        label="Tags (comma-separated)",
        hint_text="store, later",
        value=current_tags or "",
        autofocus=True,
    )

    def toggle_existing_tag(tag: str):
        current = [t.strip().lower() for t in tag_field.value.split(",") if t.strip()]
        if tag in current:
            current.remove(tag)
        else:
            current.append(tag)
        tag_field.value = ", ".join(current)
        page.update()

    existing_tags = helper.get_all_grocery_tags()
    quick_chips = [
        ft.Chip(
            label=ft.Text(t),
            on_select=lambda e, tg=t: toggle_existing_tag(tg),
        )
        for t in existing_tags
    ]

    def close(e=None):
        dialog.open = False
        page.update()

    def save(e):
        helper.update_grocery_item_tags(item_id, tag_field.value)
        on_saved()
        close()

    controls = [tag_field]
    if quick_chips:
        controls.append(ft.Text("Quick toggle existing tags:", size=12, color=ft.Colors.GREY_700))
        controls.append(ft.Row(wrap=True, spacing=6, controls=quick_chips))

    dialog = ft.AlertDialog(
        title=ft.Text(f"Tags for {name}"),
        content=ft.Column(tight=True, controls=controls),
        actions=[
            ft.TextButton("Cancel", on_click=close),
            ft.FilledButton("Save", on_click=save),
        ],
    )
    ctx["show_dialog"](dialog)


    # recuring tasks form dialog box
def open_task_form(
    ctx,
    on_saved,
    task_id=None,
    name="",
    description="",
    frequency_days=7,
    due_date="",
    ):
    page = ctx["page"]
    name_field = ft.TextField(label="Task Name", value=name, autofocus=True)
    desc_field = ft.TextField(
        label="Description (optional)",
        value=description or "",
        multiline=True,
        min_lines=2,
    )
    freq_field = ft.TextField(
        label="Repeat every (days)",
        value=str(frequency_days),
        keyboard_type=ft.KeyboardType.NUMBER,
    )
    due_field = ft.TextField(
        label="Next Due Date (YYYY-MM-DD)",
        value=due_date or date.today().isoformat(),
    )

    def close(e=None):
        dialog.open = False
        page.update()

    def save(e):
        clean_name = name_field.value.strip()
        if not clean_name:
            return
        try:
            freq = int(freq_field.value.strip())
            if freq < 1:
                raise ValueError
        except ValueError:
            ctx["notify"]("Frequency must be a positive number of days.")
            return

        target_due = due_field.value.strip() or date.today().isoformat()
        try:
            date.fromisoformat(target_due)
        except ValueError:
            ctx["notify"]("Use YYYY-MM-DD format for the due date.")
            return

        if task_id is None:
            helper.add_task(clean_name, desc_field.value, freq, target_due)
        else:
            helper.update_task(task_id, clean_name, desc_field.value, freq, target_due)

        on_saved()
        close()
        ctx["notify"](f"Saved '{clean_name}'!")

    dialog = ft.AlertDialog(
        title=ft.Text("New Recurring Task" if task_id is None else "Edit Task"),
        content=ft.Column(
            tight=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[name_field, desc_field, freq_field, due_field],
        ),
        actions=[
            ft.TextButton("Cancel", on_click=close),
            ft.FilledButton("Save", on_click=save),
        ],
    )
    ctx["show_dialog"](dialog)

def open_task_import_dialog(ctx, on_imported):
    page = ctx["page"]
    json_field = ft.TextField(
        label="Paste tasks JSON",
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
            added, updated, skipped = helper.import_tasks_from_json(
                raw,
                on_duplicate=dup_mode.value or "skip",
            )
        except (json.JSONDecodeError, ValueError) as err:
            ctx["notify"](f"Invalid JSON: {err}")
            return
        on_imported()
        close()
        ctx["notify"](f"Added {added}, updated {updated}, skipped {skipped}.")

    dialog = ft.AlertDialog(
        title=ft.Text("Import Tasks"),
        content=ft.Column(tight=True, controls=[dup_mode, json_field]),
        actions=[
            ft.TextButton("Cancel", on_click=close),
            ft.FilledButton("Import", on_click=do_import),
        ],
    )
    ctx["show_dialog"](dialog)

