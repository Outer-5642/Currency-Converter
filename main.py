import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
import urllib.request
import urllib.error
from datetime import datetime

HISTORY_FILE = "history.json"

# Fallback rates relative to USD (used if API is unavailable)
FALLBACK_RATES = {
    "USD": 1.0,
    "EUR": 0.92,
    "RUB": 90.5,
    "GBP": 0.79,
    "CNY": 7.24,
    "JPY": 149.5,
    "KZT": 448.0,
    "BYN": 3.27,
    "UAH": 39.5,
    "TRY": 32.1,
}

CURRENCIES = sorted(FALLBACK_RATES.keys())


def fetch_rates(base: str = "USD") -> dict:
    """Fetch live rates from exchangerate-api (open endpoint, no key needed)."""
    url = f"https://open.er-api.com/v6/latest/{base}"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            if data.get("result") == "success":
                return data["rates"]
    except Exception:
        pass
    # Build fallback rates relative to requested base
    base_usd = FALLBACK_RATES.get(base, 1.0)
    return {cur: round(rate / base_usd, 6) for cur, rate in FALLBACK_RATES.items()}


def load_history() -> list:
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return []
    return []


def save_history(history: list):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


class CurrencyConverter:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Currency Converter — Конвертер валют")
        self.root.resizable(False, False)

        self.history = load_history()
        self.rates: dict = {}
        self.current_base: str = ""

        self._build_converter_frame()
        self._build_history_frame()
        self._build_status_bar()

        # Load rates for default base on startup
        self._load_rates(self.from_var.get())

    # ── Converter UI ─────────────────────────────────────────────────────────

    def _build_converter_frame(self):
        frame = ttk.LabelFrame(self.root, text="Конвертация", padding=12)
        frame.grid(row=0, column=0, padx=10, pady=8, sticky="ew")

        ttk.Label(frame, text="Сумма:").grid(row=0, column=0, sticky="w")
        self.amount_var = tk.StringVar(value="1")
        ttk.Entry(frame, textvariable=self.amount_var, width=16).grid(
            row=0, column=1, padx=6)

        ttk.Label(frame, text="Из:").grid(row=0, column=2, sticky="w")
        self.from_var = tk.StringVar(value="USD")
        from_cb = ttk.Combobox(frame, textvariable=self.from_var,
                               values=CURRENCIES, width=8, state="readonly")
        from_cb.grid(row=0, column=3, padx=6)
        from_cb.bind("<<ComboboxSelected>>", lambda e: self._load_rates(self.from_var.get()))

        ttk.Label(frame, text="В:").grid(row=0, column=4, sticky="w")
        self.to_var = tk.StringVar(value="RUB")
        ttk.Combobox(frame, textvariable=self.to_var,
                     values=CURRENCIES, width=8, state="readonly").grid(
            row=0, column=5, padx=6)

        ttk.Button(frame, text="Конвертировать", command=self.convert).grid(
            row=0, column=6, padx=10)

        # Result label
        self.result_var = tk.StringVar(value="")
        ttk.Label(frame, textvariable=self.result_var,
                  font=("Arial", 13, "bold"), foreground="#1a6e1a").grid(
            row=1, column=0, columnspan=7, pady=(10, 0))

    # ── History table ─────────────────────────────────────────────────────────

    def _build_history_frame(self):
        frame = ttk.LabelFrame(self.root, text="История конвертаций", padding=8)
        frame.grid(row=1, column=0, padx=10, pady=4, sticky="nsew")

        cols = ("date", "amount", "from", "to", "result", "rate")
        self.tree = ttk.Treeview(frame, columns=cols, show="headings", height=12)

        headers = {
            "date": ("Дата и время", 140),
            "amount": ("Сумма", 90),
            "from": ("Из", 65),
            "to": ("В", 65),
            "result": ("Результат", 110),
            "rate": ("Курс", 100),
        }
        for col, (text, width) in headers.items():
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="center")

        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")

        ttk.Button(self.root, text="Очистить историю",
                   command=self.clear_history).grid(row=2, column=0, pady=4)

        self._refresh_history_table()

    # ── Status bar ────────────────────────────────────────────────────────────

    def _build_status_bar(self):
        self.status_var = tk.StringVar(value="Загрузка курсов...")
        ttk.Label(self.root, textvariable=self.status_var,
                  foreground="gray").grid(row=3, column=0, padx=10, pady=(0, 6), sticky="w")

    # ── Logic ─────────────────────────────────────────────────────────────────

    def _load_rates(self, base: str):
        if base == self.current_base:
            return
        self.status_var.set(f"Загрузка курсов для {base}...")
        self.root.update_idletasks()
        self.rates = fetch_rates(base)
        self.current_base = base
        source = "онлайн (open.er-api.com)" if self.rates else "резервные данные"
        self.status_var.set(
            f"Курсы для {base} загружены ({source}) — {datetime.now().strftime('%H:%M:%S')}")

    def validate_amount(self, value: str) -> float:
        value = value.strip().replace(",", ".")
        amount = float(value)
        if amount <= 0:
            raise ValueError("Сумма должна быть положительным числом.")
        return amount

    def convert(self):
        # Validate amount
        try:
            amount = self.validate_amount(self.amount_var.get())
        except ValueError as e:
            messagebox.showerror("Ошибка", f"Некорректная сумма: {e}")
            return

        from_cur = self.from_var.get()
        to_cur = self.to_var.get()

        # Ensure rates are loaded for current base
        self._load_rates(from_cur)

        if to_cur not in self.rates:
            messagebox.showerror("Ошибка", f"Курс для {to_cur} недоступен.")
            return

        rate = self.rates[to_cur]
        result = round(amount * rate, 4)

        self.result_var.set(
            f"{amount:,.2f} {from_cur}  =  {result:,.4f} {to_cur}   (курс: 1 {from_cur} = {rate} {to_cur})")

        # Save to history
        record = {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "amount": amount,
            "from": from_cur,
            "to": to_cur,
            "result": result,
            "rate": rate,
        }
        self.history.append(record)
        save_history(self.history)
        self._refresh_history_table()

    def _refresh_history_table(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        for rec in reversed(self.history):
            self.tree.insert("", "end", values=(
                rec["date"],
                f"{rec['amount']:,.2f}",
                rec["from"],
                rec["to"],
                f"{rec['result']:,.4f}",
                rec["rate"],
            ))

    def clear_history(self):
        if not self.history:
            messagebox.showinfo("История", "История уже пуста.")
            return
        if messagebox.askyesno("Очистить историю", "Удалить всю историю конвертаций?"):
            self.history = []
            save_history(self.history)
            self._refresh_history_table()
            self.result_var.set("")


def main():
    root = tk.Tk()
    CurrencyConverter(root)
    root.mainloop()


if __name__ == "__main__":
    main()
