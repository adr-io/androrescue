"""Zusammensetzung der Oberfläche aus den Tab-Mixins."""

from __future__ import annotations

from .base import AppBase
from .check_tab import CheckMixin
from .overview import OverviewMixin
from .reports_tab import ReportsMixin
from .rescue_tab import RescueMixin
from .tools_tab import ToolsMixin


class App(OverviewMixin, RescueMixin, CheckMixin, ToolsMixin, ReportsMixin, AppBase):
    """AndroRescue-Hauptfenster."""
