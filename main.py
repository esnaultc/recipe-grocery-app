# run with source .venv/bin/activate then flet run --web main.py


import json
import os
import re
import sqlite3
import traceback
import flet as ft

APP_DATA_DIR = os.getenv("FLET_APP_STORAGE_DATA") or os.path.expanduser("~")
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
        if conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 0:
            cur = conn.execute(
                "INSERT INTO recipes (title, instructions) VALUES (?, ?)",
                ("Garlic Butter Pasta", "1. Boil pasta.\n2. Sauté garlic in butter.\n3. Toss with parmesan."),
            )
            r1 = cur.lastrowid
            conn.executemany(
                "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
                [(r1, "Spaghetti", "1 lb"), (r1, "Butter", "3 tbsp"), (r1, "Garlic cloves", "4"), (r1, "Parmesan cheese", "1/2 cup")],
            )
            cur = conn.execute(
                "INSERT INTO recipes (title, instructions) VALUES (?, ?)",
                ("Black Bean Tacos", "1. Warm tortillas.\n2. Heat black beans.\n3. Top with salsa and avocado."),
            )
            r2 = cur.lastrowid
            conn.executemany(
                "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
                [(r2, "Corn tortillas", "1 pack"), (r2, "Black beans", "1 can"), (r2, "Avocado", "2"), (r2, "Salsa", "1 jar")],
            )


def get_recipes():
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT id, title, instructions FROM recipes ORDER BY id DESC").fetchall()


def get_recipe_ingredients(recipe_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT id, name, quantity FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,)).fetchall()


def add_recipe_to_db(title: str, instructions: str, ingredients: list[tuple[str, str]]):
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("INSERT INTO recipes (title, instructions) VALUES (?, ?)", (title, instructions))
        rid = cur.lastrowid
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
            [(rid, n, q) for n, q in ingredients],
        )

def update_recipe(recipe_id: int, title: str, instructions: str, ingredients: list[tuple[str, str]]):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE recipes SET title = ?, instructions = ? WHERE id = ?", (title, instructions, recipe_id))
        conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, name, quantity) VALUES (?, ?, ?)",
            [(recipe_id, n, q) for n, q in ingredients],
        )


def delete_recipe(recipe_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))


def export_recipes_to_json() -> str:
    data = [
        {
            "title": title,
            "instructions": instructions or "",
            "ingredients": [{"name": n, "quantity": q} for _, n, q in get_recipe_ingredients(rid)],
        }
        for rid, title, instructions in get_recipes()
    ]
    return json.dumps(data, indent=2)


def import_recipes_from_json(raw_json: str) -> int:
    records = json.loads(raw_json)
    if not isinstance(records, list):
        raise ValueError("JSON root must be a list of recipes.")
    existing = {t.strip().lower() for _, t, _ in get_recipes()}
    count = 0
    for item in records:
        title = str(item.get("title", "")).strip()
        if not title or title.lower() in existing:
            continue
        inst = str(item.get("instructions", "")).strip()
        ings = [(str(i.get("name", "")).strip(), str(i.get("quantity", "")).strip()) for i in item.get("ingredients", []) if str(i.get("name", "")).strip()]
        add_recipe_to_db(title, inst, ings)
        existing.add(title.lower())
        count += 1
    return count


def get_grocery_items():
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT id, name, quantity, is_checked FROM grocery_items ORDER BY is_checked ASC, id DESC").fetchall()


def format_grocery_list_for_clipboard() -> str:
    items = get_grocery_items()
    return "\n".join(f"{'[x]' if chk else '[ ]'} {n} ({q})" if q else f"{'[x]' if chk else '[ ]'} {n}" for _, n, q, chk in items)


def merge_quantities(q1: str, q2: str) -> str:
    q1, q2 = q1.strip(), q2.strip()
    if not q1:
        return q2
    if not q2:
        return q1
    m1 = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", q1)
    m2 = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", q2)
    if m1 and m2:
        n1, u1 = float(m1.group(1)), m1.group(2).strip().lower()
        n2, u2 = float(m2.group(1)), m2.group(2).strip().lower()
        if u1 == u2:
            return f"{n1 + n2:g} {m1.group(2).strip()}".strip()
    return f"{q1} + {q2}"


def add_grocery_items(items: list[tuple[str, str]]):
    with sqlite3.connect(DB_PATH) as conn:
        for name, qty in items:
            cname, cqty = name.strip(), qty.strip()
            if not cname:
                continue
            row = conn.execute(
                "SELECT id, quantity FROM grocery_items WHERE LOWER(TRIM(name)) = LOWER(?) AND is_checked = 0 ORDER BY id DESC LIMIT 1",
                (cname,),
            ).fetchone()
            if row:
                conn.execute("UPDATE grocery_items SET quantity = ? WHERE id = ?", (merge_quantities(row[1] or "", cqty), row[0]))
            else:
                conn.execute("INSERT INTO grocery_items (name, quantity, is_checked) VALUES (?, ?, 0)", (cname, cqty))


def toggle_grocery_item(item_id: int, checked: bool):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("UPDATE grocery_items SET is_checked = ? WHERE id = ?", (1 if checked else 0, item_id))


def clear_checked_groceries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM grocery_items WHERE is_checked = 1")


def clear_all_groceries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM grocery_items")

def main(page: ft.Page):
    try:
        init_db()
        page.title = "Recipe & Grocery List"
        page.theme_mode = ft.ThemeMode.LIGHT
        page.padding = ft.Padding.only(left=16, right=16, top=28, bottom=8)

        snack_bar = ft.SnackBar(content=ft.Text(""))
        page.overlay.append(snack_bar)

        def notify(msg: str):
            snack_bar.content = ft.Text(msg)
            snack_bar.open = True
            page.update()

        def confirm_action(title: str, message: str, on_confirm):
            def close_confirm(e=None):
                dlg.open = False
                page.update()

            def handle_confirm(e):
                close_confirm()
                on_confirm()

            dlg = ft.AlertDialog(
                title=ft.Text(title),
                content=ft.Text(message),
                actions=[
                    ft.TextButton("Cancel", on_click=close_confirm),
                    ft.FilledButton("Confirm", on_click=handle_confirm, style=ft.ButtonStyle(bgcolor=ft.Colors.RED_600, color=ft.Colors.WHITE)),
                ],
            )
            page.overlay.append(dlg)
            dlg.open = True
            page.update()

        recipes_column = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)
        grocery_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)
        quick_item_name = ft.TextField(label="Add grocery item...", expand=True, dense=True)
        quick_item_qty = ft.TextField(label="Qty", width=90, dense=True)

        def refresh_groceries():
            grocery_column.controls.clear()
            items = get_grocery_items()
            if not items:
                grocery_column.controls.append(ft.Text("Your grocery list is empty.", color=ft.Colors.GREY_600))
            for iid, name, qty, chk in items:
                grocery_column.controls.append(
                    ft.Checkbox(label=f"{name} ({qty})" if qty else name, value=bool(chk), on_change=lambda e, i=iid: (toggle_grocery_item(i, e.control.value), refresh_groceries()))
                )
            page.update()

        def on_quick_add(e):
            if quick_item_name.value.strip():
                add_grocery_items([(quick_item_name.value.strip(), quick_item_qty.value.strip())])
                quick_item_name.value = ""
                quick_item_qty.value = ""
                refresh_groceries()

        def on_clear_checked(e):
            clear_checked_groceries()
            refresh_groceries()
            notify("Cleared checked items.")

        def on_clear_all(e):
            confirm_action("Clear Grocery List?", "Remove all items from your grocery list?", lambda: (clear_all_groceries(), refresh_groceries(), notify("Cleared entire grocery list.")))
    
        async def on_copy_groceries(e):
            text = format_grocery_list_for_clipboard()
            if not text:
                notify("Grocery list is empty.")
                return
            await ft.Clipboard().set(text)
            notify("Copied grocery list to clipboard!")

        grocery_view = ft.Column(
            expand=True,
            visible=False,
            controls=[
                ft.Row(controls=[quick_item_name, quick_item_qty, ft.IconButton(icon=ft.Icons.ADD_CIRCLE, on_click=on_quick_add, tooltip="Add item")]),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("Shopping Checklist", weight=ft.FontWeight.BOLD, size=16),
                        ft.Row(
                            spacing=2,
                            controls=[
                                ft.IconButton(icon=ft.Icons.COPY, tooltip="Copy list", on_click=on_copy_groceries),
                                ft.TextButton("Clear Checked", on_click=on_clear_checked),
                                ft.TextButton("Clear All", on_click=on_clear_all, style=ft.ButtonStyle(color=ft.Colors.RED_600)),
                            ],
                        ),
                    ],
                ),
                ft.Divider(),
                grocery_column,
            ],
        )

        def open_edit_recipe_dialog(recipe_id: int, current_title: str, current_instructions: str):
            existing = get_recipe_ingredients(recipe_id)
            fmt_ings = "\n".join(f"{n}, {q}" if q else n for _, n, q in existing)
            t_field = ft.TextField(label="Recipe Title", value=current_title)
            i_field = ft.TextField(label="Ingredients (Name, Qty)", value=fmt_ings, multiline=True, min_lines=4)
            s_field = ft.TextField(label="Instructions", value=current_instructions or "", multiline=True, min_lines=2)

            def close_edit(e=None):
                ed_dlg.open = False
                page.update()

            def save_changes(e):
                if not t_field.value.strip():
                    return
                parsed = [(p[0].strip(), p[1].strip() if len(p) > 1 else "") for line in i_field.value.splitlines() if line.strip() for p in [line.split(",", 1)]]
                update_recipe(recipe_id, t_field.value.strip(), s_field.value.strip(), parsed)
                refresh_recipes()
                close_edit()
                notify(f"Updated '{t_field.value.strip()}'!")

            ed_dlg = ft.AlertDialog(
                title=ft.Text("Edit Recipe"),
                content=ft.Column(tight=True, scroll=ft.ScrollMode.AUTO, controls=[t_field, i_field, s_field]),
                actions=[ft.TextButton("Cancel", on_click=close_edit), ft.FilledButton("Save Changes", on_click=save_changes)],
            )
            page.overlay.append(ed_dlg)
            ed_dlg.open = True
            page.update()

        def open_recipe_dialog(recipe_id: int, title: str, instructions: str):
            cbs = [ft.Checkbox(label=f"{n} ({q})" if q else n, value=True, data=(n, q)) for _, n, q in get_recipe_ingredients(recipe_id)]

            def close_dialog(e=None):
                dlg.open = False
                page.update()

            def on_delete(e):
                confirm_action("Delete Recipe?", f"Delete '{title}'?", lambda: (delete_recipe(recipe_id), refresh_recipes(), close_dialog(), notify(f"Deleted '{title}'.")))

            def send_selected(e):
                selected = [cb.data for cb in cbs if cb.value]
                if selected:
                    add_grocery_items(selected)
                    refresh_groceries()
                    notify(f"Added {len(selected)} item(s)!")
                close_dialog()

            dlg = ft.AlertDialog(
                title=ft.Text(title),
                content=ft.Column(
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[ft.Text("Uncheck items you already have:", weight=ft.FontWeight.BOLD), *cbs, ft.Divider(), ft.Text("Instructions:", weight=ft.FontWeight.BOLD), ft.Text(instructions or "No instructions.")],
                ),
                actions=[
                    ft.TextButton("Delete", on_click=on_delete, style=ft.ButtonStyle(color=ft.Colors.RED_600)),
                    ft.TextButton("Edit", on_click=lambda _: (close_dialog(), open_edit_recipe_dialog(recipe_id, title, instructions))),
                    ft.TextButton("Cancel", on_click=close_dialog),
                    ft.FilledButton("Add Selected", on_click=send_selected),
                ],
            )
            page.overlay.append(dlg)
            dlg.open = True
            page.update()


        def open_new_recipe_dialog(e):
            t_field = ft.TextField(label="Recipe Title")
            i_field = ft.TextField(label="Ingredients (Name, Qty)", hint_text="Chicken, 1 lb\nOil, 2 tbsp", multiline=True, min_lines=4)
            s_field = ft.TextField(label="Instructions", multiline=True, min_lines=2)

            def close_dialog(e=None):
                dlg.open = False
                page.update()

            def save_recipe(e):
                if not t_field.value.strip():
                    return
                parsed = [(p[0].strip(), p[1].strip() if len(p) > 1 else "") for line in i_field.value.splitlines() if line.strip() for p in [line.split(",", 1)]]
                add_recipe_to_db(t_field.value.strip(), s_field.value.strip(), parsed)
                refresh_recipes()
                close_dialog()
                notify(f"Saved '{t_field.value.strip()}'!")

            dlg = ft.AlertDialog(
                title=ft.Text("New Recipe"),
                content=ft.Column(tight=True, scroll=ft.ScrollMode.AUTO, controls=[t_field, i_field, s_field]),
                actions=[ft.TextButton("Cancel", on_click=close_dialog), ft.FilledButton("Save Recipe", on_click=save_recipe)],
            )
            page.overlay.append(dlg)
            dlg.open = True
            page.update()

        def open_json_backup_dialog(e):
            j_field = ft.TextField(label="Recipes JSON (Copy or Paste)", value=export_recipes_to_json(), multiline=True, min_lines=8, max_lines=12, text_size=12)

            def close_backup(e=None):
                b_dlg.open = False
                page.update()

            async def copy_json(e):
                await ft.Clipboard().set(j_field.value)
                notify("Copied recipes JSON to clipboard!")

            def import_text(e):
                if not j_field.value.strip():
                    return
                try:
                    c = import_recipes_from_json(j_field.value.strip())
                    refresh_recipes()
                    close_backup()
                    notify(f"Imported {c} new recipe(s)!")
                except Exception as ex:
                    notify(f"Invalid JSON: {ex}")

            b_dlg = ft.AlertDialog(
                title=ft.Text("Backup & Restore Recipes"),
                content=ft.Column(tight=True, controls=[j_field]),
                actions=[ft.TextButton("Close", on_click=close_backup), ft.OutlinedButton("Copy JSON", icon=ft.Icons.COPY, on_click=copy_json), ft.FilledButton("Import JSON", icon=ft.Icons.DOWNLOAD, on_click=import_text)],
            )
            page.overlay.append(b_dlg)
            b_dlg.open = True
            page.update()

        def refresh_recipes():
            recipes_column.controls.clear()
            for rid, title, inst in get_recipes():
                recipes_column.controls.append(
                    ft.Card(content=ft.ListTile(title=ft.Text(title, weight=ft.FontWeight.W_600), subtitle=ft.Text("Tap to select ingredients & steps"), trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT), on_click=lambda e, r=rid, t=title, i=inst: open_recipe_dialog(r, t, i)))
                )
            page.update()

        recipes_view = ft.Column(
            expand=True,
            visible=True,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("My Recipes", weight=ft.FontWeight.BOLD, size=18),
                        ft.Row(spacing=4, controls=[ft.IconButton(icon=ft.Icons.IMPORT_EXPORT, tooltip="Backup / Restore JSON", on_click=open_json_backup_dialog), ft.FilledButton("New Recipe", icon=ft.Icons.ADD, on_click=open_new_recipe_dialog)]),
                    ],
                ),
                recipes_column,
            ],
        )

        def on_nav_change(e):
            is_rec = e.control.selected_index == 0
            recipes_view.visible = is_rec
            grocery_view.visible = not is_rec
            (refresh_recipes if is_rec else refresh_groceries)()
            page.update()

        page.navigation_bar = ft.NavigationBar(
            selected_index=0,
            on_change=on_nav_change,
            destinations=[ft.NavigationBarDestination(icon=ft.Icons.MENU_BOOK, label="Recipes"), ft.NavigationBarDestination(icon=ft.Icons.SHOPPING_CART, label="Grocery List")],
        )

        page.add(ft.SafeArea(expand=True, content=ft.Stack(expand=True, controls=[recipes_view, grocery_view])))
        refresh_recipes()
        refresh_groceries()
    except Exception:
        page.controls.clear()
        page.add(ft.SafeArea(ft.Column(scroll=ft.ScrollMode.AUTO, controls=[ft.Text("Startup Error:", color=ft.Colors.RED_600, weight=ft.FontWeight.BOLD), ft.Text(traceback.format_exc(), selectable=True)])))
        page.update()


if __name__ == "__main__":
    ft.run(main)

