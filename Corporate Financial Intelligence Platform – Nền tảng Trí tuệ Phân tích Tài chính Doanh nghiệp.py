import streamlit as st
import pandas as pd
import sqlite3
import hashlib
import hmac
import io
import json
from datetime import datetime
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go

# ============================================================
# CFI – Corporate Financial Intelligence
# Nền tảng Trí tuệ Phân tích Tài chính Doanh nghiệp
# ============================================================

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "cfi_database.db"

st.set_page_config(
    page_title="CFI | Phân tích tài chính doanh nghiệp",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

REQUIRED_COLUMNS = [
    "company", "ticker", "industry", "year", "revenue", "net_income",
    "total_assets", "equity", "current_assets", "current_liabilities",
    "total_debt", "cash", "operating_cash_flow", "capex",
    "ebit", "total_liabilities", "retained_earnings",
    "shares_outstanding", "share_price"
]

COLUMN_LABELS = {
    "company": "Tên doanh nghiệp", "ticker": "Mã cổ phiếu",
    "industry": "Ngành", "year": "Năm",
    "revenue": "Doanh thu", "net_income": "Lợi nhuận sau thuế",
    "total_assets": "Tổng tài sản", "equity": "Vốn chủ sở hữu",
    "current_assets": "Tài sản ngắn hạn",
    "current_liabilities": "Nợ ngắn hạn", "total_debt": "Tổng nợ vay",
    "cash": "Tiền và tương đương tiền",
    "operating_cash_flow": "Dòng tiền từ HĐKD", "capex": "Chi đầu tư (CapEx)",
    "ebit": "Lợi nhuận trước lãi vay và thuế (EBIT)",
    "total_liabilities": "Tổng nợ phải trả",
    "retained_earnings": "Lợi nhuận giữ lại",
    "shares_outstanding": "Số cổ phiếu lưu hành",
    "share_price": "Giá cổ phiếu"
}

NUMERIC_COLUMNS = [c for c in REQUIRED_COLUMNS if c not in ["company", "ticker", "industry"]]

def db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS financials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT NOT NULL, ticker TEXT NOT NULL, industry TEXT,
            year INTEGER NOT NULL, revenue REAL, net_income REAL,
            total_assets REAL, equity REAL, current_assets REAL,
            current_liabilities REAL, total_debt REAL, cash REAL,
            operating_cash_flow REAL, capex REAL, ebit REAL,
            total_liabilities REAL, retained_earnings REAL,
            shares_outstanding REAL, share_price REAL,
            UNIQUE(ticker, year)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT, username TEXT, action TEXT, details TEXT
        )
    """)
    conn.commit()
    return conn

def log_action(username, action, details=""):
    conn = db()
    conn.execute(
        "INSERT INTO audit_log(timestamp, username, action, details) VALUES(?,?,?,?)",
        (datetime.now().isoformat(timespec="seconds"), username, action, details)
    )
    conn.commit()
    conn.close()

def seed_demo_data():
    conn = db()
    count = conn.execute("SELECT COUNT(*) FROM financials").fetchone()[0]
    if count == 0:
        # Dữ liệu minh họa giả lập, không phải báo cáo tài chính thực tế.
        demo = [
            ["Công ty Mẫu A", "DEMOA", "Sản xuất", 2023, 1200, 105, 1800, 900, 650, 420, 500, 120, 160, 70, 145, 900, 260, 100, 25],
            ["Công ty Mẫu A", "DEMOA", "Sản xuất", 2024, 1380, 132, 1950, 1010, 720, 450, 520, 145, 190, 82, 180, 940, 310, 100, 29],
            ["Công ty Mẫu B", "DEMOB", "Bán lẻ", 2023, 2100, 84, 1500, 600, 580, 500, 620, 55, 115, 95, 125, 900, 150, 200, 18],
            ["Công ty Mẫu B", "DEMOB", "Bán lẻ", 2024, 2350, 101, 1620, 650, 630, 520, 650, 70, 145, 110, 150, 970, 190, 200, 20],
            ["Công ty Mẫu C", "DEMOC", "Công nghệ", 2023, 850, 150, 1250, 950, 520, 210, 230, 240, 185, 55, 190, 300, 400, 150, 42],
            ["Công ty Mẫu C", "DEMOC", "Công nghệ", 2024, 1020, 195, 1420, 1080, 610, 230, 250, 290, 230, 68, 245, 340, 470, 150, 49],
        ]
        placeholders = ",".join(["?"] * len(REQUIRED_COLUMNS))
        conn.executemany(f"INSERT OR IGNORE INTO financials ({','.join(REQUIRED_COLUMNS)}) VALUES ({placeholders})", demo)
        conn.commit()
    conn.close()

def load_data():
    conn = db()
    frame = pd.read_sql_query("SELECT * FROM financials ORDER BY company, year", conn)
    conn.close()
    return frame

def admin_credentials():
    try:
        return st.secrets["admin"]["username"], st.secrets["admin"]["password"]
    except Exception:
        return None, None

def is_admin_login(username, password):
    saved_user, saved_password = admin_credentials()
    if not saved_user or not saved_password:
        return False
    return hmac.compare_digest(str(username), str(saved_user)) and hmac.compare_digest(str(password), str(saved_password))

def safe_div(a, b):
    if pd.isna(a) or pd.isna(b) or b == 0:
        return None
    return a / b

def calculate_ratios(row):
    revenue, ni = row.get("revenue"), row.get("net_income")
    assets, equity = row.get("total_assets"), row.get("equity")
    ca, cl = row.get("current_assets"), row.get("current_liabilities")
    debt = row.get("total_debt")
    return {
        "ROA (%)": safe_div(ni, assets) * 100 if safe_div(ni, assets) is not None else None,
        "ROE (%)": safe_div(ni, equity) * 100 if safe_div(ni, equity) is not None else None,
        "ROS (%)": safe_div(ni, revenue) * 100 if safe_div(ni, revenue) is not None else None,
        "Current Ratio (lần)": safe_div(ca, cl),
        "Debt-to-Equity (lần)": safe_div(debt, equity),
        "Debt-to-Assets (%)": safe_div(debt, assets) * 100 if safe_div(debt, assets) is not None else None,
        "Asset Turnover (lần)": safe_div(revenue, assets),
        "EPS (đơn vị tiền/cp)": safe_div(ni, row.get("shares_outstanding")),
        "P/E (lần)": safe_div(row.get("share_price"), safe_div(ni, row.get("shares_outstanding"))) if safe_div(ni, row.get("shares_outstanding")) not in (None, 0) else None,
        "P/B (lần)": safe_div(row.get("share_price"), safe_div(equity, row.get("shares_outstanding"))) if safe_div(equity, row.get("shares_outstanding")) not in (None, 0) else None,
    }

def money(x):
    if pd.isna(x) or x is None:
        return "—"
    return f"{x:,.2f}"

def require_data(data):
    if data.empty:
        st.warning("Chưa có dữ liệu. Admin có thể tải dữ liệu tài chính trong mục Quản trị.")
        return False
    return True

seed_demo_data()
data = load_data()

# ------------------------- Sidebar -------------------------
with st.sidebar:
    st.markdown("# 📊 CFI")
    st.caption("Corporate Financial Intelligence")
    st.caption("Nền tảng Trí tuệ Phân tích Tài chính Doanh nghiệp")
    st.divider()
    if st.session_state.get("is_admin", False):
        st.success(f"Đang đăng nhập Admin: {st.session_state.get('admin_user')}")
        if st.button("Đăng xuất Admin", use_container_width=True):
            st.session_state["is_admin"] = False
            st.session_state["admin_user"] = None
            st.rerun()
    else:
        st.info("Chế độ Người dùng")
    pages = [
        "Tổng quan tài chính",
        "Phân tích doanh nghiệp",
        "Phân tích tỷ số tài chính",
        "Phân tích cấu trúc vốn",
        "Định giá doanh nghiệp (DCF)",
        "Phân tích rủi ro",
        "So sánh doanh nghiệp",
    ]
    # Luôn hiển thị mục Quản trị để người chưa đăng nhập có thể mở form đăng nhập.
    pages.append("Quản trị hệ thống")
    page = st.radio("ĐIỀU HƯỚNG", pages, label_visibility="visible")
    st.divider()
    st.caption("Dữ liệu mẫu chỉ phục vụ minh họa. Hãy kiểm tra nguồn và đơn vị trước khi sử dụng.")

st.title("Corporate Financial Intelligence Platform")
st.caption("Nền tảng Trí tuệ Phân tích Tài chính Doanh nghiệp | CFI")

# ------------------------- Dashboard -------------------------
if page == "Tổng quan tài chính":
    st.subheader("Tổng quan tài chính")
    if require_data(data):
        companies = data["ticker"].nunique()
        years = sorted(data["year"].dropna().unique())
        latest_year = int(max(years))
        latest = data[data.year == latest_year]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Số doanh nghiệp", f"{companies}")
        c2.metric("Số bản ghi", f"{len(data)}")
        c3.metric("Năm dữ liệu mới nhất", str(latest_year))
        c4.metric("Tổng doanh thu", money(latest["revenue"].sum()))
        left, right = st.columns(2)
        with left:
            rev = data.groupby("year", as_index=False)["revenue"].sum()
            st.plotly_chart(px.line(rev, x="year", y="revenue", markers=True, title="Tổng doanh thu theo năm"), use_container_width=True)
        with right:
            industry = latest.groupby("industry", as_index=False)["revenue"].sum()
            st.plotly_chart(px.pie(industry, names="industry", values="revenue", hole=.45, title=f"Cơ cấu doanh thu theo ngành ({latest_year})"), use_container_width=True)
        st.markdown("#### Dữ liệu doanh nghiệp mới nhất")
        st.dataframe(latest[["company", "ticker", "industry", "year", "revenue", "net_income", "total_assets", "equity"]], use_container_width=True, hide_index=True)

# ------------------------- Company analysis -------------------------
elif page == "Phân tích doanh nghiệp":
    st.subheader("Phân tích doanh nghiệp")
    if require_data(data):
        tickers = sorted(data.ticker.unique())
        ticker = st.selectbox("Chọn doanh nghiệp", tickers)
        company_data = data[data.ticker == ticker].sort_values("year")
        st.markdown(f"### {company_data.iloc[-1]['company']} ({ticker})")
        selected = st.selectbox("Chọn năm phân tích", company_data.year.astype(int).tolist(), index=len(company_data)-1)
        row = company_data[company_data.year == selected].iloc[0]
        a, b, c = st.columns(3)
        a.metric("Doanh thu", money(row.revenue))
        b.metric("Lợi nhuận sau thuế", money(row.net_income))
        c.metric("Tổng tài sản", money(row.total_assets))
        st.markdown("#### Các chỉ tiêu tài chính")
        ratios = calculate_ratios(row)
        st.dataframe(pd.DataFrame({"Chỉ tiêu": ratios.keys(), "Giá trị": [money(v) for v in ratios.values()]}), use_container_width=True, hide_index=True)
        st.markdown("#### Xu hướng doanh thu và lợi nhuận")
        trend = company_data.melt(id_vars=["year"], value_vars=["revenue", "net_income"], var_name="Chỉ tiêu", value_name="Giá trị")
        st.plotly_chart(px.line(trend, x="year", y="Giá trị", color="Chỉ tiêu", markers=True), use_container_width=True)
        st.info("Các chỉ số được tính từ dữ liệu được nhập. Cần dùng số liệu bình quân đầu kỳ/cuối kỳ khi áp dụng công thức ROA, ROE theo chuẩn phân tích chuyên sâu.")

# ------------------------- Ratios -------------------------
elif page == "Phân tích tỷ số tài chính":
    st.subheader("Phân tích tỷ số tài chính")
    if require_data(data):
        ticker = st.selectbox("Doanh nghiệp", sorted(data.ticker.unique()), key="ratio_ticker")
        subset = data[data.ticker == ticker].sort_values("year")
        rows = []
        for _, r in subset.iterrows():
            ratios = calculate_ratios(r)
            rows.append({"Năm": int(r.year), **ratios})
        ratio_df = pd.DataFrame(rows)
        st.dataframe(ratio_df, use_container_width=True, hide_index=True)
        metric = st.selectbox("Chọn chỉ tiêu để xem biểu đồ", [c for c in ratio_df.columns if c != "Năm"])
        st.plotly_chart(px.line(ratio_df, x="Năm", y=metric, markers=True, title=f"{metric} theo thời gian"), use_container_width=True)
        st.download_button("Tải bảng tỷ số (CSV)", ratio_df.to_csv(index=False).encode("utf-8-sig"), file_name=f"{ticker}_financial_ratios.csv", mime="text/csv")

# ------------------------- Capital structure -------------------------
elif page == "Phân tích cấu trúc vốn":
    st.subheader("Phân tích cấu trúc vốn")
    if require_data(data):
        ticker = st.selectbox("Doanh nghiệp", sorted(data.ticker.unique()), key="capital_ticker")
        subset = data[data.ticker == ticker].sort_values("year")
        capital = subset[["year", "total_debt", "equity", "total_assets"]].copy()
        capital["DAR (%)"] = capital.apply(lambda r: safe_div(r.total_debt, r.total_assets) * 100 if safe_div(r.total_debt, r.total_assets) is not None else None, axis=1)
        capital["DER (lần)"] = capital.apply(lambda r: safe_div(r.total_debt, r.equity), axis=1)
        st.dataframe(capital.rename(columns={"year":"Năm","total_debt":"Tổng nợ vay","equity":"Vốn chủ sở hữu","total_assets":"Tổng tài sản"}), use_container_width=True, hide_index=True)
        chart = capital.melt(id_vars=["year"], value_vars=["total_debt", "equity"], var_name="Nguồn vốn", value_name="Giá trị")
        st.plotly_chart(px.bar(chart, x="year", y="Giá trị", color="Nguồn vốn", barmode="group", title="Nợ vay và vốn chủ sở hữu"), use_container_width=True)
        st.plotly_chart(px.line(capital, x="year", y=["DAR (%)", "DER (lần)"], markers=True, title="Xu hướng đòn bẩy tài chính"), use_container_width=True)
        st.caption("DAR ở đây được tính bằng Tổng nợ vay / Tổng tài sản. Nếu nghiên cứu sử dụng Tổng nợ phải trả, hãy thay đổi biến đầu vào tương ứng.")

# ------------------------- DCF -------------------------
elif page == "Định giá doanh nghiệp (DCF)":
    st.subheader("Định giá doanh nghiệp bằng phương pháp DCF")
    st.write("Mô hình minh họa định giá dựa trên dòng tiền tự do cho doanh nghiệp (FCFF).")
    c1, c2, c3 = st.columns(3)
    with c1:
        fcff = st.number_input("FCFF năm gần nhất", min_value=0.0, value=100.0, step=10.0)
        growth = st.number_input("Tốc độ tăng trưởng FCFF (%)", min_value=-50.0, max_value=100.0, value=8.0) / 100
    with c2:
        wacc = st.number_input("WACC (%)", min_value=0.1, max_value=100.0, value=12.0) / 100
        terminal_growth = st.number_input("Tăng trưởng dài hạn (%)", min_value=-20.0, max_value=30.0, value=3.0) / 100
    with c3:
        forecast_years = st.number_input("Số năm dự báo", min_value=1, max_value=15, value=5)
        net_debt = st.number_input("Nợ ròng", value=0.0, step=10.0)
    if st.button("Tính giá trị doanh nghiệp", type="primary"):
        if wacc <= terminal_growth:
            st.error("WACC phải lớn hơn tốc độ tăng trưởng dài hạn.")
        else:
            forecast = []
            pv_sum = 0
            for yr in range(1, int(forecast_years)+1):
                cashflow = fcff * ((1 + growth) ** yr)
                pv = cashflow / ((1 + wacc) ** yr)
                pv_sum += pv
                forecast.append({"Năm": yr, "FCFF dự báo": cashflow, "Giá trị hiện tại": pv})
            terminal = forecast[-1]["FCFF dự báo"] * (1 + terminal_growth) / (wacc - terminal_growth)
            pv_terminal = terminal / ((1 + wacc) ** int(forecast_years))
            ev = pv_sum + pv_terminal
            equity_value = ev - net_debt
            st.success(f"Giá trị vốn chủ sở hữu ước tính: {equity_value:,.2f}")
            m1, m2, m3 = st.columns(3)
            m1.metric("Giá trị hiện tại FCFF", money(pv_sum))
            m2.metric("Giá trị hiện tại giá trị cuối kỳ", money(pv_terminal))
            m3.metric("Giá trị doanh nghiệp (EV)", money(ev))
            st.dataframe(pd.DataFrame(forecast), use_container_width=True, hide_index=True)
            st.caption("Đây là mô hình minh họa. Kết quả phụ thuộc vào giả định tăng trưởng, WACC, nợ ròng và chất lượng dự báo.")

# ------------------------- Risk -------------------------
elif page == "Phân tích rủi ro":
    st.subheader("Phân tích rủi ro tài chính")
    if require_data(data):
        ticker = st.selectbox("Doanh nghiệp", sorted(data.ticker.unique()), key="risk_ticker")
        subset = data[data.ticker == ticker].sort_values("year")
        risk_rows = []
        for _, r in subset.iterrows():
            wc = r.current_assets - r.current_liabilities if pd.notna(r.current_assets) and pd.notna(r.current_liabilities) else None
            z = None
            # Altman Z-score bản công nghiệp đại chúng: cần vốn lưu động, LN giữ lại, EBIT,
            # giá trị thị trường vốn CSH, doanh thu và tổng nợ phải trả.
            if all(pd.notna(r.get(k)) for k in ["total_assets", "retained_earnings", "ebit", "total_liabilities", "revenue", "equity", "share_price", "shares_outstanding"]) and r.total_assets > 0 and r.total_liabilities > 0:
                market_equity = r.share_price * r.shares_outstanding
                x1 = safe_div(wc, r.total_assets)
                x2 = safe_div(r.retained_earnings, r.total_assets)
                x3 = safe_div(r.ebit, r.total_assets)
                x4 = safe_div(market_equity, r.total_liabilities)
                x5 = safe_div(r.revenue, r.total_assets)
                if None not in [x1, x2, x3, x4, x5]:
                    z = 1.2*x1 + 1.4*x2 + 3.3*x3 + 0.6*x4 + 1.0*x5
            risk_rows.append({"Năm": int(r.year), "Current Ratio": safe_div(r.current_assets, r.current_liabilities), "Nợ vay/VCSH": safe_div(r.total_debt, r.equity), "Altman Z-Score": z})
        risk_df = pd.DataFrame(risk_rows)
        st.dataframe(risk_df, use_container_width=True, hide_index=True)
        st.warning("Altman Z-Score chỉ được tính khi đủ dữ liệu đầu vào. Công thức Z-score có nhiều phiên bản; phiên bản hiển thị phù hợp với doanh nghiệp sản xuất niêm yết, không áp dụng máy móc cho ngân hàng hoặc doanh nghiệp dịch vụ.")
        if risk_df["Altman Z-Score"].notna().any():
            st.plotly_chart(px.line(risk_df, x="Năm", y="Altman Z-Score", markers=True), use_container_width=True)

# ------------------------- Compare -------------------------
elif page == "So sánh doanh nghiệp":
    st.subheader("So sánh doanh nghiệp")
    if require_data(data):
        tickers = sorted(data.ticker.unique())
        selected = st.multiselect("Chọn doanh nghiệp (ít nhất 2)", tickers, default=tickers[:2] if len(tickers) >= 2 else tickers)
        year_options = sorted(data.year.dropna().unique())
        year = st.selectbox("Năm so sánh", year_options, index=len(year_options)-1)
        if selected:
            comp = data[(data.ticker.isin(selected)) & (data.year == year)].copy()
            if comp.empty:
                st.info("Không có dữ liệu cho các doanh nghiệp được chọn trong năm này.")
            else:
                result = []
                for _, r in comp.iterrows():
                    result.append({"Doanh nghiệp": r.company, "Mã": r.ticker, **calculate_ratios(r)})
                comp_df = pd.DataFrame(result)
                st.dataframe(comp_df, use_container_width=True, hide_index=True)
                chart_metric = st.selectbox("Chỉ tiêu so sánh", [c for c in comp_df.columns if c not in ["Doanh nghiệp", "Mã"]])
                st.plotly_chart(px.bar(comp_df, x="Mã", y=chart_metric, color="Mã", title=f"So sánh {chart_metric}"), use_container_width=True)

# ------------------------- Admin -------------------------
elif page == "Quản trị hệ thống":
    st.subheader("Khu vực quản trị hệ thống")
    if not st.session_state.get("is_admin", False):
        st.warning("Bạn cần đăng nhập bằng tài khoản Admin để truy cập khu vực này.")
        with st.form("admin_login"):
            username = st.text_input("Tên đăng nhập")
            password = st.text_input("Mật khẩu", type="password")
            submitted = st.form_submit_button("Đăng nhập Admin", type="primary")
        if submitted:
            if is_admin_login(username, password):
                st.session_state["is_admin"] = True
                st.session_state["admin_user"] = username
                log_action(username, "Đăng nhập", "Đăng nhập khu vực quản trị")
                st.success("Đăng nhập thành công.")
                st.rerun()
            else:
                st.error("Thông tin đăng nhập không chính xác hoặc chưa cấu hình tài khoản Admin trong Streamlit Secrets.")
    else:
        tab1, tab2, tab3 = st.tabs(["Tổng quan quản trị", "Nhập / cập nhật dữ liệu", "Nhật ký hoạt động"])
        with tab1:
            c1, c2, c3 = st.columns(3)
            c1.metric("Số bản ghi tài chính", len(data))
            c2.metric("Số doanh nghiệp", data.ticker.nunique() if not data.empty else 0)
            c3.metric("Số ngành", data.industry.nunique() if not data.empty else 0)
            st.markdown("#### Dữ liệu hiện tại")
            st.dataframe(data, use_container_width=True, hide_index=True)
        with tab2:
            st.markdown("#### Tải dữ liệu CSV hoặc Excel")
            st.write("File cần có các cột tiếng Anh sau: " + ", ".join(REQUIRED_COLUMNS))
            uploaded = st.file_uploader("Chọn file CSV/XLSX", type=["csv", "xlsx"])
            if uploaded:
                try:
                    incoming = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
                    missing = [c for c in REQUIRED_COLUMNS if c not in incoming.columns]
                    if missing:
                        st.error("Thiếu các cột bắt buộc: " + ", ".join(missing))
                    else:
                        incoming = incoming[REQUIRED_COLUMNS].copy()
                        for col in NUMERIC_COLUMNS:
                            incoming[col] = pd.to_numeric(incoming[col], errors="coerce")
                        st.dataframe(incoming.head(10), use_container_width=True, hide_index=True)
                        if st.button("Xác nhận nhập / cập nhật dữ liệu", type="primary"):
                            conn = db()
                            records = incoming.where(pd.notna(incoming), None).values.tolist()
                            placeholders = ",".join(["?"] * len(REQUIRED_COLUMNS))
                            updates = ",".join([f"{c}=excluded.{c}" for c in REQUIRED_COLUMNS if c not in ["ticker", "year"]])
                            sql = f"INSERT INTO financials ({','.join(REQUIRED_COLUMNS)}) VALUES ({placeholders}) ON CONFLICT(ticker,year) DO UPDATE SET {updates}"
                            conn.executemany(sql, records)
                            conn.commit()
                            conn.close()
                            log_action(st.session_state["admin_user"], "Import dữ liệu", f"{len(records)} dòng từ {uploaded.name}")
                            st.success(f"Đã nhập/cập nhật {len(records)} dòng dữ liệu.")
                            st.rerun()
                except Exception as e:
                    st.error(f"Không thể đọc file: {e}")
            st.divider()
            st.markdown("#### Xóa dữ liệu doanh nghiệp")
            if not data.empty:
                delete_ticker = st.selectbox("Chọn mã doanh nghiệp cần xóa", sorted(data.ticker.unique()))
                confirm = st.checkbox(f"Tôi xác nhận xóa toàn bộ dữ liệu của {delete_ticker}")
                if st.button("Xóa doanh nghiệp", disabled=not confirm):
                    conn = db()
                    conn.execute("DELETE FROM financials WHERE ticker=?", (delete_ticker,))
                    conn.commit()
                    conn.close()
                    log_action(st.session_state["admin_user"], "Xóa doanh nghiệp", delete_ticker)
                    st.success("Đã xóa dữ liệu doanh nghiệp.")
                    st.rerun()
            st.download_button("Tải dữ liệu hiện tại (CSV)", data.to_csv(index=False).encode("utf-8-sig"), file_name="cfi_financial_data.csv", mime="text/csv")
        with tab3:
            conn = db()
            logs = pd.read_sql_query("SELECT timestamp AS Thời_gian, username AS Người_dùng, action AS Hành_động, details AS Chi_tiết FROM audit_log ORDER BY id DESC LIMIT 500", conn)
            conn.close()
            st.dataframe(logs, use_container_width=True, hide_index=True)
            st.caption("Nhật ký lưu các thao tác quản trị cơ bản trên cơ sở dữ liệu SQLite.")

st.divider()
st.caption("© CFI – Corporate Financial Intelligence | Nền tảng Trí tuệ Phân tích Tài chính Doanh nghiệp")
st.caption("Công cụ phục vụ mục đích học tập và phân tích tham khảo; không phải tư vấn đầu tư hoặc kiểm toán.")
