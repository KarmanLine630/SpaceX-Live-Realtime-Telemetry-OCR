#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""视频截取（仅数字）模式的实时多通道图表。"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from datetime import datetime

DEFAULT_LINE_COLORS = ("#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd")
DEFAULT_BG_COLOR = "#ffffff"
CHART_SCREEN_WIDTH_RATIO = 0.30
CHART_MIN_WIDTH = 300
CHART_SCREEN_HEIGHT_RATIO = 0.92


@dataclass
class ChartChannelConfig:
    title: str = ""
    legend: str = ""
    xlabel: str = ""
    ylabel: str = ""
    bg_color: str = DEFAULT_BG_COLOR
    line_color: str = ""


@dataclass
class ChartSetup:
    enabled: bool = True
    channels: list[ChartChannelConfig] = field(default_factory=list)


def default_channel_configs(count: int) -> list[ChartChannelConfig]:
    return [
        ChartChannelConfig(
            line_color=DEFAULT_LINE_COLORS[i % len(DEFAULT_LINE_COLORS)]
        )
        for i in range(count)
    ]


def parse_timestamp(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S.%f")


def parse_region_numeric(text: str) -> float | None:
    numbers = re.findall(r"[-+]?\d+(?:\.\d+)?", text or "")
    if not numbers:
        return None
    try:
        return float(numbers[0])
    except ValueError:
        return None


def show_chart_config_dialog(region_count: int, parent=None) -> ChartSetup | None:
    """配置各通道图表样式；返回 None 表示取消整个流程。

    当 parent 传入时（嵌入到已有的 GUI 中），使用 Toplevel + wait_window；
    否则（独立运行）使用 Tk + mainloop。
    """
    import tkinter as tk
    from tkinter import colorchooser, messagebox, ttk

    setup = ChartSetup(enabled=True, channels=default_channel_configs(region_count))
    result: list[ChartSetup | None] = [None]

    if parent is not None:
        root = tk.Toplevel(parent)
    else:
        root = tk.Tk()
    root.title("实时图表配置")
    root.geometry("520x560")
    root.resizable(True, True)

    notebook = ttk.Notebook(root)
    notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

    entries: list[dict[str, tk.Variable]] = []

    def pick_color(var: tk.StringVar) -> None:
        current = var.get().strip() or DEFAULT_BG_COLOR
        color = colorchooser.askcolor(color=current, title="选择颜色")
        if color[1]:
            var.set(color[1])

    for i in range(region_count):
        frame = ttk.Frame(notebook, padding=10)
        notebook.add(frame, text=f"通道 {i + 1}")

        cfg = setup.channels[i]
        vars_map = {
            "title": tk.StringVar(value=cfg.title),
            "legend": tk.StringVar(value=cfg.legend),
            "xlabel": tk.StringVar(value=cfg.xlabel),
            "ylabel": tk.StringVar(value=cfg.ylabel),
            "bg_color": tk.StringVar(value=cfg.bg_color),
            "line_color": tk.StringVar(value=cfg.line_color),
        }
        entries.append(vars_map)

        rows = [
            ("图表标题", "title", False),
            ("图例名称", "legend", False),
            ("横坐标名称", "xlabel", False),
            ("纵坐标名称", "ylabel", False),
            ("背景颜色", "bg_color", True),
            ("曲线颜色", "line_color", True),
        ]
        for row, (label, key, is_color) in enumerate(rows):
            ttk.Label(frame, text=label + "：").grid(
                row=row, column=0, sticky=tk.W, pady=4
            )
            ttk.Entry(frame, textvariable=vars_map[key], width=28).grid(
                row=row, column=1, sticky=tk.EW, padx=(6, 4), pady=4
            )
            if is_color:
                ttk.Button(
                    frame,
                    text="选色",
                    command=lambda v=vars_map[key]: pick_color(v),
                ).grid(row=row, column=2, pady=4)
        frame.columnconfigure(1, weight=1)

    hint = ttk.Label(
        root,
        text="留空则使用默认样式；仅视频截取 + 仅数字模式启用实时图表。",
        wraplength=480,
    )
    hint.pack(fill=tk.X, padx=8, pady=(0, 4))

    btn_frame = ttk.Frame(root)
    btn_frame.pack(fill=tk.X, padx=8, pady=8)

    def collect_configs() -> list[ChartChannelConfig]:
        configs: list[ChartChannelConfig] = []
        for i, vars_map in enumerate(entries):
            line = vars_map["line_color"].get().strip()
            if not line:
                line = DEFAULT_LINE_COLORS[i % len(DEFAULT_LINE_COLORS)]
            bg = vars_map["bg_color"].get().strip() or DEFAULT_BG_COLOR
            configs.append(
                ChartChannelConfig(
                    title=vars_map["title"].get().strip(),
                    legend=vars_map["legend"].get().strip(),
                    xlabel=vars_map["xlabel"].get().strip(),
                    ylabel=vars_map["ylabel"].get().strip(),
                    bg_color=bg,
                    line_color=line,
                )
            )
        return configs

    def on_start() -> None:
        result[0] = ChartSetup(enabled=True, channels=collect_configs())
        root.destroy()

    def on_skip() -> None:
        result[0] = ChartSetup(enabled=False, channels=collect_configs())
        root.destroy()

    def on_cancel() -> None:
        if messagebox.askyesno("确认", "确定取消并退出？"):
            result[0] = None
            root.destroy()

    ttk.Button(btn_frame, text="开始采集（含图表）", command=on_start).pack(
        side=tk.LEFT, padx=4
    )
    ttk.Button(btn_frame, text="跳过图表", command=on_skip).pack(side=tk.LEFT, padx=4)
    ttk.Button(btn_frame, text="取消", command=on_cancel).pack(side=tk.RIGHT, padx=4)

    root.mainloop() if parent is None else parent.wait_window(root)
    return result[0]


def place_chart_window_left(fig, channel_count: int) -> None:
    """将图表窗口缩窄并贴靠屏幕左侧。"""
    manager = fig.canvas.manager
    win = getattr(manager, "window", None)
    if win is None:
        return

    try:
        win.update_idletasks()
        screen_w = int(win.winfo_screenwidth())
        screen_h = int(win.winfo_screenheight())
        chart_w = max(CHART_MIN_WIDTH, int(screen_w * CHART_SCREEN_WIDTH_RATIO))
        chart_h = max(320, int(screen_h * CHART_SCREEN_HEIGHT_RATIO))
        per_channel = max(2.0, min(2.6, chart_h / max(channel_count, 1) / 100))
        fig.set_size_inches(chart_w / fig.dpi, per_channel * channel_count)
        win.wm_geometry(f"{chart_w}x{chart_h}+0+0")
        fig.tight_layout()
        fig.canvas.draw_idle()
    except Exception:
        pass


class RealtimeChartManager:
    """每个通道独立子图，采集线程通过 add_sample 追加数据点。"""

    def __init__(self, configs: list[ChartChannelConfig]) -> None:
        import matplotlib

        matplotlib.use("TkAgg")
        import matplotlib.dates as mdates
        import matplotlib.pyplot as plt

        self._mdates = mdates
        self._plt = plt
        self._lock = threading.Lock()
        self._closed = False
        self.configs = configs
        n = len(configs)

        self.fig, axes = plt.subplots(
            n, 1, figsize=(4.2, max(2.2 * n, 3.0)), squeeze=False
        )
        self.fig.canvas.manager.set_window_title("OCR 实时数据图表")
        self.axes = list(axes.flat)
        self.times: list[list[datetime]] = [[] for _ in range(n)]
        self.values: list[list[float]] = [[] for _ in range(n)]
        self.lines = []
        self.chart_sources = list(range(n))

        for i, (ax, cfg) in enumerate(zip(self.axes, configs)):
            ax.set_facecolor(cfg.bg_color)
            if cfg.title:
                ax.set_title(cfg.title, fontsize=11)
            if cfg.xlabel:
                ax.set_xlabel(cfg.xlabel)
            if cfg.ylabel:
                ax.set_ylabel(cfg.ylabel)
            (line,) = ax.plot(
                [],
                [],
                color=cfg.line_color,
                linewidth=1.8,
                label=cfg.legend or None,
            )
            if cfg.legend:
                ax.legend(loc="upper left", fontsize=9)
            ax.grid(True, linestyle="--", alpha=0.35)
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
            self.lines.append(line)

        self.fig.autofmt_xdate()
        self.fig.tight_layout()
        plt.show(block=False)
        place_chart_window_left(self.fig, n)
        plt.pause(0.05)
        self._tk_window = self.fig.canvas.manager.window

    def get_tk_window(self):
        return getattr(self, "_tk_window", None)

    def add_sample(self, timestamp: str, region_texts: list[str], flush_gui: bool = True) -> None:
        """按默认顺序：区域 i -> 图表 i。"""
        sources = list(range(min(len(region_texts), len(self.configs))))
        self.add_sample_mapped(timestamp, region_texts, sources, flush_gui=flush_gui)

    def add_sample_mapped(
        self,
        timestamp: str,
        region_texts: list[str],
        chart_sources: list[int],
        flush_gui: bool = True,
    ) -> None:
        """按映射将识别框数据写入对应图表，历史数据保留。

        flush_gui=False 用于嵌入到已有 GUI 事件循环的场景
        （避免 plt.pause 引发重入事件循环导致死锁）。
        """
        if self._closed:
            return
        try:
            dt = parse_timestamp(timestamp)
        except ValueError:
            return

        with self._lock:
            updated = False
            for chart_idx, region_idx in enumerate(chart_sources):
                if chart_idx >= len(self.configs):
                    break
                if region_idx < 0 or region_idx >= len(region_texts):
                    continue
                val = parse_region_numeric(region_texts[region_idx])
                if val is None:
                    continue
                self.times[chart_idx].append(dt)
                self.values[chart_idx].append(val)
                x = self._mdates.date2num(self.times[chart_idx])
                self.lines[chart_idx].set_data(x, self.values[chart_idx])
                ax = self.axes[chart_idx]
                ax.relim()
                ax.autoscale_view()
                updated = True

            if updated:
                self.fig.canvas.draw_idle()
                if flush_gui:
                    self.fig.canvas.flush_events()
                    self._plt.pause(0.001)

    def update_mapping(self, chart_sources: list[int], region_count: int) -> None:
        """更新映射关系，不清空已有曲线数据。"""
        with self._lock:
            self.chart_sources = chart_sources[:]
            for chart_idx, region_idx in enumerate(chart_sources):
                if chart_idx >= len(self.axes):
                    break
                cfg = self.configs[chart_idx]
                region_label = (
                    f"区域{region_idx + 1}" if 0 <= region_idx < region_count else "未映射"
                )
                title = cfg.title or f"图表{chart_idx + 1} ← {region_label}"
                self.axes[chart_idx].set_title(title, fontsize=11)
            self.fig.canvas.draw_idle()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._plt.close(self.fig)
        except Exception:
            pass

    def keep_open(self) -> None:
        """采集结束后保持窗口，供用户查看。"""
        print("实时图表窗口保持打开，关闭图表窗口即可。")


def show_chart_mapping_terminal(
    chart_count: int,
    region_count: int,
    current_sources: list[int],
) -> list[int] | None:
    """在终端中配置图表与识别框的映射（避免与 matplotlib 窗口冲突）。"""
    mapping = [
        current_sources[i] if i < len(current_sources) else i
        for i in range(chart_count)
    ]
    for i in range(chart_count):
        mapping[i] = max(0, min(mapping[i], region_count - 1))

    print()
    print("=" * 50)
    print("  图表通道映射设置（终端）")
    print("=" * 50)
    print("  为每个图表输入对应的识别框编号")
    print(f"  识别框可选: 1 ~ {region_count}")
    print("  直接按 Enter 保持当前值；输入 q 取消并返回")
    print("-" * 50)
    print("  当前映射：")
    for i, region_idx in enumerate(mapping):
        print(f"    图表 {i + 1} → 识别框 {region_idx + 1}")
    print("-" * 50)

    try:
        for chart_idx in range(chart_count):
            current = mapping[chart_idx]
            prompt = (
                f"图表 {chart_idx + 1}（当前→识别框 {current + 1}）"
                f" 改为 [1-{region_count}]: "
            )
            while True:
                line = input(prompt).strip().lower()
                if line in ("q", "quit", "取消", "esc"):
                    print("[设置] 已取消。")
                    return None
                if line == "":
                    break
                try:
                    val = int(line)
                except ValueError:
                    print(f"  请输入 1-{region_count} 之间的数字，或 q 取消。")
                    continue
                if 1 <= val <= region_count:
                    mapping[chart_idx] = val - 1
                    break
                print(f"  无效编号，请输入 1-{region_count}。")

        print()
        print("  新映射预览：")
        for i, region_idx in enumerate(mapping):
            print(f"    图表 {i + 1} → 识别框 {region_idx + 1}")
        ans = input("应用以上映射？(y/n，默认 n): ").strip().lower()
        if ans in ("y", "yes", "是"):
            return mapping
        print("[设置] 已取消。")
        return None
    except (EOFError, KeyboardInterrupt):
        print()
        print("[设置] 已取消。")
        return None
