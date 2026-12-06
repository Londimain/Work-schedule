# tab_timesheet.py
# -*- coding: utf-8 -*-
# Основной каркас, который связывает все три файла
"""Вкладка «Табель»."""
import config  # noqa: F401

import math
from calendar import monthrange
from datetime import datetime, date

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from ui_widgets import HoverButton as Button, DayCell, ResultCell, CenteredField, HoverSpinner
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.widget import Widget
from kivy.uix.textinput import TextInput
from kivy.uix.checkbox import CheckBox
from kivy.graphics import Color, Rectangle
from kivy.uix.stencilview import StencilView
from kivy.uix.anchorlayout import AnchorLayout

from config import (FONT_NAME, LABEL_LIGHT, MONTHS, YEARS,
                    SPINNER_BG, SPINNER_FG, RIGHT_COLUMNS,
                    RIGHT_COLUMN_GROUPS,
                    HEADER_BG, HEADER_FG)
from data_utils import (save_data, classify_day, analyze_row,
                        apply_overtime, fmt_hours, calc_norm_hours,
                        calc_auto_norm_adjustment,
                        set_local_results_hidden, get_local_results_hidden)
from data_storage import (get_visible_right_columns,
                          get_local_visible_columns,
                          set_local_visible_columns,
                          save_cells)
from ui_helpers import (add_bottom_border, add_top_border,
                        add_left_border, add_right_border,
                        vsep, sync_vertical, measure_text_width,
                        measure_text_height, HorizontalScrollView, SmartScrollView,
                        NoOverscrollEffect, bind_enter_key)
from ui_widgets import (VerticalLabel, DayCell, ResultCell, DayHeader,
                        NavTextInput, CenteredSpinner, LightSpinnerOption)

# Подключаем наши новые файлы
from timesheet_nav import TimesheetNavMixin
from timesheet_popups import TimesheetPopupsMixin
from timesheet_ui import TimesheetUIMixin

def _stretch_grid(grid, sv):
    """Grid должен быть не меньше ScrollView по высоте,
    иначе Kivy прижимает содержимое к низу окна просмотра."""
    def _sync(*_):
        try:
            h = max(grid.minimum_height, sv.height)
            h = math.ceil(h)
            if abs(grid.height - h) > 0.5:
                grid.height = h
        except Exception:
            pass
    sv.bind(height=_sync)
    Clock.schedule_once(_sync, 0)
    Clock.schedule_once(_sync, 0.1)


class TimesheetTab(TimesheetNavMixin, TimesheetPopupsMixin, TimesheetUIMixin, BoxLayout):
    def __init__(self, app, **kwargs):
        super().__init__(orientation='vertical', **kwargs)
        self.app = app
        
        with self.canvas.before:
            Color(*config.TABLE_BG)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda i, v: setattr(self._bg, 'pos', v),
                  size=lambda i, v: setattr(self._bg, 'size', v))

        self.day_inputs = {}
        self.total_labels = {}
        self._last_key = None
        self._loading = False
        self._save_event = None
        self._auto_fit_ev = None
        self._auto_fit_right_ev = None
        self._day_types = []
        self._emp_night = {}
        self._emp_overtime = {}
        self._emp_no_weekends = {} 
        self._emp_auto_norm = {}
        self._emp_holiday = {}
        self._suppress_result_cb = False
        self._employees_order = []
        self._days_sv = None
        self._right_sv = None
        self._days_in_month = 0
        self._sel_anchor = None
        self._sel_current = None
        self._dirty_cells = set()
        self._is_syncing = False
        
        self.active_extra_popup = None
        self.active_extra_rebuild = None

        self._results_hidden = get_local_results_hidden()
        self.right_sv = None
        self.right_top = None
        self.right_header = None
        self.RIGHT_W = 0
        self._right_cols = list(RIGHT_COLUMNS)
        self.LEFT_W = 0
        self._all_day_headers = []
        self._all_day_rows = []
        self._days_grid = None
        self._dh = None
        self._update_days_header_func = None
        
        self._current_body = None
        self._current_header_top = None
        self._current_header_bottom = None
        self._current_content_h = 0

        self._shift_held = False
        self._min_right_widths = []
        self._built_names = {}
        self._built_positions = {}
        
        from kivy.core.window import Window
        Window.bind(on_keyboard=self._on_window_keyboard,
                    on_key_down=self._on_win_key_down,
                    on_key_up=self._on_win_key_up)

        self.bind(height=self._on_window_resize)
        self._build()

    def _build(self):
        self.top_bar = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(46), spacing=5, padding=(5, 2, 5, 2))
        
        left_box = BoxLayout(size_hint_x=0.35, spacing=5)
        left_box.add_widget(Label(text="Месяц:", size_hint_x=None, width=dp(60), color=LABEL_LIGHT, font_name=FONT_NAME, font_size=dp(14)))
        
        self.month_spinner = HoverSpinner(
            text=MONTHS[datetime.now().month - 1],
            values=MONTHS,
            size_hint_x=1, font_name=FONT_NAME, 
            background_color=SPINNER_BG, color=SPINNER_FG, 
            option_cls=LightSpinnerOption)
        left_box.add_widget(self.month_spinner)
        
        left_box.add_widget(Label(text="Год:", size_hint_x=None, width=dp(40), color=LABEL_LIGHT, font_name=FONT_NAME, font_size=dp(14)))
        
        self.year_spinner = HoverSpinner(
            text=str(datetime.now().year),
            values=[str(y) for y in YEARS],
            size_hint_x=1, font_name=FONT_NAME, 
            background_color=SPINNER_BG, color=SPINNER_FG, 
            option_cls=LightSpinnerOption)
        left_box.add_widget(self.year_spinner)
        
        self.top_bar.add_widget(left_box)

        right_box = BoxLayout(size_hint_x=0.65, spacing=4)
        
        def make_btn(text, hint_x, bg):
            b = Button(
                text=text, 
                size_hint_x=hint_x, 
                font_name=FONT_NAME, 
                font_size=dp(13), 
                bold=True, 
                background_color=bg, 
                color=(1, 1, 1, 1),
                shorten=True, 
                shorten_from='right',
                halign='center',
                valign='middle'
            )
            b.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0] - dp(8), val[1])))
            return b

        reset_btn = make_btn("Сбросить правки", 1.8, (0.5, 0.4, 0.75, 1))
        reset_btn.bind(on_press=lambda *a: self.reset_overrides())
        right_box.add_widget(reset_btn)

        self.toggle_btn = make_btn("Показать итоги" if self._results_hidden else "Скрыть итоги", 1.4, 
                                   (0.3, 0.7, 0.3, 1) if self._results_hidden else (0.4, 0.6, 0.8, 1))
        self.toggle_btn.bind(on_press=self.toggle_results)
        right_box.add_widget(self.toggle_btn)

        cols_btn = make_btn("Настроить итоги", 1.8, (0.55, 0.40, 0.75, 1))
        cols_btn.bind(on_press=self.show_columns_popup)
        right_box.add_widget(cols_btn)

        temp_btn = make_btn("Временные сотрудники", 2.2, (0.3, 0.6, 0.4, 1))
        temp_btn.bind(on_press=self.show_manage_extra_popup)
        right_box.add_widget(temp_btn)

        clear_btn = make_btn("Очистить", 1.2, (0.9, 0.55, 0.2, 1))
        clear_btn.bind(on_press=lambda *a: self.confirm_clear())
        right_box.add_widget(clear_btn)

        self.top_bar.add_widget(right_box)
        self.add_widget(self.top_bar)

        self.main_container = BoxLayout(orientation='vertical', spacing=0, size_hint_y=None, 
                                        padding=(dp(10), 0, dp(10), 0)) 
        self.add_widget(self.main_container)

        self.add_widget(Widget(size_hint_y=1))

        HINT_BG   = config.TOPBAR_BG
        HINT_FG   = (0.88, 0.90, 0.94, 1)
        HINT_CODE = (1.00, 0.85, 0.35, 1)
        HINT_DASH = (0.40, 0.42, 0.48, 1)

        hint_items = [
            ('В',    '  выходной'),
            ('О',    '  труд. отпуск'),
            ('Б',    '  больничный'),
            ('А',    '  за свой счёт'),
            ('РО',   '  отпуск по родам'),
            ('К',    '  командировка'),
            ('МК',   '  мед. комиссия'),
            ('СР',   '  оплата по среднему'),
            ('Р',    '  ремонт'),
            ('ТО',   '  тех. обслуживание'),
            ('КД',   '  кол. договор'),
            ('Н',    '  прочие неявки'),
            ('ДМ',   '  день матери'),
            ('П',    '  прогул'),
            ('Т',    '  текущий простой'),
            ('Ц',    '  целосменный простой'),
            ('У',    '  опоздание'),
            ('8д',   '  часы без ночных (8 тоже)'),
            ('8//N', '  часы // смена (и /)'),
            ('Tab',  '  стрелки — по ячейкам'),
            ('ПКМ',  '  пометить как смену 2'),
        ]

        self.hint_wrap = BoxLayout(orientation='vertical',
                              size_hint_y=None,
                              height=dp(96),
                              padding=(dp(6), dp(4), dp(6), dp(4)))
        with self.hint_wrap.canvas.before:
            Color(*HINT_BG)
            _hw = Rectangle(pos=self.hint_wrap.pos, size=self.hint_wrap.size)
        self.hint_wrap.bind(pos=lambda i, v, r=_hw: setattr(r, 'pos', v),
                       size=lambda i, v, r=_hw: setattr(r, 'size', v))

        hint_grid = GridLayout(cols=7, size_hint_y=None, height=dp(88),
                               spacing=dp(2))
        for code, desc in hint_items:
            cell = BoxLayout(orientation='horizontal', spacing=dp(4),
                             padding=(dp(6), 0, dp(4), 0))

            code_lbl = Label(
                text=code, bold=True, color=HINT_CODE,
                font_name=FONT_NAME, font_size=dp(13),
                size_hint_x=None, width=dp(42),
                halign='center', valign='middle',
            )
            code_lbl.bind(size=lambda i, v: setattr(i, 'text_size', v))
            cell.add_widget(code_lbl)

            dash_lbl = Label(
                text='—', color=HINT_DASH,
                font_name=FONT_NAME, font_size=dp(12),
                size_hint_x=None, width=dp(10),
                halign='center', valign='middle',
            )
            cell.add_widget(dash_lbl)

            desc_lbl = Label(
                text=desc, color=HINT_FG,
                font_name=FONT_NAME, font_size=dp(12),
                halign='left', valign='middle',
                shorten=True, shorten_from='right',
            )
            desc_lbl.bind(size=lambda i, v: setattr(i, 'text_size', v))
            cell.add_widget(desc_lbl)

            hint_grid.add_widget(cell)

        self.hint_wrap.add_widget(hint_grid)
        add_top_border(self.hint_wrap, color=(0, 0, 0, 1), thickness=1)
        self.add_widget(self.hint_wrap)

        self.month_spinner.bind(text=self._on_period_change)
        self.year_spinner.bind(text=self._on_period_change)

        self.bind(width=lambda *a: Clock.schedule_once(
            lambda dt: self._apply_results_visibility(), 0))

        Clock.schedule_once(lambda dt: self.load_timesheet(), 0.1)

    def show_columns_popup(self, *args):
        current_visible = get_local_visible_columns()
        if current_visible is None:
            current_visible = [c[1] for c in RIGHT_COLUMNS]
        current_set = set(current_visible)
        
        content = BoxLayout(orientation='vertical', spacing=8, padding=10)
        
        title = Label(
            text="Отметьте колонки, которые нужно показывать:",
            color=LABEL_LIGHT, font_name=FONT_NAME,
            size_hint_y=None, height=dp(28))
        content.add_widget(title)
        
        scroll = ScrollView(scroll_type=['bars'], effect_cls=NoOverscrollEffect)
        grid = GridLayout(cols=1, size_hint_y=None, spacing=2)
        grid.bind(minimum_height=grid.setter('height'))
        
        checkboxes = {}
        
        for label, key_, _w in RIGHT_COLUMNS:
            row = BoxLayout(size_hint_y=None, height=dp(32), spacing=5)
            cb = CheckBox(active=(key_ in current_set), size_hint_x=None, width=dp(30))
            lbl = Label(
                text=label, color=LABEL_LIGHT, font_name=FONT_NAME,
                font_size=dp(14), halign='left', valign='middle')
            lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
            row.add_widget(cb)
            row.add_widget(lbl)
            checkboxes[key_] = cb
            grid.add_widget(row)
        
        scroll.add_widget(grid)
        content.add_widget(scroll)
        
        btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=10)
        
        def save_and_close(*a):
            selected = [k for k, cb in checkboxes.items() if cb.active]
            if not selected:
                err = BoxLayout(orientation='vertical', spacing=10, padding=10)
                err.add_widget(Label(
                    text="Нельзя скрыть все колонки.\nОставьте хотя бы одну.",
                    color=LABEL_LIGHT, halign='center', valign='middle',
                    font_name=FONT_NAME, font_size=dp(14)))
                ok_btn = Button(
                    text="ОК", size_hint_y=None, height=dp(40),
                    font_name=FONT_NAME,
                    background_color=(0.3, 0.7, 0.3, 1), color=(1, 1, 1, 1))
                err.add_widget(ok_btn)
                p_err = Popup(
                    title="Ошибка", content=err, size_hint=(0.45, 0.3),
                    title_color=LABEL_LIGHT, title_font=FONT_NAME,
                    auto_dismiss=False)
                ok_btn.bind(on_press=p_err.dismiss)
                p_err.open()
                return
            
            ordered = [c[1] for c in RIGHT_COLUMNS if c[1] in selected]
            set_local_visible_columns(ordered)
            popup.dismiss()
            self.load_timesheet()
        
        def select_all(*a):
            for cb in checkboxes.values():
                cb.active = True
        
        def deselect_all(*a):
            for cb in checkboxes.values():
                cb.active = False
        
        all_btn = Button(
            text="Все", background_color=(0.35, 0.55, 0.85, 1),
            color=(1, 1, 1, 1), font_name=FONT_NAME)
        none_btn = Button(
            text="Ничего", background_color=(0.5, 0.4, 0.75, 1),
            color=(1, 1, 1, 1), font_name=FONT_NAME)
        save_btn = Button(
            text="Сохранить", background_color=(0.3, 0.7, 0.3, 1),
            color=(1, 1, 1, 1), font_name=FONT_NAME)
        cancel_btn = Button(
            text="Отмена", color=(1, 1, 1, 1), font_name=FONT_NAME)
        
        all_btn.bind(on_press=select_all)
        none_btn.bind(on_press=deselect_all)
        save_btn.bind(on_press=save_and_close)
        cancel_btn.bind(on_press=lambda *a: popup.dismiss())
        
        btns.add_widget(all_btn)
        btns.add_widget(none_btn)
        btns.add_widget(save_btn)
        btns.add_widget(cancel_btn)
        content.add_widget(btns)
        
        popup = Popup(
            title="Настроить итоги", content=content, size_hint=(0.6, 0.8),
            title_color=LABEL_LIGHT, title_font=FONT_NAME, auto_dismiss=False)
        popup.open()
        
    def _get_active_dept(self):
        for emp in self.app.data.get('employees', []):
            if emp.get('show_in_timesheet', False):
                return emp.get('department', '')
        return ''

    def _get_month_dict(self, key):
        extra_all = self.app.data.setdefault('extra_employees', {})
        if not isinstance(extra_all, dict):
            extra_all = {}
            self.app.data['extra_employees'] = extra_all
            
        month_dict = extra_all.get(key)
        if not isinstance(month_dict, dict):
            if isinstance(month_dict, list):
                month_dict = {'': month_dict}
            else:
                month_dict = {}
            extra_all[key] = month_dict
        return month_dict

    def _get_key(self):
        m = MONTHS.index(self.month_spinner.text) + 1
        y = int(self.year_spinner.text)
        return f"{y}-{m:02d}"

    def _get_norm_hours(self):
        y = int(self.year_spinner.text)
        m = MONTHS.index(self.month_spinner.text) + 1
        norm, _, _ = calc_norm_hours(y, m)
        return norm

    def _on_period_change(self, *args):
        if self._loading:
            return
        if self._last_key:
            self._save_for_key(self._last_key)
        
        if getattr(self, '_period_change_ev', None):
            self._period_change_ev.cancel()
        self._period_change_ev = Clock.schedule_once(lambda dt: self.load_timesheet(), 0.2)

    def _flush_pending_save(self):
        if not self._dirty_cells:
            return
        key = self._last_key
        if not key:
            self._dirty_cells.clear()
            return

        cells_values = {}
        for emp_id, day_str in self._dirty_cells:
            try:
                day_int = int(day_str)
            except ValueError:
                continue
            cells = self.day_inputs.get(emp_id, [])
            if 1 <= day_int <= len(cells):
                cells_values[(emp_id, day_str)] = cells[day_int - 1].input.text.strip()

        if cells_values:
            try:
                save_cells(self.app.data, key, cells_values)
                self._dirty_cells.clear()
            except ConnectionError:
                self.app._show_save_error("Отсутствует связь с сетевой базой данных. Изменения не сохранены!")
            except Exception as e:
                print("Ошибка сохранения ячеек:", e)

    def _apply_external_data(self, new_data):
        self._is_syncing = True
        try:
            key = self._get_key()
            ts = new_data.get('timesheets', {}).get(key, {})

            hl_all = new_data.get('day_highlights', {}) or {}
            month_hl = hl_all.get(key, {}) or {}

            night_flags = new_data.get('night_flags', {})
            overtime_flags = new_data.get('overtime_flags', {})
            no_weekends_flags = new_data.get('no_weekends_flags', {})
            auto_norm_flags = new_data.get('auto_norm_flags', {})
            
            employees = self._employees_for_ts()
            for emp in employees:
                emp_id = emp['id']
                pos_name = emp.get('position', '')
                self._emp_night[emp_id] = bool(night_flags.get(pos_name, False))
                self._emp_overtime[emp_id] = bool(overtime_flags.get(pos_name, False))
                self._emp_no_weekends[emp_id] = bool(no_weekends_flags.get(pos_name, False))
                self._emp_auto_norm[emp_id] = bool(auto_norm_flags.get(pos_name, False))

            for emp_id, cells in self.day_inputs.items():
                day_values = ts.get(emp_id, {})
                emp_hl = set(month_hl.get(emp_id, []))
                for d_idx, cell in enumerate(cells, start=1):
                    if cell.input.focused and (emp_id, str(d_idx)) in self._dirty_cells:
                        pass
                    else:
                        new_val = str(day_values.get(str(d_idx), ''))
                        if cell.input.text != new_val:
                            cell.input.text = new_val
                    is_hl = d_idx in emp_hl
                    if getattr(cell, '_is_shift_highlighted', False) != is_hl:
                        try:
                            cell.set_highlighted_shift(is_hl)
                        except Exception:
                            pass

            for emp_id in list(self.day_inputs.keys()):
                self._recalc_totals(emp_id)
        finally:
            self._is_syncing = False

        cells_values = {}
        for emp_id, day_str in self._dirty_cells:
            try:
                day_int = int(day_str)
            except ValueError:
                continue
            cells = self.day_inputs.get(emp_id, [])
            if 1 <= day_int <= len(cells):
                cells_values[(emp_id, day_str)] = cells[day_int - 1].input.text.strip()

        if cells_values:
            save_cells(self.app.data, key, cells_values)

        self._dirty_cells.clear()

        if getattr(self, '_auto_fit_right_ev', None):
            self._auto_fit_right_ev.cancel()
        self._auto_fit_right_ev = Clock.schedule_once(
            lambda dt: self._auto_fit_right_columns(), 0.3)

    def _save_for_key(self, key=None):
        self._flush_pending_save()

    def _save_all(self, dt=0):
        self._flush_pending_save()

    def _schedule_save(self, *a):
        if self._save_event:
            self._save_event.cancel()
        self._save_event = Clock.schedule_once(self._save_all, 0.6)

    def _on_day_change(self, emp_id, day=None):
        if getattr(self, '_is_syncing', False):
            return
        if day is not None:
            self._dirty_cells.add((emp_id, str(day)))
            
        overrides = self._get_overrides()
        emp_over = overrides.get(emp_id, {})
        if 'сверхурочные' in emp_over:
            emp_over.pop('сверхурочные')
            labels = self.total_labels.get(emp_id, {})
            cell = labels.get('сверхурочные')
            if cell:
                cell.set_modified(False)
        
        self._recalc_totals(emp_id)
        self._schedule_save()

        if getattr(self, '_auto_fit_ev', None):
            self._auto_fit_ev.cancel()
        self._auto_fit_ev = Clock.schedule_once(lambda dt: self._auto_fit_day_columns(), 0.5)

    def update_open_popups(self):
        if getattr(self, 'active_extra_popup', None) and getattr(self, 'active_extra_rebuild', None):
            Clock.schedule_once(lambda dt: self.active_extra_rebuild(), 0)
            
    def _employees_for_ts(self):
        key = self._get_key()
        dept = self._get_active_dept()
        
        emps = [emp for emp in self.app.data['employees'] if emp.get('show_in_timesheet', False)]
        
        month_dict = self._get_month_dict(key)
        extra = month_dict.get(dept, [])
        for e in extra:
            e['is_extra'] = True
        return emps + extra

    def refresh_if_needed(self):
        if getattr(self, '_last_key', None) is None:
            self.load_timesheet()
            return

        if self._last_key != self._get_key():
            self.load_timesheet()
            return

        employees = self._employees_for_ts()
        current_ids = [emp['id'] for emp in employees]
        
        if current_ids != self._employees_order:
            self.load_timesheet()
            return
            
        changed = False
        for emp in employees:
            if self._built_names.get(emp['id']) != emp.get('name', ''):
                changed = True
                break
            if self._built_positions.get(emp['id']) != emp.get('position', ''):
                changed = True
                break
                
        if changed:
            self._update_texts_only(employees)
        else:
            self._apply_external_data(self.app.data)

    def _update_texts_only(self, employees):
        try:
            left_sv = None
            if getattr(self, '_current_body', None):
                for child in self._current_body.children:
                    if isinstance(child, SmartScrollView) and child.width == self.LEFT_W:
                        left_sv = child
                        break
            
            if left_sv and left_sv.children:
                left_grid = left_sv.children[0]
                for i, emp in enumerate(employees):
                    if i < len(left_grid.children):
                        r = left_grid.children[-(i+1)]
                        pos_lbl = r.children[0]
                        name_lbl = r.children[1]
                        
                        name_lbl.text = emp.get('name', '')
                        pos_lbl.text = emp.get('position', '')
                        
                        self._built_names[emp['id']] = emp.get('name', '')
                        self._built_positions[emp['id']] = emp.get('position', '')
            
            self._apply_external_data(self.app.data)
        except Exception as e:
            print("Ошибка при обновлении текста:", e)
            self.load_timesheet()
            
    def confirm_clear(self):
        content = BoxLayout(orientation='vertical', spacing=10, padding=10)
        content.add_widget(Label(
            text=f"Очистить все данные за\n{self.month_spinner.text} "
                 f"{self.year_spinner.text}?",
            color=LABEL_LIGHT, halign='center',
            font_name=FONT_NAME, font_size=dp(15),
            outline_color=(0, 0, 0, 1), outline_width=1))
        btns = BoxLayout(size_hint_y=None, height=dp(40), spacing=10)
        yes = Button(text="Да, очистить", background_color=(0.9, 0.35, 0.35, 1),
                     color=(1, 1, 1, 1),
                     font_name=FONT_NAME, font_size=dp(16), bold=True)
        no = Button(text="Отмена", color=(1, 1, 1, 1),
                    font_name=FONT_NAME, font_size=dp(16), bold=True)
        btns.add_widget(yes)
        btns.add_widget(no)
        content.add_widget(btns)
        popup = Popup(title="Подтверждение", content=content,
                      size_hint=(0.5, 0.35), title_color=LABEL_LIGHT,
                      title_font=FONT_NAME, auto_dismiss=False)

        def do_clear(*a):
            key = self._get_key()
            self.app.data['timesheets'][key] = {}
            self.app.safe_save(self.app.data)
            popup.dismiss()
            self.load_timesheet()

        yes.bind(on_press=do_clear)
        no.bind(on_press=popup.dismiss)
        bind_enter_key(popup, do_clear)
        popup.open()

    def _get_overrides(self):
        key = self._get_key()
        return (self.app.data.setdefault('result_overrides', {})
                .setdefault(key, {}))

    def _on_result_change(self, emp_id, col_key, value):
        if self._suppress_result_cb:
            return
        cell = self.total_labels.get(emp_id, {}).get(col_key)
        if cell is None or not cell.input.focused:
            return
        emp_over = self._get_overrides().setdefault(emp_id, {})
        v = value.strip()
        if v == '':
            emp_over.pop(col_key, None)
            cell.set_modified(False)  # <--- Возвращаем обычный цвет сразу
            self._recalc_totals(emp_id)
        else:
            if len(v) > 1 and v[0] == '0' and v[1].isdigit():
                v_norm = v.lstrip('0') or '0'
                if v_norm != v:
                    self._suppress_result_cb = True
                    try:
                        cell.input.text = v_norm
                        try:
                            cell.input.cursor = (len(v_norm), 0)
                        except Exception:
                            pass
                    finally:
                        self._suppress_result_cb = False
                    v = v_norm
            emp_over[col_key] = v
            cell.set_modified(True)   # <--- Красим текст в цвет правки сразу
        self._schedule_save()
        
        if getattr(self, '_auto_fit_right_ev', None):
            self._auto_fit_right_ev.cancel()
        self._auto_fit_right_ev = Clock.schedule_once(lambda dt: self._auto_fit_right_columns(), 0.5)

    def _on_result_focus(self, emp_id, col_key, focused):
        cell = self.total_labels.get(emp_id, {}).get(col_key)
        if cell is None:
            return
        if not focused:
            if cell.input.text.strip() == '':
                self._recalc_totals(emp_id)

    def apply_overrides(self):
        key = self._get_key()
        overrides = self.app.data.setdefault('result_overrides', {}).setdefault(key, {})
        for emp_id, labels in self.total_labels.items():
            emp_over = overrides.setdefault(emp_id, {})
            for col_key, cell in labels.items():
                if not cell.input.focused:
                    continue
                txt = cell.input.text.strip()
                if txt == '':
                    emp_over.pop(col_key, None)
                else:
                    emp_over[col_key] = txt
        self.app.safe_save(self.app.data)
        for emp_id in list(self.total_labels.keys()):
            self._recalc_totals(emp_id)

    def reset_overrides(self):
        content = BoxLayout(orientation='vertical', spacing=10, padding=10)
        content.add_widget(Label(
            text=(f"Сбросить все ручные правки итогов за\n"
                  f"{self.month_spinner.text} {self.year_spinner.text}?"),
            color=LABEL_LIGHT, halign='center',
            font_name=FONT_NAME, font_size=dp(15),
            outline_color=(0, 0, 0, 1), outline_width=1))
        btns = BoxLayout(size_hint_y=None, height=dp(40), spacing=10)
        yes = Button(text="Да, сбросить",
                     background_color=(0.6, 0.4, 0.8, 1), color=(1, 1, 1, 1),
                     font_name=FONT_NAME, font_size=dp(16), bold=True)
        no = Button(text="Отмена", color=(1, 1, 1, 1),
                    font_name=FONT_NAME, font_size=dp(16), bold=True)
        btns.add_widget(yes)
        btns.add_widget(no)
        content.add_widget(btns)
        popup = Popup(title="Сброс правок", content=content,
                      size_hint=(0.5, 0.35), title_color=LABEL_LIGHT,
                      title_font=FONT_NAME, auto_dismiss=False)

        def do_reset(*a):
            key = self._get_key()
            self.app.data.setdefault('result_overrides', {})[key] = {}
            self.app.safe_save(self.app.data)
            popup.dismiss()
            self.load_timesheet()

        yes.bind(on_press=do_reset)
        no.bind(on_press=popup.dismiss)
        bind_enter_key(popup, do_reset)
        popup.open()

    def load_timesheet(self):
        if getattr(self, '_loading', False):
            return
        self._loading = True
        try:
            self._right_cols = get_visible_right_columns()
            if not self._right_cols:
                self._right_cols = list(RIGHT_COLUMNS)
                
            self._min_right_widths = [0] * len(self._right_cols)
            new_widgets = []

            self.day_inputs.clear()
            self.total_labels.clear()
            self._all_day_headers = []
            self._all_day_rows = []

            key = self._get_key()
            y = int(self.year_spinner.text)
            m = MONTHS.index(self.month_spinner.text) + 1
            days_in_month = monthrange(y, m)[1]
            self._days_in_month = days_in_month
            ts = self.app.data['timesheets'].setdefault(key, {})

            day_types = [classify_day(y, m, d) for d in range(1, days_in_month + 1)]
            self._day_types = day_types

            night_flags = self.app.data.get('night_flags', {})
            overtime_flags = self.app.data.get('overtime_flags', {})
            no_weekends_flags = self.app.data.get('no_weekends_flags', {})
            auto_norm_flags = self.app.data.get('auto_norm_flags', {})
            self._emp_night = {}
            self._emp_overtime = {}
            self._emp_auto_norm = {}
            employees = self._employees_for_ts()
            self._employees_order = [emp['id'] for emp in employees]
            for emp in employees:
                pos_name = emp.get('position', '')
                self._emp_night[emp['id']] = bool(night_flags.get(pos_name, False))
                self._emp_overtime[emp['id']] = bool(overtime_flags.get(pos_name, False))
                self._emp_no_weekends[emp['id']] = bool(no_weekends_flags.get(pos_name, False))
                self._emp_auto_norm[emp['id']] = bool(auto_norm_flags.get(pos_name, False))

            W_NUM = dp(40)
            W_DAY = dp(36)
            ROW_H = dp(28)
            HEAD_TOP_H = dp(24)
            HEAD_BOT_H = dp(120)

            max_name_w = dp(100)
            max_pos_w  = dp(90)
            for emp in employees:
                nm_w = measure_text_width(emp.get('name', ''), font_size=14)
                ps_w = measure_text_width(emp.get('position', ''), font_size=14)
                if nm_w + dp(6) > max_name_w: 
                    max_name_w = nm_w + dp(6)
                if ps_w + dp(6) > max_pos_w:
                    max_pos_w = ps_w + dp(6)
            max_name_w = min(max_name_w, dp(500))
            max_pos_w  = min(max_pos_w,  dp(140)) 

            W_NAME = max_name_w
            W_POS  = max_pos_w

            row_heights = []
            for emp in employees:
                h_name = measure_text_height(emp.get('name', ''), W_NAME - dp(6))
                h_pos = measure_text_height(emp.get('position', ''), W_POS - dp(6))
                rh = max(ROW_H, h_name + dp(4), h_pos + dp(4)) 
                row_heights.append(rh)

            LEFT_W  = W_NUM + W_NAME + W_POS

            right_widths = [max(dp(36), col[2]) for col in self._right_cols]

            for i, (label, key_, w) in enumerate(self._right_cols):
                vert_h = measure_text_height(label, 1000, font_size=9)
                req_w = vert_h + dp(16)
                if req_w > right_widths[i]:
                    right_widths[i] = req_w

            norm_hours_val = self._get_norm_hours()
            overrides_all = self.app.data.get('result_overrides', {}).get(key, {})

            for emp in employees:
                emp_id = emp['id']
                day_data = ts.get(emp_id, {})
                values = [day_data.get(str(d), '') for d in range(1, days_in_month + 1)]
                pos_name = emp.get('position', '')
                night_on = bool(night_flags.get(pos_name, False))
                overtime_on = bool(overtime_flags.get(pos_name, False))
                no_weekends_on = bool(no_weekends_flags.get(pos_name, False))
                auto_norm_on = bool(auto_norm_flags.get(pos_name, False))

                res = analyze_row(values, day_types, night_on, no_weekends_on)
                if overtime_on:
                    _delta_norm = 0.0
                    _extra_work = 0.0
                    if auto_norm_on:
                        _delta_norm, _extra_work, _, _ = calc_auto_norm_adjustment(y, m, values)
                    emp_norm = norm_hours_val + _delta_norm
                    apply_overtime(res, emp_norm, extra_work=_extra_work)
                else:
                    res['сверхурочные'] = 0.0

                emp_over = overrides_all.get(emp_id, {})
                for i, (_, key_, _) in enumerate(self._right_cols):
                    val = emp_over.get(key_, res.get(key_, 0))
                    if key_ in ('часы', 'сверхурочные', 'ночные', 'праздничные', 'выходные_часы'):
                        val_str = fmt_hours(val)
                    else:
                        val_str = str(val)
                    if val_str and val_str != '0':
                        req_w = measure_text_width(val_str, font_size=14) + dp(8)
                        if req_w > right_widths[i]:
                            right_widths[i] = req_w

            col_index_map = {col[1]: i for i, col in enumerate(self._right_cols)}
            for gname, gkeys in RIGHT_COLUMN_GROUPS:
                gvis = [k for k in gkeys if k in col_index_map]
                if not gvis:
                    continue
                gw = sum(right_widths[col_index_map[k]] for k in gvis)
                min_gw = measure_text_width(gname, font_size=11) + dp(24)
                if gw < min_gw:
                    diff = min_gw - gw
                    per_col = diff / len(gvis)
                    for k in gvis:
                        right_widths[col_index_map[k]] += per_col

            RIGHT_W = sum(right_widths)

            results_hidden = getattr(self, '_results_hidden', False)
            right_w_for_days = 0 if results_hidden else RIGHT_W

            if self.width > 0:
                avail_w_est = max(0, self.width - dp(20) - LEFT_W - right_w_for_days)
                base_w = max(dp(36), avail_w_est / days_in_month) if avail_w_est > 0 else dp(36)
            else:
                base_w = dp(36)

            day_widths = [base_w] * days_in_month
            for emp in employees:
                emp_id = emp['id']
                day_data = ts.get(emp_id, {})
                for d in range(1, days_in_month + 1):
                    val = str(day_data.get(str(d), '')).strip()
                    if val:
                        req_w = measure_text_width(val, font_size=14) + dp(6)
                        if req_w > day_widths[d - 1]:
                            day_widths[d - 1] = req_w

            DAYS_W = sum(day_widths)

            self.LEFT_W = LEFT_W
            self.RIGHT_W = RIGHT_W

            BORDER_BLACK = (0, 0, 0, 1)
            LINE_T = 1

            header_strip = BoxLayout(orientation='horizontal',
                                     size_hint_y=None, height=HEAD_TOP_H,
                                     spacing=0)

            def _spacer_bg(w):
                b = BoxLayout(size_hint=(None, 1), width=w, spacing=0)
                with b.canvas.before:
                    Color(*HEADER_BG)
                    _r = Rectangle(pos=b.pos, size=b.size)
                b.bind(pos=lambda i, v, r=_r: setattr(r, 'pos', v),
                       size=lambda i, v, r=_r: setattr(r, 'size', v))
                return b

            s_num = _spacer_bg(W_NUM)
            add_left_border(s_num, color=BORDER_BLACK, thickness=LINE_T)
            add_right_border(s_num, color=BORDER_BLACK, thickness=LINE_T)
            header_strip.add_widget(s_num)

            s_name = _spacer_bg(W_NAME)
            add_right_border(s_name, color=BORDER_BLACK, thickness=LINE_T)
            header_strip.add_widget(s_name)

            s_pos = _spacer_bg(W_POS)
            add_right_border(s_pos, color=BORDER_BLACK, thickness=LINE_T)
            header_strip.add_widget(s_pos)

            c_holder = BoxLayout(size_hint=(1, 1))
            with c_holder.canvas.before:
                Color(*HEADER_BG)
                _ch = Rectangle(pos=c_holder.pos, size=c_holder.size)
            c_holder.bind(pos=lambda i, v, r=_ch: setattr(r, 'pos', v),
                          size=lambda i, v, r=_ch: setattr(r, 'size', v))
            c_lbl = Label(text="Числа месяца", bold=True, color=HEADER_FG,
                          font_size=dp(11), halign='center', valign='middle',
                          font_name=FONT_NAME)
            c_lbl.bind(size=lambda i, v: setattr(i, 'text_size', v))
            c_holder.add_widget(c_lbl)
            header_strip.add_widget(c_holder)

            visible_keys = set(c[1] for c in self._right_cols)
            right_top = BoxLayout(size_hint=(None, 1), width=RIGHT_W, spacing=0)
            self.right_top = right_top
            add_left_border(right_top, color=BORDER_BLACK, thickness=LINE_T)

            group_widgets = []
            group_list = []
            for gname, gkeys in RIGHT_COLUMN_GROUPS:
                gvis = [k for k in gkeys if k in visible_keys]
                if not gvis:
                    continue
                gw = sum(right_widths[col_index_map[k]] for k in gvis)
                group_list.append((gname, gw))

            for i, (gname, gw) in enumerate(group_list):
                is_last = (i == len(group_list) - 1)
                width = gw if is_last else gw - 1
                g = self._lbl_bg(gname, width, HEAD_TOP_H)
                group_widgets.append(g)
                right_top.add_widget(g)
                if not is_last:
                    right_top.add_widget(vsep(color=BORDER_BLACK, thickness=LINE_T))

            self._right_top_groups = group_widgets
            header_strip.add_widget(right_top)

            add_bottom_border(c_holder, color=BORDER_BLACK, thickness=LINE_T)
            add_bottom_border(right_top, color=BORDER_BLACK, thickness=LINE_T)

            new_widgets.append(header_strip)

            header_bottom = BoxLayout(orientation='horizontal', size_hint_y=None,
                                      height=HEAD_BOT_H, spacing=0)

            lh = BoxLayout(size_hint=(None, 1), width=LEFT_W, spacing=0)
            c = self._lbl_bg("№", W_NUM, HEAD_BOT_H)
            add_left_border(c, color=BORDER_BLACK, thickness=LINE_T)
            add_right_border(c, color=BORDER_BLACK, thickness=LINE_T)
            lh.add_widget(c)
            c = self._lbl_bg("Фамилия И.О.", W_NAME, HEAD_BOT_H)
            add_right_border(c, color=BORDER_BLACK, thickness=LINE_T)
            lh.add_widget(c)
            c = self._lbl_bg("Должность", W_POS, HEAD_BOT_H)
            add_right_border(c, color=BORDER_BLACK, thickness=LINE_T)
            lh.add_widget(c)
            add_bottom_border(lh, color=BORDER_BLACK, thickness=LINE_T)

            days_head_container = StencilView(size_hint=(1, 1))
            dh = BoxLayout(size_hint=(None, None), size=(DAYS_W, HEAD_BOT_H),
                           spacing=0)
            self._dh = dh
            for i, dt in enumerate(day_types):
                wd_idx = date(y, m, i + 1).weekday()
                day_hdr = DayHeader(i + 1, day_type=dt,
                                         weekday_idx=wd_idx,
                                         show_right=True,
                                         size_hint=(None, None),
                                         size=(day_widths[i], HEAD_BOT_H))
                self._all_day_headers.append(day_hdr)
                dh.add_widget(day_hdr)
            add_bottom_border(dh, color=BORDER_BLACK, thickness=LINE_T)
            days_head_container.add_widget(dh)

            def _on_header_touch(inst, touch):
                if touch.is_mouse_scrolling:
                    step = 0.15
                    if touch.button in ('scrollup', 'scrollleft'):
                        days_sv.scroll_x = max(0.0, days_sv.scroll_x - step)
                    else:
                        days_sv.scroll_x = min(1.0, days_sv.scroll_x + step)
                    return True
                return False
            
            dh.bind(on_touch_down=_on_header_touch)
            
            rh_box = BoxLayout(size_hint=(None, 1), width=RIGHT_W, spacing=0)
            self.right_header = rh_box
            self._right_headers = []
            n = len(self._right_cols)
            for i, (label, key_, w) in enumerate(self._right_cols):
                last = (i == n - 1)
                vl = VerticalLabel(text=label, font_size=9, pad_top=6,
                                    size_hint=(None, None),
                                    size=(right_widths[i] if last else right_widths[i] - LINE_T, HEAD_BOT_H))
                if i == 0:
                    add_left_border(vl, color=BORDER_BLACK, thickness=LINE_T)
                rh_box.add_widget(vl)
                self._right_headers.append(vl)
                if not last:
                    rh_box.add_widget(vsep(color=BORDER_BLACK, thickness=LINE_T))
            add_bottom_border(rh_box, color=BORDER_BLACK, thickness=LINE_T)

            header_bottom.add_widget(lh)
            header_bottom.add_widget(days_head_container)
            header_bottom.add_widget(rh_box)
            new_widgets.append(header_bottom)

            body = BoxLayout(orientation='horizontal', spacing=0, size_hint=(1, None))

            left_sv = SmartScrollView(do_scroll_x=False, do_scroll_y=True,
                                 size_hint=(None, 1), width=LEFT_W,
                                 bar_width=0, scroll_type=['content'],
                                 effect_cls=NoOverscrollEffect)
            left_grid = GridLayout(cols=1, size_hint=(None, None), spacing=0)
            left_grid.width = LEFT_W
            _stretch_grid(left_grid, left_sv)

            for idx, emp in enumerate(employees):
                rh = row_heights[idx]
                is_extra = emp.get('is_extra', False)
                
                r = BoxLayout(size_hint=(None, None),
                              size=(LEFT_W, rh), spacing=0)
                
                if is_extra:
                    with r.canvas.before:
                        Color(0.20, 0.25, 0.35, 1) 
                        _rect = Rectangle(pos=r.pos, size=r.size)
                    r.bind(pos=lambda i, v, rect=_rect: setattr(rect, 'pos', v),
                           size=lambda i, v, rect=_rect: setattr(rect, 'size', v))

                num_lbl = self._lbl(str(idx + 1), W_NUM, rh)
                add_left_border(num_lbl, color=BORDER_BLACK, thickness=LINE_T)
                add_right_border(num_lbl, color=BORDER_BLACK, thickness=LINE_T)
                r.add_widget(num_lbl)

                name_color = (1.0, 0.75, 0.3, 1) if is_extra else config.TABLE_FG
                pos_color = (0.8, 0.8, 0.85, 1) if is_extra else config.TABLE_FG

                name_lbl = self._lbl(emp.get('name', ''),
                                      W_NAME, rh, align_left=True, shorten=False, color=name_color)
                add_right_border(name_lbl, color=BORDER_BLACK, thickness=LINE_T)
                r.add_widget(name_lbl)

                pos_lbl = self._lbl(emp.get('position', ''), W_POS, rh,
                                     align_left=True, shorten=False, color=pos_color)
                add_right_border(pos_lbl, color=BORDER_BLACK, thickness=LINE_T)
                r.add_widget(pos_lbl)

                add_bottom_border(r)
                left_grid.add_widget(r)
            left_sv.add_widget(left_grid)
            body.add_widget(left_sv)

            days_sv = HorizontalScrollView(do_scroll_x=True, do_scroll_y=True,
                                            bar_width=0,
                                            scroll_type=['content'],
                                            effect_cls=NoOverscrollEffect)
            self._days_sv = days_sv
            
            days_grid = GridLayout(cols=1, size_hint=(None, None), spacing=0)
            days_grid.width = DAYS_W 
            _stretch_grid(days_grid, days_sv)
            self._days_grid = days_grid

            hl_all = self.app.data.get('day_highlights', {}) or {}
            month_hl = hl_all.get(key, {}) or {}

            for idx, emp in enumerate(employees):
                rh = row_heights[idx]
                emp_id = emp['id']
                emp_hl = set(month_hl.get(emp_id, []))
                r = BoxLayout(size_hint=(None, None),
                              size=(DAYS_W, rh), spacing=0)
                self._all_day_rows.append(r)
                day_values = ts.get(emp_id, {})
                cells = []
                for d in range(1, days_in_month + 1):
                    cb = self._make_day_nav_callback(emp_id, d)
                    cell = DayCell(text=str(day_values.get(str(d), '')),
                                    day_type=day_types[d - 1],
                                    show_right=True,
                                    on_key_callback=cb,
                                    on_cell_touch_down=self._on_cell_touch_down,
                                    extra_key_callback=self._on_extra_key,
                                    is_highlighted=(d in emp_hl),
                                    on_cell_right_click=self._on_day_cell_right_click,
                                    size_hint=(None, None),
                                    size=(day_widths[d - 1], rh))
                    cell.input.bind(text=lambda inst, val, eid=emp_id, d=d:
                                    self._on_day_change(eid, d))
                    r.add_widget(cell)
                    cells.append(cell)
                add_bottom_border(r)
                self.day_inputs[emp_id] = cells
                days_grid.add_widget(r)
            days_sv.add_widget(days_grid)
            body.add_widget(days_sv)

            def _update_days_header(*args):
                try:
                    dh.y = days_head_container.y
                    sx = max(0.0, min(1.0, days_sv.scroll_x))
                    max_scroll = max(0, dh.width - days_sv.width)
                    if max_scroll > 0:
                        dh.x = days_head_container.x - (sx * max_scroll)
                    else:
                        dh.x = days_head_container.x
                except Exception:
                    pass
            
            def _delayed_update_days_header(*args):
                Clock.schedule_once(_update_days_header, 0)

            self._update_days_header_func = _update_days_header
            days_sv.bind(scroll_x=_update_days_header)
            days_sv.bind(size=_delayed_update_days_header)
            days_head_container.bind(pos=_delayed_update_days_header, size=_delayed_update_days_header)
            
            Clock.schedule_once(_update_days_header, 0)

            right_sv = SmartScrollView(do_scroll_x=False, do_scroll_y=True,
                                  size_hint=(None, 1), width=RIGHT_W,
                                  bar_width=0, scroll_type=['content'],
                                  effect_cls=NoOverscrollEffect)
            self._right_sv = right_sv
            self.right_sv = right_sv
            right_grid = GridLayout(cols=1, size_hint=(None, None), spacing=0)
            right_grid.width = RIGHT_W
            _stretch_grid(right_grid, right_sv)
            
            self._right_grid = right_grid
            self._right_rows = []
            self._right_col_cells = [[] for _ in range(len(self._right_cols))]
            for idx, emp in enumerate(employees):
                rh = row_heights[idx]
                emp_id = emp['id']
                r = BoxLayout(size_hint=(None, None),
                              size=(RIGHT_W, rh), spacing=0)
                self._right_rows.append(r)
                labels = {}
                last_i = len(self._right_cols) - 1
                for i, (_, key_, w) in enumerate(self._right_cols):
                    cb = self._make_result_nav_callback(emp_id, i)
                    cell = ResultCell(
                        text='0', fg_color=config.TABLE_FG,
                        show_left=(i == 0),
                        show_right=(i < last_i),
                        border_color=BORDER_BLACK, border_th=LINE_T,
                        size_hint=(None, None), size=(right_widths[i], rh),
                        on_key_callback=cb,
                        on_cell_touch_down=self._on_cell_touch_down,
                        extra_key_callback=self._on_extra_key,
                    )
                    cell.input.bind(
                        text=lambda inst, val, eid=emp_id, k=key_:
                            self._on_result_change(eid, k, val),
                        focus=lambda inst, val, eid=emp_id, k=key_:
                            self._on_result_focus(eid, k, val),
                    )
                    cell.input.bind(
                        on_text_validate=lambda inst, eid=emp_id, k=key_:
                            self._commit_one(eid, k)
                    )
                    r.add_widget(cell)
                    labels[key_] = cell
                    self._right_col_cells[i].append(cell)
                self.total_labels[emp_id] = labels
                add_bottom_border(r)
                right_grid.add_widget(r)
            right_sv.add_widget(right_grid)
            body.add_widget(right_sv)

            new_widgets.append(body)
            sync_vertical([left_sv, days_sv, right_sv])

            for emp_id in list(self.day_inputs.keys()):
                self._recalc_totals(emp_id)

            self._last_key = key
            
            self._current_body = body
            self._current_header_top = header_strip
            self._current_header_bottom = header_bottom
            self._current_content_h = sum(row_heights)
            
            self._built_names = {emp['id']: emp.get('name', '') for emp in employees}
            self._built_positions = {emp['id']: emp.get('position', '') for emp in employees}

            main_h = 0
            try:
                avail_h = self.height - self.top_bar.height - self.hint_wrap.height - dp(10)
                avail_h -= header_strip.height + header_bottom.height
                target_h = min(avail_h, self._current_content_h)
                if target_h < dp(50):
                    target_h = dp(50)
                
                body.height = target_h
                main_h = header_strip.height + header_bottom.height + target_h
            except Exception:
                pass

            self.main_container.opacity = 0
            
            if main_h > 0:
                self.main_container.height = main_h
                
            self.main_container.clear_widgets()
            for w in new_widgets:
                self.main_container.add_widget(w)
                
            if getattr(self, '_finalize_ev', None):
                self._finalize_ev.cancel()

            def _finalize(dt):
                try:
                    self._resize_body()
                    self._apply_results_visibility()
                except Exception:
                    pass
                finally:
                    self.main_container.opacity = 1

            self._finalize_ev = Clock.schedule_once(_finalize, 0.02)

        finally:
            self._loading = False

    @staticmethod
    def _lbl(text, w, h, bold=False, align_left=False, shorten=False, color=None):
        if color is None:
            color = config.TABLE_FG
            
        lbl = Label(text=text, bold=bold,
                    size_hint=(None, None), size=(w, h),
                    color=color,
                    font_name=FONT_NAME, font_size=dp(14),
                    halign='left' if align_left else 'center',
                    valign='middle',
                    shorten=shorten,
                    shorten_from='right',
                    text_size=(w - 6, h))
        return lbl

    @staticmethod
    def _lbl_bg(text, w, h):
        holder = BoxLayout(size_hint=(None, None), size=(w, h))
        with holder.canvas.before:
            Color(*HEADER_BG)
            rect = Rectangle(pos=holder.pos, size=holder.size)
        holder.bind(pos=lambda inst, val: setattr(rect, 'pos', val),
                    size=lambda inst, val: setattr(rect, 'size', val))
        
        lbl = Label(text=text, bold=True, color=HEADER_FG,
                    font_name=FONT_NAME,
                    font_size=dp(11),
                    halign='center', valign='middle')
        
        lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0] - dp(8), val[1])))
        
        holder.add_widget(lbl)
        return holder

    def _commit_one(self, emp_id, col_key):
        cell = self.total_labels.get(emp_id, {}).get(col_key)
        if cell is None:
            return
        txt = cell.input.text.strip()
        emp_over = self._get_overrides().setdefault(emp_id, {})
        if txt == '':
            emp_over.pop(col_key, None)
        else:
            emp_over[col_key] = txt
        cell.input.focus = False
        self._schedule_save()
        self._recalc_totals(emp_id)

    def _recalc_totals(self, emp_id):
        cells = self.day_inputs.get(emp_id, [])
        values = [c.input.text for c in cells]
        night_on = self._emp_night.get(emp_id, False)
        overtime_on = self._emp_overtime.get(emp_id, False)
        no_weekends_on = self._emp_no_weekends.get(emp_id, False)
        auto_norm_on = self._emp_auto_norm.get(emp_id, False)

        key = self._get_key()
        hl_all = self.app.data.get('day_highlights', {}) or {}
        emp_hl = set((hl_all.get(key, {}) or {}).get(emp_id, []))

        res = analyze_row(values, self._day_types, night_on, no_weekends_on,
                          highlighted_days=emp_hl)
        if overtime_on:
            norm_hours_val = self._get_norm_hours()
            _delta_norm = 0.0
            _extra_work = 0.0
            if auto_norm_on:
                y = int(self.year_spinner.text)
                m = MONTHS.index(self.month_spinner.text) + 1
                _delta_norm, _extra_work, _, _ = calc_auto_norm_adjustment(y, m, values)
            emp_norm = norm_hours_val + _delta_norm
            apply_overtime(res, emp_norm, extra_work=_extra_work)
        else:
            res['сверхурочные'] = 0.0

        overrides = (self.app.data.get('result_overrides', {})
                     .get(self._get_key(), {})
                     .get(emp_id, {}))

        labels = self.total_labels.get(emp_id, {})
        self._suppress_result_cb = True
        try:
            for k, cell in labels.items():
                if cell.input.focused:
                    continue
                is_mod = k in overrides
                if is_mod:
                    new_text = str(overrides[k])
                else:
                    val = res.get(k, 0)
                    if k in ('часы', 'сверхурочные', 'ночные', 'праздничные', 'выходные_часы'):
                        new_text = fmt_hours(val)
                    else:
                        new_text = str(val)
                if cell._modified != is_mod:
                    cell.set_modified(is_mod)
                if cell.input.text != new_text:
                    cell.text = new_text
        finally:
            self._suppress_result_cb = False
            
        if getattr(self, '_is_syncing', False):
            return
        if getattr(self, '_auto_fit_right_ev', None):
            self._auto_fit_right_ev.cancel()
        self._auto_fit_right_ev = Clock.schedule_once(lambda dt: self._auto_fit_right_columns(), 0.5)

    def _on_day_cell_right_click(self, cell, touch):
        info = self._cell_info(cell)
        if info is None:
            return
        emp_id, day_idx, kind = info
        if kind != 'd':
            return
        Clock.schedule_once(lambda dt: self._toggle_day_highlight(emp_id, day_idx), 0)

    def _toggle_day_highlight(self, emp_id, day):
        key = self._get_key()
        hl_all = self.app.data.setdefault('day_highlights', {})
        month = hl_all.setdefault(key, {})
        emp_days = month.setdefault(emp_id, [])
        
        if day in emp_days:
            emp_days.remove(day)
            is_hl = False
        else:
            emp_days.append(day)
            is_hl = True
            
        if not emp_days:
            month.pop(emp_id, None)
            
        self.app.safe_save(self.app.data)
        
        cells = self.day_inputs.get(emp_id, [])
        if 1 <= day <= len(cells):
            try:
                cells[day - 1].set_highlighted_shift(is_hl)
            except Exception:
                pass
                
        self._recalc_totals(emp_id)