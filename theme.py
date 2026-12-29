"""Reusable visual theme for The Smart Closet Streamlit app.
Soft Feminine | Blush Pink | Lavender | Elegant Editorial Design
"""

PALETTE = {
    # Brand colors
    "pink": "#D46A9C",
    "purple": "#8578C4",
    "lavender": "#B9AEE0",
    "coral": "#E48C86",
     "tint_deep": "#B85C8A",

    # Backgrounds
    "bg": "#F6EDF3",
    "sidebar": "#EBDCE6",
    "surface": "#FFFFFF",
    "surface_alt": "#EFE4EA",
    "tint": "#F6EDF3",
    "border": "#E5D3DF",

    # Charts
    "chart_bg": "#FFFFFF",
    "chart_panel": "#FFFFFF",
    "chart_grid": "#EFE4EA",

    # Typography
    "heading": "#2B2235",
    "muted": "#6F6479",
    "axis": "#2B2424",
    "on_pink": "#FFFFFF",
}

CHART_COLORS = [
    PALETTE["pink"],
    PALETTE["purple"],
    PALETTE["lavender"],
    PALETTE["coral"],
    "#E9A1BE",
    "#A78BC8",
]

HEATMAP_SCALE = [
    [0.0, "#FCF5FB"],
    [0.5, "#E9A1BE"],
    [1.0, "#D46A9C"],
]


def inject_css(st):
    """Inject the app-wide soft feminine styling."""

    st.markdown(
        """
        <style>

        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        :root {
            --sc-bg: #F6EDF3;
            --sc-sidebar: #EBDCE6;
            --sc-surface: #FFFFFF;
            --sc-surface-alt: #EFE4EA;
            --sc-tint: #F6EDF3;
            --sc-border: #E5D3DF;

            --sc-pink: #D46A9C;
            --sc-pink-hover: #BC5689;
            --sc-purple: #8578C4;
            --sc-lavender: #B9AEE0;
            --sc-coral: #E48C86;

            --sc-heading: #2B2235;
            --sc-muted: #6F6479;
            --sc-on-pink: #FFFFFF;
        }

        /* ================= BASE ================= */

        html, body, [class*="css"], .stApp {
            font-family: Inter, sans-serif;
            color: var(--sc-heading);
        }

        .stApp {
            background: #F6EDF3 !important;
        }

        [data-testid="stMainBlockContainer"] {
            max-width: 1440px;
            padding-top: 3rem;
            padding-bottom: 3rem;
        }

        /* ================= HEADER ================= */

        [data-testid="stHeader"] {
            background: rgba(246,237,243,0.96) !important;
            border-bottom: 1px solid #E5D3DF;
        }

        [data-testid="stHeader"] *,
        [data-testid="stToolbar"] * {
            color: #2B2235 !important;
        }

        [data-testid="stHeader"] button:hover {
            background: #EFE4EA !important;
        }

        /* ================= TYPOGRAPHY ================= */

        h1, h2, h3, h4,
        [data-testid="stMetricLabel"] {
            font-family: Cambria, Georgia, serif !important;
            color: #2B2235 !important;
            font-weight: 700 !important;
        }

        h1 {
            font-size: clamp(2.2rem, 4vw, 2.7rem) !important;
            letter-spacing: -0.035em;
            line-height: 1.12 !important;
        }

        h2 {
            font-size: 1.65rem !important;
        }

        h3 {
            font-size: 1.25rem !important;
        }

        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li,
        [data-testid="stWidgetLabel"] p,
        [data-testid="stWidgetLabel"] label,
        label {
            color: #2B2235 !important;
        }

        [data-testid="stMarkdownContainer"] strong {
            color: #2B2235 !important;
        }

        [data-testid="stMarkdownContainer"] a {
            color: #D46A9C !important;
        }

        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p {
            color: #6F6479 !important;
        }

        .sc-eyebrow {
            color: #D46A9C;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            font-size: 0.72rem;
            font-weight: 800;
            margin-bottom: 0.55rem;
        }

        .sc-subtitle {
            color: #6F6479;
            font-size: 1.02rem;
            line-height: 1.65;
            max-width: 760px;
            margin: 0.45rem 0 1.4rem;
        }

        .sc-section-kicker {
            color: #8578C4;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
        }

        /* ================= KPI CARDS ================= */

        [data-testid="stMetric"] {
            background: #FFFFFF !important;
            padding: 22px;
            border-radius: 18px;
            border: 1px solid #E5D3DF !important;
            box-shadow: 0 5px 18px rgba(90,45,75,0.08);
            transition: transform 0.2s ease,
                        box-shadow 0.2s ease;
        }

        [data-testid="stMetric"]:hover {
            transform: translateY(-3px);
            box-shadow: 0 9px 22px rgba(212,106,156,0.13);
        }

        [data-testid="stMetricLabel"] {
            color: #6F6479 !important;
        }

        [data-testid="stMetricValue"] {
            color: #D46A9C !important;
            font-family: Cambria, Georgia, serif !important;
            font-weight: 800;
        }

        [data-testid="stMetricDelta"] {
            color: #8578C4 !important;
        }

        .sc-kpi {
            background: #FFFFFF;
            border: 1px solid #E5D3DF;
            border-radius: 18px;
            padding: 1.2rem;
            min-height: 112px;
            box-shadow: 0 5px 18px rgba(90,45,75,0.08);
            position: relative;
            overflow: hidden;
        }

        .sc-kpi:before {
            content: "";
            position: absolute;
            left: 0;
            top: 0;
            bottom: 0;
            width: 5px;
            background: var(--kpi-accent, #D46A9C);
        }

        .sc-kpi-label {
            color: #6F6479;
            font-size: 0.82rem;
            font-weight: 600;
            margin-bottom: 0.55rem;
        }

        .sc-kpi-value {
            color: var(--kpi-accent, #D46A9C);
            font-family: Cambria, Georgia, serif;
            font-size: 1.9rem;
            font-weight: 800;
            line-height: 1.1;
        }

        .sc-kpi-note {
            color: #6F6479;
            font-size: 0.75rem;
            margin-top: 0.4rem;
        }

        /* ================= CONTAINERS ================= */

        [data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF !important;
            border: 1px solid #E5D3DF !important;
            border-radius: 18px !important;
            box-shadow: 0 5px 18px rgba(90,45,75,0.06);
        }

        [data-testid="stExpander"] {
            background: #FFFFFF !important;
            border: 1px solid #E5D3DF !important;
            border-radius: 14px !important;
        }

        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary * {
            color: #2B2235 !important;
        }

        /* ================= PRODUCT CARDS ================= */

        .sc-product-name {
            color: #2B2235;
            font-weight: 700;
            font-size: 0.92rem;
            line-height: 1.4;
            margin: 0.65rem 0 0.35rem;
        }

        .sc-badge {
            display: inline-block;
            background: #F6EDF3;
            color: #D46A9C;
            border: 1px solid #E5D3DF;
            border-radius: 999px;
            padding: 0.25rem 0.7rem;
            font-size: 0.7rem;
            font-weight: 700;
        }

        .sc-meta {
            color: #6F6479;
            font-size: 0.74rem;
        }

        .sc-thumb {
            width: 100%;
            aspect-ratio: 4 / 5;
            border-radius: 14px;
            overflow: hidden;
            background: #F6EDF3;
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .sc-thumb img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
        }

        .sc-thumb-empty {
            color: #6F6479;
            font-size: 0.8rem;
            text-align: center;
            padding: 0 0.6rem;
        }

        .sc-thumb-sm {
            aspect-ratio: 1 / 1;
        }

        .sc-layer {
            background: #FFFFFF;
            border: 1px solid #E5D3DF;
            border-radius: 14px;
            padding: 0.95rem 1.1rem;
            height: 100%;
        }

        .sc-layer b {
            color: #2B2235;
        }

        .sc-layer span {
            color: #6F6479;
            font-size: 0.86rem;
            line-height: 1.5;
        }

        .sc-score-wrap {
            background: #FFFFFF;
            border: 1px solid rgba(212,106,156,0.4);
            border-radius: 18px;
            padding: 1.2rem 1.4rem;
        }

        .sc-score-num {
            font-family: Cambria, Georgia, serif;
            font-size: 2.6rem;
            font-weight: 700;
            color: #D46A9C;
            line-height: 1;
        }

        .sc-bar {
            height: 10px;
            border-radius: 999px;
            background: #EFE4EA;
            overflow: hidden;
            margin: 0.7rem 0 0.4rem;
        }

        .sc-bar > div {
            height: 100%;
            background: linear-gradient(90deg, #8578C4, #D46A9C);
        }

        .sc-pill-ok,
        .sc-pill-off {
            display: inline-block;
            border-radius: 999px;
            padding: 0.22rem 0.7rem;
            font-size: 0.74rem;
            font-weight: 700;
        }

        .sc-pill-ok {
            background: #E5F3E9;
            color: #34734B;
        }

        .sc-pill-off {
            background: #F6EDF3;
            color: #D46A9C;
        }

        /* ================= SIDEBAR ================= */

        [data-testid="stSidebar"] {
            background: linear-gradient(
                180deg,
                #EBDCE6 0%,
                #F6EDF3 100%
            ) !important;
            border-right: 1px solid #E5D3DF;
        }

        [data-testid="stSidebar"] * {
            color: #2B2235;
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] label {
            padding: 0.5rem 0.7rem;
            border-radius: 10px;
            width: 100%;
            transition: background 0.2s ease;
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
            background: rgba(212,106,156,0.12);
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
            background: rgba(212,106,156,0.17);
            box-shadow: inset 3px 0 0 #D46A9C;
        }

        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {
            color: #6F6479 !important;
        }

        [data-testid="stSidebar"] .sc-eyebrow {
            color: #D46A9C;
        }

        /* ================= INPUTS ================= */

        [data-baseweb="select"] > div,
        [data-baseweb="input"] > div,
        [data-baseweb="base-input"],
        [data-baseweb="textarea"] > div {
            background: #FFFFFF !important;
            border-color: #E5D3DF !important;
            border-radius: 10px;
            color: #2B2235 !important;
        }

        input, textarea {
            color: #2B2235 !important;
            -webkit-text-fill-color: #2B2235 !important;
        }

        input::placeholder,
        textarea::placeholder {
            color: #8B7C8D !important;
            -webkit-text-fill-color: #8B7C8D !important;
            opacity: 1;
        }

        [data-baseweb="select"] svg,
        [data-baseweb="input"] svg {
            fill: #6F6479 !important;
        }

        [data-testid="stNumberInput"] button {
            background: #F6EDF3 !important;
            color: #2B2235 !important;
            border-color: #E5D3DF !important;
        }

        [data-baseweb="popover"] [data-baseweb="menu"],
        [data-baseweb="popover"] ul {
            background: #FFFFFF !important;
            border: 1px solid #E5D3DF;
        }

        [data-baseweb="popover"] li,
        [data-baseweb="popover"] li * {
            color: #2B2235 !important;
        }

        [data-baseweb="popover"] li:hover,
        [data-baseweb="popover"] li[aria-selected="true"] {
            background: #F6EDF3 !important;
        }

        [data-baseweb="tag"] {
            background: #F6EDF3 !important;
            color: #2B2235 !important;
        }

        /* ================= BUTTONS ================= */

        [data-testid="stButton"] {
            width: 100% !important;
        }

        [data-testid="stButton"] button {
            width: 100%;
            background: linear-gradient(
                100deg,
                #D46A9C,
                #8578C4
            ) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 12px;
            padding: 0.6rem 1rem;
            font-weight: 700;
            transition: all 0.2s ease;
        }

        [data-testid="stButton"] button p {
            color: #FFFFFF !important;
        }

        [data-testid="stButton"] button:hover {
            background: linear-gradient(
                100deg,
                #BC5689,
                #7567B5
            ) !important;
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(212,106,156,0.2);
        }

        [data-testid="stButton"] button:disabled {
            opacity: 0.55;
        }

        /* ================= ALERTS ================= */

        [data-testid="stAlert"] {
            background: #FFFFFF !important;
            border: 1px solid #E5D3DF;
            border-left: 4px solid #D46A9C;
            border-radius: 12px;
        }

        [data-testid="stAlert"] *,
        [data-testid="stAlert"] p {
            color: #2B2235 !important;
        }

        /* ================= DATAFRAMES ================= */

        [data-testid="stDataFrame"] {
            background: #FFFFFF !important;
            border: 1px solid #E5D3DF;
            border-radius: 14px;
            overflow: hidden;
        }

        /* ================= DIVIDERS ================= */

        hr {
            border: none;
            border-top: 1px solid #E5D3DF;
            margin: 1.5rem 0;
        }

        /* ================= SCROLLBAR ================= */

        ::-webkit-scrollbar {
            width: 8px;
        }

        ::-webkit-scrollbar-track {
            background: #F6EDF3;
        }

        ::-webkit-scrollbar-thumb {
            background: #B9AEE0;
            border-radius: 10px;
        }

        ::-webkit-scrollbar-thumb:hover {
            background: #D46A9C;
        }

        /* ================= RESPONSIVE ================= */

        @media (max-width: 768px) {
            [data-testid="stMainBlockContainer"] {
                padding: 3rem 1rem 2rem;
            }
        }

        </style>
        """,
        unsafe_allow_html=True,
    )


def apply_plotly_theme(fig):
    """Apply light chart panels with the Smart Closet color identity."""

    fig.update_layout(
        template="plotly_white",

        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",

        font=dict(
            family="Inter, sans-serif",
            color="#2B2235",
            size=13,
        ),

        colorway=CHART_COLORS,

        title_font=dict(
            family="Cambria, Georgia, serif",
            color="#2B2235",
            size=25,
        ),

        legend=dict(
            bgcolor="rgba(255,255,255,0.8)",
            font=dict(color="#2B2235"),
        ),

        margin=dict(l=35, r=25, t=60, b=35),

        hoverlabel=dict(
            bgcolor="#FFFFFF",
            bordercolor="#D46A9C",
            font=dict(
                color="#2B2235",
                family="Inter",
            ),
        ),
    )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        color="#2B2424",
        tickfont=dict(size=12, color="#2B2424"),
        title_font=dict(size=13, color="#2B2235"),
    )

    fig.update_yaxes(
        showgrid=True,
        gridcolor="#EFE4EA",
        gridwidth=1,
        zeroline=False,
        color="#2B2424",
        tickfont=dict(size=12, color="#2B2424"),
        title_font=dict(size=13, color="#2B2235"),
    )

    return fig
