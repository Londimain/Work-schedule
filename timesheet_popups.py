# timesheet_popups.py
# -*- coding: utf-8 -*-
# Здесь логика всплывающих окон выбора сотрудников и временных сотрудников
"""Всплывающие окна вкладки Табель."""
from datetime import datetime
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from config import FONT_NAME, LABEL_LIGHT
from ui_helpers import (add_left_border, add_right_border, add_top_border, 
                        add_bottom_border, NoOverscrollEffect, bind_enter_key)
from ui_widgets import HoverButton as Button

class TimesheetPopupsMixin:
    """Примесь для TimesheetTab. Отвечает за всплывающие окна."""

    def _show_selection_popup(self, title, items, callback):
        """items может быть списком ИЛИ функцией-геттером, возвращающей список."""
        def _get_items():
            try:
                if callable(items):
                    return list(items() or [])
                return list(items or [])
            except Exception:
                return []

        content = BoxLayout(orientation='vertical', spacing=5, padding=5)

        search_input = TextInput(
            multiline=False, font_size=dp(14), font_name=FONT_NAME,
            foreground_color=(0.05, 0.05, 0.05, 1),
            background_color=(1, 1, 1, 1),
            cursor_color=(0.10, 0.30, 0.70, 1),
            padding=[dp(8), dp(8), dp(8), dp(8)],
            size_hint_y=None, height=dp(36),
            hint_text="Введите для поиска..."
        )
        content.add_widget(search_input)

        scroll = ScrollView(scroll_type=['bars'], effect_cls=NoOverscrollEffect)
        grid = GridLayout(cols=1, size_hint_y=None, spacing=2)
        grid.bind(minimum_height=grid.setter('height'))

        popup = Popup(title=title, content=content, size_hint=(0.6, 0.5),
                      title_color=LABEL_LIGHT, title_font=FONT_NAME,
                      auto_dismiss=False)

        def do_select(val):
            callback(val)
            popup.dismiss()

        def rebuild_list(query=''):
            grid.clear_widgets()
            q = query.lower()
            current_items = _get_items()
            for it in current_items:
                if q in it.lower():
                    btn = Button(
                        text=it, size_hint_y=None, height=dp(36),
                        font_name=FONT_NAME, font_size=dp(14),
                        background_normal='',
                        background_color=(0.2, 0.2, 0.25, 1),
                        color=(1, 1, 1, 1),
                        halign='center', valign='middle',
                        shorten=True, shorten_from='right'
                    )
                    btn.bind(size=lambda instance, value: setattr(
                        instance, 'text_size', (value[0] - 20, None)))
                    btn.bind(on_press=lambda *a, x=it: do_select(x))
                    grid.add_widget(btn)

            if not grid.children:
                grid.add_widget(Label(
                    text="Нет элементов",
                    color=(0.6, 0.6, 0.6, 1),
                    font_name=FONT_NAME, font_size=dp(14),
                    size_hint_y=None, height=dp(36)
                ))

        search_input.bind(text=lambda inst, val: rebuild_list(val))
        rebuild_list()

        scroll.add_widget(grid)
        content.add_widget(scroll)

        close_btn = Button(text="Отмена", size_hint_y=None, height=dp(40),
                           font_name=FONT_NAME, color=(1, 1, 1, 1))
        close_btn.bind(on_press=popup.dismiss)
        content.add_widget(close_btn)

        popup.open()

    def show_manage_extra_popup(self, *args):
        dept = self._get_active_dept()
        if not dept:
            err_content = BoxLayout(orientation='vertical', spacing=10, padding=10)
            err_content.add_widget(Label(
                text="Сначала выберите отдел\nна вкладке «Рабочий персонал»",
                color=LABEL_LIGHT, halign='center', valign='middle',
                font_name=FONT_NAME, font_size=dp(15)
            ))
            ok = Button(text="ОК", size_hint_y=None, height=dp(40), font_name=FONT_NAME)
            err_content.add_widget(ok)
            p = Popup(title="Внимание", content=err_content, size_hint=(0.45, 0.3), title_color=LABEL_LIGHT, title_font=FONT_NAME)
            ok.bind(on_press=p.dismiss)
            p.open()
            return

        content = BoxLayout(orientation='vertical', spacing=10, padding=15)

        add_title = Label(text="Добавить нового сотрудника:", color=LABEL_LIGHT, font_name=FONT_NAME, size_hint_y=None, height=dp(24), halign='left')
        add_title.bind(size=lambda i, v: setattr(i, 'text_size', v))
        content.add_widget(add_title)

        name_input = TextInput(
            multiline=False, font_size=dp(15), font_name=FONT_NAME,
            foreground_color=(0.05, 0.05, 0.05, 1), background_color=(1, 1, 1, 1),
            cursor_color=(0.10, 0.30, 0.70, 1), cursor_width=dp(2),
            padding=[dp(8), dp(10), dp(8), dp(10)], size_hint_y=None, height=dp(40),
            hint_text="Введите любую фамилию", halign='left'
        )
        name_btn = Button(text="Выбрать...", size_hint=(None, None), size=(dp(100), dp(40)), font_name=FONT_NAME)
        name_btn.bind(on_press=lambda *a: self._show_selection_popup(
            "Выбор сотрудника",
            lambda: sorted(list(set(
                e['name'] for e in self.app.data.get('employees', [])
            ))),
            lambda val: setattr(name_input, 'text', val)))
        
        name_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=5)
        name_row.add_widget(name_input)
        name_row.add_widget(name_btn)

        pos_holder = BoxLayout(size_hint_y=None, height=dp(40), padding=(dp(8), 0, 0, 0))
        with pos_holder.canvas.before:
            Color(1, 1, 1, 1)
            _pos_rect = Rectangle(pos=pos_holder.pos, size=pos_holder.size)
        pos_holder.bind(pos=lambda i, v: setattr(_pos_rect, 'pos', v),
                        size=lambda i, v: setattr(_pos_rect, 'size', v))
        
        pos_input = Label(text="", font_size=dp(15), font_name=FONT_NAME, color=(0.05, 0.05, 0.05, 1), halign='left', valign='middle')
        pos_input.bind(size=lambda i, v: setattr(i, 'text_size', (v[0]-dp(8), v[1])))
        pos_holder.add_widget(pos_input)
        
        pos_btn = Button(text="Выбрать...", size_hint=(None, None), size=(dp(100), dp(40)), font_name=FONT_NAME)
        pos_btn.bind(on_press=lambda *a: self._show_selection_popup(
            "Выбор должности",
            lambda: list(self.app.data.get('positions', [])),
            lambda val: setattr(pos_input, 'text', val)))
        
        pos_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=5)
        pos_row.add_widget(pos_holder)
        pos_row.add_widget(pos_btn)

        add_btn = Button(text="Добавить в табель", size_hint_y=None, height=dp(44), 
                         font_name=FONT_NAME, background_color=(0.3, 0.7, 0.3, 1), color=(1,1,1,1))

        content.add_widget(name_row)
        content.add_widget(pos_row)
        content.add_widget(add_btn)

        content.add_widget(Widget(size_hint_y=None, height=dp(10)))

        list_title = Label(text="Добавленные сотрудники:", color=LABEL_LIGHT, font_name=FONT_NAME, size_hint_y=None, height=dp(24), halign='left')
        list_title.bind(size=lambda i, v: setattr(i, 'text_size', v))
        content.add_widget(list_title)

        hdr_row = BoxLayout(size_hint_y=None, height=dp(30), spacing=0)
        
        h_box = BoxLayout(size_hint_x=None, width=dp(40))
        add_left_border(h_box, color=(0.4, 0.4, 0.4, 1))
        add_right_border(h_box, color=(0.4, 0.4, 0.4, 1))
        h_box.add_widget(Label(text="№", bold=True, color=LABEL_LIGHT, font_name=FONT_NAME))
        hdr_row.add_widget(h_box)

        h_box = BoxLayout(size_hint_x=1)
        add_right_border(h_box, color=(0.4, 0.4, 0.4, 1))
        lbl = Label(text="Фамилия И.О.", bold=True, color=LABEL_LIGHT, font_name=FONT_NAME, halign='center', valign='middle')
        lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        h_box.add_widget(lbl)
        hdr_row.add_widget(h_box)

        h_box = BoxLayout(size_hint_x=1.5)
        add_right_border(h_box, color=(0.4, 0.4, 0.4, 1))
        lbl = Label(text="Должность", bold=True, color=LABEL_LIGHT, font_name=FONT_NAME, halign='center', valign='middle')
        lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        h_box.add_widget(lbl)
        hdr_row.add_widget(h_box)

        h_box = BoxLayout(size_hint_x=None, width=dp(200))
        add_right_border(h_box, color=(0.4, 0.4, 0.4, 1))
        h_box.add_widget(Label(text="Действия", bold=True, color=LABEL_LIGHT, font_name=FONT_NAME))
        hdr_row.add_widget(h_box)

        add_top_border(hdr_row, color=(0.4, 0.4, 0.4, 1))
        add_bottom_border(hdr_row, color=(0.4, 0.4, 0.4, 1))
        content.add_widget(hdr_row)

        list_scroll = ScrollView(size_hint_y=1, scroll_type=['bars'], effect_cls=NoOverscrollEffect)
        list_grid = GridLayout(cols=1, size_hint_y=None, spacing=0)
        list_grid.bind(minimum_height=list_grid.setter('height'))
        list_scroll.add_widget(list_grid)
        content.add_widget(list_scroll)

        close_btn = Button(text="Закрыть", size_hint_y=None, height=dp(44), font_name=FONT_NAME, color=(1,1,1,1))
        content.add_widget(close_btn)

        popup = Popup(title=f"Временные сотрудники (Отдел: {dept})", content=content, 
                      size_hint=(0.7, 0.8), title_color=LABEL_LIGHT, title_font=FONT_NAME, auto_dismiss=False)

        def open_edit_dialog(emp_data):
            edit_content = BoxLayout(orientation='vertical', spacing=10, padding=15)

            name_in = TextInput(
                text=emp_data['name'], multiline=False, font_size=dp(15), font_name=FONT_NAME,
                foreground_color=(0.05, 0.05, 0.05, 1), background_color=(1, 1, 1, 1),
                padding=[dp(8), dp(10), dp(8), dp(10)], size_hint_y=None, height=dp(40), halign='left'
            )
            name_btn = Button(text="Выбрать...", size_hint=(None, None), size=(dp(100), dp(40)), font_name=FONT_NAME)
            name_btn.bind(on_press=lambda *a: self._show_selection_popup(
                "Выбор сотрудника",
                lambda: sorted(list(set(
                    e['name'] for e in self.app.data.get('employees', [])
                ))),
                lambda val: setattr(name_in, 'text', val)))
            name_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=5)
            name_row.add_widget(name_in)
            name_row.add_widget(name_btn)

            pos_holder_edit = BoxLayout(size_hint_y=None, height=dp(40), padding=(dp(8), 0, 0, 0))
            with pos_holder_edit.canvas.before:
                Color(1, 1, 1, 1)
                _pos_rect_edit = Rectangle(pos=pos_holder_edit.pos, size=pos_holder_edit.size)
            pos_holder_edit.bind(pos=lambda i, v: setattr(_pos_rect_edit, 'pos', v),
                                 size=lambda i, v: setattr(_pos_rect_edit, 'size', v))

            pos_in = Label(
                text=emp_data['position'], font_size=dp(15), font_name=FONT_NAME,
                color=(0.05, 0.05, 0.05, 1), halign='left', valign='middle'
            )
            pos_in.bind(size=lambda i, v: setattr(i, 'text_size', (v[0]-dp(8), v[1])))
            pos_holder_edit.add_widget(pos_in)

            pos_btn = Button(text="Выбрать...", size_hint=(None, None), size=(dp(100), dp(40)), font_name=FONT_NAME)
            pos_btn.bind(on_press=lambda *a: self._show_selection_popup(
                "Выбор должности",
                lambda: list(self.app.data.get('positions', [])),
                lambda val: setattr(pos_in, 'text', val)))
            pos_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=5)
            pos_row.add_widget(pos_holder_edit)
            pos_row.add_widget(pos_btn)

            btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=10)
            save_btn = Button(text="Сохранить", background_color=(0.3, 0.7, 0.3, 1), color=(1,1,1,1), font_name=FONT_NAME)
            cancel_btn = Button(text="Отмена", color=(1,1,1,1), font_name=FONT_NAME)
            btns.add_widget(save_btn)
            btns.add_widget(cancel_btn)

            edit_content.add_widget(Widget(size_hint_y=1))

            lbl = Label(text="Редактирование сотрудника:", color=LABEL_LIGHT, font_name=FONT_NAME, size_hint_y=None, height=dp(24), halign='center')
            lbl.bind(size=lambda i, v: setattr(i, 'text_size', v))
            edit_content.add_widget(lbl)
            
            edit_content.add_widget(name_row)
            edit_content.add_widget(pos_row)
            
            edit_content.add_widget(Widget(size_hint_y=1))
            
            edit_content.add_widget(btns)

            popup_edit = Popup(
                title="Изменить", content=edit_content, 
                size_hint=(None, None), size=(dp(550), dp(320)), 
                title_color=LABEL_LIGHT, title_font=FONT_NAME, auto_dismiss=False
            )

            def do_save_edit(*args):
                new_name = name_in.text.strip()
                new_pos = pos_in.text.strip()
                if new_name and new_pos:
                    emp_data['name'] = new_name
                    emp_data['position'] = new_pos
                    self.app.safe_save(self.app.data)
                    self.load_timesheet()
                    rebuild_list()
                    popup_edit.dismiss()

            save_btn.bind(on_press=do_save_edit)
            cancel_btn.bind(on_press=popup_edit.dismiss)
            
            name_in.bind(on_text_validate=do_save_edit)
            bind_enter_key(popup_edit, do_save_edit)
            
            popup_edit.open()

        def rebuild_list():
            list_grid.clear_widgets()
            key = self._get_key()
            month_dict = self._get_month_dict(key)
            extra = month_dict.get(dept, [])

            if not extra:
                empty_lbl = Label(text="Нет добавленных сотрудников", color=(0.6, 0.6, 0.6, 1), 
                                  font_name=FONT_NAME, size_hint_y=None, height=dp(36))
                list_grid.add_widget(empty_lbl)
                return
                
            for i, emp in enumerate(extra, start=1):
                row = BoxLayout(size_hint_y=None, height=dp(36), spacing=0)
                
                c_box = BoxLayout(size_hint_x=None, width=dp(40))
                add_left_border(c_box, color=(0.4, 0.4, 0.4, 1))
                add_right_border(c_box, color=(0.4, 0.4, 0.4, 1))
                c_box.add_widget(Label(text=str(i), color=LABEL_LIGHT, font_name=FONT_NAME))
                row.add_widget(c_box)

                c_box = BoxLayout(size_hint_x=1, padding=(dp(5), 0, 0, 0))
                add_right_border(c_box, color=(0.4, 0.4, 0.4, 1))
                lbl = Label(text=emp['name'], color=LABEL_LIGHT, font_name=FONT_NAME, halign='left', valign='middle', shorten=True, shorten_from='right')
                lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0]-dp(5), val[1])))
                c_box.add_widget(lbl)
                row.add_widget(c_box)

                c_box = BoxLayout(size_hint_x=1.5, padding=(dp(5), 0, 0, 0))
                add_right_border(c_box, color=(0.4, 0.4, 0.4, 1))
                lbl = Label(text=emp['position'], color=LABEL_LIGHT, font_name=FONT_NAME, halign='left', valign='middle', shorten=True, shorten_from='right')
                lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0]-dp(5), val[1])))
                c_box.add_widget(lbl)
                row.add_widget(c_box)

                c_box = BoxLayout(size_hint_x=None, width=dp(200), spacing=dp(4), padding=(dp(4), dp(4)))
                add_right_border(c_box, color=(0.4, 0.4, 0.4, 1))
                
                edit_btn = Button(text="Изменить", size_hint=(1, 1), 
                                 background_color=(0.35, 0.55, 0.85, 1), color=(1,1,1,1), font_name=FONT_NAME, font_size=dp(14))
                edit_btn.bind(on_press=lambda *a, e=emp: open_edit_dialog(e))
                c_box.add_widget(edit_btn)

                del_btn = Button(text="Удалить", size_hint=(1, 1), 
                                 background_color=(0.8, 0.3, 0.3, 1), color=(1,1,1,1), font_name=FONT_NAME, font_size=dp(14))
                
                def do_del(*a, eid=emp['id']):
                    month_dict[dept] = [e for e in extra if e['id'] != eid]
                    self.app.safe_save(self.app.data)
                    self.load_timesheet()
                    rebuild_list()
                    
                del_btn.bind(on_press=do_del)
                c_box.add_widget(del_btn)
                row.add_widget(c_box)
                
                add_bottom_border(row, color=(0.4, 0.4, 0.4, 1))
                list_grid.add_widget(row)

        def do_add(*args):
            name = name_input.text.strip()
            pos = pos_input.text.strip()
            
            if not name or not pos:
                missing = []
                if not name: missing.append("ФИО")
                if not pos: missing.append("Должность")
                
                err_content = BoxLayout(orientation='vertical', spacing=10, padding=10)
                err_content.add_widget(Label(text="Не выбрано:\n• " + "\n• ".join(missing), color=LABEL_LIGHT, halign='center', valign='middle', font_name=FONT_NAME, font_size=dp(15)))
                err_btn = Button(text="ОК", size_hint_y=None, height=dp(40), font_name=FONT_NAME, background_color=(0.3, 0.7, 0.3, 1), color=(1, 1, 1, 1))
                err_content.add_widget(err_btn)
                err_popup = Popup(title="Внимание", content=err_content, size_hint=(0.45, 0.3), title_color=LABEL_LIGHT, title_font=FONT_NAME, auto_dismiss=False)
                err_btn.bind(on_press=err_popup.dismiss)
                err_popup.open()
                return
            
            key = self._get_key()
            month_dict = self._get_month_dict(key)
            extra = month_dict.setdefault(dept, [])
            
            for e in extra:
                if e['name'].strip().lower() == name.lower():
                    err_content = BoxLayout(orientation='vertical', spacing=10, padding=10)
                    err_content.add_widget(Label(text=f"Сотрудник «{name}»\nуже добавлен в этот список!", color=LABEL_LIGHT, halign='center', valign='middle', font_name=FONT_NAME, font_size=dp(15)))
                    err_btn = Button(text="ОК", size_hint_y=None, height=dp(40), font_name=FONT_NAME, background_color=(0.3, 0.7, 0.3, 1), color=(1, 1, 1, 1))
                    err_content.add_widget(err_btn)
                    err_popup = Popup(title="Дубликат", content=err_content, size_hint=(0.45, 0.3), title_color=LABEL_LIGHT, title_font=FONT_NAME, auto_dismiss=False)
                    err_btn.bind(on_press=err_popup.dismiss)
                    err_popup.open()
                    return

            new_id = f"extra_{key}_{int(datetime.now().timestamp() * 1000)}"
            extra.append({'id': new_id, 'name': name, 'position': pos, 'is_contract': False})
            self.app.safe_save(self.app.data)
            self.load_timesheet()
            rebuild_list()
            
            name_input.text = ""
            pos_input.text = ""

        add_btn.bind(on_press=do_add)
        close_btn.bind(on_press=popup.dismiss)
        
        name_input.bind(on_text_validate=do_add)
        bind_enter_key(popup, do_add)

        self.active_extra_popup = popup
        self.active_extra_rebuild = rebuild_list

        def on_extra_dismiss(*args):
            self.active_extra_popup = None
            self.active_extra_rebuild = None

        popup.bind(on_dismiss=on_extra_dismiss)

        popup.open()
        rebuild_list()