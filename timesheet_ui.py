# timesheet_ui.py
# -*- coding: utf-8 -*-
# Здесь логика интерфейса: ресайз, авто-подгонка ширины колонок и скрытие/показ итогов
"""UI-логика вкладки Табель (авто-ширина, видимость итогов)."""
from kivy.clock import Clock
from kivy.metrics import dp
from config import RIGHT_COLUMN_GROUPS
from data_utils import set_local_results_hidden, get_local_results_hidden
from ui_helpers import measure_text_width, measure_text_height

class TimesheetUIMixin:
    """Примесь для TimesheetTab. Требует полей day_inputs, total_labels и т.д."""

    def _on_window_resize(self, *args):
        Clock.schedule_once(self._resize_body, 0)

    def _resize_body(self, *args):
        if self._current_body is None or self._current_header_top is None or self._current_header_bottom is None:
            return
        try:
            avail_h = self.height - self.top_bar.height - self.hint_wrap.height - dp(10)
            avail_h -= self._current_header_top.height + self._current_header_bottom.height
            avail_h -= 1

            target_h = min(avail_h, self._current_content_h)
            if target_h < dp(50):
                target_h = dp(50)
                
            if abs(self._current_body.height - target_h) > 0.5:
                self._current_body.height = target_h
                
            main_h = self._current_header_top.height + self._current_header_bottom.height + target_h
            if abs(self.main_container.height - main_h) > 0.5:
                self.main_container.height = main_h
            
            if getattr(self, '_auto_fit_ev', None):
                self._auto_fit_ev.cancel()
            self._auto_fit_ev = Clock.schedule_once(lambda dt: self._auto_fit_day_columns(), 0.1)
            
            if getattr(self, '_auto_fit_right_ev', None):
                self._auto_fit_right_ev.cancel()
            self._auto_fit_right_ev = Clock.schedule_once(lambda dt: self._auto_fit_right_columns(), 0.1)
            
        except Exception:
            pass

    def toggle_results(self, *args):
        self._results_hidden = not self._results_hidden
        if self._results_hidden:
            self.toggle_btn.text = "Показать итоги"
            self.toggle_btn.background_color = (0.3, 0.7, 0.3, 1)
        else:
            self.toggle_btn.text = "Скрыть итоги"
            self.toggle_btn.background_color = (0.4, 0.6, 0.8, 1)
            
        set_local_results_hidden(self._results_hidden)
        self._apply_results_visibility()

    def _apply_results_visibility(self):
        hidden = getattr(self, '_results_hidden', False)
        if getattr(self, 'right_sv', None) is None:
            return
            
        w = 0 if hidden else self.RIGHT_W
        
        self.right_sv.width = w
        self.right_sv.opacity = 0 if hidden else 1
        self.right_sv.disabled = hidden
        
        if getattr(self, 'right_top', None) is not None:
            self.right_top.width = w
            self.right_top.opacity = 0 if hidden else 1
            
        if getattr(self, 'right_header', None) is not None:
            self.right_header.width = w
            self.right_header.opacity = 0 if hidden else 1
        
        Clock.schedule_once(lambda dt: self._auto_fit_day_columns(), 0.05)
        Clock.schedule_once(lambda dt: self._auto_fit_right_columns(), 0.05)

    def _auto_fit_day_columns(self):
        if not getattr(self, 'day_inputs', None) or not getattr(self, '_days_in_month', 0):
            return

        days_in_month = self._days_in_month
        
        avail_w = self._days_sv.width if getattr(self, '_days_sv', None) else 0
        if avail_w <= 0:
            return
            
        base_w = max(dp(36), avail_w / days_in_month)
        new_widths = [base_w] * days_in_month

        for emp_id, cells in self.day_inputs.items():
            for d_idx, cell in enumerate(cells):
                if d_idx >= days_in_month:
                    continue
                txt = cell.input.text.strip()
                if txt:
                    req_w = measure_text_width(txt, font_size=14) + dp(6)
                    if req_w > new_widths[d_idx]:
                        new_widths[d_idx] = req_w

        changed = False
        for i in range(days_in_month):
            if i < len(self._all_day_headers):
                if abs(self._all_day_headers[i].width - new_widths[i]) > 1:
                    changed = True
                    break
        if not changed:
            return

        total_w = 0
        for i in range(days_in_month):
            w = new_widths[i]
            total_w += w
            if i < len(self._all_day_headers):
                self._all_day_headers[i].width = w
            for row in self._all_day_rows:
                if i < len(row.children):
                    child = row.children[-(i + 1)]
                    child.width = w

        self._days_grid.width = total_w
        if self._dh is not None:
            self._dh.width = total_w

        for row in self._all_day_rows:
            row.width = total_w

        if self._update_days_header_func:
            self._update_days_header_func()

        if self._days_grid.width <= self._days_sv.width + 1:
            self._days_sv.scroll_x = 0

    def _auto_fit_right_columns(self):
        if not getattr(self, 'total_labels', None) or not self.total_labels:
            return

        num_cols = len(self._right_cols)
        new_widths = [max(dp(36), col[2]) for col in self._right_cols]

        for i, (label, key_, w) in enumerate(self._right_cols):
            vert_h = measure_text_height(label, 1000, font_size=9)
            req_w = vert_h + dp(16)
            if req_w > new_widths[i]:
                new_widths[i] = req_w

        for i in range(num_cols):
            cells = (getattr(self, '_right_col_cells', [[]])[i]
                     if hasattr(self, '_right_col_cells') else [])
            for cell in cells:
                txt = cell.input.text.strip()
                if txt:
                    req_w = measure_text_width(txt, font_size=14) + dp(8)
                    if req_w > new_widths[i]:
                        new_widths[i] = req_w

        if not hasattr(self, '_min_right_widths') or len(self._min_right_widths) != num_cols:
            self._min_right_widths = [0] * num_cols

        for i in range(num_cols):
            if new_widths[i] > self._min_right_widths[i]:
                self._min_right_widths[i] = new_widths[i]
            new_widths[i] = self._min_right_widths[i]

        col_index = {col[1]: i for i, col in enumerate(self._right_cols)}
        group_widths = []
        
        for gname, gkeys in RIGHT_COLUMN_GROUPS:
            gvis = [k for k in gkeys if k in col_index]
            if not gvis:
                continue
            
            gw = sum(new_widths[col_index[k]] for k in gvis)
            min_gw = measure_text_width(gname, font_size=11) + dp(24)
            
            if gw < min_gw:
                diff = min_gw - gw
                per_col = diff / len(gvis)
                for k in gvis:
                    new_widths[col_index[k]] += per_col
                gw = min_gw
                
            group_widths.append(gw)

        total_w = sum(new_widths)
        if abs(self.RIGHT_W - total_w) < 1:
            return

        self.RIGHT_W = total_w
        
        if hasattr(self, '_right_headers'):
            for i, hdr in enumerate(self._right_headers):
                last = (i == num_cols - 1)
                hdr.width = new_widths[i] if last else new_widths[i] - 1

        if hasattr(self, '_right_col_cells'):
            for i in range(num_cols):
                for cell in self._right_col_cells[i]:
                    cell.width = new_widths[i]

        if hasattr(self, '_right_rows'):
            for r in self._right_rows:
                r.width = self.RIGHT_W

        if getattr(self, '_right_grid', None):
            self._right_grid.width = self.RIGHT_W

        if not getattr(self, '_results_hidden', False):
            if getattr(self, 'right_sv', None):
                self.right_sv.width = self.RIGHT_W
            if getattr(self, 'right_header', None):
                self.right_header.width = self.RIGHT_W
            if getattr(self, 'right_top', None):
                self.right_top.width = self.RIGHT_W
                
        if hasattr(self, '_right_top_groups') and self._right_top_groups:
            for i, gw in enumerate(group_widths):
                is_last = (i == len(group_widths) - 1)
                self._right_top_groups[i].width = gw if is_last else gw - 1
                
        Clock.schedule_once(lambda dt: self._apply_results_visibility(), 0)