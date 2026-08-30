import calendar
from datetime import datetime, timedelta
import sqlite3
import customtkinter as ctk

# ==========================================
# 1. テーマ（スキン）とポイントの定義
# ==========================================
DB_NAME = "schedule.db"

STAGE_POINTS = {
    0: 1,  # 当日達成: 1 pt
    1: 2,  # 翌日(1日後)復習: 2 pt
    2: 3,  # 1週間後復習: 3 pt
    3: 5,  # 1ヶ月後復習: 5 pt
}

STAGE_NAMES = {0: "当日", 1: "翌日(1日後)", 2: "1週間後", 3: "1ヶ月後"}

#テーマカラーの定義
SKIN_PRESETS = {
    "blue": {
        "name": "ホワイト(初期)",
        "price": 0,
        "primary": ["#F5F8FA", "#1F6AA5"],
        "highlight": ("#9EC5FF", "#9EC5FF"),
        "accent": "#1F6AA5",
    },
    "emerald": {
        "name": "グリーン",
        "price": 100,
        "primary": ["#2E7D32", "#1B5E20"],
        "highlight": ("#134E18", "#134E18"),
        "accent": "#2E7D32",
    },
    "purple": {
        "name": "シルバー",
        "price": 300,
        "primary": ["#CFCCD1", "#C0C0C0"],
        "highlight": ("#2F2D31", "#242424"),
        "accent": "#C0C0C0",
    },
    "gold": {
        "name": "ゴールド",
        "price": 600,
        "primary": ["#C69214", "#8C6508"],
        "highlight": ("#5E4300", "#5E4300"),
        "accent": "#C69214",
    },
}


# ==========================================
# 2. データベース管理クラス (SQLite)
# ==========================================
class TaskDB:

    def __init__(self):
        self.init_db()

    def get_connection(self):
        return sqlite3.connect(DB_NAME)

    def init_db(self):
        """テーブルの初期化"""
        with self.get_connection() as conn:
            cur = conn.cursor()
            # タスクテーブル
            cur.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    content TEXT NOT NULL,
                    priority INTEGER DEFAULT 2,
                    is_completed INTEGER DEFAULT 0,
                    is_review INTEGER DEFAULT 0,
                    review_stage INTEGER DEFAULT 0
                )
            """)
            # ユーザー設定・解放スキンテーブル
            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS unlocked_skins (
                    skin_id TEXT PRIMARY KEY
                )
            """)
            # デフォルトスキンの登録
            cur.execute(
                "INSERT OR IGNORE INTO unlocked_skins (skin_id) VALUES ('blue')"
            )
            cur.execute(
                "INSERT OR IGNORE INTO user_settings (key, value) VALUES ('current_skin', 'blue')"
            )
            conn.commit()

    def add_task_with_reviews(
        self, base_date_str, content, priority=2, generate_reviews=True
    ):
        base_date = datetime.strptime(base_date_str, "%Y-%m-%d")
        records = [(base_date_str, content, priority, 0, 0, 0)]

        if generate_reviews:
            review_plan = [
                (base_date + timedelta(days=1), 1),
                (base_date + timedelta(days=7), 2),
                (base_date + timedelta(days=30), 3),
            ]
            for r_date, stage in review_plan:
                records.append(
                    (
                        r_date.strftime("%Y-%m-%d"),
                        content,
                        priority,
                        0,
                        1,
                        stage,
                    )
                )

        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.executemany(
                """
                INSERT INTO tasks (date, content, priority, is_completed, is_review, review_stage)
                VALUES (?, ?, ?, ?, ?, ?)
            """,
                records,
            )
            conn.commit()

    def get_tasks_by_date(self, date_str):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, content, priority, is_completed, is_review, review_stage
                FROM tasks WHERE date = ? ORDER BY is_completed ASC, id ASC
            """,
                (date_str,),
            )
            return cur.fetchall()

    def delete_task(self, task_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            conn.commit()

    def toggle_completed(self, task_id, current_status):
        new_status = 0 if current_status == 1 else 1
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "UPDATE tasks SET is_completed = ? WHERE id = ?",
                (new_status, task_id),
            )
            conn.commit()

    def get_month_task_counts(self, year, month):
        month_prefix = f"{year:04d}-{month:02d}-%"
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT date, COUNT(*) FROM tasks 
                WHERE date LIKE ? AND is_completed = 0 GROUP BY date
            """,
                (month_prefix,),
            )
            return dict(cur.fetchall())

    def get_stage_scores(self):
        """スコアと総合ポイントの集計"""
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT review_stage, COUNT(*) FROM tasks 
                WHERE is_completed = 1 GROUP BY review_stage
            """)
            counts = dict(cur.fetchall())

        scores = {}
        total_score = 0
        for stage, pt_unit in STAGE_POINTS.items():
            cnt = counts.get(stage, 0)
            stage_pt = cnt * pt_unit
            scores[stage] = {"count": cnt, "points": stage_pt}
            total_score += stage_pt

        scores["total"] = total_score
        return scores

    # --- スキン関連メソッド ---
    def get_current_skin(self):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT value FROM user_settings WHERE key = 'current_skin'"
            )
            row = cur.fetchone()
            return row[0] if row else "blue"

    def set_current_skin(self, skin_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "REPLACE INTO user_settings (key, value) VALUES ('current_skin', ?)",
                (skin_id,),
            )
            conn.commit()

    def get_unlocked_skins(self):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT skin_id FROM unlocked_skins")
            return [row[0] for row in cur.fetchall()]

    def unlock_skin(self, skin_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT OR IGNORE INTO unlocked_skins (skin_id) VALUES (?)",
                (skin_id,),
            )
            conn.commit()


db = TaskDB()


# ==========================================
# 3. スキンショップ & トロフィー画面 (CTkToplevel)
# ==========================================
class ShopPopup(ctk.CTkToplevel):

    def __init__(self, master, on_update_callback=None):
        super().__init__(master)
        self.on_update_callback = on_update_callback

        self.title("スキンショップ & 実績トロフィー")
        self.geometry("520x580")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.grab_set()

        self.scores = db.get_stage_scores()
        self.total_points = self.scores["total"]

        self.create_widgets()

    def create_widgets(self):
        # 1. トロフィー実績エリア
        trophy_frame = ctk.CTkFrame(self)
        trophy_frame.pack(fill="x", padx=15, pady=(15, 10))

        trophy_title = ctk.CTkLabel(
            trophy_frame,
            text="獲得トロフィー",
            font=("Helvetica", 14, "bold"),
        )
        trophy_title.pack(pady=(8, 4))

        badges_box = ctk.CTkFrame(trophy_frame, fg_color="transparent")
        badges_box.pack(pady=(0, 8))

        # トロフィー解放判定（総得点基準）
        t_bronze = "🥉 銅 (100pt)" if self.total_points >= 100 else "🔒 銅 (100pt)"
        t_silver = "🥈 銀 (300pt)" if self.total_points >= 300 else "🔒 銀 (300pt)"
        t_gold = "🥇 金 (600pt)" if self.total_points >= 600 else "🔒 金 (600pt)"

        for t_text, active in [
            (t_bronze, self.total_points >= 100),
            (t_silver, self.total_points >= 300),
            (t_gold, self.total_points >= 600),
        ]:
            col = "#060606" if active else "gray"
            lbl = ctk.CTkLabel(
                badges_box,
                text=t_text,
                font=("Helvetica", 12, "bold"),
                text_color=col,
            )
            lbl.pack(side="left", padx=10)

        # 2. 所持ポイント表示
        pt_lbl = ctk.CTkLabel(
            self,
            text=f"現在の総獲得ポイント: {self.total_points} pt",
            font=("Helvetica", 15, "bold"),
        )
        pt_lbl.pack(pady=5)

        # 3. スキン購入一覧（スクロール）
        skin_scroll = ctk.CTkScrollableFrame(self, width=470, height=360)
        skin_scroll.pack(fill="both", expand=True, padx=15, pady=10)

        unlocked = db.get_unlocked_skins()
        current = db.get_current_skin()

        for skin_id, info in SKIN_PRESETS.items():
            card = ctk.CTkFrame(skin_scroll)
            card.pack(fill="x", pady=5, padx=5)

            # カラープレビュー正方形
            color_box = ctk.CTkFrame(
                card,
                width=30,
                height=30,
                fg_color=info["primary"][1],
                corner_radius=6,
            )
            color_box.pack(side="left", padx=10, pady=8)

            # スキン名と必要ポイント
            title_text = f"{info['name']}"
            sub_text = (
                "解放済み"
                if skin_id in unlocked
                else f"必要: {info['price']} pt"
            )
            text_frame = ctk.CTkFrame(card, fg_color="transparent")
            text_frame.pack(side="left", fill="x", expand=True)

            ctk.CTkLabel(
                text_frame,
                text=title_text,
                font=("Helvetica", 13, "bold"),
                anchor="w",
            ).pack(anchor="w")
            ctk.CTkLabel(
                text_frame,
                text=sub_text,
                font=("Helvetica", 11),
                text_color="gray",
                anchor="w",
            ).pack(anchor="w")

            # アクションボタン（適用中 / 適用する / 解放する）
            if skin_id == current:
                btn = ctk.CTkButton(
                    card,
                    text="適用中",
                    width=80,
                    state="disabled",
                    fg_color="gray",
                )
            elif skin_id in unlocked:
                btn = ctk.CTkButton(
                    card,
                    text="適用",
                    width=80,
                    command=lambda s=skin_id: self.apply_skin(s),
                )
            else:
                can_buy = self.total_points >= info["price"]
                btn = ctk.CTkButton(
                    card,
                    text="解放",
                    width=80,
                    state="normal" if can_buy else "disabled",
                    fg_color="#2E7D32" if can_buy else "gray",
                    command=lambda s=skin_id: self.buy_skin(s),
                )

            btn.pack(side="right", padx=10)

    def buy_skin(self, skin_id):
        db.unlock_skin(skin_id)
        db.set_current_skin(skin_id)
        if self.on_update_callback:
            self.on_update_callback()
        self.destroy()

    def apply_skin(self, skin_id):
        db.set_current_skin(skin_id)
        if self.on_update_callback:
            self.on_update_callback()
        self.destroy()


# ==========================================
# 4. タスク管理ポップアップ (CTkToplevel)
# ==========================================
class TaskPopup(ctk.CTkToplevel):

    def __init__(self, master, year, month, day, on_update_callback=None):
        super().__init__(master)
        self.date_str = f"{year:04d}-{month:02d}-{day:02d}"
        self.on_update_callback = on_update_callback

        self.title(f"{self.date_str} のタスク管理")
        self.geometry("460x540")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.create_widgets()
        self.load_tasks()

    def create_widgets(self):
        title_lbl = ctk.CTkLabel(
            self,
            text=f"📅 {self.date_str} の予定・復習",
            font=("Helvetica", 16, "bold"),
        )
        title_lbl.pack(pady=12)

        self.task_frame = ctk.CTkScrollableFrame(self, width=410, height=300)
        self.task_frame.pack(pady=5, padx=15, fill="both", expand=True)

        input_container = ctk.CTkFrame(self, fg_color="transparent")
        input_container.pack(pady=10, padx=15, fill="x")

        entry_row = ctk.CTkFrame(input_container, fg_color="transparent")
        entry_row.pack(fill="x", pady=(0, 5))

        self.entry_task = ctk.CTkEntry(
            entry_row, placeholder_text="学習内容を入力..."
        )
        self.entry_task.pack(side="left", fill="x", expand=True, padx=(0, 8))

        btn_add = ctk.CTkButton(
            entry_row, text="追加", width=65, command=self.on_add_task
        )
        btn_add.pack(side="right")

        self.chk_review_var = ctk.BooleanVar(value=True)
        self.chk_review = ctk.CTkCheckBox(
            input_container,
            text="復習予定を自動生成 (翌日:2pt / 1週:3pt / 1ヶ月:5pt)",
            variable=self.chk_review_var,
            font=("Helvetica", 11),
        )
        self.chk_review.pack(anchor="w", padx=5)

    def load_tasks(self):
        for widget in self.task_frame.winfo_children():
            widget.destroy()

        tasks = db.get_tasks_by_date(self.date_str)
        if not tasks:
            empty_lbl = ctk.CTkLabel(
                self.task_frame, text="予定はありません", text_color="gray"
            )
            empty_lbl.pack(pady=25)
            return

        for (
            task_id,
            content,
            priority,
            is_completed,
            is_review,
            stage,
        ) in tasks:
            row = ctk.CTkFrame(self.task_frame)
            row.pack(fill="x", pady=3, padx=2)

            chk_var = ctk.BooleanVar(value=bool(is_completed))
            chk = ctk.CTkCheckBox(
                row,
                text="",
                variable=chk_var,
                width=24,
                command=lambda t_id=task_id, st=is_completed: self.on_toggle_task(
                    t_id, st
                ),
            )
            chk.pack(side="left", padx=5)

            stage_tag = f"[{STAGE_NAMES.get(stage, '')}] "
            pt_tag = f"(+{STAGE_POINTS.get(stage, 10)}pt) "
            display_text = (
                f"{stage_tag}{pt_tag}{content}" if is_review else content
            )
            text_color = "black" 

            lbl = ctk.CTkLabel(
                row,
                text=display_text,
                text_color=text_color,
                anchor="w",
                font=("Helvetica", 12),
            )
            lbl.pack(side="left", fill="x", expand=True, padx=5)

            btn_del = ctk.CTkButton(
                row,
                text="✕",
                width=28,
                height=24,
                fg_color="#D32F2F",
                hover_color="#9A0007",
                command=lambda t_id=task_id: self.on_delete_task(t_id),
            )
            btn_del.pack(side="right", padx=5)

    def notify_change(self):
        if self.on_update_callback:
            self.on_update_callback()

    def on_add_task(self):
        text = self.entry_task.get().strip()
        if text:
            db.add_task_with_reviews(
                self.date_str, text, generate_reviews=self.chk_review_var.get()
            )
            self.entry_task.delete(0, "end")
            self.load_tasks()
            self.notify_change()

    def on_delete_task(self, task_id):
        db.delete_task(task_id)
        self.load_tasks()
        self.notify_change()

    def on_toggle_task(self, task_id, current_status):
        db.toggle_completed(task_id, current_status)
        self.load_tasks()
        self.notify_change()

    def on_close(self):
        self.notify_change()
        self.destroy()


# ==========================================
# 5. メインカレンダー画面 (CTk)
# ==========================================
class CalendarApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.geometry("880x700")
        self.title("復習管理カレンダー & スコアボード")

        calendar.setfirstweekday(calendar.SUNDAY)

        now = datetime.now()
        self.year = now.year
        self.month = now.month

        # 1. スコアボード
        self.create_score_dashboard()

        # 2. 月移動 & ショップボタンヘッダー
        self.create_header()

        # 3. カレンダーグリッド枠
        self.cal_frame = ctk.CTkFrame(self)
        self.cal_frame.pack(pady=10, padx=20)

        self.render_all()

    def create_score_dashboard(self):
        self.score_container = ctk.CTkFrame(self)
        self.score_container.pack(fill="x", padx=25, pady=(15, 5))

        self.score_labels = {}
        cards = [
            (0, "当日達成", "#3A3A3A"),
            (1, "翌日復習", "#1E4620"),
            (2, "1週間後復習", "#1B3B6F"),
            (3, "1ヶ月後復習", "#5A3D1E"),
            ("total", "総合成績", "#5C2040"),
        ]

        for idx, (key, title, bg_col) in enumerate(cards):
            card = ctk.CTkFrame(self.score_container, fg_color=bg_col)
            card.pack(side="left", fill="both", expand=True, padx=4, pady=6)

            lbl_title = ctk.CTkLabel(
                card,
                text=title,
                font=("Helvetica", 11, "bold"),
                text_color="#E0E0E0",
            )
            lbl_title.pack(pady=(4, 0))

            lbl_val = ctk.CTkLabel(
                card,
                text="0 pt",
                font=("Helvetica", 14, "bold"),
                text_color="#FFFFFF",
            )
            lbl_val.pack(pady=(0, 4))

            self.score_labels[key] = lbl_val

    def create_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(10, 5), padx=25)

        btn_prev = ctk.CTkButton(
            header, text="◀ 前月", width=70, command=self.prev_month
        )
        btn_prev.pack(side="left")

        self.lbl_title = ctk.CTkLabel(
            header, text="", font=("Helvetica", 18, "bold")
        )
        self.lbl_title.pack(side="left", expand=True)

        # ショップボタン
        btn_shop = ctk.CTkButton(
            header,
            text="ショップ & 実績",
            width=130,
            fg_color="#D97706",
            hover_color="#B45309",
            command=self.open_shop,
        )
        btn_shop.pack(side="right", padx=(10, 0))

        btn_next = ctk.CTkButton(
            header, text="翌月 ▶", width=70, command=self.next_month
        )
        btn_next.pack(side="right")

    def open_shop(self):
        ShopPopup(self, on_update_callback=self.render_all)

    def update_scores(self):
        scores = db.get_stage_scores()
        for stage in [0, 1, 2, 3]:
            data = scores.get(stage, {"points": 0, "count": 0})
            self.score_labels[stage].configure(
                text=f"{data['points']} pt\n({data['count']}回)"
            )
        self.score_labels["total"].configure(
            text=f"{scores.get('total', 0)} pt"
        )

    def render_all(self):
        self.update_scores()
        self.render_calendar()

    def render_calendar(self):
        self.lbl_title.configure(text=f"{self.year}年 {self.month}月")

        # 現在のスキン設定を取得
        current_skin_id = db.get_current_skin()
        skin_info = SKIN_PRESETS.get(current_skin_id, SKIN_PRESETS["blue"])

        for widget in self.cal_frame.winfo_children():
            widget.destroy()

        # 曜日のヘッダー
        weekdays = ["日", "月", "火", "水", "木", "金", "土"]
        for col, name in enumerate(weekdays):
            color = (
                "red"
                if col == 0
                else ("blue" if col == 6 else ("#333333", "#CCCCCC"))
            )
            lbl = ctk.CTkLabel(
                self.cal_frame,
                text=name,
                font=("Helvetica", 14, "bold"),
                text_color=color,
                width=105,
            )
            lbl.grid(row=0, column=col, padx=2, pady=4)

        task_counts = db.get_month_task_counts(self.year, self.month)
        month_days = calendar.monthcalendar(self.year, self.month)

        for row_idx, week in enumerate(month_days):
            for col_idx, day in enumerate(week):
                if day == 0:
                    btn = ctk.CTkButton(
                        self.cal_frame,
                        text="",
                        width=105,
                        height=60,
                        state="disabled",
                        fg_color="transparent",
                    )
                else:
                    date_key = f"{self.year:04d}-{self.month:02d}-{day:02d}"
                    count = task_counts.get(date_key, 0)

                    if count > 0:
                        btn_text = f"{day}\n(残り: {count}件)"
                        fg_col = skin_info["highlight"]
                    else:
                        btn_text = f"{day}\n"
                        fg_col = skin_info["primary"]

                    text_col = (
                        "red"
                        if col_idx == 0
                        else ("blue" if col_idx == 6 else "black")
                    )

                    btn = ctk.CTkButton(
                        self.cal_frame,
                        text=btn_text,
                        width=105,
                        height=60,
                        font=("Helvetica", 12),
                        text_color=text_col,
                        fg_color=fg_col,
                        corner_radius=8,
                        command=lambda d=day: self.open_task_popup(d),
                    )

                btn.grid(row=row_idx + 1, column=col_idx, padx=3, pady=2)

    def open_task_popup(self, day):
        TaskPopup(
            self,
            self.year,
            self.month,
            day,
            on_update_callback=self.render_all,
        )

    def prev_month(self):
        if self.month == 1:
            self.month = 12
            self.year -= 1
        else:
            self.month -= 1
        self.render_calendar()

    def next_month(self):
        if self.month == 12:
            self.month = 1
            self.year += 1
        else:
            self.month += 1
        self.render_calendar()


# ==========================================
# 6. アプリケーション起動
# ==========================================
if __name__ == "__main__":
    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")

    app = CalendarApp()
    app.mainloop()

