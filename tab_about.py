# tab_about.py
# -*- coding: utf-8 -*-
"""Вкладка «О программе»."""
import config  # noqa: F401

import os
import sys
import json
import webbrowser
import platform
import kivy
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from ui_widgets import HoverButton
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.graphics import Color, Rectangle
from kivy.uix.popup import Popup

from config import FONT_NAME, LABEL_LIGHT, ICON_EMOJI, DELETE_PASSWORD, APP_VERSION
from ui_helpers import NoOverscrollEffect, bind_enter_key

# Пытаемся импортировать функцию обновления (если файла нет - не падаем)
try:
    from updater import check_for_updates
except ImportError:
    check_for_updates = None

class AboutTab(BoxLayout):
    def __init__(self, app, **kwargs):
        super().__init__(orientation='vertical', **kwargs)
        self.app = app

        with self.canvas.before:
            Color(*config.TABLE_BG)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda i, v: setattr(self._bg, 'pos', v),
                  size=lambda i, v: setattr(self._bg, 'size', v))

        self._build()

    def _build(self):
        top = BoxLayout(size_hint_y=None, height=dp(52),
                        spacing=5, padding=(10, 6, 10, 6))

        top.add_widget(Widget())

        # --- КНОПКА ПРОВЕРКИ ОБНОВЛЕНИЙ ---
        update_btn = HoverButton(
            text="Проверить обновления",
            size_hint_x=None, width=dp(210),
            font_name=FONT_NAME, font_size=dp(15), bold=True,
            background_color=(0.25, 0.55, 0.85, 1),  # Синий
            color=(1, 1, 1, 1),
        )
        update_btn.bind(on_press=self._on_check_updates)
        top.add_widget(update_btn)

        # --- КНОПКА ИСТОРИИ ОБНОВЛЕНИЙ ---
        history_btn = HoverButton(
            text="История обновлений",
            size_hint_x=None, width=dp(200),
            font_name=FONT_NAME, font_size=dp(15), bold=True,
            background_color=(0.55, 0.40, 0.75, 1),  # Фиолетовый
            color=(1, 1, 1, 1),
        )
        history_btn.bind(on_press=self._on_show_history)
        top.add_widget(history_btn)

        # --- КНОПКА GITHUB ---
        gh_btn = HoverButton(
            text="Открыть репозиторий на GitHub",
            size_hint_x=None, width=dp(310),
            font_name=FONT_NAME, font_size=dp(15), bold=True,
            background_color=(0.15, 0.25, 0.45, 1),
            color=(1, 1, 1, 1),
        )
        gh_btn.bind(on_press=lambda *a: self._open_github())
        top.add_widget(gh_btn)
        self.add_widget(top)

        line = Widget(size_hint_y=None, height=dp(2))
        with line.canvas:
            Color(0.5, 0.5, 0.5, 1)
            line._rect = Rectangle(pos=line.pos, size=line.size)
        line.bind(pos=lambda i, v: setattr(i._rect, 'pos', v),
                  size=lambda i, v: setattr(i._rect, 'size', v))
        self.add_widget(line)

        scroll = ScrollView(scroll_type=['bars'],
                            effect_cls=NoOverscrollEffect)
        content = BoxLayout(orientation='vertical',
                             size_hint_y=None, spacing=dp(10),
                             padding=(dp(30), dp(20)))
        content.bind(minimum_height=content.setter('height'))

        # ==========================================
        # ЗАГОЛОВОК
        # ==========================================
        content.add_widget(self._mk_title("ТАБЕЛЬ УЧЁТА РАБОЧЕГО ВРЕМЕНИ"))
        content.add_widget(self._mk_sub(
            "Настольное приложение на Kivy для ведения табеля по форме Т-13 "
            "(упрощённой). Работает локально и поддерживает совместную работу "
            "нескольких компьютеров через общий файл данных.\n\n"
            f"Текущая версия: [b]{APP_VERSION}[/b]"))
        content.add_widget(self._mk_sep())

        # ==========================================
        # ПОСЛЕДНИЕ ИЗМЕНЕНИЯ
        # ==========================================
        content.add_widget(self._mk_h2("Последние изменения в этой версии"))
        content.add_widget(self._mk_p(
            "•  [b]Авто норма для должностей[/b]: новый чекбокс в окне должностей. При активации часы в неполных неделях (в начале и конце месяца) автоматически корректируют норму и сверхурочные.\n"
            "•  [b]Умный расчёт ночных[/b]: обновлены правила для обычных дней (5ч = 2 ночных, 7ч = 6 ночных, от 16ч и выше — до 8 ночных) и для второй смены (формат 8/2, 9/2 и т.д.).\n"
            "•  [b]Мгновенные правки итогов[/b]: кнопка «Применить правки» убрана. Теперь при вводе цифры в колонку итогов она сразу меняет цвет и сохраняется автоматически.\n"
            "•  [b]Улучшенный Excel[/b]: результаты норм выровнены по левому краю в отдельной колонке (без лишних расчётов), подписи в бланке выровнены по правому краю, а шапка краткого отчёта стала выше."
        ))
        content.add_widget(self._mk_sep())

        # ==========================================
        # ВОЗМОЖНОСТИ
        # ==========================================
        content.add_widget(self._mk_h2("Основные возможности"))
        content.add_widget(self._mk_p(
            "•  [b]Ежедневный учёт[/b] явок, неявок и отработанных часов.\n"
            "•  [b]Автоматический подсчёт итогов[/b]: явки, неявки по категориям, "
            "сверхурочные, ночные и праздничные.\n"
            "•  [b]Гибкая настройка авто-нормы[/b] для точного расчёта сверхурочных в неполных неделях.\n"
            "•  [b]Списочная и среднесписочная численность[/b] рассчитываются автоматически.\n"
            "•  Четыре настраиваемых признака должности: «Ночные», «Сверхурочные», «Без вых.», «Авто норма».\n"
            "•  [b]Гибкий ввод часов[/b]: 8, 7,5; смены 8//1, 8//2, 12//2; пометка «д» (8д — без ночных).\n"
            "•  [b]Большой набор кодов неявок[/b]: В, О, Б, А, РО, К, МК, СР, Р, ТО, КД, Н, ДМ, П, Т, Ц, У.\n"
            "•  [b]Своя настройка отображаемых итогов[/b]: «Настроить итоги» — на каждом ПК свой набор колонок.\n"
            "•  [b]Ручные правки итогов[/b]: ввод значения в колонку итогов применяется и сохраняется автоматически.\n"
            "•  [b]Временные сотрудники[/b]: добавляются на конкретный месяц и отдел, в списочной численности не учитываются.\n"
            "•  [b]Эффект наведения мыши[/b]: лёгкое осветление строк и кнопок в таблицах для удобства работы.\n"
            "•  [b]Автосохранение[/b] через 0,6 с после изменения.\n"
            "•  [b]Автосинхронизация между ПК[/b] раз в 3 секунды через общий файл.\n"
            "•  [b]Плавное обновление табеля[/b]: при смене месяца или синхронизации таблица не мерцает.\n"
            "•  [b]5 тем оформления[/b] на выбор (Стандартная, Синяя, Зелёная, Тёплая, Светлая).\n"
            "•  [b]Экспорт в Excel[/b]: умная шапка, автоширина, подсветка выходных/праздников, "
            "строка ИТОГО, подписи, условные обозначения.\n"
            "•  [b]Массовая выгрузка[/b] всех отделов за месяц или за все месяцы (защищена паролем).\n"
            "•  [b]Защита паролем[/b] на удаление записей и изменение признаков должностей.\n"
            "•  [b]Пароли отделов[/b] с возможностью быстрого копирования по двойному клику.\n"
            "•  [b]Автообновление[/b]: при старте программа проверяет новую версию "
            "в сетевой папке и предлагает установить.\n"
            "•  [b]Индикатор связи с базой[/b]: в верхней панели цветная точка "
            "показывает состояние подключения.\n"
            "•  [b]Защита от повторного запуска[/b] (на Windows — по Mutex)."))
        content.add_widget(self._mk_sep())

        # ==========================================
        # ПРИНЦИП РАБОТЫ
        # ==========================================
        content.add_widget(self._mk_h2("Принцип работы"))

        content.add_widget(self._mk_h3("1. Рабочий персонал"))
        content.add_widget(self._mk_p(
            "Вкладка «Рабочий персонал» — это справочник. Здесь ведутся отделы, "
            "должности и сотрудники. Сотрудники сгруппированы по отделам.\n\n"
            "[color=ffaa00]Галочка «В таблицу»[/color] определяет, будет ли сотрудник "
            "отображаться в табеле. Одновременно табель может вестись [b]только по одному отделу[/b]. "
            "Выбор галочек индивидуален для каждого ПК.\n\n"
            "[color=ffaa00]Сотрудники без отдела[/color] попадают в блок «Без отдела».\n"
            "[color=ffaa00]Поля «Организация» и «Директор»[/color] редактируются на вкладке "
            "«Отчёт и печать» и попадают в Excel.\n\n"
            "Списки сотрудников внутри отделов можно [b]сворачивать[/b] кликом по полосе отдела — "
            "состояние запоминается для каждого компьютера."))

        content.add_widget(self._mk_h3("2. Перестановка и настройка"))
        content.add_widget(self._mk_p(
            "Порядок сотрудников и отделов меняется произвольно через "
            "[b]контекстное меню (правый клик)[/b]. Выбранная строка подсвечивается "
            "жёлтой рамкой.\n\n"
            "Для каждой должности задаются четыре независимых признака:\n"
            "  •  [b]«Ночные»[/b] — при вводе часов автоматически рассчитываются ночные часы (по правилам: 5ч=2, 7ч=6, от 16ч до 23ч — от 1 до 8, выше — 8).\n"
            "  •  [b]«Сверхурочные»[/b] — считаются часы, превышающие норму месяца. "
            "Часы в выходные и праздники исключаются во избежание двойной оплаты.\n"
            "  •  [b]«Без вых.»[/b] — часы в выходные не попадают в колонку «в т.ч. выходной», "
            "оставаясь только в «Всего».\n"
            "  •  [b]«Авто норма»[/b] — позволяет гибко учитывать часы в начале и конце месяца (дробные идут в норму, целые корректируют сверхурочные).\n\n"
            "[color=ffaa00]Изменение этих признаков, как и удаление записей, "
            "защищено паролем![/color]"))

        content.add_widget(self._mk_h3("3. Табель"))
        content.add_widget(self._mk_p(
            "Вкладка «Табель» — основная рабочая область. В ячейку вводится число "
            "часов или один из кодов неявки:\n"
            "  [b]В[/b] — выходной;   [b]О[/b] — трудовой отпуск;   [b]Б[/b] — больничный;\n"
            "  [b]А[/b] — отпуск за свой счёт;   [b]РО[/b] — отпуск по родам;\n"
            "  [b]К[/b] — командировка;   [b]МК[/b] — медкомиссия;   [b]СР[/b] — оплата по среднему;\n"
            "  [b]Р[/b] — ремонт;   [b]ТО[/b] — тех. обслуживание;   [b]КД[/b] — колдоговор;\n"
            "  [b]Н[/b] — прочие неявки;   [b]ДМ[/b] — день матери (в «Прочие неявки»);\n"
            "  [b]П[/b] — прогул;   [b]Т[/b] — текущий простой;   [b]Ц[/b] — целосменный простой;\n"
            "  [b]У[/b] — опоздание.\n\n"
            "[color=4da6ff][b]Форматы ввода часов:[/b][/color]\n"
            "  •  Простое число: 8;  7,5;  4.\n"
            "  •  Со сменой: 8//1 (1-я смена, ночных нет);  8//2 (2-я смена, 1 ночной час);  12//2 (8 ночных).\n"
            "  •  Без ночных: 8д, 7,5д — явка есть, часы идут в общие, ночные не начисляются.\n\n"
            "[color=ffaa00]Выходные и праздники:[/color] часы за реальные праздники идут в "
            "колонку «праздничные», за обычные выходные — в «Всего» и «в т.ч. выходной» "
            "(если не включён признак «Без вых.»). Эти часы не участвуют в расчёте "
            "сверхурочных — защита от двойной оплаты."))

        content.add_widget(self._mk_h3("4. Навигация и горячие клавиши"))
        content.add_widget(self._mk_p(
            "  [b]Tab[/b] / [b]Shift+Tab[/b] — следующая / предыдущая ячейка.\n"
            "  [b]Стрелки[/b] ← → ↑ ↓ — переход между ячейками и сотрудниками.\n"
            "  [b]Ctrl+C[/b] / [b]Ctrl+V[/b] — копировать / вставить (в том числе диапазон TSV).\n"
            "  [b]Shift+клик[/b] — выделить диапазон ячеек.\n"
            "  [b]Del[/b] — очистить выделенный диапазон или активную ячейку.\n\n"
            "Первый печатный символ после получения фокуса [b]заменяет всё содержимое[/b] "
            "ячейки (как в Excel). Колесико мыши над днями месяца прокручивает их "
            "строго по горизонтали, не сбивая список сотрудников."))

        content.add_widget(self._mk_h3("5. Настройка отображаемых итогов"))
        content.add_widget(self._mk_p(
            "На вкладке «Табель» есть кнопка [b]«Настроить итоги»[/b]. В открывшемся окне "
            "можно отметить галочками те колонки, которые вы хотите видеть у себя. "
            "Скрытые колонки не занимают место, а таблица становится компактнее.\n\n"
            "Настройка сохраняется [b]локально[/b] — у каждого пользователя своя. "
            "Те же колонки попадают и в Excel-файл.\n\n"
            "[color=ffaa00]Кнопка «Скрыть итоги»[/color] полностью убирает правую часть "
            "таблицы — удобно, когда нужно увидеть сразу все дни месяца на узком экране. "
            "Повторное нажатие возвращает колонки."))

        content.add_widget(self._mk_h3("6. Ручные правки итогов"))
        content.add_widget(self._mk_p(
            "Любую ячейку в колонках итогов можно поправить вручную.\n"
            "  •  [b]Автосохранение[/b] — как только вы вводите число в итог, оно применяется, окрашивается в другой цвет и сохраняется.\n"
            "  •  [b]Сбросить правки[/b] — вернуть авто-расчёт за текущий месяц (удаляет все ручные правки).\n\n"
            "После ручной правки ячейка содержит ваше значение, пока её не очистят "
            "или не сбросят все правки за месяц."))

        content.add_widget(self._mk_h3("7. Временные сотрудники"))
        content.add_widget(self._mk_p(
            "Добавляются через кнопку [b]«Временные сотрудники»[/b] в верхней панели табеля. "
            "Привязаны к месяцу и отделу. В общий справочник не попадают, в списочной "
            "численности не учитываются. В таблице выделяются другим цветом.\n\n"
            "Списки ФИО и должностей в окнах «Выбрать...» автоматически подхватывают "
            "изменения с других ПК — открытое окно выбора всегда показывает актуальный "
            "список при вводе символа поиска."))

        content.add_widget(self._mk_sep())

        # ==========================================
        # СОВМЕСТНАЯ РАБОТА
        # ==========================================
        content.add_widget(self._mk_h2("Совместная работа"))
        content.add_widget(self._mk_p(
            "Приложение может работать на нескольких компьютерах с общим файлом "
            "[b]tabel_data.json[/b] (например, на сетевом диске).\n\n"
            "[color=4da6ff][b]Что синхронизируется автоматически (раз в 3 секунды):[/b][/color]\n"
            "  •  Справочник сотрудников, их ФИО, должности и порядок.\n"
            "  •  Отделы и их порядок.\n"
            "  •  Список должностей и признаки «Ночные», «Сверхурочные», «Без вых.», «Авто норма».\n"
            "  •  Все дневные часы и коды неявок.\n"
            "  •  Ручные правки итогов.\n"
            "  •  Временные сотрудники.\n"
            "  •  Общая база дополнительных подписантов.\n\n"
            "[color=4da6ff][b]Что у каждого ПК своё (local.json):[/b][/color]\n"
            "  •  Тема оформления.\n"
            "  •  Галочки «В таблицу» и порядок отделов/сотрудников.\n"
            "  •  Свёрнутые/развёрнутые отделы.\n"
            "  •  Настройка видимых колонок итогов.\n"
            "  •  Скрытие/отображение итогов целиком.\n"
            "  •  Локальный список выбранных подписантов для печати.\n\n"
            "[color=ffaa00]Живое обновление окон:[/color] если у вас открыто окно "
            "редактирования сотрудника, список должностей, отделов, подписантов или "
            "окно «Временные сотрудники» — при изменениях на другом ПК выпадающие "
            "списки и таблица подхватят новые данные без перезапуска.\n\n"
            "[color=ffaa00]Индикатор связи:[/color] в левой части верхней панели "
            "находится цветная точка. Зелёная — связь с базой есть, красная — нет. "
            "Состояние проверяется каждые 5 секунд. При потере связи сохранение "
            "блокируется с сообщением об ошибке."))

        content.add_widget(self._mk_sep())

        # ==========================================
        # НАСТРОЙКА БАЗЫ ДАННЫХ
        # ==========================================
        content.add_widget(self._mk_h2("Настройка базы данных"))
        content.add_widget(self._mk_p(
            "Кнопка [b]«База Данных»[/b] в верхней панели открывает окно настройки "
            "сетевого пути к файлу [b]tabel_data.json[/b].\n\n"
            "  •  [b]Поле «Путь к общей базе»[/b] — сюда вводится путь к файлу "
            "(например, [i]\\\\Server\\Tabel\\tabel_data.json[/i]).\n"
            "  •  [b]Кнопка «Обзор...»[/b] — открывает системное окно выбора файла.\n"
            "  •  [b]Сохранить[/b] — записывает путь. [b]Требуется перезапуск[/b] "
            "программы, чтобы применить настройки.\n\n"
            "Если оставить поле пустым — программа использует локальную базу в папке "
            "с установленной программой. Настройка хранится в файле [b]local.json[/b] "
            "и не синхронизируется с коллегами."))

        content.add_widget(self._mk_sep())

        # ==========================================
        # ПОДПИСАНТЫ
        # ==========================================
        content.add_widget(self._mk_h2("Дополнительные подписанты"))
        content.add_widget(self._mk_p(
            "На вкладке «Отчёт и печать» есть кнопка [b]«Доп. подписанты»[/b]. "
            "Она позволяет добавить произвольных лиц для подписи табеля в Excel.\n\n"
            "  •  [b]Список для печати (локальный)[/b] — хранится в вашем файле local.json, "
            "не пересекается с коллегами.\n"
            "  •  [b]Общая база[/b] — раздел shared_signers в общем файле tabel_data.json. "
            "Видна всем пользователям сети.\n"
            "  •  [b]Галочка[/b] — печатать в вашем Excel или скрыть из печати.\n"
            "  •  [b]Добавить[/b] — сохраняет и в ваш список, и в общую базу. "
            "Повторное добавление заблокировано.\n"
            "  •  [b]Удалить[/b] — убирает подписанта [b]только из вашего списка печати[/b] "
            "(в общей базе он остаётся).\n"
            "  •  [b]Выбрать...[/b] — открывает общую базу с поиском. Именно здесь доступно "
            "[b]полное удаление из базы[/b] или [b]редактирование[/b] подписанта для всех "
            "пользователей (действия защищены паролем)."))

        content.add_widget(self._mk_sep())

        # ==========================================
        # EXCEL
        # ==========================================
        content.add_widget(self._mk_h2("Экспорт в Excel"))
        content.add_widget(self._mk_p(
            "На вкладке «Отчёт и печать» три кнопки:\n"
            "  •  [b]Сохранить в Excel[/b] — полный табель с шапкой, подсветкой, "
            "итогами и подписями.\n"
            "  •  [b]Кратко в Excel[/b] — сокращённый табель: ФИО + дни месяца + Всего + Выходные.\n"
            "  •  [b]Выгрузить всё[/b] — массовая выгрузка всех отделов за текущий месяц "
            "или за все месяцы, где есть данные (защищена паролем). Позволяет выбрать "
            "папку для сохранения.\n\n"
            "Файл сохраняется в папку [b]Табель / <Отдел> / <Год> /[/b] рядом с программой. "
            "В Excel попадают только те колонки итогов, которые вы отметили в окне "
            "«Настроить итоги». Ширина колонок подстраивается под самые длинные значения.\n\n"
            "Если включена галочка «Условные обозначения» — под подписями будет выведена "
            "расшифровка всех кодов.\n\n"
            "Для сетевых баз при первом сохранении создаётся ярлык "
            "[b]«Сетевые отчёты табеля»[/b] на рабочем столе — быстрый доступ к папке с отчётами."))

        content.add_widget(self._mk_sep())

        # ==========================================
        # АВТООБНОВЛЕНИЕ
        # ==========================================
        content.add_widget(self._mk_h2("Автообновление"))
        content.add_widget(self._mk_p(
            "При запуске программа проверяет наличие новой версии в файле "
            "[b]version.json[/b] рядом с общей базой данных. Если версия новее — "
            "появляется окно с описанием изменений и кнопками:\n\n"
            "  •  [b]Обновить сейчас[/b] — скачать установщик, запустить его в фоновом "
            "режиме и перезапустить программу.\n"
            "  •  [b]Напомнить позже[/b] — закрыть окно, обновление не выполнять.\n\n"
            "Проверка выполняется в фоне через 2 секунды после старта и не мешает "
            "работе, если новой версии нет или файл version.json недоступен.\n\n"
            "[color=ffaa00]Для администратора:[/color] публикация обновлений выполняется "
            "через отдельную программу [b]Publisher[/b]. Она обновляет локальные файлы "
            "версии и копирует установщик в сетевую папку."))

        content.add_widget(self._mk_sep())

        # ==========================================
        # ПАРОЛЬ
        # ==========================================
        content.add_widget(self._mk_h2("Защита паролем"))
        content.add_widget(self._mk_p(
            "Все операции удаления (сотрудники, отделы, должности, подписанты), "
            "изменение признаков должностей («Ночные», «Сверхурочные», «Без вых.», «Авто норма») "
            "и массовая выгрузка Excel защищены паролем.\n\n"
            "Пароль по умолчанию: [b]****[/b]\n"
            "Изменить пароль можно в файле [b]config.py[/b] (константа DELETE_PASSWORD).\n\n"
            "[color=ffaa00]Пароли отделов:[/color]\n"
            "В окне «Отделы» -> «Показать пароли» (требуется пароль администратора) "
            "можно просмотреть пароли всех отделов. Для быстрого копирования пароля "
            "достаточно сделать по нему [b]двойной клик левой кнопкой мыши[/b]. "
            "При успешном копировании текст подсветится зелёным цветом."))

        content.add_widget(self._mk_sep())

        # ==========================================
        # СИСТЕМА И ОРГАНИЗАЦИЯ
        # ==========================================
        content.add_widget(self._mk_h2("Об организации и системе"))
        
        content.add_widget(self._mk_p(
            "[b][color=ffaa00]ОАО «Компания МогНат» © 2026[/color][/b]\n\n"
            "Все права защищены. Программа разработана для внутреннего использования.\n\n"
            "[color=ffaa00]Разработчик:[/color] Ильенков С.М."
        ))

        content.add_widget(self._mk_p(
            "  •  Защита от случайного повторного запуска (на Windows — по Mutex).\n"
            "  •  Автоматическая проверка целостности шрифтов и иконки при старте.\n"
            "  •  Атомарная запись файлов через временный файл (защита от повреждения при сбое).\n"
            "  •  Блокировка файла на время записи (filelock) — предотвращает конфликты "
            "при одновременном сохранении с нескольких ПК.\n"
            "  •  Резервное копирование: достаточно скопировать tabel_data.json в надёжное место."
        ))

        # Технические версии
        tech_text = (
            f"Python: {platform.python_version()}  |  "
            f"Kivy: {kivy.__version__}\n\n"
            f"Текущая ОС: {platform.system()} {platform.release()}  "
            f"(Программа поддерживает Windows 7, 8, 10 и 11)"
        )
        content.add_widget(self._mk_p(f"[color=888888]{tech_text}[/color]"))

        scroll.add_widget(content)
        self.add_widget(scroll)

    # ------------------------------------------------------------------
    # МЕТОДЫ ДЛЯ ПРОВЕРКИ ОБНОВЛЕНИЙ
    # ------------------------------------------------------------------
    def _on_check_updates(self, *args):
        if check_for_updates:
            import inspect
            try:
                # Проверяем, обновлен ли updater.py и есть ли там аргумент manual
                sig = inspect.signature(check_for_updates)
                has_manual = 'manual' in sig.parameters
            except Exception:
                has_manual = False
                
            if has_manual:
                # Если updater.py новый, передаем manual=True
                Clock.schedule_once(lambda dt: check_for_updates(self.app, manual=True), 0.1)
            else:
                # Если updater.py старый, вызываем без аргумента и предупреждаем
                Clock.schedule_once(lambda dt: check_for_updates(self.app), 0.1)
                self._show_msg("Внимание", "Вы используете старую версию updater.py.\nЕсли обновлений нет, окно не появится.\n\nПожалуйста, обновите файл updater.py.")
        else:
            self._show_msg("Ошибка", "Модуль обновления (updater.py) не найден в папке с программой.")

    def _find_version_json(self):
        """Ищет version.json там же, где его ищет updater.py."""
        candidates = []
        # 1. Рядом с базой данных (основной путь updater.py)
        try:
            if config.DATA_FILE:
                net_dir = os.path.dirname(config.DATA_FILE)
                candidates.append(os.path.join(net_dir, "version.json"))
        except Exception:
            pass
        # 2. Рядом с приложением (exe / скрипт)
        try:
            if getattr(sys, 'frozen', False):
                base = os.path.dirname(sys.executable)
            else:
                base = os.path.dirname(os.path.abspath(__file__))
            candidates.append(os.path.join(base, "version.json"))
        except Exception:
            pass
        # 3. Внутри ресурсов PyInstaller (если встроили)
        try:
            meipass = getattr(sys, '_MEIPASS', None)
            if meipass:
                candidates.append(os.path.join(meipass, "version.json"))
        except Exception:
            pass

        for p in candidates:
            if p and os.path.exists(p):
                return p
        return candidates[0] if candidates else None

    def _on_show_history(self, *args):
        """Открывает окно с историей обновлений."""
        json_path = self._find_version_json()

        content = BoxLayout(orientation='vertical', spacing=8, padding=(10, 10))

        scroll = ScrollView(scroll_type=['bars'], effect_cls=NoOverscrollEffect)
        box = BoxLayout(orientation='vertical', size_hint_y=None,
                        spacing=dp(6), padding=(dp(12), dp(6)))
        box.bind(minimum_height=box.setter('height'))

        history = []
        error_msg = None

        if json_path and os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                history = data.get('history', []) or []
                # Fallback для старых version.json без поля history
                if not history and data.get('latest_version'):
                    history = [{
                        'version': data.get('latest_version', '—'),
                        'date': '—',
                        'notes': data.get('release_notes', ''),
                    }]
            except Exception as e:
                error_msg = f"Ошибка чтения version.json:\n{e}"
        else:
            error_msg = ("Файл version.json не найден.\n\n"
                         "Проверенный путь:\n" + (json_path or "—"))

        if error_msg:
            box.add_widget(Label(
                text=error_msg, color=(1, 0.55, 0.45, 1),
                font_name=FONT_NAME, font_size=dp(14),
                halign='center', valign='middle',
                size_hint_y=None, height=dp(120)))
        elif not history:
            box.add_widget(Label(
                text="История обновлений пуста.",
                color=LABEL_LIGHT, font_name=FONT_NAME,
                font_size=dp(14), halign='center', valign='middle',
                size_hint_y=None, height=dp(80)))
        else:
            for item in history:
                ver = str(item.get('version', '—'))
                date = str(item.get('date', '')).strip()
                notes = item.get('notes', '') or ''

                # Если дата есть и это не прочерк — показываем её в скобках
                if date and date != '—':
                    header_text = (f"[b][color=4da6ff]Версия {ver}[/color][/b]  "
                                   f"[color=888888]({date})[/color]")
                else:
                    header_text = f"[b][color=4da6ff]Версия {ver}[/color][/b]"

                ver_lbl = Label(
                    text=header_text,
                    markup=True, color=LABEL_LIGHT,
                    font_name=FONT_NAME, font_size=dp(15),
                    halign='left', valign='middle', size_hint_y=None)
                ver_lbl.bind(width=lambda i, v: setattr(i, 'text_size', (v, None)))
                ver_lbl.bind(texture_size=lambda i, v: setattr(i, 'height', v[1] + dp(6)))
                box.add_widget(ver_lbl)

                notes_lbl = Label(
                    text=notes if notes.strip() else '—',
                    markup=False,
                    color=(0.88, 0.88, 0.88, 1),
                    font_name=FONT_NAME, font_size=dp(13),
                    halign='left', valign='top', size_hint_y=None)
                notes_lbl.bind(width=lambda i, v: setattr(i, 'text_size', (v, None)))
                notes_lbl.bind(texture_size=lambda i, v: setattr(i, 'height', v[1]))
                box.add_widget(notes_lbl)

                sep = Label(
                    text="[color=444444]" + "─" * 70 + "[/color]",
                    markup=True, font_name=FONT_NAME,
                    font_size=dp(10), size_hint_y=None,
                    height=dp(18), halign='center', valign='middle')
                box.add_widget(sep)

        scroll.add_widget(box)
        content.add_widget(scroll)

        close_btn = HoverButton(
            text="Закрыть", size_hint_y=None, height=dp(42),
            background_color=(0.3, 0.7, 0.3, 1), color=(1, 1, 1, 1),
            font_name=FONT_NAME, bold=True)
        content.add_widget(close_btn)

        popup = Popup(
            title="История обновлений", content=content,
            size_hint=(0.75, 0.75),
            title_color=LABEL_LIGHT, title_font=FONT_NAME,
            auto_dismiss=False)

        close_btn.bind(on_press=popup.dismiss)
        try:
            bind_enter_key(popup, popup.dismiss)
        except Exception:
            pass
        popup.open()
        
    def _show_msg(self, title, text):
        content = BoxLayout(orientation='vertical', spacing=10, padding=10)
        content.add_widget(Label(text=text, color=LABEL_LIGHT, font_name=FONT_NAME, halign='center'))
        btn = HoverButton(text="ОК", size_hint_y=None, height=dp(40), font_name=FONT_NAME)
        content.add_widget(btn)
        p = Popup(title=title, content=content, size_hint=(0.5, 0.3), 
                  title_color=LABEL_LIGHT, title_font=FONT_NAME)
        btn.bind(on_press=p.dismiss)
        p.open()

    # ------------------------------------------------------------------
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ДЛЯ ТЕКСТА С РАЗМЕТКОЙ
    # ------------------------------------------------------------------
    @staticmethod
    def _mk_title(text):
        lbl = Label(text=f"[b][color=4da6ff]{text}[/color][/b]",
                    markup=True, color=config.TABLE_FG,
                    font_name=FONT_NAME, font_size=dp(22),
                    halign='center', valign='middle', size_hint_y=None)
        lbl.bind(width=lambda i, v: setattr(i, 'text_size', (v, None)))
        lbl.bind(texture_size=lambda i, v: setattr(i, 'height', v[1] + dp(10)))
        return lbl

    @staticmethod
    def _mk_h2(text):
        lbl = Label(text=f"[b][color=4da6ff]{text}[/color][/b]",
                    markup=True, color=config.TABLE_FG,
                    font_name=FONT_NAME, font_size=dp(18),
                    halign='left', valign='top', size_hint_y=None)
        lbl.bind(width=lambda i, v: setattr(i, 'text_size', (v, None)))
        lbl.bind(texture_size=lambda i, v: setattr(i, 'height', v[1] + dp(8)))
        return lbl

    @staticmethod
    def _mk_h3(text):
        lbl = Label(text=f"[b][color=ffaa00]{text}[/color][/b]",
                    markup=True, color=config.TABLE_FG,
                    font_name=FONT_NAME, font_size=dp(15),
                    halign='left', valign='top', size_hint_y=None)
        lbl.bind(width=lambda i, v: setattr(i, 'text_size', (v, None)))
        lbl.bind(texture_size=lambda i, v: setattr(i, 'height', v[1] + dp(5)))
        return lbl

    @staticmethod
    def _mk_sub(text):
        lbl = Label(text=text, markup=True, color=config.TABLE_FG,
                    font_name=FONT_NAME, font_size=dp(14),
                    halign='left', valign='top', size_hint_y=None)
        lbl.bind(width=lambda i, v: setattr(i, 'text_size', (v, None)))
        lbl.bind(texture_size=lambda i, v: setattr(i, 'height', v[1]))
        return lbl

    @staticmethod
    def _mk_p(text):
        lbl = Label(text=text, markup=True, color=config.TABLE_FG,
                    font_name=FONT_NAME, font_size=dp(14),
                    halign='left', valign='top', size_hint_y=None)
        lbl.bind(width=lambda i, v: setattr(i, 'text_size', (v, None)))
        lbl.bind(texture_size=lambda i, v: setattr(i, 'height', v[1]))
        return lbl

    @staticmethod
    def _mk_sep():
        # Визуальный разделитель
        lbl = Label(text="[color=555555]" + "─" * 80 + "[/color]",
                    markup=True, font_name=FONT_NAME, font_size=dp(12),
                    halign='center', valign='middle', size_hint_y=None, height=dp(20))
        return lbl

    def _open_github(self):
        try:
            webbrowser.open("https://github.com/Londimain/Work-schedule")
        except Exception as e:
            print("Не удалось открыть ссылку:", e)