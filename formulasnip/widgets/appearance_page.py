"""“设置 → 外观”页面与实时预览。"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from formulasnip.appearance.background_manager import (
    BackgroundImageError,
    BackgroundManager,
)
from formulasnip.appearance.background_widget import BackgroundWidget
from formulasnip.appearance.models import AppearanceSettings
from formulasnip.appearance.palette import ACCENT_PRESETS
from formulasnip.appearance.theme_manager import ThemeManager


THEME_LABELS = {
    "跟随系统": "system",
    "浅色模式": "light",
    "深色模式": "dark",
}
BACKGROUND_LABELS = {
    "填充窗口（Cover）": "cover",
    "完整显示（Contain）": "contain",
    "拉伸": "stretch",
    "居中": "center",
    "平铺": "tile",
}


class ColorSwatchButton(QAbstractButton):
    """不依赖局部 QSS 的主题色圆形按钮。"""

    def __init__(self, name: str, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.name = name
        self.color = QColor(color)
        self.setCheckable(True)
        self.setToolTip(name)
        self.setFixedSize(34, 34)
        self.setAccessibleName(f"主题色：{name}")

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(34, 34)

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(6, 6, -6, -6)
        painter.setPen(QPen(self.palette().color(self.foregroundRole()), 1))
        painter.setBrush(self.color)
        painter.drawEllipse(rect)
        if self.isChecked():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(self.color, 3))
            painter.drawEllipse(QRectF(self.rect()).adjusted(2, 2, -2, -2))


class AppearancePreview(BackgroundWidget):
    """复用实际背景绘制器的小型预览，不写入任何业务数据。"""

    def __init__(self, manager: BackgroundManager) -> None:
        super().__init__(manager)
        self.setMinimumHeight(210)
        self.setObjectName("appearancePreview")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.addStretch()
        card = QFrame()
        card.setObjectName("previewCard")
        card_layout = QVBoxLayout(card)
        title = QLabel("FormulaSnip 外观预览")
        title.setObjectName("cardTitle")
        detail = QLabel("内容卡片保持清晰，背景只作用于窗口底层。")
        detail.setObjectName("hintLabel")
        button = QPushButton("主题色按钮")
        button.setObjectName("primaryButton")
        card_layout.addWidget(title)
        card_layout.addWidget(detail)
        card_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(card)
        layout.addStretch()


class AppearanceSettingsPage(QWidget):
    """实时保存的外观设置页面。"""

    appearance_changed = Signal(object)

    def __init__(
        self,
        settings: AppearanceSettings,
        theme_manager: ThemeManager,
        background_manager: BackgroundManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.theme_manager = theme_manager
        self.background_manager = background_manager
        self._settings = settings.normalized()
        self._updating = False
        self._swatches: dict[str, ColorSwatchButton] = {}
        self._background_timer = QTimer(self)
        self._background_timer.setSingleShot(True)
        self._background_timer.setInterval(180)
        self._background_timer.timeout.connect(self._controls_changed)
        self._build_ui()
        self.set_settings(self._settings)

    @property
    def settings(self) -> AppearanceSettings:
        return self._settings

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setObjectName("appearanceScroll")
        scroll.viewport().setProperty("glassRole", "transparent")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        page = QVBoxLayout(content)
        page.setContentsMargins(4, 4, 8, 12)
        page.setSpacing(14)

        intro = QLabel("外观修改会立即预览并自动保存，不影响正在运行的公式识别。")
        intro.setObjectName("hintLabel")
        intro.setWordWrap(True)
        page.addWidget(intro)

        theme_card, theme_form = self._section("主题模式")
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(THEME_LABELS)
        self.theme_combo.currentTextChanged.connect(self._controls_changed)
        theme_form.addRow("显示模式", self.theme_combo)
        page.addWidget(theme_card)

        color_card, color_layout = self._section("主题颜色", form=False)
        hint = QLabel("主题色仅用于按钮、选中项、焦点和收藏等强调元素。")
        hint.setObjectName("hintLabel")
        hint.setWordWrap(True)
        color_layout.addWidget(hint)
        swatch_row = QHBoxLayout()
        swatch_row.setSpacing(8)
        self.swatch_group = QButtonGroup(self)
        self.swatch_group.setExclusive(True)
        for name, color in ACCENT_PRESETS.items():
            button = ColorSwatchButton(name, color)
            button.clicked.connect(
                lambda _checked=False, value=color: self._set_accent(value)
            )
            self.swatch_group.addButton(button)
            self._swatches[color.lower()] = button
            swatch_row.addWidget(button)
        swatch_row.addStretch()
        color_layout.addLayout(swatch_row)
        self.custom_color_button = QPushButton("自定义颜色…")
        self.custom_color_button.clicked.connect(self._choose_custom_color)
        color_layout.addWidget(
            self.custom_color_button, 0, Qt.AlignmentFlag.AlignLeft
        )
        page.addWidget(color_card)

        material_card, material_form = self._section("界面材质")
        self.card_opacity_slider, self.card_opacity_value = self._slider(
            30, 95, "%"
        )
        self.card_opacity_slider.valueChanged.connect(
            lambda _value: self._schedule_background_change()
        )
        material_form.addRow(
            "卡片不透明度",
            self._slider_widget(
                self.card_opacity_slider, self.card_opacity_value
            ),
        )
        material_hint = QLabel(
            "数值越低，连续背景越明显；LaTeX 编辑区会保留额外的可读性保护。"
        )
        material_hint.setObjectName("hintLabel")
        material_hint.setWordWrap(True)
        material_form.addRow("", material_hint)
        page.addWidget(material_card)

        background_card, background_form = self._section("自定义背景")
        self.background_enabled = QCheckBox("启用自定义背景")
        self.background_enabled.toggled.connect(self._controls_changed)
        background_form.addRow("背景开关", self.background_enabled)

        actions = QHBoxLayout()
        self.choose_background_button = QPushButton("选择图片…")
        self.choose_background_button.clicked.connect(self._choose_background)
        self.remove_background_button = QPushButton("移除背景图片")
        self.remove_background_button.setObjectName("dangerButton")
        self.remove_background_button.clicked.connect(self._remove_background)
        actions.addWidget(self.choose_background_button)
        actions.addWidget(self.remove_background_button)
        actions.addStretch()
        action_widget = QWidget()
        action_widget.setLayout(actions)
        background_form.addRow("背景文件", action_widget)

        self.background_name = QLabel("尚未选择背景图片")
        self.background_name.setObjectName("hintLabel")
        self.background_name.setWordWrap(True)
        background_form.addRow("当前图片", self.background_name)

        self.background_mode = QComboBox()
        self.background_mode.addItems(BACKGROUND_LABELS)
        self.background_mode.currentTextChanged.connect(self._controls_changed)
        background_form.addRow("显示方式", self.background_mode)

        self.opacity_slider, self.opacity_value = self._slider(0, 100, "%")
        self.opacity_slider.valueChanged.connect(
            lambda _value: self._schedule_background_change()
        )
        background_form.addRow("图片透明度", self._slider_widget(self.opacity_slider, self.opacity_value))

        self.overlay_slider, self.overlay_value = self._slider(0, 100, "%")
        self.overlay_slider.valueChanged.connect(
            lambda _value: self._schedule_background_change()
        )
        background_form.addRow("遮罩强度", self._slider_widget(self.overlay_slider, self.overlay_value))

        self.blur_enabled = QCheckBox("启用预处理模糊")
        self.blur_enabled.toggled.connect(self._controls_changed)
        background_form.addRow("背景模糊", self.blur_enabled)
        self.blur_slider, self.blur_value = self._slider(0, 30, "")
        self.blur_slider.valueChanged.connect(
            lambda _value: self._schedule_background_change()
        )
        background_form.addRow("模糊程度", self._slider_widget(self.blur_slider, self.blur_value))
        page.addWidget(background_card)

        preview_card, preview_layout = self._section("实时预览", form=False)
        self.preview = AppearancePreview(self.background_manager)
        preview_layout.addWidget(self.preview)
        page.addWidget(preview_card)

        reset_row = QHBoxLayout()
        reset_row.addStretch()
        self.reset_button = QPushButton("恢复默认外观")
        self.reset_button.setObjectName("dangerButton")
        self.reset_button.clicked.connect(self._reset_defaults)
        reset_row.addWidget(self.reset_button)
        page.addLayout(reset_row)
        page.addStretch()
        scroll.setWidget(content)
        root.addWidget(scroll)

    def _section(self, title: str, form: bool = True):
        frame = QFrame()
        frame.setObjectName("settingsSection")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(12)
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        if form:
            form_layout = QFormLayout()
            form_layout.setHorizontalSpacing(18)
            form_layout.setVerticalSpacing(12)
            form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
            layout.addLayout(form_layout)
            return frame, form_layout
        return frame, layout

    def _slider(self, minimum: int, maximum: int, suffix: str):
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        label = QLabel()
        label.setObjectName("valueLabel")
        label.setMinimumWidth(46)
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        slider.valueChanged.connect(lambda value: label.setText(f"{value}{suffix}"))
        return slider, label

    @staticmethod
    def _slider_widget(slider: QSlider, label: QLabel) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(slider, 1)
        layout.addWidget(label)
        return widget

    def set_settings(self, settings: AppearanceSettings) -> None:
        self._updating = True
        self._settings = settings.normalized()
        try:
            self.theme_combo.setCurrentText(
                next(label for label, value in THEME_LABELS.items() if value == self._settings.theme_mode)
            )
            for color, button in self._swatches.items():
                button.setChecked(color == self._settings.accent_color)
            self.card_opacity_slider.setValue(self._settings.card_opacity)
            self.card_opacity_value.setText(f"{self._settings.card_opacity}%")
            self.background_enabled.setChecked(self._settings.background_enabled)
            self.background_mode.setCurrentText(
                next(label for label, value in BACKGROUND_LABELS.items() if value == self._settings.background_mode)
            )
            self.opacity_slider.setValue(self._settings.background_opacity)
            self.opacity_value.setText(f"{self._settings.background_opacity}%")
            self.overlay_slider.setValue(self._settings.background_overlay)
            self.overlay_value.setText(f"{self._settings.background_overlay}%")
            self.blur_enabled.setChecked(self._settings.background_blur_enabled)
            self.blur_slider.setValue(self._settings.background_blur_radius)
            self.blur_value.setText(str(self._settings.background_blur_radius))
            resolved = self.background_manager.resolve(self._settings.background_path)
            self.background_name.setText(
                resolved.name if resolved and resolved.is_file() else "尚未选择背景图片"
            )
            self.remove_background_button.setEnabled(bool(resolved and resolved.is_file()))
            self._refresh_enabled_state()
            self.preview.apply_appearance(self._settings, self.theme_manager.palette)
        finally:
            self._updating = False

    def _controls_changed(self, *_args) -> None:
        if self._updating:
            return
        self._settings = replace(
            self._settings,
            theme_mode=THEME_LABELS[self.theme_combo.currentText()],
            card_opacity=self.card_opacity_slider.value(),
            background_enabled=self.background_enabled.isChecked(),
            background_mode=BACKGROUND_LABELS[self.background_mode.currentText()],
            background_opacity=self.opacity_slider.value(),
            background_overlay=self.overlay_slider.value(),
            background_blur_enabled=self.blur_enabled.isChecked(),
            background_blur_radius=self.blur_slider.value(),
        ).normalized()
        self._publish()

    def _schedule_background_change(self) -> None:
        if not self._updating:
            self._background_timer.start()

    def _set_accent(self, color: str) -> None:
        if self._updating:
            return
        self._settings = replace(self._settings, accent_color=color).normalized()
        self._publish()

    def _choose_custom_color(self) -> None:
        selected = QColorDialog.getColor(
            QColor(self._settings.accent_color), self, "选择 FormulaSnip 主题色"
        )
        if not selected.isValid():
            return
        self._settings = replace(
            self._settings,
            accent_color=selected.name(QColor.NameFormat.HexRgb),
        ).normalized()
        self._publish()

    def _choose_background(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self,
            "选择 FormulaSnip 背景图片",
            str(Path.home()),
            "图片文件 (*.jpg *.jpeg *.png *.webp *.bmp)",
        )
        if not path:
            return
        try:
            relative = self.background_manager.import_background(
                path, self._settings.background_path
            )
        except BackgroundImageError as exc:
            QMessageBox.warning(self, "无法使用背景图片", str(exc))
            return
        self._settings = replace(
            self._settings, background_path=relative, background_enabled=True
        ).normalized()
        self.set_settings(self._settings)
        self._publish()

    def _remove_background(self) -> None:
        if not self._settings.background_path:
            return
        answer = QMessageBox.question(
            self,
            "移除背景图片",
            "确定移除 FormulaSnip 保存的背景副本吗？不会删除你原来的图片。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.background_manager.remove_background(self._settings.background_path)
        except BackgroundImageError as exc:
            QMessageBox.warning(self, "无法移除背景图片", str(exc))
            return
        self._settings = replace(
            self._settings, background_path="", background_enabled=False
        ).normalized()
        self.set_settings(self._settings)
        self._publish()

    def _reset_defaults(self) -> None:
        answer = QMessageBox.question(
            self,
            "恢复默认外观",
            "确定恢复默认外观设置吗？背景副本会保留，可稍后重新启用。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._settings = AppearanceSettings.defaults_preserving_background(
            self._settings.background_path
        )
        self.set_settings(self._settings)
        self._publish()

    def _publish(self) -> None:
        self._refresh_enabled_state()
        self.appearance_changed.emit(self._settings)
        self.set_settings(self._settings)

    def _refresh_enabled_state(self) -> None:
        resolved = self.background_manager.resolve(self._settings.background_path)
        has_background = bool(resolved and resolved.is_file())
        self.background_enabled.setEnabled(has_background)
        for widget in (
            self.background_mode,
            self.opacity_slider,
            self.overlay_slider,
            self.blur_enabled,
        ):
            widget.setEnabled(has_background and self.background_enabled.isChecked())
        self.blur_slider.setEnabled(
            has_background
            and self.background_enabled.isChecked()
            and self.blur_enabled.isChecked()
        )
