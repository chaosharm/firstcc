"""
番茄钟应用 - Pomodoro Timer
功能：25分钟工作 + 5分钟休息，可自定义时长，弹窗提醒，系统托盘，统计次数
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import json
import os
from datetime import datetime

# 尝试导入系统托盘库
try:
    from pystray import Icon, Menu, MenuItem
    from PIL import Image, ImageDraw
    TRAY_AVAILABLE = True
except ImportError:
    TRAY_AVAILABLE = False


class PomodoroTimer:
    def __init__(self, root):
        self.root = root
        self.root.title("番茄钟 Pomodoro Timer")
        self.root.geometry("380x520")
        self.root.resizable(False, False)

        # 配置文件路径
        self.config_file = "pomodoro_config.json"
        self.load_config()

        # 计时器状态
        self.is_running = False
        self.is_paused = False
        self.is_break = False
        self.remaining_seconds = self.work_duration * 60
        self.completed_pomodoros = 0
        self.silent_mode = False

        # 系统托盘
        self.tray_icon = None
        self.tray_thread = None

        # 创建界面
        self.create_widgets()

        # 窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def load_config(self):
        """加载配置"""
        default_config = {
            "work_duration": 25,
            "break_duration": 5,
            "silent_mode": False
        }

        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.work_duration = config.get("work_duration", 25)
                    self.break_duration = config.get("break_duration", 5)
                    self.silent_mode = config.get("silent_mode", False)
            except:
                self.work_duration = 25
                self.break_duration = 5
                self.silent_mode = False
        else:
            self.work_duration = 25
            self.break_duration = 5
            self.silent_mode = False

    def save_config(self):
        """保存配置"""
        config = {
            "work_duration": self.work_duration,
            "break_duration": self.break_duration,
            "silent_mode": self.silent_mode
        }
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    def create_widgets(self):
        """创建界面组件"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 标题
        title_label = ttk.Label(main_frame, text="🍅 番茄钟", font=("Microsoft YaHei", 24, "bold"))
        title_label.pack(pady=(0, 10))

        # 状态标签
        self.status_label = ttk.Label(main_frame, text="准备开始工作", font=("Microsoft YaHei", 12))
        self.status_label.pack(pady=5)

        # 时间显示
        self.time_label = ttk.Label(main_frame, text="25:00", font=("Consolas", 48, "bold"))
        self.time_label.pack(pady=20)

        # 进度条
        self.progress = ttk.Progressbar(main_frame, length=300, mode='determinate')
        self.progress.pack(pady=10)

        # 统计信息
        stats_frame = ttk.LabelFrame(main_frame, text="今日统计", padding="10")
        stats_frame.pack(fill=tk.X, pady=10)

        self.stats_label = ttk.Label(stats_frame, text="已完成: 0 个番茄", font=("Microsoft YaHei", 11))
        self.stats_label.pack()

        # 控制按钮
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=15)

        self.start_btn = ttk.Button(btn_frame, text="▶ 开始", width=10, command=self.start_timer)
        self.start_btn.grid(row=0, column=0, padx=5)

        self.pause_btn = ttk.Button(btn_frame, text="⏸ 暂停", width=10, command=self.pause_timer, state=tk.DISABLED)
        self.pause_btn.grid(row=0, column=1, padx=5)

        self.reset_btn = ttk.Button(btn_frame, text="🔄 重置", width=10, command=self.reset_timer)
        self.reset_btn.grid(row=0, column=2, padx=5)

        # 设置区域
        settings_frame = ttk.LabelFrame(main_frame, text="设置", padding="10")
        settings_frame.pack(fill=tk.X, pady=10)

        # 工作时长
        work_frame = ttk.Frame(settings_frame)
        work_frame.pack(fill=tk.X, pady=3)
        ttk.Label(work_frame, text="工作时长(分钟):").pack(side=tk.LEFT)
        self.work_spinbox = ttk.Spinbox(work_frame, from_=1, to=60, width=5)
        self.work_spinbox.set(self.work_duration)
        self.work_spinbox.pack(side=tk.RIGHT)

        # 休息时长
        break_frame = ttk.Frame(settings_frame)
        break_frame.pack(fill=tk.X, pady=3)
        ttk.Label(break_frame, text="休息时长(分钟):").pack(side=tk.LEFT)
        self.break_spinbox = ttk.Spinbox(break_frame, from_=1, to=30, width=5)
        self.break_spinbox.set(self.break_duration)
        self.break_spinbox.pack(side=tk.RIGHT)

        # 静音模式
        self.silent_var = tk.BooleanVar(value=self.silent_mode)
        silent_check = ttk.Checkbutton(settings_frame, text="静音模式(仅弹窗提醒)",
                                        variable=self.silent_var, command=self.toggle_silent)
        silent_check.pack(pady=5)

        # 保存设置按钮
        ttk.Button(settings_frame, text="保存设置", command=self.apply_settings).pack(pady=5)

        # 最小化到托盘按钮
        if TRAY_AVAILABLE:
            ttk.Button(main_frame, text="📍 最小化到托盘", command=self.minimize_to_tray).pack(pady=5)

    def toggle_silent(self):
        """切换静音模式"""
        self.silent_mode = self.silent_var.get()

    def apply_settings(self):
        """应用设置"""
        try:
            self.work_duration = int(self.work_spinbox.get())
            self.break_duration = int(self.break_spinbox.get())
            self.silent_mode = self.silent_var.get()
            self.save_config()

            if not self.is_running:
                self.remaining_seconds = self.work_duration * 60
                self.update_display()

            messagebox.showinfo("设置", "设置已保存!")
        except ValueError:
            messagebox.showerror("错误", "请输入有效的数字!")

    def start_timer(self):
        """开始计时"""
        if self.is_paused:
            self.is_paused = False
            self.is_running = True
            self.start_btn.config(state=tk.DISABLED)
            self.pause_btn.config(state=tk.NORMAL)
            threading.Thread(target=self.run_timer, daemon=True).start()
            return

        # 应用当前设置
        self.work_duration = int(self.work_spinbox.get())
        self.break_duration = int(self.break_spinbox.get())

        self.is_running = True
        self.is_paused = False
        self.is_break = False
        self.remaining_seconds = self.work_duration * 60

        self.start_btn.config(state=tk.DISABLED)
        self.pause_btn.config(state=tk.NORMAL)

        self.status_label.config(text="工作中...")

        threading.Thread(target=self.run_timer, daemon=True).start()

    def pause_timer(self):
        """暂停/继续计时"""
        if self.is_paused:
            self.is_paused = False
            self.pause_btn.config(text="⏸ 暂停")
            self.status_label.config(text="工作中..." if not self.is_break else "休息中...")
            threading.Thread(target=self.run_timer, daemon=True).start()
        else:
            self.is_paused = True
            self.pause_btn.config(text="▶ 继续")
            self.status_label.config(text="已暂停")

    def reset_timer(self):
        """重置计时器"""
        self.is_running = False
        self.is_paused = False
        self.is_break = False
        self.remaining_seconds = self.work_duration * 60

        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED, text="⏸ 暂停")
        self.status_label.config(text="准备开始工作")
        self.update_display()

    def run_timer(self):
        """计时器主循环"""
        total_seconds = self.remaining_seconds

        while self.is_running and self.remaining_seconds > 0:
            if not self.is_paused:
                self.update_display()

                # 更新进度条
                if not self.is_break:
                    progress = (self.work_duration * 60 - self.remaining_seconds) / (self.work_duration * 60) * 100
                else:
                    progress = (self.break_duration * 60 - self.remaining_seconds) / (self.break_duration * 60) * 100
                self.progress['value'] = progress

                time.sleep(1)
                self.remaining_seconds -= 1
            else:
                time.sleep(0.1)

        if self.is_running and self.remaining_seconds <= 0:
            self.timer_complete()

    def update_display(self):
        """更新时间显示"""
        minutes = self.remaining_seconds // 60
        seconds = self.remaining_seconds % 60
        time_str = f"{minutes:02d}:{seconds:02d}"
        self.time_label.config(text=time_str)

        # 更新窗口标题
        mode = "休息" if self.is_break else "工作"
        self.root.title(f"[{mode}] {time_str} - 番茄钟")

    def timer_complete(self):
        """计时完成"""
        self.is_running = False

        if not self.is_break:
            # 工作完成
            self.completed_pomodoros += 1
            self.stats_label.config(text=f"已完成: {self.completed_pomodoros} 个番茄")

            self.show_notification("工作完成!", f"太棒了! 已完成 {self.completed_pomodoros} 个番茄\n休息一下吧~")

            # 切换到休息
            self.is_break = True
            self.remaining_seconds = self.break_duration * 60
            self.progress['value'] = 0
            self.status_label.config(text="休息中...")

            # 自动开始休息
            self.is_running = True
            threading.Thread(target=self.run_timer, daemon=True).start()
        else:
            # 休息完成
            self.show_notification("休息结束!", "开始新的番茄吧!")

            # 重置到工作状态
            self.is_break = False
            self.remaining_seconds = self.work_duration * 60
            self.progress['value'] = 0
            self.status_label.config(text="准备开始工作")
            self.update_display()

            self.start_btn.config(state=tk.NORMAL)
            self.pause_btn.config(state=tk.DISABLED)
            self.root.title("番茄钟 Pomodoro Timer")

    def show_notification(self, title, message):
        """显示通知弹窗"""
        # 尝试使用 Windows 通知
        try:
            from win10toast import ToastNotifier
            toaster = ToastNotifier()
            toaster.show_toast(title, message, duration=5, threaded=True)
            return
        except ImportError:
            pass

        # 尝试使用系统托盘通知
        if TRAY_AVAILABLE and self.tray_icon:
            self.tray_icon.notify(message, title)
            return

        # 最后使用弹窗
        self.root.after(0, lambda: messagebox.showinfo(title, message))

    def create_tray_icon(self):
        """创建系统托盘图标"""
        if not TRAY_AVAILABLE:
            return None

        # 创建图标图像
        def create_image():
            image = Image.new('RGB', (64, 64), color=(255, 99, 71))
            dc = ImageDraw.Draw(image)
            dc.ellipse([8, 8, 56, 56], fill=(255, 255, 255), outline=(200, 50, 50), width=2)
            dc.ellipse([20, 20, 30, 30], fill=(255, 99, 71))
            return image

        # 托盘菜单
        menu = Menu(
            MenuItem('显示窗口', self.show_window),
            MenuItem('开始/暂停', self.toggle_from_tray),
            MenuItem('退出', self.quit_app)
        )

        icon = Icon("pomodoro", create_image(), "番茄钟", menu)
        return icon

    def minimize_to_tray(self):
        """最小化到系统托盘"""
        if not TRAY_AVAILABLE:
            messagebox.showwarning("提示", "请先安装 pystray 和 Pillow:\npip install pystray Pillow")
            return

        if self.tray_icon is None:
            self.tray_icon = self.create_tray_icon()
            if self.tray_icon:
                self.tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
                self.tray_thread.start()

        self.root.withdraw()

    def show_window(self):
        """显示窗口"""
        self.root.deiconify()
        self.root.focus_force()

    def toggle_from_tray(self):
        """从托盘切换计时"""
        if self.is_running:
            self.pause_timer()
        else:
            self.start_timer()

    def quit_app(self):
        """退出应用"""
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.quit()

    def on_closing(self):
        """窗口关闭事件"""
        if TRAY_AVAILABLE and self.tray_icon:
            self.minimize_to_tray()
        else:
            self.quit_app()


def main():
    root = tk.Tk()

    # 设置样式
    style = ttk.Style()
    style.theme_use('clam')

    # 自定义样式
    style.configure('TLabel', font=('Microsoft YaHei', 10))
    style.configure('TButton', font=('Microsoft YaHei', 10), padding=5)
    style.configure('TLabelframe.Label', font=('Microsoft YaHei', 10, 'bold'))

    app = PomodoroTimer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
