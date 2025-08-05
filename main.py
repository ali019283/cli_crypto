#!/usr/bin/env python
import curses
from binance.client import Client
import pandas as pd
import numpy as np
from time import time

class BinanceTerminal:
    def __init__(self):
        self.client = Client()
        self.symbol = "BTCUSDT"
        self.symbol_display = "BTC/USDT"
        self.interval = "1h"
        self.limit = 400
        self.data = None
        self.last_update = 0
        self.mode = 'normal'
        self.refresh_rate = 60
        self.def_width = 0.5
        self.scroll_offset = 0

        self.pairs = ["BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT"]
        self.intervals = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]
        self.selected_nav = 0
        self.selected_indicator = 0

        self.active_indicators = {
            'RSI': True,
            'MACD': True,
            'Stochastic': False,
            'EMA20': False,
            'EMA50': True
        }
        self.indicator_menu = [
            ("RSI", 'RSI'),
            ("MACD", 'MACD'),
            ("Stochastic", 'Stochastic'),
            ("EMA 20", 'EMA20'),
            ("EMA 50", 'EMA50')
        ]

    def fetch_data(self):
        try:
            klines = self.client.get_klines(
                symbol=self.symbol,
                interval=self.interval,
                limit=self.limit
            )
            self.data = pd.DataFrame(klines, columns=[
                "timestamp", "open", "high", "low", "close", "volume",
                "close_time", "quote_asset_volume", "trades",
                "taker_buy_base", "taker_buy_quote", "ignore"
            ])
            for col in ["open", "high", "low", "close", "volume"]:
                self.data[col] = self.data[col].astype(float)
            self.calculate_indicators()
            self.last_update = time()
        except Exception as e:
            return False
        return True

    def calculate_indicators(self):
        closes = self.data['close'].values
        highs = self.data['high'].values
        lows = self.data['low'].values

        if self.active_indicators['EMA20']:
            self.data['EMA20'] = pd.Series(closes).ewm(span=20, adjust=False).mean()
        else:
            self.data['EMA20'] = np.nan
        if self.active_indicators['EMA50']:
            self.data['EMA50'] = pd.Series(closes).ewm(span=50, adjust=False).mean()
        else:
            self.data['EMA50'] = np.nan

        if self.active_indicators['RSI']:
            delta = self.data['close'].diff()
            gain = delta.where(delta > 0, 0)
            loss = -delta.where(delta < 0, 0)
            avg_gain = gain.rolling(14).mean()
            avg_loss = loss.rolling(14).mean()
            rs = avg_gain / avg_loss
            self.data['RSI'] = 100 - (100 / (1 + rs))
            self.data['RSI'] = self.data['RSI'].fillna(50)
        else:
            self.data['RSI'] = np.nan

        if self.active_indicators['MACD']:
            ema12 = pd.Series(closes).ewm(span=12, adjust=False).mean()
            ema26 = pd.Series(closes).ewm(span=26, adjust=False).mean()
            self.data['MACD'] = ema12 - ema26
            self.data['Signal'] = self.data['MACD'].ewm(span=9, adjust=False).mean()
            self.data['Histogram'] = self.data['MACD'] - self.data['Signal']
        else:
            self.data['MACD'] = np.nan
            self.data['Signal'] = np.nan
            self.data['Histogram'] = np.nan

        if self.active_indicators['Stochastic']:
            low_min = self.data['low'].rolling(14).min()
            high_max = self.data['high'].rolling(14).max()
            self.data['%K'] = 100 * ((self.data['close'] - low_min) / (high_max - low_min))
            self.data['%D'] = self.data['%K'].rolling(3).mean()
        else:
            self.data['%K'] = np.nan
            self.data['%D'] = np.nan

    def draw_chart(self, stdscr):
        height, width = stdscr.getmaxyx()
        if self.data is None or height < 10 or width < 20:
            return

        header_height = 5
        footer_height = 1
        chart_height = height - header_height - footer_height

        active_indicators = [ind for ind in ['RSI', 'MACD', 'Stochastic']
                             if self.active_indicators[ind]]
        show_indicators = len(active_indicators) > 0

        if show_indicators:
            chart_width = int(width * self.def_width)
            indicators_width = width - chart_width
        else:
            chart_width = width
            indicators_width = 0

        max_offset = max(0, len(self.data) - chart_width)
        self.scroll_offset = max(0, min(self.scroll_offset, max_offset))

        start = len(self.data) - chart_width - self.scroll_offset
        end = len(self.data) - self.scroll_offset
        visible_data = self.data.iloc[start:end].reset_index(drop=True)

        min_price = visible_data['low'].min()
        max_price = visible_data['high'].max()
        price_range = max_price - min_price if max_price != min_price else 1

        for i, (_, row) in enumerate(visible_data.iterrows()):
            x = i

            high_pos = int(chart_height * (max_price - row['high']) / price_range)
            low_pos = int(chart_height * (max_price - row['low']) / price_range)
            open_pos = int(chart_height * (max_price - row['open']) / price_range)
            close_pos = int(chart_height * (max_price - row['close']) / price_range)

            high_pos = max(0, min(chart_height - 1, high_pos))
            low_pos = max(0, min(chart_height - 1, low_pos))
            upper = min(open_pos, close_pos)
            lower = max(open_pos, close_pos)

            color = curses.color_pair(1) if row['close'] >= row['open'] else curses.color_pair(2)

            for y in range(high_pos, low_pos + 1):
                if 0 <= y < chart_height and 0 <= x < chart_width:
                    try:
                        stdscr.addch(header_height + y, x, curses.ACS_VLINE)
                    except:
                        pass

            for y in range(upper, lower + 1):
                if 0 <= y < chart_height and 0 <= x < chart_width:
                    try:
                        stdscr.addch(header_height + y, x, curses.ACS_CKBOARD, color)
                    except:
                        pass

            if self.active_indicators['EMA20'] and 'EMA20' in row and not pd.isna(row['EMA20']):
                ema20_pos = int(chart_height * (max_price - row['EMA20']) / price_range)
                ema20_pos = max(0, min(chart_height - 1, ema20_pos))
                if 0 <= ema20_pos < chart_height and 0 <= x < chart_width:
                    try:
                        stdscr.addch(header_height + ema20_pos, x, '.', curses.color_pair(3))
                    except:
                        pass

            if self.active_indicators['EMA50'] and 'EMA50' in row and not pd.isna(row['EMA50']):
                ema50_pos = int(chart_height * (max_price - row['EMA50']) / price_range)
                ema50_pos = max(0, min(chart_height - 1, ema50_pos))
                if 0 <= ema50_pos < chart_height and 0 <= x < chart_width:
                    try:
                        stdscr.addch(header_height + ema50_pos, x, '.', curses.color_pair(4))
                    except:
                        pass

        if show_indicators:
            panel_height = chart_height // len(active_indicators)

            for i, indicator in enumerate(active_indicators):
                y_start = header_height + (i * panel_height)

                try:
                    stdscr.addstr(y_start, chart_width, "┌" + "─" * (indicators_width - 2) + "┐")
                    stdscr.addstr(y_start, chart_width + (indicators_width - len(indicator)) // 2, f" {indicator} ")
                except:
                    pass

                if indicator == 'RSI':
                    self.draw_rsi(stdscr, y_start + 1, chart_width + 1, indicators_width - 2, panel_height - 2, visible_data)
                elif indicator == 'MACD':
                    self.draw_macd(stdscr, y_start + 1, chart_width + 1, indicators_width - 2, panel_height - 2, visible_data)
                elif indicator == 'Stochastic':
                    self.draw_stochastic(stdscr, y_start + 1, chart_width + 1, indicators_width - 2, panel_height - 2, visible_data)

                try:
                    stdscr.addstr(y_start + panel_height - 1, chart_width, "└" + "─" * (indicators_width - 2) + "┘")
                except:
                    pass

    def draw_rsi(self, stdscr, y, x, width, height, data):
        if 'RSI' not in data or data['RSI'].isnull().all():
            return

        values = data['RSI'].values[-width:]

        try:
            stdscr.addstr(y, x, "70 ", curses.color_pair(1))
            stdscr.addstr(y + height // 2, x, "50 ")
            stdscr.addstr(y + height - 1, x, "30 ", curses.color_pair(2))

            for line_y in [y, y + height // 2, y + height - 1]:
                stdscr.addstr(line_y, x + 3, "┤" + "─" * (width - 4))
        except:
            pass

        prev_y = None
        for i in range(min(len(values), width)):
            val = values[i]
            if np.isnan(val):
                continue

            curr_y = y + int(height * (1 - val / 100))
            curr_y = max(y, min(y + height - 1, curr_y))

            if prev_y is not None:
                for line_y in range(min(prev_y, curr_y), max(prev_y, curr_y) + 1):
                    try:
                        stdscr.addch(line_y, x + i, curses.ACS_CKBOARD,
                                     curses.color_pair(1) if val > 70 else
                                     curses.color_pair(2) if val < 30 else 0)
                    except:
                        pass

            try:
                stdscr.addch(curr_y, x + i, '●',
                             curses.color_pair(1) if val > 70 else
                             curses.color_pair(2) if val < 30 else 0)
            except:
                pass

            prev_y = curr_y

    def draw_macd(self, stdscr, y, x, width, height, data):
        if any(col not in data.columns for col in ['MACD', 'Signal', 'Histogram']):
            return
        if data['MACD'].isnull().all() or data['Signal'].isnull().all() or data['Histogram'].isnull().all():
            return

        macd = data['MACD'].values[-width:]
        signal = data['Signal'].values[-width:]
        hist = data['Histogram'].values[-width:]

        all_vals = np.concatenate([macd, signal])
        min_val = np.nanmin(all_vals)
        max_val = np.nanmax(all_vals)
        val_range = max_val - min_val if max_val != min_val else 1

        try:
            zero_pos = y + int(height * (1 - (0 - min_val) / val_range))
            zero_pos = max(y, min(y + height - 1, zero_pos))
            stdscr.addstr(zero_pos, x, "┤" + "─" * (width - 1))
        except:
            pass

        for i in range(min(len(macd), width)):
            h = hist[i]
            if not np.isnan(h):
                h_pos = y + int(height * (1 - (h - min_val) / val_range))
                h_pos = max(y, min(y + height - 1, h_pos))
                zero_pos = y + int(height * (1 - (0 - min_val) / val_range))
                zero_pos = max(y, min(y + height - 1, zero_pos))

                for bar_y in range(min(h_pos, zero_pos), max(h_pos, zero_pos) + 1):
                    try:
                        stdscr.addch(bar_y, x + i, '▄',
                                     curses.color_pair(1) if h >= 0 else curses.color_pair(2))
                    except:
                        pass

            if not np.isnan(macd[i]):
                m_pos = y + int(height * (1 - (macd[i] - min_val) / val_range))
                m_pos = max(y, min(y + height - 1, m_pos))
                try:
                    stdscr.addch(m_pos, x + i, '○', curses.color_pair(3))
                except:
                    pass

            if not np.isnan(signal[i]):
                s_pos = y + int(height * (1 - (signal[i] - min_val) / val_range))
                s_pos = max(y, min(y + height - 1, s_pos))
                try:
                    stdscr.addch(s_pos, x + i, '×', curses.color_pair(4))
                except:
                    pass

    def draw_stochastic(self, stdscr, y, x, width, height, data):
        if '%K' not in data or '%D' not in data:
            return
        if data['%K'].isnull().all() or data['%D'].isnull().all():
            return

        k = data['%K'].values[-width:]
        d = data['%D'].values[-width:]

        try:
            stdscr.addstr(y, x, "80 ")
            stdscr.addstr(y + height // 2, x, "50 ")
            stdscr.addstr(y + height - 1, x, "20 ")

            for line_y in [y, y + height // 2, y + height - 1]:
                stdscr.addstr(line_y, x + 3, "┤" + "─" * (width - 4))
        except:
            pass

        prev_k = None
        prev_d = None
        for i in range(min(len(k), width)):
            if not np.isnan(k[i]):
                curr_k = y + int(height * (1 - k[i] / 100))
                curr_k = max(y, min(y + height - 1, curr_k))

                if prev_k is not None:
                    for line_y in range(min(prev_k, curr_k), max(prev_k, curr_k) + 1):
                        try:
                            stdscr.addch(line_y, x + i, curses.ACS_CKBOARD, curses.color_pair(3))
                        except:
                            pass

                try:
                    stdscr.addch(curr_k, x + i, 'K', curses.color_pair(3))
                except:
                    pass

                prev_k = curr_k

            if not np.isnan(d[i]):
                curr_d = y + int(height * (1 - d[i] / 100))
                curr_d = max(y, min(y + height - 1, curr_d))

                if prev_d is not None:
                    for line_y in range(min(prev_d, curr_d), max(prev_d, curr_d) + 1):
                        try:
                            stdscr.addch(line_y, x + i, curses.ACS_CKBOARD, curses.color_pair(4))
                        except:
                            pass

                try:
                    stdscr.addch(curr_d, x + i, 'D', curses.color_pair(4))
                except:
                    pass

                prev_d = curr_d

    def draw_header(self, stdscr):
        height, width = stdscr.getmaxyx()

        header = f" {self.symbol_display} | {self.interval} "
        try:
            stdscr.addstr(0, (width - len(header)) // 2, header, curses.A_REVERSE)
        except:
            pass

        if self.data is not None and not self.data.empty:
            last = self.data.iloc[-1]
            change = (last['close'] - last['open']) / last['open'] * 100
            change_color = curses.color_pair(1) if change >= 0 else curses.color_pair(2)
            price_str = f" ${last['close']:.2f} ({change:+.2f}%) "
            try:
                stdscr.addstr(1, (width - len(price_str)) // 2, price_str, change_color)
            except:
                pass

    def draw_navbar(self, stdscr):
        height, width = stdscr.getmaxyx()

        pairs_text = "Pairs: "
        for i, pair in enumerate(self.pairs):
            if self.selected_nav == 0:
                if i == (self.pairs.index(self.symbol_display) if self.symbol_display in self.pairs else 0):
                    pairs_text += f"[{pair}] "
                else:
                    pairs_text += f"{pair} "
            else:
                if pair == self.symbol_display:
                    pairs_text += f"<{pair}> "
                else:
                    pairs_text += f"{pair} "

        try:
            stdscr.addstr(2, 0, pairs_text[:width - 1])
        except:
            pass

        intervals_text = "Intervals: "
        for i, interval in enumerate(self.intervals):
            if self.selected_nav == 1 and i == self.intervals.index(self.interval):
                intervals_text += f"[{interval}] "
            else:
                if interval == self.interval:
                    intervals_text += f"<{interval}> "
                else:
                    intervals_text += f"{interval} "

        try:
            stdscr.addstr(3, 0, intervals_text[:width - 1])
        except:
            pass

        indicators_text = "Indicators: "
        for i, (name, key) in enumerate(self.indicator_menu):
            active = self.active_indicators.get(key, False)
            if self.selected_nav == 2 and i == self.selected_indicator:
                indicator_str = f"[{'*' if active else ''}{name}] "
            else:
                indicator_str = f"{'*' if active else ''}{name} "
            indicators_text += indicator_str

        try:
            stdscr.addstr(4, 0, indicators_text[:width - 1])
        except:
            pass

    def handle_input(self, stdscr):
        c = stdscr.getch()

        if c == ord('q'):
            return False

        elif c == ord('i'):
            self.mode = 'insert'
        elif c == ord('n'):
            self.mode = 'normal'

        elif self.mode == 'insert':
            if c == ord('l'):
                self.scroll_offset = max(0, self.scroll_offset - 1)
            elif c == ord('h'):
                max_offset = max(0, len(self.data) - 1) if self.data is not None else 0
                self.scroll_offset = min(max_offset, self.scroll_offset + 1)
            elif c == ord('j'):
                self.def_width -= 0.05
            elif c == ord('k'):
                self.def_width += 0.05

        elif self.mode == 'normal':
            if c == ord('j'):
                self.selected_nav = (self.selected_nav + 1) % 3
            elif c == ord('k'):
                self.selected_nav = (self.selected_nav - 1) % 3
            elif c == ord('l'):
                if self.selected_nav == 0:
                    current_index = self.pairs.index(self.symbol_display) if self.symbol_display in self.pairs else 0
                    current_index = (current_index + 1) % len(self.pairs)
                    self.symbol_display = self.pairs[current_index]
                    self.symbol = self.symbol_display.replace("/", "")
                    self.fetch_data()
                    self.scroll_offset = 0
                elif self.selected_nav == 1:
                    current_index = self.intervals.index(self.interval)
                    current_index = (current_index + 1) % len(self.intervals)
                    self.interval = self.intervals[current_index]
                    self.fetch_data()
                    self.scroll_offset = 0
                elif self.selected_nav == 2:
                    self.selected_indicator = (self.selected_indicator + 1) % len(self.indicator_menu)
            elif c == ord('h'):
                if self.selected_nav == 0:
                    current_index = self.pairs.index(self.symbol_display) if self.symbol_display in self.pairs else 0
                    current_index = (current_index - 1 + len(self.pairs)) % len(self.pairs)
                    self.symbol_display = self.pairs[current_index]
                    self.symbol = self.symbol_display.replace("/", "")
                    self.fetch_data()
                    self.scroll_offset = 0
                elif self.selected_nav == 1:
                    current_index = self.intervals.index(self.interval)
                    current_index = (current_index - 1 + len(self.intervals)) % len(self.intervals)
                    self.interval = self.intervals[current_index]
                    self.fetch_data()
                    self.scroll_offset = 0
                elif self.selected_nav == 2:
                    self.selected_indicator = (self.selected_indicator - 1) % len(self.indicator_menu)
            elif c == ord(' '):
                if self.selected_nav == 2:
                    key = self.indicator_menu[self.selected_indicator][1]
                    self.active_indicators[key] = not self.active_indicators[key]
                    self.calculate_indicators()
                    self.scroll_offset = 0

        return True

    def run(self, stdscr):
        curses.curs_set(0)
        stdscr.nodelay(False)
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_GREEN, -1)
        curses.init_pair(2, curses.COLOR_RED, -1)
        curses.init_pair(3, curses.COLOR_YELLOW, -1)
        curses.init_pair(4, curses.COLOR_CYAN, -1)

        self.fetch_data()

        while True:
            stdscr.clear()
            self.draw_header(stdscr)
            self.draw_navbar(stdscr)
            self.draw_chart(stdscr)
            stdscr.refresh()

            if not self.handle_input(stdscr):
                break

            if time() - self.last_update > self.refresh_rate:
                self.fetch_data()

def main():
    app = BinanceTerminal()
    curses.wrapper(app.run)

if __name__ == "__main__":
    main()
