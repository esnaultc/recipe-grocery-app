# run with source .venv/bin/activate then flet run --web main.py
# this opens in internet browser and no need for downloading visualization package from github
# next steps:
# - save grocery list
# - import recipe / export recipe
# and then convert to android app

import json
import os
import re
import sqlite3
import flet as ft

APP_DATA_DIR = os.getenv("FLET_APP_STORAGE_DATA", ".")
os.makedirs(APP_DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(APP_DATA_DIR, "recipes.db")

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                instructions TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS recipe_ingredients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity TEXT,
                FOREIGN KEY (recipe_id) REFERENCES recipes (id) ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS grocery_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                quantity TEXT,
                is_checked INTEGER DEFAULT 0
            )
        """)

        count = conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
        if count == 0:
            cur = conn.execute(
                "INSERT INTO recipes (title, instructions) VALUES (?, ?)",
                ("Garlic Butter Pasta", "1. Boil pasta.\n2. Sauté garlic in butter.\n3. Toss together with parmesan."),
            )
            r1_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
                [
                    (r1_id, "Spaghetti", "1 lb"),
                    (r1_id, "Butter", "3 tbsp"),
                    (r1_id, "Garlic cloves", "4"),
                    (r1_id, "Parmesan cheese", "1/2 cup"),
                ],
            )

            cur = conn.execute(
                "INSERT INTO recipes (title, instructions) VALUES (?, ?)",
                ("Black Bean Tacos", "1. Warm tortillas.\n2. Heat seasoned black beans.\n3. Top with salsa and avocado."),
            )
            r2_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
                [
                    (r2_id, "Corn tortillas", "1 pack"),
                    (r2_id, "Black beans", "1 can"),
                    (r2_id, "Avocado", "2"),
                    (r2_id, "Salsa", "1 jar"),
                ],
            )

def export_recipes_to_json() -> str:
    data = []
    for r_id, title, instructions in get_recipes():
        ingredients = [
            {"name": name, "quantity": qty}
            for _, name, qty in get_recipe_ingredients(r_id)
        ]
        data.append({
            "title": title,
            "instructions": instructions or "",
            "ingredients": ingredients,
        })
    return json.dumps(data, indent=2)


def import_recipes_from_json(raw_json: str) -> int:
    records = json.loads(raw_json)
    if not isinstance(records, list):
        raise ValueError("JSON root must be a list of recipes.")

    existing_titles = {title.strip().lower() for _, title, _ in get_recipes()}
    imported_count = 0

    for item in records:
        title = str(item.get("title", "")).strip()
        if not title or title.lower() in existing_titles:
            continue
        instructions = str(item.get("instructions", "")).strip()
        ingredients = [
            (str(ing.get("name", "")).strip(), str(ing.get("quantity", "")).strip())
            for ing in item.get("ingredients", [])
            if str(ing.get("name", "")).strip()
        ]
        add_recipe_to_db(title, instructions, ingredients)
        existing_titles.add(title.lower())
        imported_count += 1

    return imported_count
    

def get_recipes():
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT id, title, instructions FROM recipes ORDER BY id DESC").fetchall()


def get_recipe_ingredients(recipe_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute(
            "SELECT id, name, quantity FROM recipe_ingredients WHERE recipe_id = ?",
            (recipe_id,),
        ).fetchall()


def add_recipe_to_db(title: str, instructions: str, ingredients: list[tuple[str, str]]):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "INSERT INTO recipes (title, instructions) VALUES (?, ?)",
            (title, instructions),
        )
        recipe_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
            [(recipe_id, name, qty) for name, qty in ingredients],
        )


def delete_recipe(recipe_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))

def update_recipe(recipe_id: int, title: str, instructions: str, ingredients: list[tuple[str, str]]):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE recipes SET title = ?, instructions = ? WHERE id = ?",
            (title, instructions, recipe_id),
        )
        conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
            [(recipe_id, name, qty) for name, qty in ingredients],
        )

def get_grocery_items():
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute(
            "SELECT id, name, quantity, is_checked FROM grocery_items ORDER BY is_checked ASC, id DESC"
        ).fetchall()


def merge_quantities(q1: str, q2: str) -> str:
    q1, q2 = q1.strip(), q2.strip()
    if not q1:
        return q2
    if not q2:
        return q1

    m1 = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", q1)
    m2 = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", q2)

    if m1 and m2:
        num1, unit1 = float(m1.group(1)), m1.group(2).strip().lower()
        num2, unit2 = float(m2.group(1)), m2.group(2).strip().lower()
        if unit1 == unit2:
            total = num1 + num2
            total_str = f"{total:g}"
            display_unit = m1.group(2).strip()
            return f"{total_str} {display_unit}".strip()

    return f"{q1} + {q2}"


def add_grocery_items(items: list[tuple[str, str]]):
    with sqlite3.connect(DB_PATH) as conn:
        for name, qty in items:
            clean_name = name.strip()
            clean_qty = qty.strip()
            if not clean_name:
                continue

            existing = conn.execute(
                """
                SELECT id, quantity FROM grocery_items
                WHERE LOWER(TRIM(name)) = LOWER(?) AND is_checked = 0
                ORDER BY id DESC LIMIT 1
                """,
                (clean_name,),
            ).fetchone()

            if existing:
                item_id, existing_qty = existing
                combined_qty = merge_quantities(existing_qty or "", clean_qty)
                conn.execute(
                    "UPDATE grocery_items SET quantity = ? WHERE id = ?",
                    (combined_qty, item_id),
                )
            else:
                conn.execute(
                    "INSERT INTO grocery_items (name, quantity, is_checked) VALUES (?, ?, 0)",
                    (clean_name, clean_qty),
                )


def toggle_grocery_item(item_id: int, checked: bool):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE grocery_items SET is_checked = ? WHERE id = ?",
            (1 if checked else 0, item_id),
        )


def clear_checked_groceries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM grocery_items WHERE is_checked = 1")


def clear_all_groceries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM grocery_items")



def main(page: ft.Page):
    init_db()
    page.title = "Recipe & Grocery List"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = ft.Padding.only(left=16, right=16, top=24, bottom=8)

    snack_bar = ft.SnackBar(content=ft.Text(""))
    page.overlay.append(snack_bar)

    def notify(msg: str):
        snack_bar.content = ft.Text(msg)
        snack_bar.open = True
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
        page.overlay.append(confirm_dialog)
        confirm_dialog.open = True
        page.update()

    recipes_column = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)
    grocery_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

    quick_item_name = ft.TextField(label="Add grocery item...", expand=True, dense=True)
    quick_item_qty = ft.TextField(label="Qty", width=90, dense=True)

    def refresh_groceries():
        grocery_column.controls.clear()
        items = get_grocery_items()
        if not items:
            grocery_column.controls.append(
                ft.Text("Your grocery list is empty.", color=ft.Colors.GREY_600)
            )
        for item_id, name, qty, is_checked in items:
            label = f"{name} ({qty})" if qty else name
            cb = ft.Checkbox(
                label=label,
                value=bool(is_checked),
                on_change=lambda e, iid=item_id: on_toggle_grocery(iid, e.control.value),
            )
            grocery_column.controls.append(cb)
        page.update()

    def on_toggle_grocery(item_id: int, checked: bool):
        toggle_grocery_item(item_id, checked)
        refresh_groceries()

    def on_quick_add(e):
        name = quick_item_name.value.strip()
        if not name:
            return
        qty = quick_item_qty.value.strip()
        add_grocery_items([(name, qty)])
        quick_item_name.value = ""
        quick_item_qty.value = ""
        refresh_groceries()

    def on_clear_checked(e):
        clear_checked_groceries()
        refresh_groceries()
        notify("Cleared checked items.")

    def on_clear_all(e):
        def do_clear():
            clear_all_groceries()
            refresh_groceries()
            notify("Cleared entire grocery list.")

        confirm_action(
            "Clear Grocery List?",
            "Remove all items (checked and unchecked) from your grocery list?",
            do_clear,
        )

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

    def open_edit_recipe_dialog(recipe_id: int, current_title: str, current_instructions: str):
        existing_ingredients = get_recipe_ingredients(recipe_id)
        formatted_ingredients = "\n".join(
            f"{name}, {qty}" if qty else name for _, name, qty in existing_ingredients
        )

        title_field = ft.TextField(label="Recipe Title", value=current_title)
        ingredients_field = ft.TextField(
            label="Ingredients (one per line: Name, Qty)",
            value=formatted_ingredients,
            multiline=True,
            min_lines=4,
        )
        instructions_field = ft.TextField(
            label="Instructions",
            value=current_instructions or "",
            multiline=True,
            min_lines=2,
        )

        def close_edit(e=None):
            edit_dialog.open = False
            page.update()

        def save_changes(e):
            new_title = title_field.value.strip()
            if not new_title:
                return
            parsed_ingredients = []
            for line in ingredients_field.value.splitlines():
                if not line.strip():
                    continue
                parts = [p.strip() for p in line.split(",", 1)]
                name = parts[0]
                qty = parts[1] if len(parts) > 1 else ""
                parsed_ingredients.append((name, qty))

            update_recipe(recipe_id, new_title, instructions_field.value.strip(), parsed_ingredients)
            refresh_recipes()
            close_edit()
            notify(f"Updated '{new_title}'!")

        edit_dialog = ft.AlertDialog(
            title=ft.Text("Edit Recipe"),
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                controls=[title_field, ingredients_field, instructions_field],
            ),
            actions=[
                ft.TextButton("Cancel", on_click=close_edit),
                ft.FilledButton("Save Changes", on_click=save_changes),
            ],
        )
        page.overlay.append(edit_dialog)
        edit_dialog.open = True
        page.update()

    def open_recipe_dialog(recipe_id: int, title: str, instructions: str):
        ingredients = get_recipe_ingredients(recipe_id)
        checkboxes = [
            ft.Checkbox(
                label=f"{name} ({qty})" if qty else name,
                value=True,
                data=(name, qty),
            )
            for _, name, qty in ingredients
        ]

        def close_dialog(e=None):
            dialog.open = False
            page.update()

        def on_delete_recipe(e):
            def do_delete():
                delete_recipe(recipe_id)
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
            open_edit_recipe_dialog(recipe_id, title, instructions)

        def send_selected_to_list(e):
            selected = [cb.data for cb in checkboxes if cb.value]
            if selected:
                add_grocery_items(selected)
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
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    def open_new_recipe_dialog(e):
        title_field = ft.TextField(label="Recipe Title")
        instructions_field = ft.TextField(label="Instructions", multiline=True, min_lines=2)
        ingredients_field = ft.TextField(
            label="Ingredients (one per line: Name, Qty)",
            hint_text="Chicken breast, 1 lb\nOlive oil, 2 tbsp",
            multiline=True,
            min_lines=4,
        )

        def close_dialog(e=None):
            dialog.open = False
            page.update()

        def save_recipe(e):
            title = title_field.value.strip()
            if not title:
                return
            parsed_ingredients = []
            for line in ingredients_field.value.splitlines():
                if not line.strip():
                    continue
                parts = [p.strip() for p in line.split(",", 1)]
                name = parts[0]
                qty = parts[1] if len(parts) > 1 else ""
                parsed_ingredients.append((name, qty))

            add_recipe_to_db(title, instructions_field.value.strip(), parsed_ingredients)
            refresh_recipes()
            close_dialog()
            notify(f"Saved '{title}'!")

        dialog = ft.AlertDialog(
            title=ft.Text("New Recipe"),
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                controls=[title_field, ingredients_field, instructions_field],
            ),
            actions=[
                ft.TextButton("Cancel", on_click=close_dialog),
                ft.FilledButton("Save Recipe", on_click=save_recipe),
            ],
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    def refresh_recipes():
        recipes_column.controls.clear()
        for r_id, title, instructions in get_recipes():
            card = ft.Card(
                content=ft.ListTile(
                    title=ft.Text(title, weight=ft.FontWeight.W_600),
                    subtitle=ft.Text("Tap to select ingredients & view steps"),
                    trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
                    on_click=lambda e, rid=r_id, t=title, ins=instructions: open_recipe_dialog(rid, t, ins),
                )
            )
            recipes_column.controls.append(card)
        page.update()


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
                                icon=ft.Icons.UPLOAD_FILE,
                                tooltip="Import JSON",
                                on_click=lambda _: import_picker.pick_files(
                                    allowed_extensions=["json"],
                                    allow_multiple=False,
                                ),
                            ),
                            ft.IconButton(
                                icon=ft.Icons.DOWNLOAD,
                                tooltip="Export JSON",
                                on_click=lambda _: export_picker.save_file(
                                    file_name="recipes_backup.json",
                                    allowed_extensions=["json"],
                                ),
                            ),
                            ft.FilledButton("New Recipe", icon=ft.Icons.ADD, on_click=open_new_recipe_dialog),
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
        content=ft.Stack(
            expand=True,
            controls=[recipes_view, grocery_view],
        ),
    )
    )

    refresh_recipes()
    refresh_groceries()
    
    def on_export_result(e: ft.FilePickerResultEvent):
        if not e.path:
            return
        try:
            with open(e.path, "w", encoding="utf-8") as f:
                f.write(export_recipes_to_json())
            notify("Exported recipes backup!")
        except Exception as ex:
            notify(f"Export failed: {ex}")

    def on_import_result(e: ft.FilePickerResultEvent):
        if not e.files:
            return
        try:
            with open(e.files[0].path, "r", encoding="utf-8") as f:
                count = import_recipes_from_json(f.read())
            refresh_recipes()
            notify(f"Imported {count} new recipe(s)!")
        except Exception as ex:
            notify(f"Import failed: {ex}")

    export_picker = ft.FilePicker(on_result=on_export_result)
    import_picker = ft.FilePicker(on_result=on_import_result)
    page.overlay.extend([export_picker, import_picker])
    

if __name__ == "__main__":
    ft.run(main)

