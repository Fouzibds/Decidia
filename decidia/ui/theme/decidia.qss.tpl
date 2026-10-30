/* Base */

QWidget {
    font-family: @font.family;
    font-size: @font.size.body;
    color: @color.text.primary;
}

QMainWindow, QWidget#Page, QDialog, QTabWidget > QStackedWidget > QWidget {
    background: @color.bg.app;
}

QFrame[role="card"] {
    background: @color.bg.surface;
    border: 1px solid @color.border.default;
    border-radius: @radius.lg;
}

QFrame[role="card"][recommended="true"] {
    background: @color.accent.decision-subtle;
    border-color: @color.accent.decision-border;
}

QFrame[role="separator"] {
    background: @color.border.default;
    border: none;
    max-height: 1px;
}

QWidget#Overlay {
    background: @color.bg.overlay;
}

/* Typographie */

QLabel {
    background: transparent;
}

QLabel[type="display"] {
    font-size: @font.size.display;
    font-weight: @font.weight.semibold;
}

QLabel[type="h1"] {
    font-size: @font.size.h1;
    font-weight: @font.weight.semibold;
}

QLabel[type="h2"] {
    font-size: @font.size.h2;
    font-weight: @font.weight.semibold;
}

QLabel[type="body-strong"] {
    font-weight: @font.weight.semibold;
}

QLabel[type="label"] {
    color: @color.text.secondary;
    font-size: @font.size.small;
    font-weight: @font.weight.medium;
}

QLabel[type="small"] {
    color: @color.text.muted;
    font-size: @font.size.small;
}

QLabel[type="overline"] {
    color: @color.text.muted;
    font-size: @font.size.overline;
    font-weight: @font.weight.semibold;
}

QLabel[type="link"] {
    color: @color.text.link;
}

QLabel[type="mono"] {
    font-family: @font.family.mono;
    font-size: @font.size.small;
}

/* Barre latérale : zone sombre dans les deux thèmes */

#Sidebar {
    background: @color.sidebar.bg;
    border-right: 1px solid @color.sidebar.border;
}

#Sidebar QLabel {
    color: @color.sidebar.text-secondary;
}

#Sidebar QLabel[type="overline"] {
    color: @color.sidebar.text-muted;
}

#Sidebar QFrame[role="separator"] {
    background: @color.sidebar.line;
}

#Sidebar QPushButton[role="nav"] {
    min-height: 36px;
    padding: 0 11px;
    border: none;
    border-radius: @radius.md;
    background: transparent;
    color: @color.sidebar.text-secondary;
    font-weight: @font.weight.regular;
    text-align: left;
}

#Sidebar QPushButton[role="nav"]:hover {
    background: @color.sidebar.hover;
}

#Sidebar QPushButton[role="nav"]:checked {
    background: @color.sidebar.active;
    color: @color.sidebar.text;
    font-weight: @font.weight.semibold;
}

#Sidebar QPushButton[role="nav"]:disabled {
    background: transparent;
    color: @color.sidebar.text-muted;
}

#Sidebar QPushButton[role="nav"]:focus {
    border: 2px solid @color.sidebar.accent;
    padding: 0 9px;
}

#Sidebar QPushButton[role="nav"][collapsed="true"],
#Sidebar QPushButton[role="nav"][collapsed="true"]:focus {
    padding: 0;
    text-align: center;
}

/* Barres de l'application */

#TopBar {
    background: @color.bg.surface;
    border-bottom: 1px solid @color.border.default;
    min-height: @size.topbar;
    max-height: @size.topbar;
}

#StepFooter {
    background: @color.bg.surface;
    border-top: 1px solid @color.border.default;
    min-height: @size.footer;
    max-height: @size.footer;
}

QStatusBar {
    background: @color.bg.surface;
    border-top: 1px solid @color.border.default;
    color: @color.text.muted;
    font-size: @font.size.small;
    min-height: @size.statusbar;
    max-height: @size.statusbar;
}

QStatusBar::item {
    border: none;
}

QStatusBar QPushButton, QStatusBar QPushButton:focus {
    min-height: 20px;
    max-height: 20px;
    padding: 0 4px;
    border: none;
    font-size: @font.size.small;
}

QMenuBar {
    background: @color.bg.surface;
    border-bottom: 1px solid @color.border.default;
}

QMenuBar::item {
    padding: @space.1 @space.3;
    border-radius: @radius.sm;
    background: transparent;
}

QMenuBar::item:selected {
    background: @color.bg.hover;
}

QMenu {
    padding: @space.1;
    background: @color.bg.surface;
    border: 1px solid @color.border.default;
    border-radius: @radius.md;
}

QMenu::item {
    padding: @space.1 @space.2;
    min-height: 20px;
    border-radius: @radius.sm;
}

QMenu::item:selected {
    background: @color.bg.selected;
}

QMenu::item:disabled {
    color: @color.text.disabled;
}

QMenu::separator {
    height: 1px;
    margin: @space.1 0;
    background: @color.border.default;
}

/* Boutons : les hauteurs incluent 2 px de bordure */

QPushButton, QToolButton {
    min-height: 30px;
    padding: 0 @space.3;
    border: 1px solid @color.border.strong;
    border-radius: @radius.md;
    background: @color.bg.surface;
    color: @color.text.primary;
    font-weight: @font.weight.medium;
}

QPushButton:hover, QToolButton:hover {
    background: @color.bg.hover;
}

QPushButton:pressed, QToolButton:pressed {
    background: @color.bg.pressed;
    border-color: @color.border.control;
}

QPushButton:disabled, QToolButton:disabled {
    color: @color.text.disabled;
    border-color: @color.border.default;
}

QPushButton:focus, QToolButton:focus {
    border: 2px solid @color.border.focus;
    padding: 0 11px;
}

QPushButton[size="sm"] {
    min-height: 26px;
    padding: 0 10px;
    font-size: @font.size.small;
}

QPushButton[size="lg"] {
    min-height: 38px;
    padding: 0 @space.4;
    font-size: 14px;
}

QPushButton[variant="primary"] {
    background: @color.accent.decision;
    border-color: @color.accent.decision;
    color: @color.text.on-accent;
    font-weight: @font.weight.semibold;
}

QPushButton[variant="primary"]:hover {
    background: @color.accent.decision-hover;
    border-color: @color.accent.decision-hover;
}

QPushButton[variant="primary"]:pressed {
    background: @color.accent.decision-pressed;
    border-color: @color.accent.decision-pressed;
}

QPushButton[variant="primary"]:disabled {
    background: @color.bg.sunken;
    border-color: @color.border.default;
    color: @color.text.disabled;
}

QPushButton[variant="primary"]:focus {
    border: 2px solid @color.border.focus;
}

QPushButton[variant="ghost"] {
    padding: 0 10px;
    border-color: transparent;
    background: transparent;
    color: @color.text.secondary;
}

QPushButton[variant="ghost"]:hover {
    background: @color.bg.hover;
    color: @color.text.primary;
}

QPushButton[variant="ghost"]:pressed {
    background: @color.bg.pressed;
    border-color: transparent;
    color: @color.text.primary;
}

QPushButton[variant="ghost"]:disabled {
    color: @color.text.disabled;
}

QPushButton[variant="ghost"]:focus {
    border: 2px solid @color.border.focus;
    padding: 0 9px;
}

QPushButton[variant="danger"] {
    background: @color.status.error.fg;
    border-color: @color.status.error.fg;
    color: @color.text.on-danger;
    font-weight: @font.weight.semibold;
}

QPushButton[variant="danger"]:hover {
    background: @color.status.error.hover;
    border-color: @color.status.error.hover;
}

QPushButton[variant="danger"]:pressed {
    background: @color.status.error.pressed;
    border-color: @color.status.error.pressed;
}

QPushButton[variant="danger"]:disabled {
    background: @color.bg.sunken;
    border-color: @color.border.default;
    color: @color.text.disabled;
}

QPushButton[variant="danger"]:focus {
    border: 2px solid @color.border.focus;
}

QPushButton[variant="icon"] {
    min-width: @size.control.md;
    max-width: @size.control.md;
    min-height: @size.control.md;
    max-height: @size.control.md;
    padding: 0;
    border: none;
    background: transparent;
    color: @color.text.secondary;
}

QPushButton[variant="icon"]:hover {
    background: @color.bg.hover;
    color: @color.text.primary;
}

QPushButton[variant="icon"]:focus {
    border: 2px solid @color.border.focus;
}

/* Contrôle segmenté et bascule de sens */

QFrame[role="segmented"] {
    padding: 2px;
    border-radius: @radius.lg;
    background: @color.bg.sunken;
}

QPushButton[variant="segment"] {
    min-height: @size.control.sm;
    padding: 0 @space.3;
    border: none;
    border-radius: @radius.md;
    background: transparent;
    color: @color.text.secondary;
    font-size: @font.size.small;
}

QPushButton[variant="segment"]:checked {
    background: @color.bg.surface;
    color: @color.text.primary;
    font-weight: @font.weight.semibold;
}

QPushButton[variant="segment"][size="sm"] {
    min-height: 26px;
    max-height: 22px;
    padding: 0 4px;
}

QPushButton[variant="direction"] {
    min-width: 48px;
    max-width: 48px;
    min-height: 26px;
    padding: 0;
    border: 1px solid @color.border.strong;
    border-radius: 0;
    background: transparent;
    color: @color.text.muted;
    font-size: @font.size.small;
    font-weight: @font.weight.semibold;
}

QPushButton[variant="direction"]:checked {
    background: @color.bg.inverse;
    color: @color.text.inverse;
}

/* Champs */

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    min-height: 30px;
    padding: 0 @space.3;
    border: 1px solid @color.border.strong;
    border-radius: @radius.md;
    background: @color.bg.surface;
    color: @color.text.primary;
    selection-background-color: @color.bg.selected;
    selection-color: @color.text.primary;
    placeholder-text-color: @color.text.muted;
}

QTextEdit, QPlainTextEdit {
    padding: @space.2 @space.3;
    border: 1px solid @color.border.strong;
    border-radius: @radius.md;
    background: @color.bg.surface;
    color: @color.text.primary;
    selection-background-color: @color.bg.selected;
    selection-color: @color.text.primary;
}

QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 2px solid @color.border.focus;
    padding: 0 11px;
}

QTextEdit:focus, QPlainTextEdit:focus {
    border: 2px solid @color.border.focus;
    padding: 7px 11px;
}

QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled,
QTextEdit:disabled, QPlainTextEdit:disabled {
    border-color: @color.border.default;
    background: @color.bg.sunken;
    color: @color.text.disabled;
}

QLineEdit[state="error"], QSpinBox[state="error"], QDoubleSpinBox[state="error"],
QComboBox[state="error"], QTextEdit[state="error"], QPlainTextEdit[state="error"] {
    border-color: @color.status.error.fg;
}

QLineEdit[state="warning"], QSpinBox[state="warning"], QDoubleSpinBox[state="warning"],
QComboBox[state="warning"], QTextEdit[state="warning"], QPlainTextEdit[state="warning"] {
    border-color: @color.status.warning.fg;
}

QComboBox::drop-down {
    width: 26px;
    border: none;
    background: transparent;
}

QComboBox::down-arrow {
    width: 16px;
    height: 16px;
    image: url(__THEME_ASSETS__/chevron-down.svg);
}

QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {
    width: 22px;
    border: none;
    background: transparent;
}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    width: 12px;
    height: 12px;
    image: url(__THEME_ASSETS__/chevron-up.svg);
}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    width: 12px;
    height: 12px;
    image: url(__THEME_ASSETS__/chevron-down.svg);
}

QComboBox QAbstractItemView {
    padding: @space.1;
    border: 1px solid @color.border.default;
    border-radius: @radius.md;
    background: @color.bg.surface;
    selection-background-color: @color.bg.selected;
    selection-color: @color.text.primary;
    outline: none;
}

QCheckBox {
    spacing: @space.2;
    background: transparent;
}

QCheckBox:disabled {
    color: @color.text.disabled;
}

QCheckBox::indicator {
    width: 13px;
    height: 13px;
    border: 1.5px solid @color.border.control;
    border-radius: @radius.sm;
    background: @color.bg.surface;
}

QCheckBox::indicator:checked, QCheckBox::indicator:indeterminate,
QTableView::indicator:checked {
    border-color: @color.text.primary;
    background: @color.text.primary;
    image: url(__THEME_ASSETS__/check.svg);
}

QCheckBox::indicator:indeterminate {
    image: url(__THEME_ASSETS__/minus.svg);
}

QTableView::indicator {
    width: 13px;
    height: 13px;
    border: 1.5px solid @color.border.control;
    border-radius: @radius.sm;
    background: @color.bg.surface;
}

QCheckBox::indicator:disabled {
    border-color: @color.border.default;
    background: @color.bg.sunken;
}

/* Curseur et barre de progression */

QSlider::groove:horizontal {
    height: 4px;
    border-radius: 2px;
    background: @color.neutral.data-subtle;
}

QSlider::sub-page:horizontal {
    border-radius: 2px;
    background: @color.text.primary;
}

QSlider::handle:horizontal {
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border: 1px solid @color.border.control;
    border-radius: 8px;
    background: @color.bg.surface;
}

QSlider::handle:horizontal:focus {
    border: 2px solid @color.border.focus;
}

QProgressBar {
    max-height: 6px;
    border: none;
    border-radius: 3px;
    background: @color.neutral.data-subtle;
    text-align: center;
}

QProgressBar::chunk {
    border-radius: 3px;
    background: @color.text.primary;
}

QProgressBar[state="success"]::chunk {
    background: @color.status.success.fg;
}

/* Onglets */

QTabWidget::pane {
    border: none;
    border-top: 1px solid @color.border.default;
}

QTabBar {
    background: transparent;
}

QTabBar::tab {
    height: 38px;
    margin-right: 24px;
    padding: 0;
    border: none;
    border-bottom: 2px solid transparent;
    background: transparent;
    color: @color.text.secondary;
    font-weight: @font.weight.medium;
}

QTabBar::tab:hover {
    border-bottom-color: @color.border.strong;
    color: @color.text.primary;
}

QTabBar::tab:selected {
    border-bottom-color: @color.text.primary;
    color: @color.text.primary;
    font-weight: @font.weight.semibold;
}

QTabBar::tab:disabled {
    color: @color.text.disabled;
}

/* Tableaux : les hauteurs de ligne se règlent sur l'en-tête vertical, et les
   statuts des cellules sur un délégué qui lit les mêmes jetons. */

QTableView, QTableWidget {
    border: 1px solid @color.border.default;
    border-radius: @radius.lg;
    background: @color.bg.surface;
    gridline-color: @color.border.subtle;
    selection-background-color: @color.bg.selected;
    selection-color: @color.text.primary;
    outline: none;
}

QTableView::item, QTableWidget::item {
    padding: 0 @space.3;
    border-bottom: 1px solid @color.border.subtle;
}

QTableView::item:hover, QTableWidget::item:hover {
    background: @color.bg.hover;
}

QTableView::item:selected, QTableWidget::item:selected {
    background: @color.bg.selected;
    color: @color.text.primary;
}

QHeaderView {
    background: @color.bg.surface-alt;
}

#MatrixGrid QHeaderView::section:horizontal {
    padding: 0 @space.2;
}

QHeaderView::section {
    min-height: @size.header.table;
    padding: 0 @space.3;
    border: none;
    border-bottom: 1px solid @color.border.default;
    background: @color.bg.surface-alt;
    color: @color.text.muted;
    font-size: @font.size.small;
    font-weight: @font.weight.medium;
}

QTableCornerButton::section {
    border: none;
    border-bottom: 1px solid @color.border.default;
    background: @color.bg.surface-alt;
}

/* Badges de statut */

QLabel[role="badge"] {
    min-height: 22px;
    max-height: 22px;
    padding: 0 @space.2;
    border-radius: @radius.sm;
    background: @color.bg.sunken;
    color: @color.text.secondary;
    font-size: @font.size.small;
    font-weight: @font.weight.semibold;
}

QLabel[role="badge"][state="success"] {
    background: @color.status.success.bg;
    color: @color.status.success.fg;
}

QLabel[role="badge"][state="warning"] {
    background: @color.status.warning.bg;
    color: @color.status.warning.fg;
}

QLabel[role="badge"][state="error"] {
    background: @color.status.error.bg;
    color: @color.status.error.fg;
}

QLabel[role="badge"][state="progress"] {
    border: 1px solid @color.accent.decision-border;
    background: @color.accent.decision-subtle;
    color: @color.text.primary;
}

/* Bandeaux de message */

QFrame[role="banner"][state="success"] {
    border: 1px solid @color.status.success.border;
    border-radius: @radius.md;
    background: @color.status.success.bg;
}

QFrame[role="banner"][state="warning"] {
    border: 1px solid @color.status.warning.border;
    border-radius: @radius.md;
    background: @color.status.warning.bg;
}

QFrame[role="banner"][state="error"] {
    border: 1px solid @color.status.error.border;
    border-radius: @radius.md;
    background: @color.status.error.bg;
}

/* Barres de défilement */

QScrollArea {
    border: none;
    background: transparent;
}

QScrollBar:vertical {
    width: 10px;
    margin: 0;
    border: none;
    background: transparent;
}

QScrollBar:horizontal {
    height: 10px;
    margin: 0;
    border: none;
    background: transparent;
}

QScrollBar::handle:vertical {
    min-height: 24px;
    border-radius: 4px;
    margin: 1px;
    background: @color.border.strong;
}

QScrollBar::handle:horizontal {
    min-width: 24px;
    border-radius: 4px;
    margin: 1px;
    background: @color.border.strong;
}

QScrollBar::handle:hover {
    background: @color.border.control;
}

QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {
    width: 0;
    height: 0;
    background: transparent;
}

/* Infobulles */

QToolTip {
    padding: 6px 10px;
    border: none;
    background: @color.tooltip.bg;
    color: @color.tooltip.text;
    font-size: @font.size.small;
}

/* Coquille et écrans */

QLabel[role="kbd"] {
    padding: 0 5px;
    border: 1px solid @color.border.default;
    border-radius: @radius.sm;
    color: @color.text.muted;
    font-size: @font.size.overline;
}

#Sidebar QLabel#Brand {
    color: @color.sidebar.text;
    font-size: 17px;
    font-weight: @font.weight.semibold;
}

#Sidebar QPushButton[role="nav"][state="error"] {
    color: @color.sidebar.text-secondary;
}

QFrame[role="panel"] {
    background: @color.bg.surface-alt;
    border: 1px solid @color.border.default;
    border-radius: @radius.md;
}

QFrame[role="info"] {
    background: @color.bg.surface-alt;
    border-radius: @radius.md;
}

QFrame[role="dashed"] {
    background: transparent;
    border: 1px dashed @color.border.strong;
    border-radius: @radius.lg;
}

QFrame[role="hero"] {
    background: @color.accent.decision-subtle;
    border: 1px solid @color.accent.decision-border;
    border-left: 4px solid @color.accent.decision;
    border-radius: @radius.lg;
}

QFrame[role="tile"] {
    background: @color.accent.decision;
    border-radius: @radius.lg;
}

QFrame[role="tile"] QLabel {
    color: @color.text.on-accent;
}

QFrame[role="clickable"] {
    background: @color.bg.surface;
    border: 1px solid @color.border.default;
    border-radius: @radius.lg;
}

QFrame[role="clickable"]:hover {
    background: @color.bg.hover;
}

QLabel[state="error"] {
    color: @color.status.error.fg;
}

QLabel[state="warning"] {
    color: @color.status.warning.fg;
}

QLabel[state="success"] {
    color: @color.status.success.fg;
}

QListWidget {
    border: none;
    background: transparent;
    outline: none;
}

QListWidget::item {
    padding: @space.2;
    border-bottom: 1px solid @color.border.subtle;
}

QListWidget::item:selected {
    background: @color.bg.selected;
    color: @color.text.primary;
}

QTreeWidget {
    border: none;
    background: transparent;
    outline: none;
}

QTreeWidget::item:selected {
    background: @color.bg.selected;
    color: @color.text.primary;
}

QGraphicsView {
    border: 1px solid @color.border.default;
    border-radius: @radius.md;
    background: @color.bg.surface-alt;
}
