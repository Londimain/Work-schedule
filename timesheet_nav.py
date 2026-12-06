# timesheet_nav.py
# -*- coding: utf-8 -*-
# Здесь вся логика навигации, клавиатуры, копирования и выделения ячеек
"""Навигация, обработка клавиатуры и выделение ячеек табеля."""
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from ui_widgets import NavTextInput

class TimesheetNavMixin:
    """Примесь для TimesheetTab. Требует наличия полей day_inputs, total_labels и т.д."""

    def _on_win_key_down(self, window, key, scancode, codepoint, modifiers):
        if 'shift' in (modifiers or []):
            self._shift_held = True
            NavTextInput.shift_state['held'] = True

    def _on_win_key_up(self, window, key, scancode):
        if key in (303, 304):
            self._shift_held = False
            NavTextInput.shift_state['held'] = False

    def _make_day_nav_callback(self, emp_id, day_idx):
        def cb(key, modifiers):
            return self._handle_day_nav(emp_id, day_idx, key, modifiers)
        return cb

    def _make_result_nav_callback(self, emp_id, col_idx):
        def cb(key, modifiers):
            return self._handle_result_nav(emp_id, col_idx, key, modifiers)
        return cb

    def _on_extra_key(self, key, modifiers):
        mods = modifiers or []
        ctrl = 'ctrl' in mods

        if key == 127:
            cell = self._get_focused_cell()
            if cell is not None:
                try:
                    if cell.input.selection_text:
                        return False
                except Exception:
                    pass
            if (self._sel_anchor and self._sel_current
                    and self._sel_anchor != self._sel_current):
                if self._clear_selection_cells():
                    return True
                return False
            if cell is not None:
                cell.input.text = ''
                return True
            return False

        if not ctrl:
            return False

        if key == 99:
            if (self._sel_anchor and self._sel_current
                    and self._sel_anchor != self._sel_current):
                return self._save_selection_to_clipboard()
            cell = self._get_focused_cell()
            if cell is not None:
                value = cell.input.text
                try:
                    Clipboard.copy(value)
                    return True
                except Exception:
                    return False
            return False

        if key == 118:
            try:
                txt = Clipboard.paste() or ''
            except Exception:
                txt = ''

            if not txt:
                return False

            lines = txt.replace('\r\n', '\n').split('\n')
            while len(lines) > 1 and lines[-1] == '':
                lines.pop()

            if len(lines) == 1 and '\t' not in lines[0]:
                cell = self._get_focused_cell()
                if cell is None:
                    return False
                value = lines[0]
                cell.input.text = value
                try:
                    cell.input.cursor = (len(value), 0)
                except Exception:
                    pass
                return True

            if self._paste_tsv_from_text(lines):
                return True
            return False

        return False

    def _on_window_keyboard(self, window, key, scancode, codepoint, modifiers):
        mods = modifiers or []
        ctrl = 'ctrl' in mods

        if ctrl and key == 99:
            if self._sel_anchor and self._sel_current:
                if self._save_selection_to_clipboard():
                    return True
            return False

        if ctrl and key == 118:
            if self._sel_anchor and self._sel_current:
                try:
                    txt = Clipboard.paste() or ''
                except Exception:
                    txt = ''
                if not txt:
                    return False
                lines = txt.replace('\r\n', '\n').split('\n')
                while len(lines) > 1 and lines[-1] == '':
                    lines.pop()
                if self._paste_tsv_from_text(lines):
                    return True
            return False

        if key != 127:
            return False

        cell = self._get_focused_cell()

        if cell is not None:
            try:
                if cell.input.selection_text:
                    return False
            except Exception:
                pass

        if (self._sel_anchor and self._sel_current
                and self._sel_anchor != self._sel_current):
            if self._clear_selection_cells():
                return True
            return False

        if cell is not None:
            cell.input.text = ''
            return True
        return False

    def _save_selection_to_clipboard(self):
        bounds = self._selection_bounds()
        if bounds is None:
            return False
        kind, ia, ib, ca, cb = bounds
        emps = self._employees_order
        rows = []
        if kind == 'd':
            for i in range(ia, ib + 1):
                emp = emps[i]
                cells = self.day_inputs.get(emp, [])
                row = []
                for c in range(ca, cb + 1):
                    if 1 <= c <= len(cells):
                        row.append(cells[c - 1].input.text)
                    else:
                        row.append('')
                rows.append('\t'.join(row))
        else:
            for i in range(ia, ib + 1):
                emp = emps[i]
                labels = self.total_labels.get(emp, {})
                row = []
                for c in range(ca, cb + 1):
                    if 0 <= c < len(self._right_cols):
                        key_ = self._right_cols[c][1]
                        cell = labels.get(key_)
                        row.append(cell.input.text if cell else '')
                    else:
                        row.append('')
                rows.append('\t'.join(row))
        text = '\n'.join(rows)
        try:
            Clipboard.copy(text)
            return True
        except Exception:
            return False

    def _paste_tsv_from_text(self, lines):
        kind = None
        emp_id_start = None
        idx_start = None

        if self._sel_anchor:
            kind = self._sel_anchor[0]
            emp_id_start = self._sel_anchor[1]
            idx_start = self._sel_anchor[2]
        else:
            cell = self._get_focused_cell()
            info = self._cell_info(cell) if cell else None
            if info is not None:
                emp_id_start, idx_start, kind = info

        if emp_id_start is None or kind is None:
            return False

        emps = self._employees_order
        try:
            i0 = emps.index(emp_id_start)
        except ValueError:
            return False

        if kind == 'd':
            for r, line in enumerate(lines):
                ei = i0 + r
                if ei >= len(emps):
                    break
                emp = emps[ei]
                cells = self.day_inputs.get(emp, [])
                parts = line.split('\t')
                for c, val in enumerate(parts):
                    d = idx_start + c
                    if 1 <= d <= len(cells):
                        cells[d - 1].input.text = val
            self._schedule_save()
        else:
            overrides = self._get_overrides()
            affected = []
            for r, line in enumerate(lines):
                ei = i0 + r
                if ei >= len(emps):
                    break
                emp = emps[ei]
                labels = self.total_labels.get(emp, {})
                emp_over = overrides.setdefault(emp, {})
                parts = line.split('\t')
                for c, val in enumerate(parts):
                    cc = idx_start + c
                    if 0 <= cc < len(self._right_cols):
                        key_ = self._right_cols[cc][1]
                        cell = labels.get(key_)
                        v = val.strip()
                        if v == '':
                            emp_over.pop(key_, None)
                        else:
                            emp_over[key_] = v
                        if cell is not None and cell.input.focused:
                            cell.input.text = v
                affected.append(emp)
            for emp_id in affected:
                try:
                    self._recalc_totals(emp_id)
                except Exception:
                    pass
            self._schedule_save()
        return True

    def _clear_selection_cells(self):
        bounds = self._selection_bounds()
        if bounds is None:
            return False
        kind, ia, ib, ca, cb = bounds
        emps = self._employees_order

        if kind == 'd':
            for i in range(ia, ib + 1):
                emp = emps[i]
                cells = self.day_inputs.get(emp, [])
                for d in range(ca, cb + 1):
                    if 1 <= d <= len(cells):
                        cells[d - 1].input.text = ''
            for i in range(ia, ib + 1):
                try:
                    self._recalc_totals(emps[i])
                except Exception:
                    pass
        else:
            overrides = self._get_overrides()
            for i in range(ia, ib + 1):
                emp_id = emps[i]
                labels = self.total_labels.get(emp_id, {})
                emp_over = overrides.setdefault(emp_id, {})
                for c in range(ca, cb + 1):
                    if 0 <= c < len(self._right_cols):
                        key_ = self._right_cols[c][1]
                        emp_over.pop(key_, None)
                        cell = labels.get(key_)
                        if cell is not None and cell.input.focused:
                            cell.input.text = ''
            for i in range(ia, ib + 1):
                try:
                    self._recalc_totals(emps[i])
                except Exception:
                    pass
        self._schedule_save()
        return True

    def _get_focused_cell(self):
        for cells in self.day_inputs.values():
            for c in cells:
                try:
                    if c.input.focused:
                        return c
                except Exception:
                    pass
        for labels in self.total_labels.values():
            for c in labels.values():
                try:
                    if c.input.focused:
                        return c
                except Exception:
                    pass
        return None

    def has_focused_cell(self):
        return self._get_focused_cell() is not None

    def _blur_all_cells(self):
        for cells in self.day_inputs.values():
            for c in cells:
                try:
                    if c.input.focused:
                        c.input.focus = False
                except Exception:
                    pass
        for labels in self.total_labels.values():
            for c in labels.values():
                try:
                    if c.input.focused:
                        c.input.focus = False
                except Exception:
                    pass

    def _on_cell_touch_down(self, cell, touch):
        info = self._cell_info(cell)
        if info is None:
            return
        emp_id, idx, kind = info
        if self._shift_held:
            self._blur_all_cells()

            if self._sel_anchor is None or self._sel_anchor[0] != kind:
                self._sel_anchor = (kind, emp_id, idx)
            self._sel_current = (kind, emp_id, idx)
            self._refresh_highlights()
        else:
            if self._sel_anchor or self._sel_current:
                self._clear_selection()

    def _cell_info(self, cell):
        for emp_id, cells in self.day_inputs.items():
            for idx, c in enumerate(cells, start=1):
                if c is cell:
                    return (emp_id, idx, 'd')
        for emp_id, labels in self.total_labels.items():
            for col_idx, (_, key_, _) in enumerate(self._right_cols):
                c = labels.get(key_)
                if c is cell:
                    return (emp_id, col_idx, 'r')
        return None

    def _clear_selection(self):
        self._sel_anchor = None
        self._sel_current = None
        self._refresh_highlights()

    def _refresh_highlights(self):
        for emp_cells in self.day_inputs.values():
            for c in emp_cells:
                try:
                    c.set_highlight(False)
                except Exception:
                    pass
        for labels in self.total_labels.values():
            for c in labels.values():
                try:
                    c.set_highlight(False)
                except Exception:
                    pass

        if not self._sel_anchor or not self._sel_current:
            return
        a = self._sel_anchor
        b = self._sel_current
        if a[0] != b[0]:
            return
        kind = a[0]
        idx_a, idx_b = a[2], b[2]

        emps = self._employees_order
        try:
            ia = emps.index(a[1])
            ib = emps.index(b[1])
        except ValueError:
            return
        if ia > ib:
            ia, ib = ib, ia
        if idx_a > idx_b:
            idx_a, idx_b = idx_b, idx_a

        if kind == 'd':
            for i in range(ia, ib + 1):
                emp = emps[i]
                cells = self.day_inputs.get(emp, [])
                for d in range(idx_a, idx_b + 1):
                    if 1 <= d <= len(cells):
                        try:
                            cells[d - 1].set_highlight(True)
                        except Exception:
                            pass
        else:
            for i in range(ia, ib + 1):
                emp = emps[i]
                labels = self.total_labels.get(emp, {})
                for cc in range(idx_a, idx_b + 1):
                    if 0 <= cc < len(self._right_cols):
                        key_ = self._right_cols[cc][1]
                        cell = labels.get(key_)
                        if cell is not None:
                            try:
                                cell.set_highlight(True)
                            except Exception:
                                pass

    def _selection_bounds(self):
        if not self._sel_anchor or not self._sel_current:
            return None
        a = self._sel_anchor
        b = self._sel_current
        if a[0] != b[0]:
            return None
        kind = a[0]
        emps = self._employees_order
        try:
            ia = emps.index(a[1])
            ib = emps.index(b[1])
        except ValueError:
            return None
        if ia > ib:
            ia, ib = ib, ia
        ca, cb = a[2], b[2]
        if ca > cb:
            ca, cb = cb, ca
        return (kind, ia, ib, ca, cb)

    def _handle_day_nav(self, emp_id, day_idx, key, modifiers):
        mods = modifiers or []
        if 'ctrl' in mods:
            return False
        shift = 'shift' in mods

        if key == 9:
            if shift:
                self._focus_prev_day(emp_id, day_idx)
            else:
                self._focus_next_day(emp_id, day_idx)
            return True

        if key == 275:
            cell = self._get_day_cell(emp_id, day_idx)
            if cell is not None:
                try:
                    if cell.input.cursor_index() >= len(cell.input.text):
                        return self._focus_next_day(emp_id, day_idx)
                except Exception:
                    pass
            return False

        if key == 276:
            cell = self._get_day_cell(emp_id, day_idx)
            if cell is not None:
                try:
                    if cell.input.cursor_index() <= 0:
                        return self._focus_prev_day(emp_id, day_idx)
                except Exception:
                    pass
            return False

        if key == 274:
            return self._focus_row_down_day(emp_id, day_idx)
        if key == 273:
            return self._focus_row_up_day(emp_id, day_idx)
        return False

    def _handle_result_nav(self, emp_id, col_idx, key, modifiers):
        mods = modifiers or []
        if 'ctrl' in mods:
            return False
        shift = 'shift' in mods

        if key == 9:
            if shift:
                self._focus_result_prev(emp_id, col_idx)
            else:
                self._focus_result_next(emp_id, col_idx)
            return True

        if key == 275:
            cell = self._get_result_cell(emp_id, col_idx)
            if cell is not None:
                try:
                    if cell.input.cursor_index() >= len(cell.input.text):
                        self._focus_result_next(emp_id, col_idx)
                        return True
                except Exception:
                    pass
            return False

        if key == 276:
            cell = self._get_result_cell(emp_id, col_idx)
            if cell is not None:
                try:
                    if cell.input.cursor_index() <= 0:
                        self._focus_result_prev(emp_id, col_idx)
                        return True
                except Exception:
                    pass
            return False

        if key == 274:
            return self._focus_result_row_down(emp_id, col_idx)
        if key == 273:
            return self._focus_result_row_up(emp_id, col_idx)
        return False

    def _get_day_cell(self, emp_id, day_idx):
        cells = self.day_inputs.get(emp_id, [])
        if 1 <= day_idx <= len(cells):
            return cells[day_idx - 1]
        return None

    def _focus_next_day(self, emp_id, day_idx):
        cells = self.day_inputs.get(emp_id, [])
        if day_idx < len(cells):
            self._focus_cell(cells[day_idx])
            return True
        return self._focus_result_first(emp_id)

    def _focus_prev_day(self, emp_id, day_idx):
        if day_idx > 1:
            cells = self.day_inputs.get(emp_id, [])
            if day_idx - 2 < len(cells):
                self._focus_cell(cells[day_idx - 2])
                return True
        emps = self._employees_order
        try:
            ei = emps.index(emp_id)
        except ValueError:
            return False
        if ei > 0:
            return self._focus_result_last(emps[ei - 1])
        return False

    def _focus_row_down_day(self, emp_id, day_idx):
        emps = self._employees_order
        try:
            ei = emps.index(emp_id)
        except ValueError:
            return False
        if ei + 1 < len(emps):
            next_cells = self.day_inputs.get(emps[ei + 1], [])
            if day_idx <= len(next_cells):
                self._focus_cell(next_cells[day_idx - 1])
                return True
        return False

    def _focus_row_up_day(self, emp_id, day_idx):
        emps = self._employees_order
        try:
            ei = emps.index(emp_id)
        except ValueError:
            return False
        if ei > 0:
            prev_cells = self.day_inputs.get(emps[ei - 1], [])
            if day_idx <= len(prev_cells):
                self._focus_cell(prev_cells[day_idx - 1])
                return True
        return False

    def _get_result_cell(self, emp_id, col_idx):
        if col_idx < 0 or col_idx >= len(self._right_cols):
            return None
        key_ = self._right_cols[col_idx][1]
        return self.total_labels.get(emp_id, {}).get(key_)

    def _focus_result_first(self, emp_id):
        return self._focus_result_by_index(emp_id, 0)

    def _focus_result_last(self, emp_id):
        return self._focus_result_by_index(emp_id, len(self._right_cols) - 1)

    def _focus_result_by_index(self, emp_id, col_idx):
        cell = self._get_result_cell(emp_id, col_idx)
        if cell is None:
            return False
        self._focus_result_cell(cell)
        return True

    def _focus_result_next(self, emp_id, col_idx):
        if col_idx + 1 < len(self._right_cols):
            return self._focus_result_by_index(emp_id, col_idx + 1)
        emps = self._employees_order
        try:
            ei = emps.index(emp_id)
        except ValueError:
            return False
        if ei + 1 < len(emps):
            next_cells = self.day_inputs.get(emps[ei + 1], [])
            if next_cells:
                self._focus_cell(next_cells[0])
                return True
        return False

    def _focus_result_prev(self, emp_id, col_idx):
        if col_idx > 0:
            return self._focus_result_by_index(emp_id, col_idx - 1)
        cells = self.day_inputs.get(emp_id, [])
        if cells:
            self._focus_cell(cells[-1])
            return True
        return False

    def _focus_result_row_down(self, emp_id, col_idx):
        emps = self._employees_order
        try:
            ei = emps.index(emp_id)
        except ValueError:
            return False
        if ei + 1 < len(emps):
            return self._focus_result_by_index(emps[ei + 1], col_idx)
        return False

    def _focus_result_row_up(self, emp_id, col_idx):
        emps = self._employees_order
        try:
            ei = emps.index(emp_id)
        except ValueError:
            return False
        if ei > 0:
            return self._focus_result_by_index(emps[ei - 1], col_idx)
        return False

    def _focus_cell(self, cell):
        try:
            cell.input.focus = True
            sv = self._days_sv
            if sv is not None:
                Clock.schedule_once(lambda dt: self._scroll_to_safe(sv, cell), 0)
        except Exception:
            pass

    def _focus_result_cell(self, cell):
        try:
            cell.input.focus = True
        except Exception:
            pass

    @staticmethod
    def _select_all_safe(cell):
        try:
            cell.input.select_all()
        except Exception:
            pass

    @staticmethod
    def _scroll_to_safe(sv, cell):
        try:
            if not sv.children:
                return
            grid = sv.children[0]
            content_w = grid.width
            view_w = sv.width
            if content_w <= view_w or view_w <= 0:
                return
            cell_left = cell.x
            cell_right = cell.x + cell.width
            cur_x = sv.scroll_x * (content_w - view_w)
            if cur_x <= cell_left and cell_right <= cur_x + view_w:
                return
            target_x = cell_left + cell.width / 2.0 - view_w / 2.0
            max_x = content_w - view_w
            if target_x < 0:
                target_x = 0
            if target_x > max_x:
                target_x = max_x
            sv.scroll_x = target_x / max_x
        except Exception:
            pass