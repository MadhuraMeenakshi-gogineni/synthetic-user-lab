import json
import random
import csv
import io
import html
from collections import Counter, defaultdict
from datetime import datetime

import plotly.graph_objects as go
import streamlit as st

from modules.behavior_mapping import generate_behaviour
from modules.psychology_profile import generate_psychology_profile
from modules.user_memory import UserMemory
from modules.real_user_validation import render_real_user_validation


def get_gemini_client():
    """Create a Gemini client from Streamlit secrets; return None if unavailable."""
    api_key = st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        return None
    try:
        from google import genai
        return genai.Client(api_key=api_key)
    except Exception:
        return None


def generate_gemini_text(client, prompt, model=None):
    """Generate text with Gemini. Raises errors for the caller to handle."""
    model = model or st.secrets.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    response = client.models.generate_content(model=model, contents=prompt)
    return (getattr(response, "text", "") or "").strip()


def records_to_csv(records):
    if not records:
        return ""
    fieldnames = list(dict.fromkeys(key for row in records for key in row.keys()))
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue()


def average_ratings(rows):
    totals = defaultdict(float)
    counts = Counter()
    for row in rows:
        feature = row.get("feature")
        try:
            rating = float(row.get("rating"))
        except (TypeError, ValueError):
            continue
        totals[feature] += rating
        counts[feature] += 1
    return [
        {"feature": feature, "rating": totals[feature] / counts[feature]}
        for feature in sorted(totals, key=lambda item: totals[item] / counts[item], reverse=True)
    ]


def count_field(records, field):
    return dict(Counter(row.get(field, "Unknown") for row in records))


def plot_bar(rows, x_key, y_key, title, y_range=None):
    figure = go.Figure(data=[go.Bar(
        x=[row.get(x_key) for row in rows],
        y=[row.get(y_key) for row in rows],
    )])
    figure.update_layout(title=title, xaxis_title=x_key.replace("_", " ").title(),
                         yaxis_title=y_key.replace("_", " ").title())
    if y_range:
        figure.update_yaxes(range=y_range)
    return figure


def create_experiment_pdf(record):
    """Build a downloadable PDF report for one saved experiment."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
        KeepTogether,
    )
    from reportlab.graphics.shapes import Drawing, String
    from reportlab.graphics.charts.barcharts import VerticalBarChart

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=17 * mm, leftMargin=17 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=f"{record.get('name', 'Experiment')} - Experiment Report",
        author="Synthetic User Lab",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle", parent=styles["Title"], fontSize=21,
        leading=26, textColor=colors.HexColor("#123968"), alignment=TA_CENTER,
        spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name="SectionBlue", parent=styles["Heading2"], fontSize=13,
        leading=17, textColor=colors.HexColor("#123968"), spaceBefore=12,
        spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name="SmallBody", parent=styles["BodyText"], fontSize=8.5, leading=12,
        spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="SmallMuted", parent=styles["BodyText"], fontSize=8, leading=11,
        textColor=colors.HexColor("#555555"),
    ))

    def para(value, style="SmallBody"):
        if isinstance(value, (dict, list, tuple)):
            value = json.dumps(value, ensure_ascii=False, indent=2)
        value = "—" if value is None or value == "" else str(value)
        return Paragraph(html.escape(value).replace("\n", "<br/>"), styles[style])

    def bullet_list(items):
        if not items:
            return [para("Not available.", "SmallMuted")]
        return [para("• " + str(item)) for item in items]

    story = [
        para("SYNTHETIC USER LAB", "SmallMuted"),
        para("Product Experiment Report", "ReportTitle"),
        para(record.get("name", "Untitled experiment"), "Heading2"),
        para(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"),
        Spacer(1, 5),
    ]

    personas = record.get("personas", []) or []
    outputs = record.get("outputs", []) or []
    testing = record.get("testing", []) or []
    features = record.get("features", []) or []
    question = record.get("question", "")
    avg_rows = average_ratings(testing)
    valid_ratings = []
    for row in testing:
        try:
            valid_ratings.append(float(row.get("rating")))
        except (TypeError, ValueError):
            pass
    overall = sum(valid_ratings) / len(valid_ratings) if valid_ratings else None

    summary_data = [
        [para("Simulated users"), para("Features tested"), para("Ratings recorded"), para("Overall average")],
        [para(str(len(personas))), para(str(len(features))), para(str(len(valid_ratings))),
         para(f"{overall:.2f} / 5" if overall is not None else "N/A")],
    ]
    summary_table = Table(summary_data, colWidths=[42*mm, 42*mm, 42*mm, 42*mm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8F0FA")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#111111")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B7C8DC")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story += [summary_table, para("Experiment overview", "SectionBlue"),
              para(f"Experiment date: {record.get('time', 'Not recorded')}"),
              para(f"Interview question: {question}"),
              para("Features selected: " + (", ".join(map(str, features)) if features else "None"))]

    story.append(para("Feature rating summary", "SectionBlue"))
    if avg_rows:
        rating_data = [[para("Feature"), para("Average rating"), para("Rating count")]]
        for item in avg_rows:
            count_for_feature = sum(1 for row in testing if row.get("feature") == item["feature"] and str(row.get("rating", "")).strip() != "")
            rating_data.append([para(item["feature"]), para(f"{item['rating']:.2f} / 5"), para(str(count_for_feature))])
        rating_table = Table(rating_data, colWidths=[85*mm, 55*mm, 28*mm], repeatRows=1)
        rating_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#123968")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B7C8DC")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7FB")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(rating_table)

        chart = Drawing(470, 205)
        chart.add(String(8, 188, "Average rating by feature (out of 5)", fontSize=9, fillColor=colors.HexColor("#123968")))
        bar = VerticalBarChart()
        bar.x, bar.y, bar.height, bar.width = 38, 28, 145, 415
        bar.data = [[round(item["rating"], 2) for item in avg_rows]]
        bar.categoryAxis.categoryNames = [str(item["feature"])[:18] for item in avg_rows]
        bar.categoryAxis.labels.boxAnchor = "ne"
        bar.categoryAxis.labels.dx = -4
        bar.categoryAxis.labels.dy = -5
        bar.categoryAxis.labels.angle = 25
        bar.categoryAxis.labels.fontSize = 7
        bar.valueAxis.valueMin = 0
        bar.valueAxis.valueMax = 5
        bar.valueAxis.valueStep = 1
        bar.bars[0].fillColor = colors.HexColor("#3977B8")
        bar.barWidth = min(24, 300 / max(1, len(avg_rows)))
        chart.add(bar)
        story += [Spacer(1, 8), chart]
    else:
        story.append(para("No numeric ratings were recorded for this experiment.", "SmallMuted"))

    story.append(para("Simulated user profiles and insights", "SectionBlue"))
    if outputs:
        for index, output in enumerate(outputs, start=1):
            persona = output.get("persona", {}) or {}
            heading = f"User {index}: {persona.get('name', 'Synthetic persona')}"
            profile_items = [f"{key.replace('_', ' ').title()}: {value}" for key, value in persona.items()]
            block = [para(heading, "Heading3")]
            block += bullet_list(profile_items)
            interview = (output.get("interview") or {}).get("answer", "")
            block += [para("Interview response", "Heading4"), para(interview or "Not available.")]
            psychology = output.get("psychology", {}) or {}
            if psychology:
                block.append(para("Psychology profile", "Heading4"))
                block += bullet_list([f"{k.replace('_', ' ').title()}: {v}" for k, v in psychology.items()])
            block.append(para("Recommendations", "Heading4"))
            block += bullet_list(output.get("recommendations", []))
            journey = output.get("journey", [])
            if journey:
                block.append(para("User journey: " + " → ".join(map(str, journey))))
            story.append(KeepTogether(block))
    else:
        story.append(para("No individual persona output was stored.", "SmallMuted"))

    story.append(para("Detailed feature feedback", "SectionBlue"))
    if testing:
        detail_data = [[para("Persona"), para("Feature"), para("Rating"), para("Behaviour")]]
        for row in testing:
            detail_data.append([
                para(row.get("persona", row.get("persona_name", "Synthetic user"))),
                para(row.get("feature", "—")), para(str(row.get("rating", "—"))),
                para(row.get("behaviour", "—")),
            ])
        detail_table = Table(detail_data, colWidths=[43*mm, 48*mm, 22*mm, 55*mm], repeatRows=1)
        detail_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#123968")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#B7C8DC")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7FB")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(detail_table)
    else:
        story.append(para("No detailed feature feedback was recorded.", "SmallMuted"))

    if record.get("ai_insights"):
        story.append(para("Gemini-generated experiment insights (synthetic data)", "SectionBlue"))
        story.append(para(record.get("ai_insights")))

    story += [Spacer(1, 12), para("Interpretation and limitations", "SectionBlue"),
        para("This report summarises simulated responses generated by Synthetic User Lab. Ratings, interviews, personas and recommendations are synthetic outputs and should be treated as exploratory hypotheses. They are not observations from actual customers, do not establish market demand, and should be validated through real-user research before product decisions are made.")]

    def add_page_number(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#D5DFEA"))
        canvas.line(17*mm, 13*mm, A4[0]-17*mm, 13*mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#555555"))
        canvas.drawString(17*mm, 8*mm, "Synthetic User Lab | Simulated research report")
        canvas.drawRightString(A4[0]-17*mm, 8*mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    return buffer.getvalue()


def render_attribute_boxes(attributes, columns_per_row=3, key_prefix="attribute"):
    """Render dictionary attributes as individual bordered cards."""
    if not isinstance(attributes, dict) or not attributes:
        st.info("No attributes to display.")
        return

    items = list(attributes.items())
    for start in range(0, len(items), columns_per_row):
        row_items = items[start:start + columns_per_row]
        columns = st.columns(columns_per_row)
        for index, (column, (attribute, value)) in enumerate(zip(columns, row_items)):
            label = str(attribute).replace("_", " ").title()
            if isinstance(value, (dict, list, tuple)):
                display_value = json.dumps(value, ensure_ascii=False, indent=2)
            elif value is None:
                display_value = "—"
            else:
                display_value = str(value)

            with column:
                with st.container(border=True, key=f"{key_prefix}-{start + index}"):
                    st.caption(label)
                    st.markdown(f"**{display_value}**")




# ---------------------------------------------------------------------
# PAGE CONFIGURATION AND STYLES
# ---------------------------------------------------------------------

st.set_page_config(
    page_title="Synthetic User Lab",
    page_icon="🧪",
    layout="wide",
)

st.markdown(
    """
<style>
/* SYNTHETIC USER LAB — DARK BLUE + WHITE THEME */
:root { color-scheme: dark; }
.stApp, [data-testid="stAppViewContainer"] {
    background: linear-gradient(135deg,#06152e 0%,#0a2347 52%,#103765 100%) !important;
    color: #ffffff !important;
}
[data-testid="stHeader"] { background: rgba(6,21,46,.96) !important; }
[data-testid="stToolbar"] { color:#ffffff !important; }
[data-testid="stSidebar"] {
    background:linear-gradient(180deg,#041126 0%,#0a2850 100%) !important;
    border-right:1px solid rgba(255,255,255,.16);
}
[data-testid="stSidebar"] * { color:#ffffff !important; }
.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp p,.stApp li,
.stApp [data-testid="stMarkdownContainer"],
.stApp [data-testid="stCaptionContainer"] { color:#ffffff !important; }
.stApp a { color:#93c5fd !important; }

/* White surfaces */
div[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stMetric"], [data-testid="stForm"],
div[class*="st-key-persona-card-"] {
    background:#ffffff !important;
    border:1px solid #bfdbfe !important;
    border-radius:14px !important;
    color:#000000 !important;
    color-scheme:light !important;
}
div[data-testid="stVerticalBlockBorderWrapper"] *,
[data-testid="stMetric"] *, [data-testid="stForm"] *,
div[class*="st-key-persona-card-"] *,
div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stMarkdownContainer"],
div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stCaptionContainer"] {
    color:#000000 !important;
    -webkit-text-fill-color:#000000 !important;
}
/* Restore white text on buttons, even when they are inside a white surface */
div.stButton > button, div.stFormSubmitButton > button,
[data-testid="stDownloadButton"] button,
div.stButton > button *, div.stFormSubmitButton > button *,
[data-testid="stDownloadButton"] button * {
    background:linear-gradient(90deg,#1d4ed8,#2563eb) !important;
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    border:1px solid #93c5fd !important;
    border-radius:10px !important;
    font-weight:650 !important;
}
/* Inputs on dark canvas */
.stTextInput input,.stTextArea textarea,.stNumberInput input,
.stDateInput input,.stTimeInput input {
    background:#ffffff !important; color:#000000 !important;
    -webkit-text-fill-color:#000000 !important;
    caret-color:#000000 !important; color-scheme:light !important;
    border:1px solid #93c5fd !important; border-radius:8px !important;
}
.stTextInput input::placeholder,.stTextArea textarea::placeholder {
    color:#64748b !important; -webkit-text-fill-color:#64748b !important; opacity:1 !important;
}
.stSelectbox div[data-baseweb="select"],.stMultiSelect div[data-baseweb="select"] {
    background:#ffffff !important; color:#000000 !important;
}
.stSelectbox div[data-baseweb="select"] *,
.stMultiSelect div[data-baseweb="select"] * { color:#000000 !important; }
.stTextInput label,.stTextArea label,.stSelectbox label,.stMultiSelect label,
.stNumberInput label,.stDateInput label,.stTimeInput label,.stSlider label,
.stRadio label,.stCheckbox label,.stFileUploader label { color:#ffffff !important; }
[data-testid="stSidebar"] input,[data-testid="stSidebar"] textarea {
    background:#ffffff !important; color:#000000 !important;
    -webkit-text-fill-color:#000000 !important;
}
/* Dropdowns and popovers */
div[data-baseweb="popover"],div[data-baseweb="menu"],div[role="listbox"] {
    background:#ffffff !important; color:#000000 !important;
}
div[data-baseweb="popover"] *,div[data-baseweb="menu"] *,
div[role="listbox"] *,div[role="option"] { color:#000000 !important; }
/* Expanders and tabs */
[data-testid="stExpander"] { background:rgba(255,255,255,.08) !important; border:1px solid rgba(191,219,254,.55) !important; border-radius:12px !important; }
[data-testid="stExpander"] summary,[data-testid="stExpander"] summary * { color:#ffffff !important; }
[data-testid="stTabs"] button,[data-testid="stTabs"] button p { color:#ffffff !important; }
[data-testid="stTabs"] button[aria-selected="true"] { border-bottom-color:#93c5fd !important; }
/* File uploader */
[data-testid="stFileUploader"] section { background:rgba(255,255,255,.10) !important; border:1px dashed #93c5fd !important; }
[data-testid="stFileUploader"] section * { color:#ffffff !important; }
/* Tables and code areas */
[data-testid="stDataFrame"],[data-testid="stTable"] { background:#ffffff !important; color-scheme:light !important; border:1px solid #bfdbfe !important; border-radius:10px !important; }
[data-testid="stJson"],[data-testid="stCode"] { background:#ffffff !important; color:#000000 !important; }
/* Info / success / warning / error message boxes: white box, black text */
[data-testid="stAlert"] {
    background:#ffffff !important;
    border:1px solid #bfdbfe !important;
    border-radius:10px !important;
    color:#000000 !important;
    color-scheme:light !important;
}
[data-testid="stAlert"] *,
[data-testid="stAlert"] p,
[data-testid="stAlert"] span,
[data-testid="stAlert"] div,
[data-testid="stAlert"] [data-testid="stMarkdownContainer"],
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] * {
    color:#000000 !important;
    -webkit-text-fill-color:#000000 !important;
}
[data-testid="stAlert"] svg { color:#000000 !important; fill:currentColor !important; }
hr { border-color:rgba(255,255,255,.22) !important; }
</style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------
# SECURE SIGN-IN (Streamlit OpenID Connect)
# Configure the Google OIDC provider in .streamlit/secrets.toml before use.
# ---------------------------------------------------------------------
auth_settings = st.secrets.get("auth", {})
google_settings = auth_settings.get("google", {})
auth_configured = bool(
    google_settings.get("client_id")
    and google_settings.get("client_secret")
    and google_settings.get("server_metadata_url")
    and auth_settings.get("redirect_uri")
    and auth_settings.get("cookie_secret")
)

if not st.user.is_logged_in:
    st.title("🔐 Sign in to Synthetic User Lab")
    st.write("Sign in with your authorized account to access the synthetic-user research workspace.")
    if auth_configured:
        if st.button("Continue with Google", type="primary"):
            st.login("google")
    else:
        st.warning(
            "Secure sign-in is not configured yet. Add your Google OpenID Connect "
            "settings to `.streamlit/secrets.toml` using the setup example provided "
            "with this app, then restart Streamlit."
        )
    st.stop()


# ---------------------------------------------------------------------
# CORE DATA AND PERSONA GENERATION
# ---------------------------------------------------------------------

OCCUPATIONS = [
    "Student",
    "Software Engineer",
    "Business Owner",
    "Teacher",
    "Home Maker",
]

INTERESTS = [
    "Technology",
    "Shopping",
    "Education",
    "Finance",
    "Healthcare",
]

BEHAVIOURS = [
    "Price Conscious",
    "Quality Focused",
    "Technology Focused",
    "Convenience Focused",
]

LEVELS = ["Low", "Medium", "High"]

FEATURES = [
    "Free Delivery",
    "Cash On Delivery",
    "AI Recommendation",
    "Discount Offers",
    "Easy Checkout",
    "Advanced Features",
]

FIRST_NAMES = [
    "Aarav", "Ananya", "Ishaan", "Diya", "Rohan",
    "Meera", "Arjun", "Kavya", "Aditya", "Saanvi",
    "Vihaan", "Aadhya", "Kabir", "Nisha", "Reyansh",
    "Tara", "Kiran", "Maya", "Dev", "Ira",
]

LAST_NAMES = [
    "Sharma", "Reddy", "Patel", "Rao", "Mehta",
    "Nair", "Gupta", "Iyer", "Verma", "Das",
    "Kapoor", "Joshi", "Khan", "Mishra", "Sen",
    "Pillai", "Bose", "Naidu", "Malhotra", "Jain",
]


def generate_persona():
    """Generate one synthetic persona."""
    first_name = random.choice(FIRST_NAMES)
    last_name = random.choice(LAST_NAMES)

    return {
        "name": f"{first_name} {last_name}",
        "age": random.randint(18, 64),
        "gender": random.choice(["Male", "Female", "Other"]),
        "occupation": random.choice(OCCUPATIONS),
        "interest": random.choice(INTERESTS),
        # "budget": random.choice(LEVELS),
        # "behaviour": random.choice(BEHAVIOURS),
        # "risk_taking": random.choice(LEVELS),
        # "price_sensitivity": random.choice(LEVELS),
        # "brand_loyalty": random.choice(LEVELS),
        # "technology_adoption": random.choice(LEVELS),
    }


def generate_multiple_personas(count):
    """Generate multiple synthetic personas with unique names."""
    personas = []
    used_names = set()

    while len(personas) < count:
        persona = generate_persona()

        if persona["name"] in used_names:
            continue

        used_names.add(persona["name"])
        personas.append(persona)

    return personas


def generate_ai_personas(client, count, product_context=""):
    """Generate enriched synthetic personas with Gemini, using Python fallback for gaps."""
    personas = []
    used_names = set()
    ai_generated_count = 0
    batch_size = 10

    for batch_start in range(0, count, batch_size):
        batch_count = min(batch_size, count - batch_start)
        prompt = f"""Create exactly {batch_count} distinct fictional synthetic-user personas for early-stage product research.
Product or research context: {product_context or 'General digital product and e-commerce research'}

Return ONLY a valid JSON array. Every item must be an object with these fields:
name (realistic fictional full name), age (integer 18-64), gender (Male/Female/Other),
occupation (one of {OCCUPATIONS}), interest (one of {INTERESTS}),
budget (Low/Medium/High), behaviour (one of {BEHAVIOURS}),
risk_taking (Low/Medium/High), price_sensitivity (Low/Medium/High),
brand_loyalty (Low/Medium/High), technology_adoption (Low/Medium/High),
persona_summary (2-3 sentence background), goals (array of 2-4 strings),
pain_points (array of 2-4 strings), motivations (array of 2-4 strings),
preferred_channels (array of 1-3 strings), purchase_triggers (array of 2-3 strings),
decision_factors (array of 2-4 strings), quote (one short first-person sentence).

Make personas meaningfully diverse and internally consistent. Do not claim these are real people or real research participants. Do not include identifying details such as phone numbers, email addresses, or exact home addresses."""
        try:
            raw = generate_gemini_text(client, prompt)
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[-1]
                if cleaned.endswith("```"):
                    cleaned = cleaned[:-3]
            start = cleaned.find("[")
            end = cleaned.rfind("]")
            if start < 0 or end <= start:
                raise ValueError("Gemini did not return a JSON array.")
            batch = json.loads(cleaned[start:end + 1])
            if not isinstance(batch, list):
                raise ValueError("Gemini response was not a list.")
        except Exception:
            batch = []

        for candidate in batch:
            if not isinstance(candidate, dict) or len(personas) >= count:
                continue
            fallback = generate_persona()
            persona = dict(fallback)
            for key in fallback:
                if candidate.get(key) not in (None, ""):
                    persona[key] = candidate[key]

            try:
                persona["age"] = max(18, min(64, int(persona.get("age", fallback["age"]))))
            except (TypeError, ValueError):
                persona["age"] = fallback["age"]

            allowed_values = {
                "gender": ["Male", "Female", "Other"],
                "occupation": OCCUPATIONS,
                "interest": INTERESTS,
                "budget": LEVELS,
                "behaviour": BEHAVIOURS,
                "risk_taking": LEVELS,
                "price_sensitivity": LEVELS,
                "brand_loyalty": LEVELS,
                "technology_adoption": LEVELS,
            }
            for key, choices in allowed_values.items():
                if persona.get(key) not in choices:
                    persona[key] = fallback[key]

            for key in ("persona_summary", "goals", "pain_points", "motivations",
                        "preferred_channels", "purchase_triggers", "decision_factors", "quote"):
                value = candidate.get(key)
                if isinstance(value, list):
                    persona[key] = [str(item) for item in value if str(item).strip()][:5]
                elif isinstance(value, str) and value.strip():
                    persona[key] = value.strip()

            name = str(persona.get("name", "")).strip()
            if not name or name in used_names:
                continue
            persona["name"] = name
            persona["generation_method"] = "Gemini AI"
            used_names.add(name)
            personas.append(persona)
            ai_generated_count += 1

    # Keep the app usable if Gemini returns fewer personas or an API call fails.
    while len(personas) < count:
        persona = generate_persona()
        if persona["name"] in used_names:
            continue
        persona["generation_method"] = "Rule-based fallback"
        used_names.add(persona["name"])
        personas.append(persona)

    return personas, ai_generated_count


def generate_behaviour(persona):
    """Map a persona's occupation to a likely behaviour."""
    occupation_behaviour = {
        "Student": "Price Conscious",
        "Software Engineer": "Technology Focused",
        "Business Owner": "Quality Focused",
        "Teacher": "Convenience Focused",
        "Home Maker": "Convenience Focused",
        "Engineer": "Technology Focused",
    }

    persona["behaviour"] = occupation_behaviour.get(
        persona["occupation"],
        persona.get("behaviour", "Convenience Focused"),
    )

    return persona


def generate_psychology():
    """Generate a simple synthetic psychology profile."""
    return {
        "risk_taking": random.choice(LEVELS),
        "price_sensitivity": random.choice(LEVELS),
        "brand_loyalty": random.choice(LEVELS),
        "technology_adoption": random.choice(LEVELS),
    }


def simulate_interview(persona, question, gemini_client=None):
    """Generate an AI response when enabled, otherwise use rule-based simulation."""
    answers = {
        "Price Conscious": (
            "I prefer affordable pricing, transparent costs, "
            "and attractive discounts."
        ),
        "Quality Focused": (
            "I prefer reliable, high-quality products and services."
        ),
        "Convenience Focused": (
            "I prefer a simple process with fewer steps and convenient options."
        ),
        "Technology Focused": (
            "I prefer advanced features and a smooth digital experience."
        ),
    }

    fallback_answer = answers.get(
        persona["behaviour"], answers["Convenience Focused"]
    )
    answer = fallback_answer
    if gemini_client is not None:
        prompt = f"""You are simulating an interview with a fictional synthetic user for early-stage product research. This is not a real customer.
Persona: {json.dumps(persona, ensure_ascii=False)}
Interviewer question: {question}
Write a natural first-person answer in 2-4 sentences. Stay consistent with the persona. Do not claim real-world experience or invent facts beyond the persona. Return only the answer."""
        try:
            generated = generate_gemini_text(gemini_client, prompt)
            if generated:
                answer = generated
        except Exception:
            pass  # Keep the existing rule-based workflow available.

    return {"user": persona["name"], "question": question, "answer": answer}


def simulate_product_testing(persona, features):
    """Generate synthetic ratings for selected product features."""
    results = []

    for feature in features:
        feature_text = feature.lower()
        behaviour = persona.get("behaviour", "")

        if behaviour == "Price Conscious":
            keywords = ("discount", "free", "price", "affordable")
        elif behaviour == "Quality Focused":
            keywords = ("quality", "reliable", "secure")
        elif behaviour == "Convenience Focused":
            keywords = ("convenience", "easy", "delivery", "checkout")
        else:
            keywords = ("advanced", "ai", "feature", "smooth")

        if any(keyword in feature_text for keyword in keywords):
            rating = 5
        else:
            rating = random.randint(3, 4)

        results.append(
            {
                "user": persona["name"],
                "behaviour": behaviour or "Unknown",
                "feature": feature,
                "rating": rating,
            }
        )

    return results


def simulate_journey(persona):
    """Create a simple synthetic user journey."""
    journey = [
        "Open Application",
        "Search Product",
        "Compare Prices",
        "Add to Cart",
        "Checkout",
        "Payment",
    ]

    behaviour_steps = {
        "Price Conscious": "Check Discounts",
        "Quality Focused": "Check Product Quality",
        "Convenience Focused": "Check Convenience",
        "Technology Focused": "Explore Advanced Features",
    }

    extra_step = behaviour_steps.get(
        persona["behaviour"],
        "Explore Product",
    )
    journey.insert(2, extra_step)

    return journey


def generate_recommendation(persona, psychology, memory):
    """Generate simple recommendations based on persona preferences."""
    choices = {
        "Technology": ["Smartphone", "Laptop", "Smart Watch"],
        "Shopping": ["Clothing", "Fashion Accessories", "Footwear"],
        "Education": ["Online Courses", "E-books", "Learning Applications"],
        "Finance": ["Budget Planner", "Investment Tools", "Financial Courses"],
        "Healthcare": [
            "Fitness Tracker",
            "Health Monitoring App",
            "Wellness Products",
        ],
    }

    recommendations = list(choices.get(persona["interest"], []))

    if persona["budget"] == "Low":
        recommendations = recommendations[:2]
    elif persona["budget"] == "Medium":
        recommendations = recommendations[:3]

    if psychology["price_sensitivity"].lower() == "high":
        recommendations = [
            f"Affordable {item}" for item in recommendations
        ]

    preferred_category = memory.get("preferred_category", "").strip()

    if preferred_category:
        recommendations.insert(0, f"{preferred_category} Products")

    return list(dict.fromkeys(recommendations))


def run_simulation(persona, question, features, memory, gemini_client=None):
    """Run all simulations for one persona."""
    psychology = generate_psychology()
    interview = simulate_interview(persona, question, gemini_client)
    testing = simulate_product_testing(persona, features)
    journey = simulate_journey(persona)
    recommendations = generate_recommendation(
        persona,
        psychology,
        memory,
    )

    return {
        "persona": persona,
        "psychology": psychology,
        "interview": interview,
        "testing": testing,
        "journey": journey,
        "recommendations": recommendations,
    }


# ---------------------------------------------------------------------
# SESSION STATE
# ---------------------------------------------------------------------

if "runs" not in st.session_state:
    st.session_state.runs = []

if "persona" not in st.session_state:
    st.session_state.persona = None

if "personas" not in st.session_state:
    st.session_state.personas = []


# ---------------------------------------------------------------------
# SIDEBAR NAVIGATION
# ---------------------------------------------------------------------

st.sidebar.title("🧪 Synthetic User Lab")

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Generate Personas",
        "Behavior Mapping",
        "Psychology Profile",
        "User Memory",
        "Real User Validation",
        "Run Product Experiment",
        "Analytics",
        "About",
    ],
)

st.sidebar.caption(
    "Simulate user profiles, preferences and product interactions."
)
_gemini_ready = bool(st.secrets.get("GEMINI_API_KEY", ""))
st.sidebar.caption("Gemini API: " + ("Configured" if _gemini_ready else "Not configured"))

st.sidebar.divider()
st.sidebar.caption(f"Signed in: {st.user.get('email', 'Authorized user')}")
if st.sidebar.button("Sign out", use_container_width=True):
    st.logout()


# ---------------------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------------------

if page == "Dashboard":
    st.title("🧪 Synthetic User Generation")
    st.write(
        "Generate synthetic personas and simulate interviews, "
        "feature feedback, journeys and personalized recommendations."
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Experiments in this session",
        len(st.session_state.runs),
    )
    col2.metric(
        "Personas generated",
        len(st.session_state.personas),
    )
    col3.metric(
        "Features in test library",
        len(FEATURES),
    )

    st.subheader("Quick start")
    st.markdown(
        """
        1. Generate Personas to create synthetic profiles.
        2. Run Product Experiment to simulate interview responses
           and feature ratings.
        3. Analytics to inspect feature ratings and experiment history.
        """
    )

    st.info(
        "All users and ratings are simulated. They are not real customer "
        "data or validated market research."
    )

    if st.session_state.runs:
        st.subheader("Recent runs")
        recent_rows = []

        for run in st.session_state.runs[-5:][::-1]:
            recent_rows.append(
                {
                    "Time": run["time"],
                    "Experiment": run["name"],
                    "Personas": len(run["personas"]),
                }
            )

        st.dataframe(
            recent_rows,
            use_container_width=True,
            hide_index=True,
        )


# ---------------------------------------------------------------------
# GENERATE PERSONAS
# ---------------------------------------------------------------------

elif page == "Generate Personas":
    st.title("👥 Persona Generator")
    st.caption("Generate and explore synthetic users with Gemini AI or the built-in Python generator.")

    count = st.slider("Number of personas", 1, 100, 5)
    persona_context = st.text_area(
        "Product or research context (optional)",
        placeholder="Example: A student-focused shopping app with affordable products and fast checkout.",
        help="Gemini uses this context to make the fictional personas relevant to your product or research question.",
    )
    use_gemini_personas = st.checkbox(
        "Use Gemini AI for richer persona profiles",
        value=True,
        help="Gemini adds a background, goals, pain points, motivations, preferred channels, purchase triggers and a user quote. If unavailable, the app uses the existing Python generator.",
    )

    if st.button("✨ Generate Personas", type="primary"):
        ai_count = 0
        if use_gemini_personas:
            persona_client = get_gemini_client()
            if persona_client is not None:
                with st.spinner("Gemini is creating diverse synthetic personas..."):
                    generated_personas, ai_count = generate_ai_personas(
                        persona_client, count, persona_context.strip()
                    )
                st.session_state.personas = generated_personas
                if ai_count < count:
                    st.warning(
                        f"Gemini generated {ai_count} personas. The remaining {count - ai_count} were created with the Python fallback."
                    )
                else:
                    st.success(f"Gemini generated {ai_count} synthetic personas.")
            else:
                st.warning("Gemini is not configured. Using the existing Python persona generator.")
                st.session_state.personas = generate_multiple_personas(count)
        else:
            st.session_state.personas = generate_multiple_personas(count)
            st.info("Personas generated using the built-in Python rule-based generator.")

        # Clear mapping results from the previous generated batch.
        st.session_state.pop("behavior_mapping_results", None)

    personas = st.session_state.get("personas", [])

    if personas:
        st.caption(f"{len(personas)} personas generated")

        columns_per_row = 3

        for start in range(0, len(personas), columns_per_row):
            columns = st.columns(columns_per_row)
            row_personas = personas[start:start + columns_per_row]

            for card_index, (column, persona) in enumerate(
                zip(columns, row_personas),
                start=start,
            ):
                with column:
                    with st.container(
                        border=True,
                        key=f"persona-card-{card_index}",
                    ):
                        st.markdown(f"**{persona.get('name', 'Persona')}**")

                        if persona.get("generation_method"):
                            st.caption(f"Generated by: {persona['generation_method']} · Synthetic profile")
                        for attribute, value in persona.items():
                            if attribute not in ("name", "generation_method"):
                                label = attribute.replace("_", " ").title()
                                if isinstance(value, list):
                                    display_value = ", ".join(map(str, value))
                                else:
                                    display_value = value
                                st.write(f"**{label}:** {display_value}")

        with st.expander("📥 Download persona data"):
            st.download_button(
                "Download personas CSV",
                records_to_csv(personas),
                "personas.csv",
                "text/csv",
            )

            st.download_button(
                "Download personas JSON",
                json.dumps(personas, indent=2),
                "personas.json",
                "application/json",
            )

        st.subheader("📊 Persona Distribution")
        chart_col1, chart_col2 = st.columns(2)

        with chart_col1:
            occupation_counts = count_field(personas, "occupation")
            st.plotly_chart(
                go.Figure(data=[go.Bar(x=list(occupation_counts), y=list(occupation_counts.values()))])
                .update_layout(title="Occupations", xaxis_title="Occupation", yaxis_title="Count"),
                use_container_width=True,
            )

        with chart_col2:
            interest_counts = count_field(personas, "interest")
            st.plotly_chart(
                go.Figure(data=[go.Bar(x=list(interest_counts), y=list(interest_counts.values()))])
                .update_layout(title="Interests", xaxis_title="Interest", yaxis_title="Count"),
                use_container_width=True,
            )
    else:
        st.info(
            "Choose how many personas to generate, then click the button."
        )


# ---------------------------------------------------------------------
# BEHAVIOR MAPPING
# ---------------------------------------------------------------------

elif page == "Behavior Mapping":
    st.title("🧭 Behavior Mapping")
    st.caption(
        "Choose a persona generated earlier. Map behavior to reveal the "
        "remaining details for that same persona."
    )

    personas_data = st.session_state.get("personas", [])
    persona_options = personas_data or []

    if not persona_options:
        st.info("Generate personas first, then return here.")
    else:
        selected_index = st.selectbox(
            "Choose a persona",
            range(len(persona_options)),
            format_func=lambda index: (
                f"{persona_options[index].get('name', f'Persona {index + 1}')} — "
                f"{persona_options[index].get('occupation', 'Occupation not specified')}"
            ),
            key="behavior_persona_choice",
        )

        selected_persona = dict(persona_options[selected_index])
        basic_fields = ("name", "age", "occupation", "interest")

        st.subheader("Selected Persona")
        with st.container(border=True):
            for attribute in basic_fields:
                if attribute in selected_persona:
                    label = attribute.replace("_", " ").title()
                    st.write(f"**{label}:** {selected_persona[attribute]}")

        mapping_results = st.session_state.setdefault("behavior_mapping_results", {})

        if st.button("🧭 Map Behavior", type="primary"):
            mapping_results[selected_index] = generate_behaviour(dict(selected_persona))

        mapped_persona = mapping_results.get(selected_index)
        if mapped_persona:
            st.subheader("Behavior Mapping Results")
            st.caption("Remaining details for this selected persona")
            with st.container(border=True):
                for attribute, value in mapped_persona.items():
                    if attribute not in basic_fields:
                        label = attribute.replace("_", " ").title()
                        st.write(f"**{label}:** {value}")
        else:
            st.info("Click **Map Behavior** to reveal this persona's remaining details.")


# PSYCHOLOGY PROFILE
# ---------------------------------------------------------------------

elif page == "Psychology Profile":
    st.title("🧠 Psychology Profile")

    personas_data = st.session_state.get("personas", [])

    persona_options = personas_data or []

    if not persona_options:
        st.info("Generate personas first, then return here.")
    else:
        selected_index = st.selectbox(
            "Choose a persona",
            range(len(persona_options)),
            format_func=lambda index: (
                f"{persona_options[index].get('name', f'Persona {index + 1}')} — "
                f"{persona_options[index].get('occupation', 'Occupation not specified')}"
            ),
            key="psychology_persona_choice",
        )

        if st.button("Generate Psychology Profile", type="primary"):
            profile = generate_psychology_profile(
                dict(persona_options[selected_index])
            )
            st.session_state.persona = profile
            st.success("Psychology profile generated!")
            render_attribute_boxes(profile, key_prefix="psychology-profile")


# ---------------------------------------------------------------------
# USER MEMORY
# ---------------------------------------------------------------------

elif page == "User Memory":
    st.title("🧠 User Memory")

    if "user_memory" not in st.session_state:
        st.session_state.user_memory = UserMemory()

    personas_data = st.session_state.get("personas", [])

    persona_options = personas_data or []

    if not persona_options:
        st.info(
            "Generate personas first, then return here to save their memories."
        )
    else:
        selected_index = st.selectbox(
            "Choose a persona",
            range(len(persona_options)),
            format_func=lambda index: (
                f"{persona_options[index].get('name', f'Persona {index + 1}')} — "
                f"{persona_options[index].get('occupation', 'Occupation not specified')}"
            ),
            key="memory_persona_choice",
        )

        selected_persona = dict(persona_options[selected_index])

        st.subheader("Selected User Details")
        render_attribute_boxes(selected_persona, key_prefix="memory-selected-user")

        with st.form("user_memory_form"):
            question_choice = st.selectbox(
                "Choose a question",
                [
                    "What product category does this user prefer?",
                    "What is this user's budget?",
                    "Which product features matter most to this user?",
                    "What problem does this user want to solve?",
                    "What did this user like or dislike?",
                    "Custom question...",
                ],
            )

            if question_choice == "Custom question...":
                question = st.text_input("Enter your question")
            else:
                question = question_choice

            answer = st.text_area(
                "Answer",
                placeholder="Enter this user's answer or preference...",
            )

            submitted = st.form_submit_button("Save Memory")

        if submitted:
            if question.strip() and answer.strip():
                st.session_state.user_memory.add_memory(
                    question.strip(),
                    answer.strip(),
                    selected_persona,
                )
                st.success("Memory saved for this user.")
            else:
                st.warning("Enter both the question and answer.")

        st.subheader("Saved Memories")

        memories = st.session_state.user_memory.show_memory()

        if memories:
            for index, memory in enumerate(memories, start=1):
                memory_name = memory["persona"].get("name", "User")

                with st.expander(f"Memory {index}: {memory_name}"):
                    st.write("User details")
                    render_attribute_boxes(
                        memory["persona"],
                        key_prefix=f"saved-memory-{index}-persona",
                    )
                    st.write("Question:", memory["question"])
                    st.write("Answer:", memory["answer"])
        else:
            st.info("No memories saved yet.")


# ---------------------------------------------------------------------
# REAL USER VALIDATION
# ---------------------------------------------------------------------

elif page == "Real User Validation":
    render_real_user_validation()


# ---------------------------------------------------------------------
# RUN PRODUCT EXPERIMENT
# ---------------------------------------------------------------------

elif page == "Run Product Experiment":
    st.title("🔬 Run a Product Experiment")
    st.caption(
        "Experiments reuse synthetic users and apply any saved memories for each user."
    )

    with st.form("experiment_form"):
        experiment_name_options = [
            "Shopping App Feature Test",
            "E-commerce Checkout Usability",
            "Product Recommendation Test",
            "Discount and Pricing Preferences",
            "Mobile Shopping Experience",
            "Custom experiment name...",
        ]
        experiment_name_choice = st.selectbox(
            "Experiment name",
            experiment_name_options,
            index=0,
        )
        if experiment_name_choice == "Custom experiment name...":
            experiment_name = st.text_input("Enter a custom experiment name")
        else:
            experiment_name = experiment_name_choice

        interview_question_options = [
            "What do you expect from this shopping app?",
            "Which features would make you more likely to complete a purchase?",
            "What would make the checkout process easier for you?",
            "How important are discounts and free delivery to you?",
            "What information helps you decide whether to buy a product?",
            "What would improve your overall shopping experience?",
            "Custom interview question...",
        ]
        question_choice = st.selectbox(
            "Interview question",
            interview_question_options,
            index=0,
        )
        if question_choice == "Custom interview question...":
            question = st.text_input("Enter a custom interview question")
        else:
            question = question_choice

        count = st.slider("Number of simulated users", 1, 50, 5)
        use_gemini = st.checkbox(
            "Use Gemini AI for synthetic interview responses",
            value=False,
            help="When enabled, Gemini generates fictional persona responses. Python still calculates ratings and analytics.",
        )

        selected_features = st.multiselect(
            "Features to test",
            FEATURES,
            default=FEATURES[:3],
        )

        submitted = st.form_submit_button(
            "Run experiment",
            type="primary",
        )

    if submitted:
        if not selected_features:
            st.warning("Select at least one feature to test.")
        else:
            gemini_client = get_gemini_client() if use_gemini else None
            gemini_active = use_gemini and gemini_client is not None
            if use_gemini and not gemini_active:
                st.warning("Gemini is not configured. This experiment will use the existing rule-based interview simulator.")
            # UserMemory loads saved records from its persistent storage file.
            if "user_memory" not in st.session_state:
                st.session_state.user_memory = UserMemory()
            memory_store = st.session_state.user_memory
            saved_records = memory_store.show_memory()

            # Prefer personas with saved memories, then reuse the current
            # generated batch. De-duplicate by the full persona profile.
            persona_pool = []
            seen_personas = set()

            for saved_record in saved_records:
                saved_persona = saved_record.get("persona")
                if isinstance(saved_persona, dict):
                    persona_key = json.dumps(
                        saved_persona, sort_keys=True, ensure_ascii=False
                    )
                    if persona_key not in seen_personas:
                        seen_personas.add(persona_key)
                        persona_pool.append(dict(saved_persona))

            for existing_persona in st.session_state.get("personas", []):
                if isinstance(existing_persona, dict):
                    persona_key = json.dumps(
                        existing_persona, sort_keys=True, ensure_ascii=False
                    )
                    if persona_key not in seen_personas:
                        seen_personas.add(persona_key)
                        persona_pool.append(dict(existing_persona))

            # Create and retain additional personas only if the requested
            # experiment size is larger than the available reusable pool.
            while len(persona_pool) < count:
                new_persona = generate_persona()
                persona_key = json.dumps(
                    new_persona, sort_keys=True, ensure_ascii=False
                )
                if persona_key not in seen_personas:
                    seen_personas.add(persona_key)
                    persona_pool.append(new_persona)

            personas = persona_pool[:count]
            st.session_state.personas = persona_pool

            outputs = []
            for persona in personas:
                if hasattr(memory_store, "get_memories"):
                    saved_memories = memory_store.get_memories(persona)
                else:
                    saved_memories = [
                        item for item in saved_records
                        if item.get("persona") == persona
                    ]

                # Apply saved category/budget answers when recognizable.
                memory = {
                    "preferred_category": "",
                    "budget": "",
                    "saved_memories": saved_memories,
                }
                for saved_memory in saved_memories:
                    saved_question = str(saved_memory.get("question", "")).lower()
                    saved_answer = str(saved_memory.get("answer", "")).strip()
                    answer_lower = saved_answer.lower()

                    if "categor" in saved_question and saved_answer:
                        memory["preferred_category"] = saved_answer
                    if "budget" in saved_question or "spending limit" in saved_question:
                        memory["budget"] = saved_answer

                experiment_persona = dict(persona)
                budget_text = memory["budget"].lower()
                if budget_text:
                    if any(word in budget_text for word in ("low", "limited", "tight", "affordable")):
                        experiment_persona["budget"] = "Low"
                    elif "medium" in budget_text or "moderate" in budget_text:
                        experiment_persona["budget"] = "Medium"
                    elif any(word in budget_text for word in ("high", "premium", "no limit")):
                        experiment_persona["budget"] = "High"

                output = run_simulation(
                    experiment_persona,
                    question,
                    selected_features,
                    memory,
                    gemini_client=gemini_client,
                )
                output["saved_memories"] = saved_memories
                outputs.append(output)

            test_rows = [
                row
                for output in outputs
                for row in output["testing"]
            ]

            ai_insights = ""
            if gemini_active:
                insight_prompt = f"""You are an assistant analysing a synthetic product experiment. All data below is simulated, not real customer evidence.
Experiment: {experiment_name}
Question: {question}
Features: {json.dumps(selected_features)}
Synthetic ratings: {json.dumps(test_rows, ensure_ascii=False)}
Synthetic interview responses: {json.dumps([o['interview'] for o in outputs], ensure_ascii=False)}
Write concise sections: (1) patterns in the simulated results, (2) possible product opportunities, (3) risks or limitations, (4) 3 suggested real-user validation questions. Do not present simulated findings as facts about actual customers."""
                try:
                    ai_insights = generate_gemini_text(gemini_client, insight_prompt)
                except Exception as exc:
                    st.warning(f"Gemini insight generation failed; experiment data was still saved. Details: {exc}")

            record = {
                "name": experiment_name,
                "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "personas": personas,
                "outputs": outputs,
                "testing": test_rows,
                "features": selected_features,
                "question": question,
                "ai_enabled": bool(gemini_active),
                "ai_insights": ai_insights,
                "memory": {
                    "memory_records_used": sum(
                        len(output.get("saved_memories", [])) for output in outputs
                    )
                },
            }

            st.session_state.runs.append(record)
            st.session_state.latest = record

            st.success(
                f"Experiment completed for {count} simulated users. "
                f"Saved memories used: {record['memory']['memory_records_used']}."
            )

    record = st.session_state.get("latest")

    if record:
        if record.get("ai_insights"):
            st.subheader("✨ Gemini experiment insights")
            st.info("These insights analyse synthetic outputs only; validate them with real users.")
            st.markdown(record["ai_insights"])
        st.subheader(f"Results: {record['name']}")

        test_rows = record["testing"]
        st.dataframe(test_rows, use_container_width=True, hide_index=True)
        average_rows = average_ratings(test_rows)
        st.plotly_chart(
            plot_bar(average_rows, "feature", "rating", "Average feature rating", [0, 5]),
            use_container_width=True,
        )

        with st.expander("Individual simulated profiles and responses"):
            for output_index, output in enumerate(record["outputs"]):
                persona = output["persona"]

                st.markdown(
                    f"**{persona['name']}** · "
                    f"{persona['occupation']} · "
                    f"{persona['behaviour']}"
                )

                render_attribute_boxes(
                    persona,
                    key_prefix=f"experiment-persona-{output_index}",
                )
                st.write(
                    "Interview response:",
                    output["interview"]["answer"],
                )
                st.write("Psychology profile")
                render_attribute_boxes(
                    output["psychology"],
                    key_prefix=f"experiment-psychology-{output_index}",
                )
                st.write(
                    "Recommendations:",
                    ", ".join(output["recommendations"]),
                )
                st.write(
                    "Journey:",
                    " → ".join(output["journey"]),
                )
                remembered = output.get("saved_memories", [])
                if remembered:
                    with st.expander(f"Saved memories used ({len(remembered)})"):
                        for saved_memory in remembered:
                            st.write(
                                f"**{saved_memory.get('question', 'Memory')}** — "
                                f"{saved_memory.get('answer', '')}"
                            )

        st.download_button(
            "Download experiment results CSV",
            records_to_csv(test_rows),
            "experiment_feedback.csv",
            "text/csv",
        )

        st.download_button(
            "Download experiment JSON",
            json.dumps(record, indent=2),
            "experiment.json",
            "application/json",
        )

        # Generate the PDF only when the user requests it.
        pdf_report = create_experiment_pdf(record)
        safe_name = "".join(
            character.lower() if character.isalnum() else "_"
            for character in str(record.get("name", "experiment"))
        ).strip("_") or "experiment"
        st.download_button(
            "📄 Download PDF Experiment Report",
            data=pdf_report,
            file_name=f"{safe_name}_experiment_report.pdf",
            mime="application/pdf",
            type="primary",
            help="Download a formatted report with experiment details, synthetic personas, ratings, charts and limitations.",
        )


# ---------------------------------------------------------------------
# ANALYTICS
# ---------------------------------------------------------------------

elif page == "Analytics":
    st.title("📊 Experiment Analytics")

    if not st.session_state.runs:
        st.info("Run an experiment first to populate analytics.")
    else:
        all_rows = [
            row
            for run in st.session_state.runs
            for row in run.get("testing", [])
        ]
        feedback_rows = all_rows
        st.metric("Total simulated ratings", len(feedback_rows))

        st.subheader("Feature performance")
        average_rows = average_ratings(feedback_rows)
        if average_rows:
            st.plotly_chart(
                plot_bar(average_rows, "feature", "rating",
                         "Average rating by feature", [0, 5]),
                use_container_width=True,
            )

        st.subheader("Behaviour vs. feature preferences")
        behaviour_feature_ratings = defaultdict(list)
        for item in feedback_rows:
            behaviour = item.get("behaviour", "Unknown") or "Unknown"
            feature = item.get("feature", "Unknown") or "Unknown"
            try:
                behaviour_feature_ratings[(behaviour, feature)].append(
                    float(item.get("rating"))
                )
            except (TypeError, ValueError):
                continue

        behaviours = sorted({key[0] for key in behaviour_feature_ratings})
        features = sorted({key[1] for key in behaviour_feature_ratings})
        if behaviours and features:
            heatmap_values = []
            for behaviour in behaviours:
                values = []
                for feature in features:
                    ratings = behaviour_feature_ratings.get((behaviour, feature), [])
                    values.append(sum(ratings) / len(ratings) if ratings else None)
                heatmap_values.append(values)

            heatmap = go.Figure(data=go.Heatmap(
                z=heatmap_values,
                x=features,
                y=behaviours,
                zmin=0,
                zmax=5,
                colorscale="Blues",
                colorbar_title="Average rating",
                hovertemplate=(
                    "Behaviour: %{y}<br>Feature: %{x}"
                    "<br>Average rating: %{z:.2f}<extra></extra>"
                ),
            ))
            heatmap.update_layout(
                title="Average feature rating by behaviour",
                xaxis_title="Feature",
                yaxis_title="Behaviour",
            )
            st.plotly_chart(heatmap, use_container_width=True)
            st.caption(
                "Blank cells indicate that no rating was recorded for that "
                "behaviour-feature combination."
            )

            comparison_rows = []
            for behaviour in behaviours:
                for feature in features:
                    ratings = behaviour_feature_ratings.get((behaviour, feature), [])
                    if ratings:
                        comparison_rows.append({
                            "Behaviour": behaviour,
                            "Feature": feature,
                            "Average rating": round(sum(ratings) / len(ratings), 2),
                            "Number of ratings": len(ratings),
                        })
            st.dataframe(comparison_rows, use_container_width=True, hide_index=True)
        else:
            st.info("Behaviour-wise comparison will appear after an experiment generates feature ratings.")

        st.subheader("Rating distribution")
        box_figure = go.Figure()
        grouped_ratings = defaultdict(list)
        for item in feedback_rows:
            try:
                grouped_ratings[item.get("feature", "Unknown")].append(
                    float(item.get("rating"))
                )
            except (TypeError, ValueError):
                continue
        for feature, values in grouped_ratings.items():
            box_figure.add_trace(go.Box(y=values, name=feature, boxpoints="outliers"))
        box_figure.update_layout(
            title="Rating spread by feature",
            xaxis_title="Feature",
            yaxis_title="Rating",
            yaxis=dict(range=[0, 5]),
        )
        st.plotly_chart(box_figure, use_container_width=True)
        st.dataframe(feedback_rows, use_container_width=True, hide_index=True)

        st.subheader("Synthetic user demographics")
        experiment_personas = []
        for run in st.session_state.runs:
            run_outputs = run.get("outputs", [])
            if run_outputs:
                experiment_personas.extend(
                    output.get("persona", {})
                    for output in run_outputs
                    if isinstance(output.get("persona"), dict)
                )
            else:
                experiment_personas.extend(
                    persona for persona in run.get("personas", [])
                    if isinstance(persona, dict)
                )

        if experiment_personas:
            ages = []
            for persona in experiment_personas:
                try:
                    age = int(persona.get("age"))
                    if 0 < age < 120:
                        ages.append(age)
                except (TypeError, ValueError):
                    continue

            demographic_col1, demographic_col2 = st.columns(2)
            with demographic_col1:
                if ages:
                    st.metric("Average age", f"{sum(ages) / len(ages):.1f} years")
                    age_counts = Counter(
                        "18–24" if age <= 24 else
                        "25–34" if age <= 34 else
                        "35–44" if age <= 44 else
                        "45–54" if age <= 54 else "55+"
                        for age in ages
                    )
                    age_order = ["18–24", "25–34", "35–44", "45–54", "55+"]
                    present_groups = [group for group in age_order if group in age_counts]
                    st.plotly_chart(
                        go.Figure(data=[go.Bar(
                            x=present_groups,
                            y=[age_counts[group] for group in present_groups],
                        )]).update_layout(
                            title="Age distribution",
                            xaxis_title="Age group",
                            yaxis_title="Number of synthetic users",
                        ),
                        use_container_width=True,
                    )
                else:
                    st.info("Age information is not available in these experiment records.")

            with demographic_col2:
                budget_counts = Counter(
                    str(persona.get("budget", "Unknown") or "Unknown")
                    for persona in experiment_personas
                )
                st.plotly_chart(
                    go.Figure(data=[go.Bar(
                        x=list(budget_counts),
                        y=list(budget_counts.values()),
                    )]).update_layout(
                        title="Budget distribution",
                        xaxis_title="Budget level",
                        yaxis_title="Number of synthetic users",
                    ),
                    use_container_width=True,
                )

            st.caption(
                f"Demographic sample: {len(experiment_personas)} persona records "
                "(a persona used in multiple experiments is counted once per run)."
            )
        else:
            st.info("No persona demographic details were found in the experiment history.")

        st.download_button(
            "Download all feedback CSV",
            records_to_csv(feedback_rows),
            "all_experiment_feedback.csv",
            "text/csv",
        )

        history = [
            {"Experiment": run["name"], "Time": run["time"],
             "Users": len(run["personas"])}
            for run in st.session_state.runs
        ]
        st.subheader("Experiment history")
        st.dataframe(history, use_container_width=True, hide_index=True)

        if st.button("Clear session experiment history"):
            st.session_state.runs = []
            st.session_state.pop("latest", None)
            st.rerun()


elif page == "About":
    st.title("ℹ️ About this project")

    st.markdown(
        """
        ### Purpose

        A prototype for generating synthetic user personas and simulating
        product research.

        ### Existing notebook modules incorporated

        - Persona generation (occupation, age, gender, interest and budget)
        - Behaviour and psychology traits
        - Interview response simulation
        - Feature rating simulation
        - User memory / preferred category
        - Personalized recommendations
        - Simulated customer journey
        - Multi-persona generation
        - Experiment aggregation and charts

        ### Important limitation

        This prototype uses rule-based Python logic and random synthetic
        profiles/ratings. It does not connect to an LLM API yet,
        despite the notebook's introductory LLM section. Outputs should
        be treated as demonstrations, not real user insights.
        """
    )