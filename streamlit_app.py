
import html
import math
from pathlib import Path
from urllib.parse import quote, urlparse

import pandas as pd
import streamlit as st
import yfinance as yf

from financial_ratios import (
    calculate_profit_margin, calculate_roa, calculate_roe,
    calculate_current_ratio, calculate_debt_to_equity,
    calculate_asset_turnover,
)

from historical_analysis import (
    ALL_RATIOS, PERCENT_RATIOS,
    calculate_historical_ratios, calculate_yoy_changes,
)

from dupont_analysis import calculate_dupont
from industry_benchmark import (
    identify_industry,
    get_industry_benchmark,
    compare_with_industry,
    load_benchmarks,
)


# ==========================================
# PAGE DESIGN AND SETTINGS
# ==========================================

st.set_page_config(
    page_title="Finance Analyzer",
    page_icon=":material/monitoring:",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.html("""
<style>
.stApp {
    background: #FCFCFC;
}

section[data-testid="stSidebar"] {
    background: #F8F9F9;
    border-right: 1px solid #E4E7E7;
}

/* Additional spacing above the company heading */
section.main .block-container,
[data-testid="stMainBlockContainer"] {
    max-width: 1150px;
    padding-top: 3.5rem !important;
}

div.stButton > button[kind="primary"] {
    background: #23827C;
    border-color: #23827C;
    color: white;
    border-radius: 9px;
}

div.stButton > button[kind="primary"]:hover {
    background: #176E69;
    border-color: #176E69;
    color: white;
}

div[data-testid="stMetric"] {
    padding: 8px 5px;
}

div[data-testid="stMetricValue"] {
    font-weight: 650;
}

div[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 14px;
}
</style>
""")


# ==========================================
# INDUSTRY CLASSIFICATIONS
# ==========================================


FALLBACK_WEBSITES = {
    "MSFT": "https://www.microsoft.com",
    "AAPL": "https://www.apple.com",
    "GOOGL": "https://www.google.com",
    "GOOG": "https://www.google.com",
    "AMZN": "https://www.amazon.com",
    "NVDA": "https://www.nvidia.com",
    "META": "https://www.meta.com",
}

CSV_PATH = (
    Path(__file__).resolve().parent
    / "data"
    / "compustat_annual.csv"
)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def is_valid(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def format_ratio(value, is_percent=False):
    if not is_valid(value):
        return "N/A"

    if is_percent:
        return f"{value:.2%}"

    return f"{value:.2f}x"


def metric_card(label, value, is_percent=False):
    with st.container(border=True):
        st.metric(
            label,
            format_ratio(value, is_percent)
        )


def ratios_for_year(income, balance, year=None):
    return {
        "ROA": (
            calculate_roa(income, balance, year=year),
            True
        ),
        "ROE": (
            calculate_roe(income, balance, year=year),
            True
        ),
        "Profit Margin": (
            calculate_profit_margin(income, year=year),
            True
        ),
        "Current Ratio": (
            calculate_current_ratio(balance, year=year),
            False
        ),
        "Debt-to-Equity": (
            calculate_debt_to_equity(balance, year=year),
            False
        ),
        "Asset Turnover": (
            calculate_asset_turnover(income, balance, year=year),
            False
        ),
    }


# ==========================================
# LOAD COMPANY FINANCIAL DATA
# ==========================================

def load_company(ticker):

    company = yf.Ticker(ticker)

    income = company.get_income_stmt(freq="yearly")
    balance = company.get_balance_sheet(freq="yearly")

    if (
        income is None
        or balance is None
        or income.empty
        or balance.empty
    ):
        raise ValueError(
            "Annual financial statements are unavailable "
            "for this ticker."
        )

    try:
        info = company.get_info() or {}
    except Exception:
        info = {}

    latest_year = max(income.columns)

    return {
        "ticker": ticker,

        "company_name": (
            info.get("longName")
            or info.get("shortName")
            or ticker
        ),

        "sector": (
            info.get("sector") or "Not available"
        ),

        "yahoo_industry": (
            info.get("industry") or "Not available"
        ),

        "assigned_sic": (
    f"{industry['sic2']} — {industry['industry_name']}"
    if (industry := identify_industry(ticker)) is not None
    else "Not covered by selected industries"),

        "fiscal_year_end": (
            pd.Timestamp(latest_year).strftime("%B %Y")
        ),

        "website": (
            info.get("website")
            or FALLBACK_WEBSITES.get(ticker, "")
        ),

        "income_statement": income,
        "balance_sheet": balance,

        "ratios": ratios_for_year(
            income, balance, year=latest_year
        ),
    }


# ==========================================
# CENTERED COMPANY HEADING WITH LOGO
# ==========================================

def show_company_heading(report):

    name = html.escape(str(report["company_name"]))
    ticker = html.escape(str(report["ticker"]))
    fiscal_year = html.escape(
        str(report["fiscal_year_end"])
    )

    website = str(
        report.get("website") or ""
    ).strip()

    if website and "://" not in website:
        website = "https://" + website

    domain = (
        urlparse(website).hostname
        if website else None
    )

    # Get the company website icon
    if domain and "." in domain:

        logo_url = (
            "https://www.google.com/s2/favicons?domain="
            + quote(domain, safe="")
            + "&sz=128"
        )

        icon_html = (
            f'<img src="{html.escape(logo_url, quote=True)}" '
            f'alt="{ticker} icon" '
            'style="width:26px;height:26px;'
            'object-fit:contain;border-radius:4px;">'
        )

    else:

        initial = ticker[:1] or "?"

        icon_html = (
            '<span style="'
            'width:26px;height:26px;'
            'display:inline-flex;'
            'align-items:center;'
            'justify-content:center;'
            'background:#23827C;'
            'color:white;'
            'border-radius:6px;'
            'font-size:14px;'
            'font-weight:600;">'
            f'{initial}</span>'
        )

    # Fixed spacing and line-height to prevent clipping
    st.html(f"""
    <div style="
        text-align: center;
        padding: 18px 10px 16px;
        margin: 0 auto 28px;
        overflow: visible;
    ">

        <h1 style="
            margin: 0 0 12px;
            padding: 4px 0;
            font-size: clamp(1.8rem, 3.5vw, 2.3rem);
            font-weight: 700;
            line-height: 1.35;
            overflow: visible;
        ">
            {name}
        </h1>

        <div style="
            display: flex;
            align-items: center;
            justify-content: center;
            flex-wrap: wrap;
            gap: 9px;
            color: #697177;
            font-size: 1rem;
            line-height: 1.5;
        ">

            {icon_html}

            <span>
                {ticker} · Fiscal year ended {fiscal_year}
            </span>

        </div>

    </div>
    """)


# ==========================================
# FINANCIAL PERFORMANCE SUMMARY
# ==========================================

def financial_summary(report):

    ratios = report["ratios"]
    name = report["company_name"]

    sentences = []

    pm = ratios["Profit Margin"][0]
    roe = ratios["ROE"][0]
    roa = ratios["ROA"][0]
    current = ratios["Current Ratio"][0]

    if is_valid(pm) and is_valid(roe):
        sentences.append(
            f"{name} reported a net profit margin of "
            f"{format_ratio(pm, True)} and ROE of "
            f"{format_ratio(roe, True)} for its "
            "latest fiscal year."
        )

    if is_valid(roa):
        sentences.append(
            f"ROA was {format_ratio(roa, True)}."
        )

    if is_valid(current):
        sentences.append(
            f"The current ratio was {format_ratio(current)}, "
            "comparing current assets to current liabilities."
        )

    sentences.append(
        "Historical trends and industry medians "
        "provide context for these results."
    )

    return " ".join(sentences)


# ==========================================
# DISPLAY FINANCIAL RATIO CARDS
# ==========================================

def display_ratio_grid(report, names, per_row):

    for start in range(0, len(names), per_row):

        cols = st.columns(per_row)

        for col, name in zip(
            cols, names[start:start + per_row]
        ):

            with col:

                value, is_percent = report["ratios"][name]

                metric_card(
                    name,
                    value,
                    is_percent
                )


# ==========================================
# PAGE 1 — COMPANY OVERVIEW
# ==========================================

def company_overview():

    report = st.session_state.report

    st.header("Financial Overview")

    display_ratio_grid(
        report,
        ["ROA", "ROE", "Profit Margin", "Current Ratio"],
        4
    )

    st.subheader("Company Information")

    with st.container(border=True):

        col1, col2, col3 = st.columns([1, 2, 1.2])

        with col1:
            st.caption("Ticker")
            st.write(report["ticker"])

            st.caption("Sector")
            st.write(report["sector"])

        with col2:
            st.caption("Assigned SIC classification")
            st.write(report["assigned_sic"])

            st.caption("Yahoo Finance industry")
            st.write(report["yahoo_industry"])

        with col3:
            st.caption("Fiscal year ended")
            st.write(report["fiscal_year_end"])

    st.subheader("Financial Performance Summary")

    with st.container(border=True):
        st.write(financial_summary(report))


# ==========================================
# PAGE 2 — FINANCIAL ANALYSIS
# ==========================================

def financial_analysis():

    report = st.session_state.report

    income = report["income_statement"]
    balance = report["balance_sheet"]

    st.header("Financial Analysis")

    # Six Financial Ratios
    st.subheader("Financial Ratios")

    display_ratio_grid(report, ALL_RATIOS, 3)

    # Historical Ratio Trends
    history = calculate_historical_ratios(
        income, balance
    )

    st.subheader("Historical Ratio Trends")

    if history.empty:
        st.warning(
            "Historical annual data is unavailable."
        )

    else:

        selected_ratio = st.selectbox(
            "Choose a ratio to graph",
            ALL_RATIOS
        )

        chart = history[
            ["Fiscal Year", selected_ratio]
        ].copy()

        chart[selected_ratio] = pd.to_numeric(
            chart[selected_ratio],
            errors="coerce"
        )

        if selected_ratio in PERCENT_RATIOS:
            chart[selected_ratio] *= 100

        chart = chart.dropna(
            subset=[selected_ratio]
        )

        if chart.empty:
            st.info(
                "No available values for this ratio."
            )

        else:

            st.line_chart(
                chart.set_index("Fiscal Year")
            )

            st.caption(
                "Chart units: percent (%)"
                if selected_ratio in PERCENT_RATIOS
                else "Chart units: multiples (x)"
            )

        with st.expander("View Historical Ratio Table"):

            display_history = history.copy()

            for label in ALL_RATIOS:

                display_history[label] = (
                    display_history[label].map(
                        lambda v, n=label: format_ratio(
                            v,
                            n in PERCENT_RATIOS
                        )
                    )
                )

            st.dataframe(
                display_history,
                width="stretch",
                hide_index=True
            )

    # Year-over-Year Comparison
    st.subheader("Year-over-Year Comparison")

    if history.empty:
        st.info(
            "Not enough historical data for "
            "year-over-year comparisons."
        )

    else:

        yoy = calculate_yoy_changes(history)
        display_yoy = yoy.copy()

        for label in display_yoy.columns:

            if label == "Fiscal Year":
                continue

            suffix = (
                " pp"
                if label.endswith("(pp)")
                else "x"
            )

            display_yoy[label] = display_yoy[label].map(
                lambda v, unit=suffix: (
                    f"{v:+.2f}{unit}"
                    if is_valid(v)
                    else "N/A"
                )
            )

        st.dataframe(
            display_yoy,
            width="stretch",
            hide_index=True
        )

        st.caption(
            "pp = percentage-point change; "
            "x = change in ratio multiples."
        )

    # DuPont Analysis
    st.subheader("DuPont Analysis")

    years = sorted(
        income.columns,
        reverse=True
    )

    selected_year = st.selectbox(
        "Fiscal year for DuPont analysis",
        years,
        format_func=lambda y: (
            f"FY{pd.Timestamp(y).year}"
        ),
        key=f"dupont_year_{report['ticker']}",
    )

    dupont = calculate_dupont(
        income,
        balance,
        year=selected_year
    )

    if dupont is None:

        st.warning(
            "Insufficient beginning/ending balances "
            "for this fiscal year."
        )

    else:

        st.latex(
            r"\mathrm{ROE}=\mathrm{Profit\ Margin}\times"
            r"\mathrm{Asset\ Turnover}\times"
            r"\mathrm{Equity\ Multiplier}"
        )

        cols = st.columns(4)

        factors = [
            (
                "Profit Margin",
                dupont["profit_margin"],
                True
            ),
            (
                "Asset Turnover",
                dupont["asset_turnover"],
                False
            ),
            (
                "Equity Multiplier",
                dupont["equity_multiplier"],
                False
            ),
            (
                "DuPont ROE",
                dupont["dupont_roe"],
                True
            ),
        ]

        for col, (label, value, is_percent) in zip(
            cols, factors
        ):

            with col:
                metric_card(
                    label,
                    value,
                    is_percent
                )

        st.caption(
            "Check: ROE = Net Income ÷ Average Equity = "
            + format_ratio(
                dupont["calculated_roe"],
                True
            )
        )

    # Raw Financial Statements
    with st.expander("View Raw Financial Statements"):

        income_tab, balance_tab = st.tabs([
            "Income Statement",
            "Balance Sheet"
        ])

        with income_tab:
            st.dataframe(
                income,
                width="stretch"
            )

        with balance_tab:
            st.dataframe(
                balance,
                width="stretch"
            )


# ==========================================
# PAGE 3 — INDUSTRY COMPARISON
# ==========================================


def industry_comparison():

    report = st.session_state.report

    st.header("Industry Comparison")

    st.caption(
        f"Assigned classification: "
        f"{report['assigned_sic']}"
    )

    # Identify SIC2 automatically
    try:
        industry = identify_industry(report["ticker"])
    except (OSError, ValueError, KeyError) as exc:
        st.warning(f"Industry classification unavailable: {exc}")
        return

    if industry is None:
        st.warning(
            "This ticker is not covered by the selected industries."
        )
        return

    sic = industry["sic2"]

    # Load precomputed Compustat industry medians
    st.subheader("Compustat Industry Medians")

    try:
        benchmarks = load_benchmarks()
    except (OSError, ValueError, KeyError) as exc:
        st.error(f"Unable to read benchmark data: {exc}")
        return

    income = report["income_statement"]
    balance = report["balance_sheet"]

    benchmark_years = set(
        benchmarks.loc[
            benchmarks["sic2"] == sic, "fyear"
        ].dropna().astype(int)
    )

    income_years = {
        pd.Timestamp(col).year for col in income.columns
    }
    balance_years = {
        pd.Timestamp(col).year for col in balance.columns
    }

    available_years = sorted(
        benchmark_years & income_years & balance_years,
        reverse=True
    )

    if not available_years:
        st.info(
            "No matching fiscal years are available for "
            "both company data and industry benchmarks."
        )
        return

    # Choose fiscal year
    fyear = st.selectbox(
        "Fiscal year",
        available_years
    )

    # Retrieve industry medians
    try:
        benchmark = get_industry_benchmark(
            report["ticker"], fyear
        )
    except (OSError, ValueError, KeyError) as exc:
        st.warning(f"Industry medians unavailable: {exc}")
        return

    if benchmark is None:
        st.warning(
            "Industry medians are unavailable for this year."
        )
        return

    # Calculate company ratios for the same fiscal year
    company_ratios = ratios_for_year(
        income,
        balance,
        year=fyear
    )

    # Build comparison table
    rows = []

    for ratio in ALL_RATIOS:

        if ratio not in benchmark["ratios"]:
            continue

        company_value, is_percent = company_ratios[ratio]

        median_value = benchmark["ratios"][ratio]["median"]
        peer_count = benchmark["ratios"][ratio]["count"]

        if (
            is_valid(company_value)
            and is_valid(median_value)
        ):

            delta = float(company_value) - float(median_value)

            position = (
                "Above median"
                if delta > 0
                else (
                    "Below median"
                    if delta < 0
                    else "At median"
                )
            )

            difference = (
                f"{delta * 100:+.2f} pp"
                if is_percent
                else f"{delta:+.2f}x"
            )

        else:
            position = "N/A"
            difference = "N/A"

        rows.append({
            "Ratio": ratio,
            "Company": format_ratio(
                company_value, is_percent
            ),
            "Industry Median": format_ratio(
                median_value, is_percent
            ),
            "Difference": difference,
            "Position": position,
            "Peer Count": peer_count,
        })

    st.caption(
        f"SIC2 {sic} · FY{fyear} · "
        "Minimum 20 valid peers per ratio. "
        "Above median does not always mean "
        "better performance."
    )

    st.dataframe(
        pd.DataFrame(rows),
        width="stretch",
        hide_index=True
    )

    # Company vs. Industry Chart
    st.subheader("Company vs. Industry")

    selected = st.selectbox(
        "Select ratio",
        ALL_RATIOS
    )

    company_value, is_percent = company_ratios[selected]

    industry_value = benchmark["ratios"][selected]["median"]

    if (
        not is_valid(company_value)
        or not is_valid(industry_value)
    ):

        st.info(
            "Not enough data for this comparison."
        )

    else:

        multiplier = 100 if is_percent else 1

        chart = pd.DataFrame({
            "Source": [
                report["ticker"],
                "Industry Median"
            ],
            "Value": [
                float(company_value) * multiplier,
                float(industry_value) * multiplier
            ],
        }).set_index("Source")

        st.bar_chart(chart)

        st.caption(
            "Chart units: percent (%)"
            if is_percent
            else "Chart units: multiples (x)"
        )

    # Benchmark indicators
    st.subheader("Benchmark Indicators")

    st.write(
        "The Position column shows "
        "above/below-industry-median comparisons. "
        "A higher ratio is not necessarily better, "
        "particularly for leverage."
    )


# ==========================================
# PAGE 4 — SOURCE CODE
# ==========================================

def source_code():

    st.header("Source Code")

    st.write(
        "Explore the source code and data preparation "
        "procedures behind the Financial Performance Analyzer."
    )

    st.subheader("GitHub Repository")

    st.markdown(
        "[View the complete GitHub repository]"
        "(https://github.com/SiyuL0226/"
        "AC420-Financial-Performance-Analyzer)"
    )

    st.subheader("Python Source Files")

    base_dir = Path(__file__).resolve().parent

    source_files = {
        "streamlit_app.py": "Main Streamlit application",
        "data.py": "Data retrieval and processing",
        "financial_ratios.py": "Financial ratio calculations",
        "historical_analysis.py": "Historical ratio analysis",
        "dupont_analysis.py": "DuPont analysis",
        "industry_benchmark.py": "Industry benchmark comparison",
        "prepare_benchmark": "Compustat data preparation",
        "requirements.txt": "Required Python packages"
    }

    for filename, description in source_files.items():

        with st.expander(f"{filename} — {description}"):

            file_path = base_dir / filename

            if file_path.exists():

                st.code(
                    file_path.read_text(encoding="utf-8"),
                    language=(
                        "text"
                        if filename.endswith(".txt")
                        else "python"
                    )
                )

            else:
                st.info("Source file is unavailable.")

    st.subheader("Google Colab Notebook")

    st.markdown(
        "[Industry Benchmark Data Preparation Notebook]"
        "(https://colab.research.google.com/drive/"
        "1c70myCEQW4fVBZGYm7GeDLdXJep4XjZn)"
    )

    st.write(
        "The notebook contains the Compustat data cleaning, "
        "financial ratio calculations, industry selection, "
        "and benchmark construction procedures."
    )

    notebook_path = base_dir / "industry_benchmark.ipynb"

    if notebook_path.exists():

        import json

        notebook = json.loads(
            notebook_path.read_text(encoding="utf-8")
        )

        with st.expander("View Full Colab Source Code"):

            for cell in notebook.get("cells", []):

                if cell.get("cell_type") == "code":

                    st.code(
                        "".join(cell.get("source", [])),
                        language="python"
                    )

    else:

        st.caption(
            "The original notebook is available "
            "through the Colab link above."
        )


# ==========================================
# PAGE 5 — DATA SOURCES & AI USAGE
# ==========================================

def data_sources():

    st.header("Data Sources & AI Usage")

    st.write(
        "This page documents the data sources, methodology, "
        "and AI assistance used in developing this application."
    )

    st.subheader("1. Yahoo Finance")

    st.markdown("""
    **Source:** [Yahoo Finance](https://finance.yahoo.com/)

    **Purpose:** Individual company financial analysis.

    **Data Acquisition:**

    Company-specific financial data are retrieved dynamically
    through the `yfinance` Python package based on the stock
    ticker entered by the user.

    - `yf.Ticker(ticker)` identifies the selected company.
    - `get_income_stmt(freq="yearly")` retrieves annual
      income statements.
    - `get_balance_sheet(freq="yearly")` retrieves annual
      balance sheets.
    - `get_info()` retrieves company information.

    Financial ratios are calculated using Python based
    on the retrieved financial statements.
    """)

    st.subheader("2. WRDS Compustat")

    st.markdown("""
    **Source:** [WRDS Compustat North America Fundamentals Annual](https://wrds-www.wharton.upenn.edu/)

    **Purpose:** Construction of historical industry benchmarks.

    **Data Acquisition:**

    Annual financial statement data were downloaded from
    WRDS Compustat as a CSV file and imported into Google
    Colab for data preprocessing and benchmark calculations.
    """)

    cols = st.columns(4)

    cols[0].metric("Fiscal Years", "2015-2025")
    cols[1].metric("Industries", "21")
    cols[2].metric("Companies", "4,860")
    cols[3].metric("Observations", "40,197")

    st.subheader("3. Data Processing and Methodology")

    st.markdown("""
    The industry benchmark construction process includes:

    1. Cleaning and standardizing Compustat financial data.
    2. Removing duplicate company-year observations.
    3. Excluding financial industries.
    4. Calculating company-level financial ratios.
    5. Selecting 21 non-financial industries.
    6. Grouping companies by two-digit SIC codes
       and fiscal years.
    7. Calculating industry median ratios and valid
       observation counts.
    8. Creating ticker-to-industry mappings.
    9. Exporting processed CSV files for Streamlit.

    Industry medians are used instead of means to reduce
    the influence of extreme financial ratio values.

    Each industry-year ratio benchmark requires at least
    20 valid observations.

    **Processed Files:**

    - `industry_benchmarks_final.csv`
    - `ticker_industry_mapping_final.csv`
    - `industry_coverage_final.csv`

    The Streamlit application loads the precomputed benchmark
    and ticker mapping files rather than directly querying WRDS.
    """)

    st.subheader("4. Why Two Data Sources?")

    st.markdown("""
    Compustat provides standardized historical financial data
    across a large number of companies, making it suitable
    for constructing industry benchmarks.

    Yahoo Finance allows the application to dynamically
    retrieve company-specific financial data without
    requiring users to have WRDS access.

    Combining these sources balances historical data coverage,
    accessibility, and application interactivity.
    """)

    st.subheader("5. Additional Resources")

    st.markdown("""
    - [Streamlit](https://streamlit.io/): Application development
      and interactive visualization.
    - [pandas](https://pandas.pydata.org/): Data processing
      and analysis.
    - [NumPy](https://numpy.org/): Numerical calculations.
    - [Google Colab](https://colab.research.google.com/):
      Industry benchmark data preparation.
    - [Google Favicons](https://www.google.com/):
      Company website icons displayed in the application.
    """)

    st.subheader("6. AI Usage Disclosure")

    st.markdown("""
    **Industry Benchmark Component**

    **AI Tool:** OpenAI ChatGPT

    ChatGPT was used to assist with:

    - Developing data cleaning and preprocessing code.
    - Handling missing values and duplicate observations.
    - Developing financial ratio calculation procedures.
    - Industry selection and SIC classification.
    - Calculating industry medians and valid observation counts.
    - Creating ticker-to-industry mappings.
    - Integrating industry benchmarks into Streamlit.
    - Developing comparison tables and charts.
    - Debugging Python and data integration errors.
    - Preparing technical documentation.

    **Locations of AI Assistance:**

    - Industry Benchmark Google Colab notebook
    - `prepare_benchmark`
    - `industry_benchmark.py`
    - Industry Comparison section of `streamlit_app.py`
    - Documentation for the industry benchmark component

    The underlying financial data were obtained from
    WRDS Compustat and Yahoo Finance, not generated by AI.

    Financial ratios and industry benchmarks were calculated
    using Python based on the financial data.
    """)

    # Additional AI disclosures from other team members
    # should be added here before final submission.

    st.subheader("7. Limitations")

    st.markdown("""
    - Industry benchmarks cover only 21 selected
      non-financial industries.
    - Benchmark availability varies by fiscal year
      and financial ratio.
    - Two-digit SIC codes represent broad industry groups
      rather than exact direct competitors.
    - The selected company's observations may be included
      in its industry benchmark.
    - Differences in data reporting and financial statement
      classifications between Compustat and Yahoo Finance
      may affect comparability.
    - Historical company comparisons depend on the annual
      financial statements available through Yahoo Finance.
    """)


# ==========================================
# PAGE 6 — FINANCIAL CONCEPTS & HELP
# ==========================================

def financial_help():

    st.header("Financial Concepts & Help")

    st.write(
        "This page explains the key financial concepts "
        "used in the application and provides guidance "
        "on interpreting the analysis."
    )

    st.subheader("1. Financial Ratios")

    with st.expander("Return on Assets (ROA)"):

        st.latex(
            r"\mathrm{ROA}="
            r"\frac{\mathrm{Net\ Income}}"
            r"{\mathrm{Average\ Total\ Assets}}"
        )

        st.write(
            "ROA measures how efficiently a company "
            "uses its assets to generate profit. "
            "A higher ROA generally indicates greater "
            "asset profitability."
        )

    with st.expander("Return on Equity (ROE)"):

        st.latex(
            r"\mathrm{ROE}="
            r"\frac{\mathrm{Net\ Income}}"
            r"{\mathrm{Average\ Equity}}"
        )

        st.write(
            "ROE measures profitability relative to "
            "shareholders' equity. A higher ROE may "
            "reflect stronger profitability or greater "
            "financial leverage."
        )

    with st.expander("Profit Margin"):

        st.latex(
            r"\mathrm{Profit\ Margin}="
            r"\frac{\mathrm{Net\ Income}}"
            r"{\mathrm{Revenue}}"
        )

        st.write(
            "Profit margin measures how much net income "
            "a company generates per dollar of revenue."
        )

    with st.expander("Current Ratio"):

        st.latex(
            r"\mathrm{Current\ Ratio}="
            r"\frac{\mathrm{Current\ Assets}}"
            r"{\mathrm{Current\ Liabilities}}"
        )

        st.write(
            "The current ratio measures a company's ability "
            "to meet its short-term obligations. A higher "
            "ratio may indicate stronger liquidity, but an "
            "excessively high ratio may indicate inefficient "
            "asset utilization."
        )

    with st.expander("Debt-to-Equity Ratio"):

        st.latex(
            r"\mathrm{D/E}="
            r"\frac{\mathrm{Total\ Debt}}"
            r"{\mathrm{Equity}}"
        )

        st.write(
            "The debt-to-equity ratio measures financial "
            "leverage. A higher ratio indicates greater "
            "reliance on debt financing and may indicate "
            "higher financial risk."
        )

    with st.expander("Asset Turnover"):

        st.latex(
            r"\mathrm{Asset\ Turnover}="
            r"\frac{\mathrm{Revenue}}"
            r"{\mathrm{Average\ Total\ Assets}}"
        )

        st.write(
            "Asset turnover measures how efficiently "
            "a company uses its assets to generate revenue."
        )

    st.subheader("2. Historical Ratio Trends")

    st.write(
        "Historical ratio trends help users evaluate whether "
        "a company's profitability, liquidity, leverage, "
        "and operating efficiency have improved or declined "
        "over time."
    )

    st.subheader("3. Year-over-Year Comparison")

    st.markdown("""
    Year-over-year comparisons measure changes in financial
    ratios between consecutive fiscal years.

    - **pp:** Percentage-point change.
    - **x:** Change in ratio multiples.

    For example, an increase in ROA from 10% to 12%
    represents an increase of 2 percentage points,
    rather than a 2% relative increase.
    """)

    st.subheader("4. DuPont Analysis")

    st.latex(
        r"\mathrm{ROE}="
        r"\mathrm{Profit\ Margin}\times"
        r"\mathrm{Asset\ Turnover}\times"
        r"\mathrm{Equity\ Multiplier}"
    )

    st.markdown("""
    DuPont analysis decomposes ROE into three components:

    - **Profit Margin:** Profitability.
    - **Asset Turnover:** Operating efficiency.
    - **Equity Multiplier:** Financial leverage.

    This decomposition helps identify the underlying
    drivers of a company's return on equity.
    """)

    st.latex(
        r"\mathrm{Equity\ Multiplier}="
        r"\frac{\mathrm{Average\ Total\ Assets}}"
        r"{\mathrm{Average\ Equity}}"
    )

    st.subheader("5. Industry Benchmark Comparison")

    st.markdown("""
    Industry benchmarking compares a company's financial
    ratios with the median ratios of companies within
    the same two-digit SIC industry and fiscal year.

    **Key Concepts:**

    - **SIC:** Standard Industrial Classification,
      used to group companies by industry.
    - **Industry Median:** The middle value of valid
      financial ratio observations in an industry.
    - **Peer Count:** The number of valid observations
      used for a particular industry ratio.
    - **Difference:** Company ratio minus industry median.
    - **Position:** Whether the company is above,
      below, or at the industry median.

    Each industry-year ratio benchmark requires
    at least 20 valid observations.
    """)

    st.latex(
        r"\mathrm{Difference}="
        r"\mathrm{Company\ Ratio}-\mathrm{Industry\ Median}"
    )

    st.markdown("""
    **Example:**

    If a company's ROA is 18% and the industry median
    is 12%, the difference is +6 percentage points.
    The company is above the industry median.
    """)

    st.info(
        "Above median does not always indicate better "
        "financial performance. For example, a higher "
        "debt-to-equity ratio may indicate greater "
        "financial risk."
    )

    st.subheader("6. How to Use the Application")

    st.markdown("""
    1. Enter a stock ticker in the sidebar.
    2. Click **Analyze** to retrieve financial data.
    3. Open **Company Overview** for company information
       and key financial metrics.
    4. Open **Financial Analysis** to explore financial
       ratios, historical trends, and DuPont analysis.
    5. Open **Industry Comparison** to compare the
       company with its industry benchmarks.
    6. Select an available fiscal year and financial
       ratio for detailed comparisons.
    """)

    st.subheader("7. Understanding Missing Values")

    st.markdown("""
    **N/A** indicates that a financial ratio or industry
    benchmark is unavailable.

    Possible reasons include:

    - Missing financial statement information.
    - Insufficient historical balances.
    - Invalid or zero denominators.
    - Fewer than 20 valid industry observations.
    - The company is outside the selected industries.
    """)

    st.caption(
        "This application is designed for educational "
        "financial statement analysis and does not "
        "provide investment advice."
    )


# ==========================================
# SIX SIDEBAR PAGES WITH ICONS
# ==========================================

overview_page = st.Page(
    company_overview,
    title="Company Overview",
    icon=":material/dashboard:",
    url_path="overview",
    default=True,
)

analysis_page = st.Page(
    financial_analysis,
    title="Financial Analysis",
    icon=":material/show_chart:",
    url_path="analysis",
)

industry_page = st.Page(
    industry_comparison,
    title="Industry Comparison",
    icon=":material/bar_chart:",
    url_path="industry",
)

source_page = st.Page(
    source_code,
    title="Source Code",
    icon=":material/code:",
    url_path="source-code",
)

sources_page = st.Page(
    data_sources,
    title="Data Sources & AI Usage",
    icon=":material/database:",
    url_path="data-sources",
)

help_page = st.Page(
    financial_help,
    title="Financial Concepts & Help",
    icon=":material/menu_book:",
    url_path="help",
)

current_page = st.navigation(
    [
        overview_page,
        analysis_page,
        industry_page,
        source_page,
        sources_page,
        help_page
    ],
    position="hidden"
)


# ==========================================
# SIDEBAR
# ==========================================

with st.sidebar:

    st.markdown(
        "### :material/monitoring: Finance Analyzer"
    )

    st.divider()

    ticker = st.text_input(
        "Company",
        value="MSFT"
    ).strip().upper()

    analyze_clicked = st.button(
        "Analyze",
        type="primary",
        width="stretch"
    )

    st.write("")

    st.page_link(
        overview_page,
        label="Company Overview",
        icon=":material/dashboard:"
    )

    st.page_link(
        analysis_page,
        label="Financial Analysis",
        icon=":material/show_chart:"
    )

    st.page_link(
        industry_page,
        label="Industry Comparison",
        icon=":material/bar_chart:"
    )

    st.divider()

    st.caption("Documentation & Help")

    st.page_link(
        source_page,
        label="Source Code",
        icon=":material/code:"
    )

    st.page_link(
        sources_page,
        label="Data Sources & AI Usage",
        icon=":material/database:"
    )

    st.page_link(
        help_page,
        label="Financial Concepts & Help",
        icon=":material/menu_book:"
    )

    st.divider()

    st.caption(
        "AC420 · Financial Performance Analyzer"
    )


# ==========================================
# SESSION STATE
# ==========================================

if "report" not in st.session_state:
    st.session_state.report = None

if "has_loaded" not in st.session_state:
    st.session_state.has_loaded = False

if "load_error" not in st.session_state:
    st.session_state.load_error = None


# ==========================================
# ANALYZE COMPANY
# ==========================================

if analyze_clicked or not st.session_state.has_loaded:

    st.session_state.has_loaded = True
    st.session_state.report = None
    st.session_state.load_error = None

    if not ticker:
        st.session_state.load_error = (
            "Please enter a stock ticker."
        )

    else:

        with st.spinner(
            f"Loading financial data for {ticker}..."
        ):

            try:

                st.session_state.report = (
                    load_company(ticker)
                )

            except Exception as exc:

                st.session_state.load_error = (
                    f"Unable to load {ticker}: {exc}"
                )


# ==========================================
# DISPLAY SELECTED PAGE
# ==========================================

documentation_pages = {
    "source-code",
    "data-sources",
    "help"
}

if current_page.url_path in documentation_pages:

    current_page.run()

else:

    if st.session_state.load_error:
        st.error(st.session_state.load_error)

    if st.session_state.report is None:

        st.info(
            "Enter a ticker in the sidebar "
            "and click Analyze."
        )

        st.stop()

    show_company_heading(
        st.session_state.report
    )

    current_page.run()
