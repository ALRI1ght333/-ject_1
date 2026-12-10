"""图灵机模拟器（Tkinter 单文件版）。

运行方式：
    python TMGUI.py

规则格式（每行一条，空行会被忽略）：
    当前状态 读符号 -> 写符号 方向 新状态

约定：
    * 方向：R 右移、L 左移、N 不动；
    * 符号 "_" 表示空白格；
    * 状态 "halt" 是保留的停机状态，进入后程序会自动停止；
    * 纸带目前是有界的，读写头走出两端会停止；
    * 忙碌海狸 / 维基百科示例沿用“0 表示空白”的惯例，
      并用配置区的“读写头”指定纸带中间的起始下标。

本文件只依赖 Python 标准库（tkinter）。
"""

import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk
from typing import Dict, List, Optional, Tuple


# ===========================================================================
# 常量
# ===========================================================================

BLANK = "_"                 # 空白格在纸带 / 规则里的写法
HALT_STATE = "halt"         # 停机状态名（进入后自动停止）
STEP_DELAY_MS = 300         # 连续运行时每步之间的间隔（毫秒）

# Canvas 纸带绘制参数（单位：像素）
CELL_W = 38                 # 每个格子的宽度
CELL_H = 46                 # 每个格子的高度
CELL_TOP = 32               # 格子上边缘的 y 坐标
HEAD_TOP = 8                # 读写头三角形顶部的 y 坐标
CANVAS_H = 108              # 纸带画布的总高度


# ===========================================================================
# 规则模板
# ===========================================================================

@dataclass(frozen=True)
class RuleTemplate:
    """一个预设规则模板。

    属性说明：
        name        —— 显示在下拉框里的模板名；
        description —— 选中模板后显示在配置区的说明文字；
        tape        —— 初始纸带；
        state       —— 初始状态；
        rules       —— 规则文本，格式同界面里的规则输入框；
        head        —— 初始读写头下标（默认 0，即从纸带最左端开始）。

    忙碌海狸模板需要从纸带中间出发，因此用 head 指定起始下标。
    """

    name: str
    description: str
    tape: str
    state: str
    rules: str
    head: int = 0


# 内置模板列表。想增加模板时，只要往这个元组里再加一个 RuleTemplate 即可。
TEMPLATES: Tuple[RuleTemplate, ...] = (
    RuleTemplate(
        name="二进制加一",
        description="纸带 1011_ 执行加一，应得到 1100_；下划线 _ 表示空白格。",
        tape="1011_",
        state="q0",
        rules=(
            "q0 0 -> 0 R q0\n"
            "q0 1 -> 1 R q0\n"
            "q0 _ -> _ L q1\n"
            "q1 0 -> 1 N halt\n"
            "q1 1 -> 0 L q1"
        ),
    ),
    RuleTemplate(
        name="一元加法",
        description="把加号两边的 1 合并：111+11_ 会得到 11111__。",
        tape="111+11_",
        state="q0",
        rules=(
            "q0 1 -> 1 R q0\n"
            "q0 + -> 1 R q1\n"
            "q1 1 -> 1 R q1\n"
            "q1 _ -> _ L q2\n"
            "q2 1 -> _ N halt"
        ),
    ),
    RuleTemplate(
        name="0ⁿ1ⁿ 判定",
        description="用 X/Y 标记已匹配的 0/1；0011_ 会被接受（进入 halt），不匹配时因无规则停止。",
        tape="0011_",
        state="q0",
        rules=(
            "q0 0 -> X R q1\n"
            "q0 Y -> Y R q3\n"
            "q1 0 -> 0 R q1\n"
            "q1 Y -> Y R q1\n"
            "q1 1 -> Y L q2\n"
            "q2 0 -> 0 L q2\n"
            "q2 Y -> Y L q2\n"
            "q2 X -> X R q0\n"
            "q3 Y -> Y R q3\n"
            "q3 _ -> _ N halt"
        ),
    ),
    RuleTemplate(
        name="01 回文判定",
        description="首尾用 [ ] 标出边界；[0110] 是回文，会进入 halt。此模板不需要空白符。",
        tape="[0110]",
        state="q0",
        rules=(
            "q0 [ -> [ R qL\n"
            "qL X -> X R qL\n"
            "qL Y -> Y R qL\n"
            "qL 0 -> X R qR0\n"
            "qL 1 -> Y R qR1\n"
            "qL ] -> ] N halt\n"
            "qR0 0 -> 0 R qR0\n"
            "qR0 1 -> 1 R qR0\n"
            "qR0 X -> X R qR0\n"
            "qR0 Y -> Y R qR0\n"
            "qR0 ] -> ] L qC0\n"
            "qR1 0 -> 0 R qR1\n"
            "qR1 1 -> 1 R qR1\n"
            "qR1 X -> X R qR1\n"
            "qR1 Y -> Y R qR1\n"
            "qR1 ] -> ] L qC1\n"
            "qC0 X -> X L qC0\n"
            "qC0 Y -> Y L qC0\n"
            "qC0 0 -> X L qBack\n"
            "qC0 [ -> [ N halt\n"
            "qC1 X -> X L qC1\n"
            "qC1 Y -> Y L qC1\n"
            "qC1 1 -> Y L qBack\n"
            "qC1 [ -> [ N halt\n"
            "qBack 0 -> 0 L qBack\n"
            "qBack 1 -> 1 L qBack\n"
            "qBack X -> X L qBack\n"
            "qBack Y -> Y L qBack\n"
            "qBack [ -> [ R qL"
        ),
    ),
    # ---- 以下四个模板用 0 充当空白符（忙碌海狸/维基示例的惯例） ----
    RuleTemplate(
        name="忙碌海狸 2态2符",
        description=(
            "最大步数 S=6、Σ=4。0 当作空白符，纸带 7 格全 0，"
            "读写头从下标 3 出发；6 步后停机，留下 4 个 1。"
        ),
        tape="0000000",
        state="q0",
        head=3,
        rules=(
            "q0 0 -> 1 R q1\n"
            "q0 1 -> 1 L q1\n"
            "q1 0 -> 1 L q0\n"
            "q1 1 -> 1 R halt"
        ),
    ),
    RuleTemplate(
        name="忙碌海狸 3态2符",
        description=(
            "最大步数 S=21、Σ=5。0 当作空白符，纸带 7 格全 0，"
            "读写头从下标 3 出发；21 步后停机，留下 5 个 1。"
        ),
        tape="0000000",
        state="q0",
        head=3,
        rules=(
            "q0 0 -> 1 R q1\n"
            "q0 1 -> 1 R halt\n"
            "q1 0 -> 1 L q1\n"
            "q1 1 -> 0 R q2\n"
            "q2 0 -> 1 L q2\n"
            "q2 1 -> 1 L q0"
        ),
    ),
    RuleTemplate(
        name="忙碌海狸 2态3符",
        description=(
            "最大步数 S=38、Σ=9。0 当作空白符，纸带 13 格全 0，"
            "读写头从下标 7 出发；38 步后停机，留下 9 个非 0 符号（1 和 2）。"
        ),
        tape="0000000000000",
        state="q0",
        head=7,
        rules=(
            "q0 0 -> 1 R q1\n"
            "q0 1 -> 2 L q1\n"
            "q0 2 -> 1 R halt\n"
            "q1 0 -> 2 L q0\n"
            "q1 1 -> 2 R q1\n"
            "q1 2 -> 1 L q1"
        ),
    ),
    RuleTemplate(
        name="维基百科示例",
        description=(
            "维基百科自带的示例：纸带 0000001110110000，读写头从下标 0 出发；"
            "14 步后停机，纸带变为 0000001111100000。"
        ),
        tape="0000001110110000",
        state="q0",
        head=0,
        rules=(
            "q0 0 -> 0 R q0\n"
            "q0 1 -> 1 R q1\n"
            "q1 1 -> 1 R q1\n"
            "q1 0 -> 1 R q2\n"
            "q2 1 -> 1 R q2\n"
            "q2 0 -> 0 L q3\n"
            "q3 1 -> 0 R halt"
        ),
    ),
)


# ===========================================================================
# 主窗口
# ===========================================================================

class TuringMachineGUI:
    """图灵机模拟器的主窗口。

    职责：
        * 管理模拟状态（纸带、读写头、当前状态、规则、步数）；
        * 负责界面绘制（配置区、Canvas 纸带、控制按钮、状态栏、历史表）；
        * 用 after() 驱动连续运行，保证界面不会被阻塞。
    """

    def __init__(self, root: tk.Tk) -> None:
        # ---- 窗口基本设置 ----
        self.root = root
        self.root.title("图灵机模拟器")
        self.root.geometry("980x800")
        self.root.minsize(780, 620)

        # ---- 模拟器内部状态 ----
        # 纸带用 list 保存，每个元素代表一格；读写头用下标表示。
        self.tape: List[str] = []
        self.head_pos = 0
        self.state = "q0"
        self.step_count = 0
        # 规则：(当前状态, 读符号) -> (写符号, 方向, 新状态)
        self.rules: Dict[Tuple[str, str], Tuple[str, str, str]] = {}

        # ---- 连续运行相关 ----
        self.running = False
        # 保存 after() 返回的定时器 id，停止时用它取消尚未触发的回调，
        # 避免“暂停后马上继续”产生两条并行的定时链（越点越快）。
        self._after_id: Optional[str] = None

        # 模板名 -> 模板对象，供下拉框选择时快速查找。
        self._template_map = {t.name: t for t in TEMPLATES}

        # ---- 状态栏使用的可观察变量 ----
        self.var_state = tk.StringVar(value="q0")
        self.var_steps = tk.StringVar(value="0")
        self.var_head = tk.StringVar(value="0")
        self.var_run = tk.StringVar(value="已停止")
        self.var_message = tk.StringVar(value="")
        self.var_template_desc = tk.StringVar(value="")

        # ---- 构建界面 ----
        self._build_ui()

        # 启动时自动载入第一个模板：打开窗口就能看到一条可运行的示例，
        # 而不是空纸带 + 空规则。
        self.template_box.current(0)
        self._load_template(TEMPLATES[0])

    # -----------------------------------------------------------------------
    # 界面构建
    # -----------------------------------------------------------------------

    def _build_ui(self) -> None:
        """按顺序搭建各个区域。

        注意：状态栏用 side="bottom" 先占住底部，历史表最后用 expand 填充
        中间剩余空间，这样窗口缩放时布局才不会乱。
        """
        self._build_config_area()
        self._build_display_area()
        self._build_control_area()
        self._build_status_bar()
        self._build_history_table()

    def _build_config_area(self) -> None:
        """配置区：模板选择、纸带、初始状态、规则文本框。"""
        cfg = ttk.LabelFrame(self.root, text="配置", padding=8)
        cfg.pack(fill="x", padx=10, pady=(10, 5))
        cfg.columnconfigure(1, weight=1)

        # --- 第一行：预设模板下拉框 ---
        ttk.Label(cfg, text="预设模板:").grid(row=0, column=0, sticky="w")
        self.template_box = ttk.Combobox(
            cfg,
            values=[t.name for t in TEMPLATES],
            state="readonly",          # 只允许选内置项，避免手输入不存在的名字
            width=18,
        )
        self.template_box.grid(row=0, column=1, padx=(5, 10), sticky="w")
        # 选中模板后立即触发载入（填纸带、填状态、填规则并应用）。
        self.template_box.bind("<<ComboboxSelected>>", self._on_template_selected)

        # --- 第二行：模板说明（单独占整行，避免被右侧输入框挤掉） ---
        ttk.Label(
            cfg,
            textvariable=self.var_template_desc,
            foreground="#555555",
            wraplength=680,
        ).grid(row=1, column=0, columnspan=6, sticky="w", pady=(4, 0))

        # --- 第三行：纸带 + 初始状态 + 初始读写头位置 ---
        ttk.Label(cfg, text="纸带:").grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.tape_entry = ttk.Entry(cfg, width=34)
        self.tape_entry.grid(row=2, column=1, padx=5, pady=(8, 0), sticky="ew")

        ttk.Label(cfg, text="初始状态:").grid(row=2, column=2, sticky="w", pady=(8, 0))
        self.state_entry = ttk.Entry(cfg, width=10)
        self.state_entry.grid(row=2, column=3, padx=5, pady=(8, 0), sticky="w")

        # 忙碌海狸等模板需要从纸带中间出发，所以把读写头下标也做成可编辑项。
        ttk.Label(cfg, text="读写头:").grid(row=2, column=4, sticky="w", pady=(8, 0))
        self.head_entry = ttk.Entry(cfg, width=5)
        self.head_entry.grid(row=2, column=5, padx=5, pady=(8, 0), sticky="w")
        self.head_entry.insert(0, "0")

        # --- 第四行：规则格式提示（把方向、空白符、停机状态都写清楚） ---
        ttk.Label(
            cfg,
            text=(
                f"规则（每行：状态 读符号 -> 写符号 方向 新状态；"
                f"方向 R/L/N，{BLANK} 为空白，{HALT_STATE} 为停机）:"
            ),
        ).grid(row=3, column=0, columnspan=6, sticky="w", pady=(8, 0))

        # --- 第五行：规则文本框 + 滚动条 ---
        # 模板规则可能比较长，所以给规则框配一个纵向滚动条。
        text_wrap = ttk.Frame(cfg)
        text_wrap.grid(row=4, column=0, columnspan=6, sticky="ew", pady=4)

        self.rules_text = tk.Text(
            text_wrap,
            height=6,
            width=70,
            undo=True,                 # 打开撤销，Ctrl+Z 可用
            font=("Consolas", 10),
        )
        rules_scroll = ttk.Scrollbar(
            text_wrap, orient="vertical", command=self.rules_text.yview
        )
        self.rules_text.configure(yscrollcommand=rules_scroll.set)
        self.rules_text.pack(side="left", fill="both", expand=True)
        rules_scroll.pack(side="right", fill="y")

        # --- 第六行：应用按钮 + 提示 ---
        ttk.Button(cfg, text="应用配置", command=self.apply_config).grid(
            row=5, column=0, sticky="w", pady=(4, 0)
        )
        ttk.Label(
            cfg,
            text="（修改纸带、状态、读写头或规则后，点“应用配置”才会生效）",
            foreground="#777777",
        ).grid(row=5, column=1, columnspan=5, sticky="w", pady=(4, 0))

    def _build_display_area(self) -> None:
        """纸带显示区：用 Canvas 逐格绘制，读写头用三角形标出。"""
        display = ttk.LabelFrame(self.root, text="纸带 / 读写头", padding=8)
        display.pack(fill="x", padx=10, pady=5)

        self.tape_canvas = tk.Canvas(
            display,
            height=CANVAS_H,
            bg="#FAFAFA",
            highlightthickness=0,      # 去掉 Canvas 默认的焦点边框
        )
        self.tape_canvas.pack(fill="x")
        # 窗口宽度变化时重画，让纸带自动适应可用宽度。
        self.tape_canvas.bind("<Configure>", self._on_canvas_configure)

    def _build_control_area(self) -> None:
        """控制按钮：单步、连续运行 / 暂停、停止。"""
        ctrl = ttk.Frame(self.root)
        ctrl.pack(pady=6)

        ttk.Button(ctrl, text="单步", command=self.step_once).pack(side="left", padx=4)

        # 这个按钮的文字会在“连续运行”和“暂停”之间切换。
        self.run_btn = ttk.Button(ctrl, text="连续运行", command=self.toggle_run)
        self.run_btn.pack(side="left", padx=4)

        ttk.Button(ctrl, text="停止", command=self.stop_run).pack(side="left", padx=4)

    def _build_status_bar(self) -> None:
        """底部状态栏：常驻显示当前状态、步数、读写头位置和运行状态。"""
        bar = ttk.Frame(self.root)
        # 先占住底部，后面的历史表再用 expand 填充中间区域。
        bar.pack(side="bottom", fill="x", padx=10, pady=(0, 6))
        ttk.Separator(self.root, orient="horizontal").pack(
            side="bottom", fill="x", padx=10, pady=(0, 2)
        )

        # 三个固定字段：状态 / 步数 / 读写头位置
        self._add_status_field(bar, "状态", self.var_state)
        self._add_status_field(bar, "步数", self.var_steps)
        self._add_status_field(bar, "读写头", self.var_head)

        # 运行状态文字带颜色：运行中绿色，停止/暂停灰色，出错红色。
        ttk.Label(bar, text="运行").pack(side="left")
        self.run_value_label = tk.Label(
            bar,
            textvariable=self.var_run,
            fg="#666666",
            font=("Consolas", 9, "bold"),
        )
        self.run_value_label.pack(side="left", padx=(3, 16))

        # 右侧显示最近一次提示（例如“已进入 halt 状态，停机”）。
        self.message_label = tk.Label(
            bar,
            textvariable=self.var_message,
            fg="#B3261E",
            anchor="e",
        )
        self.message_label.pack(side="right")

    @staticmethod
    def _add_status_field(parent: ttk.Frame, label: str, var: tk.StringVar) -> None:
        """在状态栏里添加一个“标签 + 数值”的小组合。"""
        ttk.Label(parent, text=label).pack(side="left")
        tk.Label(
            parent,
            textvariable=var,
            fg="#333333",
            font=("Consolas", 9, "bold"),
        ).pack(side="left", padx=(3, 16))

    def _build_history_table(self) -> None:
        """历史表：记录每一步的状态、纸带快照和读写头位置。"""
        table_frame = ttk.LabelFrame(self.root, text="步数状态表", padding=8)
        table_frame.pack(fill="both", expand=True, padx=10, pady=(5, 12))

        columns = ("step", "state", "tape", "head")
        self.tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", height=8
        )
        for col, text in zip(columns, ("步数", "状态", "纸带", "读写头位置")):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=120, anchor="center")
        # 纸带可能比较长，单独把这一列加宽。
        self.tree.column("tape", width=320)
        self.tree.pack(fill="both", expand=True)

    # -----------------------------------------------------------------------
    # 模板载入
    # -----------------------------------------------------------------------

    def _on_template_selected(self, event=None) -> None:
        """下拉框选中模板时调用（event 参数由 Tk 传入，这里用不到）。"""
        template = self._template_map.get(self.template_box.get())
        if template is not None:
            self._load_template(template)

    def _load_template(self, template: RuleTemplate) -> None:
        """把一个模板的内容填进配置区，并立即应用。"""
        self.var_template_desc.set(template.description)
        self._set_entry(self.tape_entry, template.tape)
        self._set_entry(self.state_entry, template.state)
        # 模板可以指定初始读写头位置（忙碌海狸需要从纸带中间出发）。
        self._set_entry(self.head_entry, str(template.head))

        # 规则框整体替换；"1.0" 是第 1 行第 0 列，"end" 是文本末尾。
        self.rules_text.delete("1.0", "end")
        self.rules_text.insert("1.0", template.rules)

        # 载入后立刻应用，这样纸带显示区和历史表会同步更新。
        self.apply_config()

    @staticmethod
    def _set_entry(entry: ttk.Entry, text: str) -> None:
        """清空输入框并写入新内容（ttk.Entry 没有直接 set 的方法）。"""
        entry.delete(0, "end")
        entry.insert(0, text)

    # -----------------------------------------------------------------------
    # 配置解析
    # -----------------------------------------------------------------------

    def apply_config(self) -> None:
        """读取纸带、初始状态、初始读写头和规则，重置模拟器。

        规则解析采用原来的简单格式：
            左边 2 个词、右边 3 个词、中间用 "->" 分隔。
        """
        # 先停止连续运行，并取消可能挂起的 after 定时器。
        self.stop_run()

        # 纸带按字符拆成一格一格；空输入会得到空列表。
        self.tape = list(self.tape_entry.get().strip())

        # 初始状态留空时给一个默认值，避免状态是空字符串。
        self.state = self.state_entry.get().strip() or "q0"

        # 解析失败时保持 0 作为安全默认值；解析成功后再按输入框设置。
        self.head_pos = 0
        self.step_count = 0
        self.rules = {}

        # 逐行解析规则文本。
        for raw_line in self.rules_text.get("1.0", "end").strip().splitlines():
            line = raw_line.strip()
            # 跳过空行和没有 "->" 的行（方便写注释或分隔）。
            if not line or "->" not in line:
                continue

            left, right = line.split("->", 1)
            parts_left = left.split()
            parts_right = right.split()

            # 格式不对就弹窗提示，并放弃本次应用。
            if len(parts_left) != 2 or len(parts_right) != 3:
                messagebox.showerror("规则格式错误", f"无法解析：{line}")
                return

            state, read_sym = parts_left
            write_sym, direction, new_state = parts_right

            # 方向统一转成大写，允许用户写 r/l/n。
            self.rules[(state, read_sym)] = (
                write_sym,
                direction.upper(),
                new_state,
            )

        # 读取初始读写头下标；空值、非数字或越界时回退到最左端。
        try:
            head = int(self.head_entry.get().strip())
        except ValueError:
            head = 0
        if not (0 <= head < len(self.tape)):
            head = 0
        self.head_pos = head

        # 配置解析成功后，清空旧历史并重新显示初始状态。
        self.tree.delete(*self.tree.get_children())
        self.refresh_display()
        self.log_step("初始")
        self._set_message("配置已应用")

    # -----------------------------------------------------------------------
    # 显示刷新
    # -----------------------------------------------------------------------

    def refresh_display(self) -> None:
        """重画纸带并刷新状态栏。"""
        self._draw_tape()
        self._update_status()

    def _on_canvas_configure(self, event=None) -> None:
        """画布尺寸变化时重画纸带，保证格子始终铺满可用宽度。"""
        self._draw_tape()

    def _draw_tape(self) -> None:
        """用 Canvas 逐格绘制纸带。

        绘制规则：
            * 每个格子一个矩形，格子里写该格的符号；
            * 读写头所在格用浅黄色填充 + 红色边框；
            * 读写头上方画一个红色三角形；
            * 格子下方标出下标，方便对照历史表；
            * 纸带太长时只显示读写头附近的一段，两端用 "…" 提示。
        """
        canvas = self.tape_canvas
        canvas.delete("all")           # 每次重画前先清空旧内容

        # 窗口刚创建、还没完成布局时 winfo_width() 可能返回 1，
        # 这时用一个兜底宽度，等 <Configure> 事件触发后会再画一次。
        width = canvas.winfo_width()
        if width <= 1:
            width = 900

        n = len(self.tape)
        if n == 0:
            # 空纸带给出明确提示，而不是留一片空白。
            canvas.create_text(
                width / 2,
                CANVAS_H / 2,
                text="纸带为空",
                fill="#999999",
                font=("Microsoft YaHei UI", 10),
            )
            return

        # 根据当前画布宽度决定一屏能放多少格（至少 5 格）。
        visible = max(5, int((width - 60) // CELL_W))

        if n <= visible:
            # 纸带能完整放下：整条居中显示。
            start, end = 0, n
            x0 = max(10.0, (width - n * CELL_W) / 2)
        else:
            # 纸带太长：以读写头为中心截取一段，靠近两端时自动贴边。
            half = visible // 2
            start = max(0, min(self.head_pos - half, n - visible))
            end = start + visible
            x0 = 30.0

            # 左右两端用省略号表示“还有内容没显示”。
            if start > 0:
                canvas.create_text(
                    12,
                    CELL_TOP + CELL_H / 2,
                    text="…",
                    fill="#999999",
                    font=("Consolas", 12),
                )
            if end < n:
                canvas.create_text(
                    x0 + visible * CELL_W + 10,
                    CELL_TOP + CELL_H / 2,
                    text="…",
                    fill="#999999",
                    font=("Consolas", 12),
                )

        # 逐格绘制。
        for i in range(start, end):
            x = x0 + (i - start) * CELL_W
            is_head = i == self.head_pos

            # 读写头所在格：浅黄底 + 红色粗边框；其它格：白底 + 灰色细边框。
            fill = "#FFF3CD" if is_head else "#FFFFFF"
            outline = "#D9534F" if is_head else "#BBBBBB"
            canvas.create_rectangle(
                x,
                CELL_TOP,
                x + CELL_W,
                CELL_TOP + CELL_H,
                fill=fill,
                outline=outline,
                width=2 if is_head else 1,
            )

            # 格子里的符号。
            canvas.create_text(
                x + CELL_W / 2,
                CELL_TOP + CELL_H / 2,
                text=self.tape[i],
                font=("Consolas", 17),
            )

            # 格子下方的下标。
            canvas.create_text(
                x + CELL_W / 2,
                CELL_TOP + CELL_H + 12,
                text=str(i),
                fill="#888888",
                font=("Consolas", 8),
            )

        # 读写头上方的红色三角形（只有位置合法时才画）。
        if 0 <= self.head_pos < n:
            hx = x0 + (self.head_pos - start) * CELL_W + CELL_W / 2
            canvas.create_polygon(
                hx - 9,
                HEAD_TOP,
                hx + 9,
                HEAD_TOP,
                hx,
                HEAD_TOP + 15,
                fill="#D9534F",
                outline="",
            )

    def _update_status(self) -> None:
        """刷新状态栏里的状态、步数和读写头位置。"""
        self.var_state.set(self.state if self.state else "-")
        self.var_steps.set(str(self.step_count))
        self.var_head.set(str(self.head_pos))

    def _set_run_status(self, text: str, color: str) -> None:
        """设置运行状态文字及其颜色。"""
        self.var_run.set(text)
        self.run_value_label.config(fg=color)

    def _set_message(self, text: str) -> None:
        """设置状态栏右侧的提示文字。"""
        self.var_message.set(text)

    # -----------------------------------------------------------------------
    # 单步执行
    # -----------------------------------------------------------------------

    def step_once(self) -> bool:
        """执行一步。

        返回值：
            True  —— 成功执行了一步；
            False —— 因纸带为空、已停机、无规则或越界而停止。

        step_once 既给“单步”按钮用，也给连续运行的 _run_loop 用，
        因此所有“停止”逻辑都集中在这里，调用方只需看返回值。
        """
        # 空纸带无法读取，直接停止（避免连续运行时每 300ms 空转）。
        if not self.tape:
            self.stop_run("纸带为空，无法执行")
            return False

        # 已经处于停机状态时不再继续。
        if self.state == HALT_STATE:
            self.stop_run(f"当前已处于 {HALT_STATE} 状态，无需继续")
            return False

        # 读写头越界检查（正常情况下移动后就会停，这里是双保险）。
        if not (0 <= self.head_pos < len(self.tape)):
            self.stop_run("读写头已移出纸带，停止")
            return False

        # 读取当前格符号，查规则。
        read_sym = self.tape[self.head_pos]
        key = (self.state, read_sym)
        if key not in self.rules:
            # 图灵机“无规则可用”本身就是一种停机条件。
            self.stop_run(f"无可用规则：({self.state}, {read_sym})，停止")
            return False

        # 取出规则并执行：先写符号，再改状态，最后移动读写头。
        write_sym, direction, new_state = self.rules[key]
        self.tape[self.head_pos] = write_sym
        self.state = new_state

        if direction == "R":
            self.head_pos += 1
        elif direction == "L":
            self.head_pos -= 1
        # direction 为 "N"（或其它未校验的字符）时读写头不动。

        # 更新步数、界面和历史表。
        self.step_count += 1
        self.refresh_display()
        self.log_step(f"第 {self.step_count} 步")

        # 新状态是停机状态：记录完这一步后自动停止。
        if self.state == HALT_STATE:
            self.stop_run(f"已进入 {HALT_STATE} 状态，停机", status_text="已停机")
            return False

        # 移动后越界：停止，并提示原因。
        if not (0 <= self.head_pos < len(self.tape)):
            self.stop_run("读写头已移出纸带，停止")
            return False

        return True

    # -----------------------------------------------------------------------
    # 连续运行
    # -----------------------------------------------------------------------

    def toggle_run(self) -> None:
        """“连续运行 / 暂停”按钮的处理函数。"""
        if self.running:
            # 已在运行：暂停，但保留当前纸带现场。
            self.stop_run(status_text="已暂停")
            return

        # 开始运行前先清掉可能残留的定时器，防止出现两条并行定时链。
        self._cancel_pending_step()

        self.running = True
        self.run_btn.config(text="暂停")
        self._set_run_status("运行中", "#1A7F37")
        self._set_message("")

        # 立即执行第一步，之后由 _run_loop 用 after() 预约下一步。
        self._run_loop()

    def _run_loop(self) -> None:
        """连续运行的核心循环（非阻塞）。

        使用 after() 而不是 while 或线程：每次只执行一步就把控制权交回
        Tk 主循环，界面才能继续响应按钮和重绘。
        """
        # 本次回调已经触发，清空 id，避免停止时误取消别的定时器。
        self._after_id = None

        if not self.running:
            return

        # step_once 返回 False 说明已经在内部调用过 stop_run，直接结束。
        if not self.step_once():
            return

        # 只有仍在运行状态才预约下一步（step_once 里可能已经停机）。
        if self.running:
            self._after_id = self.root.after(STEP_DELAY_MS, self._run_loop)

    def _cancel_pending_step(self) -> None:
        """取消尚未触发的 after 回调（如果有）。"""
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except tk.TclError:
                # 定时器可能已经执行完，取消时报错可以忽略。
                pass
            self._after_id = None

    def stop_run(self, reason: Optional[str] = None, status_text: str = "已停止") -> None:
        """停止连续运行并更新状态栏。

        参数：
            reason       —— 停止原因；有值时弹窗提示并显示在状态栏右侧；
            status_text —— 运行状态文字（“已停止”“已暂停”“已停机”等）。
        """
        self.running = False
        # 关键：取消还没触发的定时器，否则“暂停后马上继续”会多出一条链。
        self._cancel_pending_step()

        self.run_btn.config(text="连续运行")
        self._set_run_status(
            status_text,
            "#B3261E" if reason else "#666666",   # 有原因用红色，否则灰色
        )
        self._set_message(reason if reason else status_text)
        self._update_status()

        # 有停止原因时弹窗告知；暂停/手动停止不弹窗。
        if reason:
            messagebox.showinfo("停止", reason)

    # -----------------------------------------------------------------------
    # 历史记录
    # -----------------------------------------------------------------------

    def log_step(self, label: str) -> None:
        """向历史表追加一行，并自动滚动到最新一行。"""
        self.tree.insert(
            "",
            "end",
            values=(label, self.state, "".join(self.tape), self.head_pos),
        )

        # 自动滚动到底部，方便观察最新状态。
        children = self.tree.get_children()
        if children:
            self.tree.see(children[-1])


# ===========================================================================
# 程序入口
# ===========================================================================

if __name__ == "__main__":
    root = tk.Tk()
    app = TuringMachineGUI(root)
    root.mainloop()
