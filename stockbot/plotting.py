"""Διαδραστικά διαγράμματα Plotly – ανάλυση και χαρτοφυλάκιο."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

import forecast as F

UP, DOWN, GREY, BLUE, ORANGE, PURPLE = "#1a9850", "#d73027", "#bbbbbb", "#4575b4", "#f46d43", "#762a83"
TV_UP, TV_DN = "#26a69a", "#ef5350"                 # χρώματα κεριών όπως TradingView / Capital.gr


def build_figure(ticker: str, name: str, df: pd.DataFrame, fc: dict, days: int = 504) -> go.Figure:
    """Τιμή + μέσοι + Bollinger + κώνος πρόγνωσης 20 ημερών, προτεινόμενη θέση, RSI."""
    d = df.tail(days)
    expo = F.target_exposure(df.Close, fc["target_vol"]).reindex(d.index)
    ch = expo.diff().fillna(0)
    ups, downs = ch[ch > 0].index, ch[ch < 0].index

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.62, 0.2, 0.18],
                        vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(x=d.index, open=d.Open, high=d.High, low=d.Low, close=d.Close,
                                 name="Τιμή", showlegend=False), 1, 1)
    m, s = d.Close.rolling(20).mean(), d.Close.rolling(20).std(ddof=0)
    fig.add_trace(go.Scatter(x=d.index, y=m + 2 * s, line=dict(width=0), showlegend=False, hoverinfo="skip"), 1, 1)
    fig.add_trace(go.Scatter(x=d.index, y=m - 2 * s, fill="tonexty", line=dict(width=0),
                             fillcolor="rgba(150,150,150,0.13)", name="Bollinger"), 1, 1)
    fig.add_trace(go.Scatter(x=d.index, y=df.Close.rolling(50).mean().reindex(d.index), name="SMA50",
                             line=dict(width=1.2, color=BLUE)), 1, 1)
    fig.add_trace(go.Scatter(x=d.index, y=df.Close.rolling(200).mean().reindex(d.index), name="SMA200",
                             line=dict(width=1.2, color=ORANGE)), 1, 1)

    # κώνος πρόγνωσης
    last_dt, px = d.index[-1], fc["price"]
    A = F.ann_days(df.index)
    fut = (pd.date_range if A == 365 else pd.bdate_range)(last_dt, periods=fc["horizon"] + 1)
    t = np.arange(len(fut)) / A
    sig = fc["vol"] * np.sqrt(t)
    q = fc["range_q"]
    for lo, hi, alpha, label in ((q[0], q[3], 0.10, "Εύρος 95%"), (q[1], q[2], 0.22, "Εύρος 68%")):
        fig.add_trace(go.Scatter(x=fut, y=px * np.exp(hi * sig), line=dict(width=0), showlegend=False,
                                 hoverinfo="skip"), 1, 1)
        fig.add_trace(go.Scatter(x=fut, y=px * np.exp(lo * sig), fill="tonexty", line=dict(width=0),
                                 fillcolor=f"rgba(69,117,180,{alpha})", name=label), 1, 1)

    fig.add_trace(go.Scatter(x=ups, y=d.loc[ups, "Low"] * 0.97, mode="markers", name="Αύξηση θέσης",
                             marker=dict(symbol="triangle-up", size=10, color=UP)), 1, 1)
    fig.add_trace(go.Scatter(x=downs, y=d.loc[downs, "High"] * 1.03, mode="markers", name="Μείωση θέσης",
                             marker=dict(symbol="triangle-down", size=10, color=DOWN)), 1, 1)

    fig.add_trace(go.Scatter(x=expo.index, y=expo * 100, fill="tozeroy", name="Προτεινόμενη θέση %",
                             line=dict(color=UP, width=1.2, shape="hv"), showlegend=False), 2, 1)
    r = d.Close.diff()
    rs = r.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean() / (-r.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    fig.add_trace(go.Scatter(x=d.index, y=100 - 100 / (1 + rs), name="RSI", showlegend=False,
                             line=dict(color=PURPLE, width=1)), 3, 1)
    for y, c in [(70, DOWN), (30, UP)]:
        fig.add_hline(y=y, line=dict(dash="dot", color=c, width=1), row=3, col=1)
    fig.update_yaxes(title_text="Θέση %", range=[0, 105], row=2, col=1)
    fig.update_yaxes(title_text="RSI", range=[0, 100], row=3, col=1)
    fig.update_layout(
        title=dict(text=f"{ticker} – {name}<br><sup>{fc['date']} · προτεινόμενη θέση {fc['exposure']:.0%} · "
                        f"κίνδυνος πτώσης {fc['drop_risk']:.0%}</sup>", x=0, font=dict(size=15)),
        height=720, margin=dict(l=10, r=10, t=70, b=40), xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", y=-0.04, x=0, yanchor="top"))
    return fig


# ------------------------------------------------------------------------------------------------
#  Επαγγελματικό διάγραμμα (σελίδα «Ανάλυση»): τύπος, δείκτες, πάνελ, εργαλεία σχεδίασης
# ------------------------------------------------------------------------------------------------
OVERLAYS = ["SMA 20", "SMA 50", "SMA 200", "EMA 20", "Bollinger", "Ichimoku", "VWAP", "Πρόγνωση 20 ημ."]
PANELS = ["Όγκος", "RSI", "RSI 7", "Stoch RSI", "MACD", "Stochastic", "Προτεινόμενη θέση"]   # «RSI» = RSI 14
KINDS = ["Κεριά", "Γραμμή", "Περιοχή", "Ράβδοι OHLC", "Heikin-Ashi"]
DRAW_TOOLS = ["drawline", "drawopenpath", "drawrect", "drawcircle", "eraseshape"]
CHART_CONFIG = {"modeBarButtonsToAdd": DRAW_TOOLS, "showSendToCloud": False, "displayModeBar": True,
                "modeBarButtonsToRemove": ["sendChartToCloud", "select2d", "lasso2d"], "scrollZoom": True, "displaylogo": False,
                "edits": {"shapePosition": True, "annotationPosition": True, "annotationTail": True}}
RANGES = [dict(count=1, label="1Μ", step="month", stepmode="backward"),
          dict(count=3, label="3Μ", step="month", stepmode="backward"),
          dict(count=6, label="6Μ", step="month", stepmode="backward"),
          dict(count=1, label="Από 1/1", step="year", stepmode="todate"),
          dict(count=1, label="1Ε", step="year", stepmode="backward"),
          dict(count=5, label="5Ε", step="year", stepmode="backward"),
          dict(step="all", label="Όλα")]


def heikin_ashi(d: pd.DataFrame) -> pd.DataFrame:
    ha = pd.DataFrame(index=d.index)
    ha["Close"] = (d.Open + d.High + d.Low + d.Close) / 4
    o = np.empty(len(d))
    o[0] = (d.Open.iloc[0] + d.Close.iloc[0]) / 2
    for i in range(1, len(d)):
        o[i] = (o[i - 1] + ha.Close.iloc[i - 1]) / 2
    ha["Open"] = o
    ha["High"] = pd.concat([d.High, ha.Open, ha.Close], axis=1).max(axis=1)
    ha["Low"] = pd.concat([d.Low, ha.Open, ha.Close], axis=1).min(axis=1)
    return ha


def pro_chart(df: pd.DataFrame, ticker: str, fc: dict | None = None, kind: str = "Κεριά",
              overlays=("SMA 50", "SMA 200"), panels=("Όγκος",), log: bool = False, intraday: bool = False,
              window: int | None = None, crypto: bool = False, tf: str = "1D") -> go.Figure:
    """Διάγραμμα σε στυλ πλατφόρμας: ό,τι επιλέγει ο χρήστης, με zoom/pan και εργαλεία σχεδίασης.
    Οι δείκτες υπολογίζονται σε ΟΛΟ το ιστορικό και μετά κόβεται το παράθυρο (σωστοί μέσοι από την αρχή)."""
    if getattr(df.index, "tz", None) is not None:          # ημερομηνίες χωρίς ζώνη ώρας για τον browser
        df = df.copy()
        df.index = df.index.tz_localize(None)
    full = df
    d = df.tail(window) if window else df
    panels = [p for p in panels if not (p == "Προτεινόμενη θέση" and (intraday or fc is None))]
    show_vol = "Όγκος" in panels                         # ο όγκος μπαίνει κάτω μέσα στο διάγραμμα, όπως στο Capital
    panels = [p for p in panels if p != "Όγκος"]
    heights = [0.62] + [0.38 / max(len(panels), 1)] * len(panels) if panels else [1.0]
    fig = make_subplots(rows=1 + len(panels), cols=1, shared_xaxes=True, vertical_spacing=0.02,
                        row_heights=heights)
    c = full.Close

    # --- τιμή ---
    src = heikin_ashi(d) if kind == "Heikin-Ashi" else d
    if kind in ("Κεριά", "Heikin-Ashi"):
        fig.add_trace(go.Candlestick(x=d.index, open=src.Open, high=src.High, low=src.Low, close=src.Close, name=ticker,
                                     increasing=dict(line=dict(color=TV_UP, width=1), fillcolor=TV_UP),
                                     decreasing=dict(line=dict(color=TV_DN, width=1), fillcolor=TV_DN),
                                     showlegend=False), 1, 1)
    elif kind == "Ράβδοι OHLC":
        fig.add_trace(go.Ohlc(x=d.index, open=d.Open, high=d.High, low=d.Low, close=d.Close, name=ticker,
                              increasing_line_color=TV_UP, decreasing_line_color=TV_DN, showlegend=False), 1, 1)
    else:
        fig.add_trace(go.Scatter(x=d.index, y=d.Close, name=ticker, showlegend=False, line=dict(color=BLUE, width=1.6),
                                 fill="tozeroy" if kind == "Περιοχή" else None,
                                 fillcolor="rgba(69,117,180,0.12)"), 1, 1)

    def line(y, name, color, width=1.2, dash=None):
        fig.add_trace(go.Scatter(x=d.index, y=y.reindex(d.index), name=name,
                                 line=dict(color=color, width=width, dash=dash)), 1, 1)

    for o in overlays:
        if o.startswith("SMA"):
            n = int(o.split()[1]); line(c.rolling(n).mean(), o, {20: "#1b9e77", 50: BLUE, 200: ORANGE}[n])
        elif o == "EMA 20":
            line(c.ewm(span=20, adjust=False).mean(), o, "#e7298a")
        elif o == "Bollinger":
            m, s = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
            fig.add_trace(go.Scatter(x=d.index, y=(m + 2 * s).reindex(d.index), line=dict(width=0.6, color=GREY),
                                     showlegend=False, hoverinfo="skip"), 1, 1)
            fig.add_trace(go.Scatter(x=d.index, y=(m - 2 * s).reindex(d.index), line=dict(width=0.6, color=GREY),
                                     fill="tonexty", fillcolor="rgba(150,150,150,0.12)", name="Bollinger (20,2)"), 1, 1)
        elif o == "Ichimoku":
            h, l = full.High, full.Low
            tenkan = (h.rolling(9).max() + l.rolling(9).min()) / 2
            kijun = (h.rolling(26).max() + l.rolling(26).min()) / 2
            a = ((tenkan + kijun) / 2).shift(26)
            b = ((h.rolling(52).max() + l.rolling(52).min()) / 2).shift(26)
            line(tenkan, "Tenkan", "#d95f02", 1); line(kijun, "Kijun", "#7570b3", 1)
            fig.add_trace(go.Scatter(x=d.index, y=a.reindex(d.index), line=dict(width=0.5, color=UP), name="Senkou A"), 1, 1)
            fig.add_trace(go.Scatter(x=d.index, y=b.reindex(d.index), line=dict(width=0.5, color=DOWN), fill="tonexty",
                                     fillcolor="rgba(120,120,120,0.10)", name="Σύννεφο"), 1, 1)
        elif o == "VWAP" and intraday:
            tp = (d.High + d.Low + d.Close) / 3
            day = d.index.normalize()
            vw = (tp * d.Volume).groupby(day).cumsum() / d.Volume.groupby(day).cumsum().replace(0, np.nan)
            line(vw, "VWAP", "#666666", 1.2, "dot")
        elif o == "Πρόγνωση 20 ημ." and fc is not None and not intraday:
            A = F.ann_days(full.index)
            fut = (pd.date_range if A == 365 else pd.bdate_range)(d.index[-1], periods=fc["horizon"] + 1)
            sig = fc["vol"] * np.sqrt(np.arange(len(fut)) / A)
            q = fc["range_q"]
            for lo, hi, alpha, lab in ((q[0], q[3], 0.10, "Εύρος 95%"), (q[1], q[2], 0.22, "Εύρος 68%")):
                fig.add_trace(go.Scatter(x=fut, y=fc["price"] * np.exp(hi * sig), line=dict(width=0), showlegend=False,
                                         hoverinfo="skip"), 1, 1)
                fig.add_trace(go.Scatter(x=fut, y=fc["price"] * np.exp(lo * sig), fill="tonexty", line=dict(width=0),
                                         fillcolor=f"rgba(69,117,180,{alpha})", name=lab), 1, 1)

    # όγκος: ράβδοι στο κάτω μέρος του διαγράμματος τιμής (δικός του αόρατος άξονας)
    if show_vol and "Volume" in d and d.Volume.fillna(0).sum() > 0:
        vc = np.where(d.Close >= d.Open, "rgba(38,166,154,0.45)", "rgba(239,83,80,0.45)")
        fig.add_trace(go.Bar(x=d.index, y=d.Volume, marker_color=vc, marker_line_width=0, name="Όγκος",
                             showlegend=False, xaxis="x", yaxis="y99"))
        fig.update_layout(yaxis99=dict(overlaying="y", anchor="x", range=[0, float(d.Volume.max()) * 5],
                                       visible=False, showgrid=False, fixedrange=True))

    # τελευταία τιμή: διακεκομμένη γραμμή + χρωματιστό πλαίσιο στον άξονα, όπως στην TradingView
    lastp = float(d.Close.iloc[-1])
    lc = TV_UP if len(d) < 2 or d.Close.iloc[-1] >= d.Close.iloc[-2] else TV_DN
    fig.add_hline(y=lastp, line=dict(color=lc, width=0.8, dash="dot"), row=1, col=1)
    fig.add_annotation(xref="paper", x=1, xanchor="right", yref="y", y=float(np.log10(lastp)) if log and lastp > 0 else lastp,
                       text=f"{lastp:,.2f}", showarrow=False, bgcolor=lc, xshift=-1, font=dict(color="white", size=11, weight="bold"),
                       borderpad=3, name="last")
    # το όνομα αχνά στο φόντο (watermark)
    wm = ticker.upper().removesuffix(".AT")
    fig.add_annotation(xref="x domain", yref="y domain", x=0.5, y=0.55, text=f"{wm}, {tf}", showarrow=False,
                       font=dict(size=64, color="rgba(120,120,120,0.12)"), name="wm")

    # --- κάτω πάνελ ---
    for i, p in enumerate(panels, start=2):
        if p == "Όγκος":
            col = np.where(d.Close >= d.Open, "rgba(26,152,80,0.55)", "rgba(215,48,39,0.55)")
            fig.add_trace(go.Bar(x=d.index, y=d.Volume, marker_color=col, name="Όγκος", showlegend=False), i, 1)
            fig.add_trace(go.Scatter(x=d.index, y=full.Volume.rolling(20).mean().reindex(d.index), name="Μ.Ο. όγκου 20",
                                     line=dict(color=GREY, width=1), showlegend=False), i, 1)
            fig.update_yaxes(title_text="Όγκος", row=i, col=1)
        elif p in ("RSI", "RSI 7"):
            # RSI 14 (κλασικό, όρια 70/30) ή RSI 7 (γρηγορότερο, συνήθη όρια 80/20)
            n, hi, lo = (7, 80, 20) if p == "RSI 7" else (14, 70, 30)
            r = c.diff()
            rs = r.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean() / (-r.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
            fig.add_trace(go.Scatter(x=d.index, y=(100 - 100 / (1 + rs)).reindex(d.index), name=f"RSI {n}", showlegend=False,
                                     line=dict(color=PURPLE if n == 14 else ORANGE, width=1)), i, 1)
            for y, cc in [(hi, DOWN), (lo, UP)]:
                fig.add_hline(y=y, line=dict(dash="dot", color=cc, width=1), row=i, col=1)
            fig.update_yaxes(title_text=f"RSI {n}", range=[0, 100], row=i, col=1)
        elif p == "Stoch RSI":
            import technicals as TA
            sk, sd = TA.stoch_rsi(c)
            fig.add_trace(go.Scatter(x=d.index, y=sk.reindex(d.index), name="Stoch RSI %K", showlegend=False,
                                     line=dict(color=BLUE, width=1)), i, 1)
            fig.add_trace(go.Scatter(x=d.index, y=sd.reindex(d.index), name="Stoch RSI %D", showlegend=False,
                                     line=dict(color=ORANGE, width=1)), i, 1)
            for y, cc in [(80, DOWN), (20, UP)]:
                fig.add_hline(y=y, line=dict(dash="dot", color=cc, width=1), row=i, col=1)
            fig.update_yaxes(title_text="StochRSI", range=[0, 100], row=i, col=1)
        elif p == "MACD":
            m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
            sg = m.ewm(span=9, adjust=False).mean()
            hist = (m - sg).reindex(d.index)
            fig.add_trace(go.Bar(x=d.index, y=hist, marker_color=np.where(hist >= 0, UP, DOWN), name="Ιστόγραμμα",
                                 showlegend=False), i, 1)
            fig.add_trace(go.Scatter(x=d.index, y=m.reindex(d.index), name="MACD", line=dict(color=BLUE, width=1),
                                     showlegend=False), i, 1)
            fig.add_trace(go.Scatter(x=d.index, y=sg.reindex(d.index), name="Σήμα", line=dict(color=ORANGE, width=1),
                                     showlegend=False), i, 1)
            fig.update_yaxes(title_text="MACD", row=i, col=1)
        elif p == "Stochastic":
            lo, hi = full.Low.rolling(14).min(), full.High.rolling(14).max()
            k = (100 * (c - lo) / (hi - lo).replace(0, np.nan)).rolling(3).mean()
            fig.add_trace(go.Scatter(x=d.index, y=k.reindex(d.index), name="%K", line=dict(color=BLUE, width=1),
                                     showlegend=False), i, 1)
            fig.add_trace(go.Scatter(x=d.index, y=k.rolling(3).mean().reindex(d.index), name="%D",
                                     line=dict(color=ORANGE, width=1), showlegend=False), i, 1)
            for y, cc in [(80, DOWN), (20, UP)]:
                fig.add_hline(y=y, line=dict(dash="dot", color=cc, width=1), row=i, col=1)
            fig.update_yaxes(title_text="Stoch", range=[0, 100], row=i, col=1)
        elif p == "Προτεινόμενη θέση":
            e = F.target_exposure(c, fc["target_vol"]).reindex(d.index)
            fig.add_trace(go.Scatter(x=d.index, y=e * 100, fill="tozeroy", name="Θέση %", showlegend=False,
                                     line=dict(color=UP, width=1.2, shape="hv")), i, 1)
            fig.update_yaxes(title_text="Θέση %", range=[0, 105], row=i, col=1)

    # --- άξονες ---
    breaks = [] if crypto else [dict(bounds=["sat", "mon"])]
    if intraday and not crypto and len(d) > 2:              # κρύψε τις ώρες που η αγορά είναι κλειστή
        step = float(pd.Series(d.index).diff().median().total_seconds()) / 3600
        tod = d.index.hour + d.index.minute / 60
        lo, hi = float(tod.min()), float(tod.max()) + step
        if 0 < lo < hi < 24:
            breaks.append(dict(bounds=[hi, lo], pattern="hour"))
    fig.update_xaxes(rangebreaks=breaks, showspikes=True, spikemode="across", spikethickness=1, spikedash="dash",
                     spikecolor="#9598a1", spikesnap="cursor", gridcolor="#f0f3fa", linecolor="#d1d4dc", showline=True)
    fig.update_yaxes(showspikes=True, spikemode="across", spikethickness=1, spikedash="dash", spikecolor="#9598a1",
                     side="right", automargin=True, gridcolor="#f0f3fa", linecolor="#d1d4dc", showline=True,
                     tickfont=dict(size=11))
    if log:
        fig.update_yaxes(type="log", row=1, col=1)
    fig.update_layout(height=560 + 130 * len(panels), margin=dict(l=10, r=72, t=30, b=20),
                      plot_bgcolor="white", font=dict(color="#131722"),
                      xaxis_rangeslider_visible=False, hovermode="x unified", dragmode="pan",
                      newshape=dict(line=dict(color="#ff7f0e", width=2)),
                      legend=dict(orientation="h", y=1.0, x=0, xanchor="left", yanchor="bottom", font=dict(size=11)))
    return fig


def gauge(score: float, title: str) -> go.Figure:
    """Μετρητής −1 (ισχυρή πώληση) … +1 (ισχυρή αγορά) για την τεχνική περίληψη."""
    import technicals as TA
    fig = go.Figure(go.Indicator(
        mode="gauge", value=score,
        title=dict(text=f"{title}<br><b>{TA.label(score)}</b>", font=dict(size=14)),
        gauge=dict(axis=dict(range=[-1, 1], tickvals=[-1, 0, 1], ticktext=["Πώληση", "", "Αγορά"],
                             tickfont=dict(size=10)),
                   bar=dict(color="rgba(0,0,0,0)"),
                   steps=[dict(range=[-1, -0.5], color="#d73027"), dict(range=[-0.5, -0.1], color="#fc8d59"),
                          dict(range=[-0.1, 0.1], color="#e0e0e0"), dict(range=[0.1, 0.5], color="#91cf60"),
                          dict(range=[0.5, 1], color="#1a9850")],
                   threshold=dict(line=dict(color="black", width=4), thickness=0.9, value=score))))
    fig.update_layout(height=210, margin=dict(l=45, r=45, t=60, b=5))
    return fig


def sparkline_heatmap(q: pd.DataFrame) -> go.Figure:
    """Χάρτης θερμότητας (treemap): μέγεθος = τζίρος, χρώμα = μεταβολή ημέρας."""
    fig = go.Figure(go.Treemap(
        labels=q["Σύμβολο"], parents=[""] * len(q), values=q["Τζίρος"].clip(lower=1),
        customdata=np.stack([q["Μεταβολή %"] * 100, q["Τιμή"]], axis=1),
        marker=dict(colors=q["Μεταβολή %"] * 100, colorscale=[[0, "#d73027"], [0.5, "#f0f0f0"], [1, "#1a9850"]],
                    cmid=0, cmin=-3, cmax=3),
        texttemplate="<b>%{label}</b><br>%{customdata[0]:+.2f}%",
        hovertemplate="%{label}<br>Τιμή %{customdata[1]:,.2f}<br>%{customdata[0]:+.2f}%<extra></extra>",
        root_color="rgba(0,0,0,0)", tiling=dict(pad=2), marker_line=dict(color="white", width=1)))
    fig.update_layout(height=420, margin=dict(l=0, r=0, t=0, b=0))
    return fig


def figure_html(fig_json: str) -> str:
    import plotly.io as pio
    return pio.from_json(fig_json).to_html(include_plotlyjs="cdn", full_html=True)
