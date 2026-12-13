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
        "budget": random.choice(LEVELS),
        "behaviour": random.choice(BEHAVIOURS),
        "risk_taking": random.choice(LEVELS),
        "price_sensitivity": random.choice(LEVELS),
        "brand_loyalty": random.choice(LEVELS),
        "technology_adoption": random.choice(LEVELS),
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


def extract_json_object(text):
    """Parse a JSON object from a Gemini response, including fenced output."""
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Gemini did not return a JSON object.")
    result = json.loads(cleaned[start:end + 1])
    if not isinstance(result, dict):
        raise ValueError("Gemini response was not a JSON object.")
    return result


def extract_json_array(text):
    """Parse a JSON array from Gemini output, including fenced JSON."""
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start < 0 or end <= start:
        raise ValueError("Gemini did not return a JSON array.")
    result = json.loads(cleaned[start:end + 1])
    if not isinstance(result, list):
        raise ValueError("Gemini response was not a JSON array.")
    return result


def generate_ai_memory_records(client, persona, interaction_notes):
    """Extract explicit, reusable preference memories from synthetic interaction notes."""
    prompt = f"""You maintain memory for a fictional synthetic product-research persona.
Extract only preferences, needs, goals, constraints, likes/dislikes, and decisions explicitly stated in the notes.
Do not invent facts, infer sensitive traits, or treat hypothetical statements as confirmed preferences.
Persona: {json.dumps(persona, ensure_ascii=False)}
Interaction notes: {interaction_notes}
Return ONLY a JSON array with 1-8 objects. Each object must contain:
question (a short neutral memory label phrased as a question), answer (a concise first-person or neutral statement preserving the user's meaning), category (one of preference, goal, pain_point, budget, feature, constraint, feedback, other).
If no reliable memory can be extracted, return []."""
    records = extract_json_array(generate_gemini_text(client, prompt))
    cleaned_records = []
    allowed_categories = {"preference", "goal", "pain_point", "budget", "feature", "constraint", "feedback", "other"}
    for item in records[:8]:
        if not isinstance(item, dict):
            continue
        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()
        category = str(item.get("category", "other")).strip().lower()
        if question and answer:
            cleaned_records.append({
                "question": question,
                "answer": answer,
                "category": category if category in allowed_categories else "other",
            })
    return cleaned_records


def generate_ai_memory_summary(client, persona, memories):
    """Summarise one persona's saved memory without adding unsupported facts."""
    prompt = f"""Summarise the saved memory of this fictional synthetic product-research persona.
Use only the supplied records. Distinguish repeated/consistent preferences from one-off comments, identify any apparent changes or contradictions, and list what remains unknown. Do not invent facts or present this as real customer evidence.
Persona: {json.dumps(persona, ensure_ascii=False)}
Saved memory records: {json.dumps(memories, ensure_ascii=False)}
Write concise sections: Current preferences; Goals and needs; Pain points and constraints; Changes or contradictions; Unknowns; How future product experiments should account for this memory."""
    return generate_gemini_text(client, prompt)


def generate_ai_behavior_mapping(client, persona):
    """Create an explainable behaviour map grounded in one synthetic persona."""
    prompt = f"""You are analysing a fictional synthetic user persona for early-stage product research.
Use only the supplied persona details and clearly label conclusions as simulated hypotheses.
Persona JSON: {json.dumps(persona, ensure_ascii=False)}
Return ONLY one valid JSON object with these keys:
primary_behavior (short label), behavior_drivers (array of 3-5 strings),
decision_process (2-3 sentences), engagement_style (2-3 sentences),
likely_actions (array of 3-5 strings), friction_points (array of 2-4 strings),
recommended_product_approach (array of 3-5 practical suggestions),
behavior_summary (2-3 sentences).
Do not describe this fictional persona as a real person or claim observed behaviour."""
    result = extract_json_object(generate_gemini_text(client, prompt))
    result["generation_method"] = "Gemini AI"
    result["simulation_notice"] = "AI-generated behavioural hypotheses for a fictional synthetic persona; validate with real users."
    return result


def generate_ai_psychology_profile(client, persona):
    """Create a cautious, non-clinical decision-making profile for a synthetic persona."""
    prompt = f"""Create a non-clinical consumer decision-making profile for this fictional synthetic user.
This is product-research simulation, NOT a mental-health or personality diagnosis.
Persona JSON: {json.dumps(persona, ensure_ascii=False)}
Return ONLY one valid JSON object with these keys:
risk_taking (Low/Medium/High), price_sensitivity (Low/Medium/High),
brand_loyalty (Low/Medium/High), technology_adoption (Low/Medium/High),
decision_style (short label), primary_motivations (array of 3-4 strings),
trust_factors (array of 3-4 strings), purchase_barriers (array of 2-4 strings),
response_to_promotions (2-3 sentences), product_adoption_likelihood (Low/Medium/High),
psychology_summary (2-3 sentences).
Base conclusions on the supplied persona. Do not infer clinical traits, diagnose, or claim these are real research findings."""
    result = extract_json_object(generate_gemini_text(client, prompt))
    allowed = {"Low", "Medium", "High"}
    for field in ("risk_taking", "price_sensitivity", "brand_loyalty", "technology_adoption", "product_adoption_likelihood"):
        if result.get(field) not in allowed:
            result[field] = persona.get(field, "Medium")
    result["generation_method"] = "Gemini AI"
    result["profile_scope"] = "Non-clinical simulated product-decision profile; not a psychological diagnosis."
    return result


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


def simulate_interview(persona, question, gemini_client=None, saved_memories=None):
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
Saved memories from this same synthetic persona's earlier interactions: {json.dumps(saved_memories or [], ensure_ascii=False)}
Interviewer question: {question}
Use relevant saved memories to keep the response consistent over time. If a saved memory is relevant, reflect it naturally. Do not treat an old preference as permanent if the supplied notes show it changed. Do not invent experiences or facts beyond the persona and saved memories. Write a natural first-person answer in 2-4 sentences. Return only the answer."""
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
    interview = simulate_interview(
        persona, question, gemini_client, memory.get("saved_memories", [])
    )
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
# INTEGRATED RESEARCH MODULES (Python-first; no Gemini calls required)
# ---------------------------------------------------------------------

def generate_text_feedback(persona, feature):
    """Generate clearly labelled fictional feedback using persona traits."""
    behaviour = persona.get("behaviour", "Convenience Focused")
    feature_text = str(feature).lower()
    templates = {
        "Price Conscious": [
            f"I would consider {feature} if the total cost is affordable and all charges are clear.",
            f"{feature} is useful, but I would compare prices and look for discounts first.",
        ],
        "Quality Focused": [
            f"I would value {feature} if it is reliable, secure and consistently well maintained.",
            f"The quality and dependability of {feature} matter more to me than flashy extras.",
        ],
        "Technology Focused": [
            f"I am interested in {feature} when it works smoothly and offers useful modern capabilities.",
            f"I would explore {feature}, especially if the technology is responsive and well integrated.",
        ],
        "Convenience Focused": [
            f"{feature} would help if it saves time and is simple to use.",
            f"I prefer {feature} when it reduces steps and makes the overall experience easier.",
        ],
    }
    return random.choice(templates.get(behaviour, templates["Convenience Focused"]))


def analyze_sentiment(text):
    """Small transparent lexicon sentiment classifier; returns label and score."""
    positive = {"great", "love", "excellent", "satisfied", "saved", "relevant", "good", "easy", "useful", "reliable", "smooth", "helpful", "affordable", "convenient"}
    negative = {"expensive", "poor", "slow", "bad", "difficult", "confusing", "frustrating", "hate", "problem", "issue", "hidden", "costly", "unreliable"}
    import re
    words = re.findall(r"[a-z]+", str(text).lower())
    pos = sum(word in positive for word in words)
    neg = sum(word in negative for word in words)
    label = "Positive" if pos > neg else "Negative" if neg > pos else "Neutral"
    return {"sentiment": label, "positive_terms": pos, "negative_terms": neg, "score": pos-neg}


def generate_recommendation(persona, psychology=None, memories=None):
    """Return product/category suggestions based on interest, budget and memory."""
    psychology = psychology or {}
    memories = memories or []
    choices = {
        "Technology": ["Smartphone", "Laptop", "Smart Watch"],
        "Shopping": ["Clothing", "Fashion Accessories", "Footwear"],
        "Education": ["Online Courses", "E-books", "Learning Applications"],
        "Finance": ["Budget Planner", "Personal Finance Tools", "Financial Courses"],
        "Healthcare": ["Fitness Tracker", "Health Monitoring App", "Wellness Products"],
    }
    recommendations = list(choices.get(persona.get("interest"), ["Product discovery tools", "Personalised services"]))
    budget = persona.get("budget", "Medium")
    if budget == "Low":
        recommendations = recommendations[:2]
    sensitivity = str(psychology.get("price_sensitivity", persona.get("price_sensitivity", "Medium"))).lower()
    if sensitivity == "high":
        recommendations = [f"Affordable {item}" for item in recommendations]
    memory_text = " ".join(
        f"{item.get('question', '')} {item.get('answer', '')}"
        for item in memories if isinstance(item, dict)
    ).lower()
    preferred = None
    for category in ["electronics", "clothing", "education", "healthcare", "finance", "technology", "shopping"]:
        if category in memory_text:
            preferred = category.title()
            break
    if preferred:
        recommendations.insert(0, f"{preferred} Products (based on saved memory)")
    return list(dict.fromkeys(recommendations))


def run_research_orchestrator(persona, features, memories=None):
    """Coordinate persona, behaviour, feedback, sentiment and recommendations."""
    persona = dict(persona)
    persona = generate_behaviour(persona)
    psychology = {
        "risk_taking": persona.get("risk_taking", "Medium"),
        "price_sensitivity": persona.get("price_sensitivity", "Medium"),
        "brand_loyalty": persona.get("brand_loyalty", "Medium"),
        "technology_adoption": persona.get("technology_adoption", "Medium"),
    }
    feedback = []
    for feature in features:
        comment = generate_text_feedback(persona, feature)
        feedback.append({"feature": feature, "feedback": comment, **analyze_sentiment(comment)})
    return {
        "persona": persona,
        "psychology": psychology,
        "feedback": feedback,
        "recommendations": generate_recommendation(persona, psychology, memories),
    }


def get_persona_choices():
    """Return current personas, creating one temporary synthetic persona if needed."""
    personas = st.session_state.get("personas", []) or []
    return personas if personas else [generate_persona()]


# ---------------------------------------------------------------------
# SESSION STATE
# ---------------------------------------------------------------------

if "runs" not in st.session_state:
    st.session_state.runs = []

if "persona" not in st.session_state:
    st.session_state.persona = None

if "personas" not in st.session_state:
    st.session_state.personas = []

if "orchestrator_results" not in st.session_state:
    st.session_state.orchestrator_results = []
if "text_feedback_results" not in st.session_state:
    st.session_state.text_feedback_results = []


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
        "Multi-Agent Research Workflow",
        "Text Feedback & Sentiment",
        "Personalised Recommendations",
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
        st.session_state.pop("psychology_profile_results", None)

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

        use_gemini_behavior = st.checkbox(
            "Use Gemini AI for detailed behaviour analysis",
            value=True,
            key="use_gemini_behavior",
            help="Generates behaviour drivers, likely actions, friction points and product suggestions from this synthetic persona.",
        )
        if st.button("🧭 Map Behavior", type="primary"):
            behavior_client = get_gemini_client() if use_gemini_behavior else None
            if behavior_client is not None:
                try:
                    with st.spinner("Gemini is analysing this synthetic persona's behaviour..."):
                        mapping_results[selected_index] = generate_ai_behavior_mapping(
                            behavior_client, selected_persona
                        )
                    st.success("AI behaviour map generated.")
                except Exception as error:
                    st.warning(f"Gemini behaviour analysis was unavailable; using the built-in mapping. Details: {error}")
                    mapping_results[selected_index] = generate_behaviour(dict(selected_persona))
                    mapping_results[selected_index]["generation_method"] = "Rule-based fallback"
            else:
                mapping_results[selected_index] = generate_behaviour(dict(selected_persona))
                mapping_results[selected_index]["generation_method"] = "Rule-based mapping"
                if use_gemini_behavior:
                    st.info("Gemini is not configured. Showing the built-in behaviour mapping.")

        mapped_persona = mapping_results.get(selected_index)
        if mapped_persona:
            st.subheader("Behavior Mapping Results")
            st.caption(f"Generated by: {mapped_persona.get('generation_method', 'Built-in mapping')} · Synthetic analysis")
            st.warning("These are simulated behavioural hypotheses, not observed customer actions.")
            render_attribute_boxes(
                {key: value for key, value in mapped_persona.items() if key not in basic_fields},
                key_prefix=f"behavior-map-{selected_index}",
            )
        else:
            st.info("Click **Map Behavior** to generate this persona's behaviour analysis.")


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

        use_gemini_psychology = st.checkbox(
            "Use Gemini AI for a richer psychology profile",
            value=True,
            key="use_gemini_psychology",
            help="Creates a non-clinical product decision-making profile using the persona's stated preferences, goals and pain points.",
        )
        psychology_results = st.session_state.setdefault("psychology_profile_results", {})

        if st.button("Generate Psychology Profile", type="primary"):
            psychology_client = get_gemini_client() if use_gemini_psychology else None
            if psychology_client is not None:
                try:
                    with st.spinner("Gemini is building this synthetic decision-making profile..."):
                        profile = generate_ai_psychology_profile(
                            psychology_client, dict(persona_options[selected_index])
                        )
                    psychology_results[selected_index] = profile
                    st.success("AI psychology profile generated.")
                except Exception as error:
                    st.warning(f"Gemini profile generation was unavailable; using the built-in profile. Details: {error}")
                    psychology_results[selected_index] = generate_psychology_profile(
                        dict(persona_options[selected_index])
                    )
                    psychology_results[selected_index]["generation_method"] = "Rule-based fallback"
            else:
                psychology_results[selected_index] = generate_psychology_profile(
                    dict(persona_options[selected_index])
                )
                psychology_results[selected_index]["generation_method"] = "Built-in profile"
                if use_gemini_psychology:
                    st.info("Gemini is not configured. Showing the built-in psychology profile.")

        profile = psychology_results.get(selected_index)
        if profile:
            st.caption(f"Generated by: {profile.get('generation_method', 'Built-in profile')} · Synthetic analysis")
            st.warning("This is a non-clinical simulated product-decision profile, not a psychological diagnosis or real-user finding.")
            render_attribute_boxes(profile, key_prefix=f"psychology-profile-{selected_index}")


# ---------------------------------------------------------------------
# USER MEMORY
# ---------------------------------------------------------------------

elif page == "User Memory":
    st.title("🧠 User Memory")
    st.caption("Save preferences across interactions and let Gemini organise them into a reusable memory for each fictional synthetic persona.")

    if "user_memory" not in st.session_state:
        st.session_state.user_memory = UserMemory()

    personas_data = st.session_state.get("personas", [])
    persona_options = personas_data or []

    if not persona_options:
        st.info("Generate personas first, then return here to save their memories.")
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
        persona_memory_key = json.dumps(selected_persona, sort_keys=True, ensure_ascii=False)

        st.subheader("Selected User Details")
        render_attribute_boxes(selected_persona, key_prefix="memory-selected-user")

        memory_store = st.session_state.user_memory
        if hasattr(memory_store, "get_memories"):
            selected_memories = memory_store.get_memories(selected_persona)
        else:
            selected_memories = [
                item for item in memory_store.show_memory()
                if item.get("persona") == selected_persona
            ]

        st.subheader("Add a memory")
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
            answer = st.text_area("Answer", placeholder="Enter this user's answer or preference...")
            submitted = st.form_submit_button("Save Memory")

        if submitted:
            if question.strip() and answer.strip():
                memory_store.add_memory(question.strip(), answer.strip(), selected_persona)
                st.success("Memory saved for this user.")
                st.rerun()
            else:
                st.warning("Enter both the question and answer.")

        st.subheader("✨ AI memory extraction")
        st.write("Paste notes from an earlier interview or product interaction. Gemini will extract only clearly stated preferences, goals, needs and feedback, then save them to this persona's memory.")
        interaction_notes = st.text_area(
            "Interaction notes or transcript",
            key=f"memory-notes-{selected_index}",
            height=150,
            placeholder="Example: I mostly use the app on my phone. I prefer affordable plans, need simple checkout, and dislike hidden delivery charges.",
        )
        if st.button("Extract and save memories with Gemini", type="primary", key="extract-ai-memories"):
            if not interaction_notes.strip():
                st.warning("Add interaction notes before extracting memories.")
            else:
                gemini_client = get_gemini_client()
                if gemini_client is None:
                    st.warning("Gemini is not configured. Add your API key in the existing secrets file, or continue using manual memory entry.")
                else:
                    try:
                        with st.spinner("Gemini is extracting reusable memories..."):
                            extracted = generate_ai_memory_records(gemini_client, selected_persona, interaction_notes.strip())
                        if extracted:
                            for item in extracted:
                                memory_store.add_memory(item["question"], item["answer"], selected_persona)
                            st.success(f"Saved {len(extracted)} memory record(s) for {selected_persona.get('name', 'this persona')}.")
                            st.rerun()
                        else:
                            st.info("Gemini did not find any clear, reusable preferences or facts in these notes.")
                    except Exception as error:
                        st.error(f"Memory extraction failed. Your existing memories were not changed. Details: {error}")

        st.subheader("Saved Memories")
        if selected_memories:
            for index, memory in enumerate(selected_memories, start=1):
                with st.expander(f"Memory {index}: {memory.get('question', 'Saved detail')}"):
                    st.write("Question:", memory.get("question", ""))
                    st.write("Answer:", memory.get("answer", ""))
                    if memory.get("category"):
                        st.caption(f"Category: {memory['category']}")
        else:
            st.info("No memories saved for this persona yet.")

        st.subheader("🧠 AI memory summary")
        if st.button("Summarise this persona's memory with Gemini", key="summarise-ai-memory"):
            if not selected_memories:
                st.info("Save at least one memory before generating a summary.")
            else:
                gemini_client = get_gemini_client()
                if gemini_client is None:
                    st.warning("Gemini is not configured. Manual memory storage will continue to work.")
                else:
                    try:
                        with st.spinner("Gemini is reviewing this persona's saved memories..."):
                            summary = generate_ai_memory_summary(gemini_client, selected_persona, selected_memories)
                        st.session_state[f"ai-memory-summary-{selected_index}"] = summary
                    except Exception as error:
                        st.error(f"Could not generate the memory summary. Details: {error}")

        saved_summary = st.session_state.get(f"ai-memory-summary-{selected_index}")
        if saved_summary:
            st.info("AI summary based only on this persona's saved synthetic memories. It is not real customer evidence.")
            st.markdown(saved_summary)


# ---------------------------------------------------------------------
# REAL USER VALIDATION
# ---------------------------------------------------------------------


elif page == "Multi-Agent Research Workflow":
    st.title("🧩 Multi-Agent Research Workflow")
    st.caption("Run the original orchestrator concept as one coordinated Python workflow. These outputs are synthetic simulations and do not require Gemini API calls.")
    personas = get_persona_choices()
    selected_index = st.selectbox("Select a synthetic persona", range(len(personas)), format_func=lambda i: f"{personas[i].get('name', f'Persona {i+1}')} — {personas[i].get('occupation', 'Unknown')}", key="orchestrator_persona")
    selected_persona = dict(personas[selected_index])
    features = st.multiselect("Features to evaluate", FEATURES, default=FEATURES[:3], key="orchestrator_features")
    if st.button("▶ Run complete research workflow", type="primary", key="run_orchestrator"):
        if not features:
            st.warning("Select at least one feature.")
        else:
            if "user_memory" not in st.session_state:
                st.session_state.user_memory = UserMemory()
            memory_store = st.session_state.user_memory
            memories = memory_store.get_memories(selected_persona) if hasattr(memory_store, "get_memories") else []
            result = run_research_orchestrator(selected_persona, features, memories)
            result["created_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            st.session_state.orchestrator_results.append(result)
            st.session_state.latest_orchestrator_result = result
            st.success("Research workflow completed using Python modules. No Gemini requests were made.")
    result = st.session_state.get("latest_orchestrator_result")
    if result:
        st.divider()
        st.subheader("1. Persona and behaviour agent")
        render_attribute_boxes(result["persona"], key_prefix="orch-persona")
        st.subheader("2. Psychology agent")
        render_attribute_boxes(result["psychology"], key_prefix="orch-psych")
        st.subheader("3. Text feedback and sentiment agent")
        st.dataframe(result["feedback"], use_container_width=True, hide_index=True)
        st.subheader("4. Personalised recommendation agent")
        for item in result["recommendations"]:
            st.write("•", item)
        st.caption("All results are generated from simulated personas and transparent Python rules.")
        st.download_button("Download workflow result (JSON)", json.dumps(result, indent=2), "synthetic_research_workflow.json", "application/json", key="download_orchestrator_json")

elif page == "Text Feedback & Sentiment":
    st.title("💬 Text Feedback & Sentiment Analysis")
    st.caption("Generate fictional persona-based feedback or analyse text entered by a researcher.")
    personas = get_persona_choices()
    selected_index = st.selectbox("Select persona", range(len(personas)), format_func=lambda i: f"{personas[i].get('name', f'Persona {i+1}')} — {personas[i].get('behaviour', 'Unknown')}", key="feedback_persona")
    feature = st.selectbox("Product feature", FEATURES, key="feedback_feature")
    if st.button("Generate synthetic feedback", type="primary"):
        comment = generate_text_feedback(personas[selected_index], feature)
        analysis = analyze_sentiment(comment)
        item = {"persona": personas[selected_index].get("name", "Synthetic persona"), "feature": feature, "feedback": comment, **analysis}
        st.session_state.text_feedback_results.append(item)
        st.session_state.latest_text_feedback = item
    latest_feedback = st.session_state.get("latest_text_feedback")
    if latest_feedback:
        st.info("Fictional synthetic feedback — not a real customer quotation.")
        st.write(latest_feedback["feedback"])
        st.metric("Detected sentiment", latest_feedback["sentiment"], f"Score {latest_feedback['score']}")
    st.divider()
    st.subheader("Analyse manually supplied feedback")
    manual_text = st.text_area("Paste feedback text", placeholder="Example: Checkout was easy, but delivery charges were expensive.")
    if st.button("Analyse entered text"):
        if manual_text.strip():
            analysis = analyze_sentiment(manual_text)
            st.metric("Sentiment", analysis["sentiment"], f"Score {analysis['score']}")
            st.write(f"Positive terms: {analysis['positive_terms']} · Negative terms: {analysis['negative_terms']}")
        else:
            st.warning("Enter some feedback text first.")
    if st.session_state.text_feedback_results:
        st.subheader("Generated feedback history")
        st.dataframe(st.session_state.text_feedback_results, use_container_width=True, hide_index=True)
        st.download_button("Download feedback CSV", records_to_csv(st.session_state.text_feedback_results), "synthetic_text_feedback.csv", "text/csv")

elif page == "Personalised Recommendations":
    st.title("🎯 Personalised Recommendation Engine")
    st.caption("Generate product/category suggestions using persona interest, budget, psychology traits and saved memory.")
    personas = get_persona_choices()
    selected_index = st.selectbox("Select persona", range(len(personas)), format_func=lambda i: f"{personas[i].get('name', f'Persona {i+1}')} — {personas[i].get('interest', 'Unknown')}", key="recommendation_persona")
    persona = dict(personas[selected_index])
    if "user_memory" not in st.session_state:
        st.session_state.user_memory = UserMemory()
    memory_store = st.session_state.user_memory
    memories = memory_store.get_memories(persona) if hasattr(memory_store, "get_memories") else [m for m in memory_store.show_memory() if m.get("persona") == persona]
    psychology = {"price_sensitivity": persona.get("price_sensitivity", "Medium"), "technology_adoption": persona.get("technology_adoption", "Medium"), "brand_loyalty": persona.get("brand_loyalty", "Medium")}
    render_attribute_boxes({"Interest": persona.get("interest"), "Budget": persona.get("budget"), "Price sensitivity": psychology["price_sensitivity"], "Saved memory records": len(memories)}, key_prefix="recommendation-inputs")
    if st.button("Generate personalised recommendations", type="primary"):
        st.session_state.latest_recommendations = generate_recommendation(persona, psychology, memories)
    recommendations = st.session_state.get("latest_recommendations", [])
    if recommendations:
        for number, recommendation in enumerate(recommendations, start=1):
            st.write(f"**{number}.** {recommendation}")
        st.caption("Recommendations are rule-based suggestions for synthetic research, not verified product matches.")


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
        # -------------------------------------------------------------
        # EXPERIMENT COMPARISON
        # -------------------------------------------------------------
        st.subheader("🔎 Compare experiments")
        st.caption(
            "Compare feature ratings and simulated-user patterns across "
            "experiments saved in this Streamlit session."
        )

        comparison_runs = st.session_state.runs
        comparison_labels = [
            f"{index + 1}. {run.get('name', 'Untitled')} — {run.get('time', 'No date')}"
            for index, run in enumerate(comparison_runs)
        ]
        default_comparison = comparison_labels[-2:] if len(comparison_labels) >= 2 else comparison_labels
        selected_labels = st.multiselect(
            "Select experiments to compare",
            options=comparison_labels,
            default=default_comparison,
            help="Select at least two experiments to see changes between runs.",
            key="experiment_comparison_selection",
        )

        selected_indices = [
            comparison_labels.index(label)
            for label in selected_labels
            if label in comparison_labels
        ]
        selected_runs = [comparison_runs[index] for index in selected_indices]
        selection_signature = tuple(selected_labels)
        if st.session_state.get("experiment_comparison_signature") != selection_signature:
            st.session_state.pop("experiment_comparison_ai_insights", None)
            st.session_state["experiment_comparison_signature"] = selection_signature

        if len(selected_runs) >= 2:
            summary_rows = []
            feature_sets = []
            for run in selected_runs:
                averages = average_ratings(run.get("testing", []))
                feature_sets.append({item["feature"]: item["rating"] for item in averages})
                numeric_ratings = []
                for row in run.get("testing", []):
                    try:
                        numeric_ratings.append(float(row.get("rating")))
                    except (TypeError, ValueError):
                        continue
                summary_rows.append({
                    "Experiment": run.get("name", "Untitled"),
                    "Date": run.get("time", "Unknown"),
                    "Simulated users": len(run.get("personas", [])),
                    "Features tested": len(run.get("features", [])),
                    "Ratings": len(numeric_ratings),
                    "Overall average (/5)": round(
                        sum(numeric_ratings) / len(numeric_ratings), 2
                    ) if numeric_ratings else None,
                })

            st.dataframe(summary_rows, use_container_width=True, hide_index=True)

            compared_features = sorted({
                feature
                for feature_map in feature_sets
                for feature in feature_map
            })
            if compared_features:
                comparison_chart = go.Figure()
                for run, feature_map in zip(selected_runs, feature_sets):
                    comparison_chart.add_trace(go.Bar(
                        name=f"{run.get('name', 'Experiment')} ({run.get('time', '')})",
                        x=compared_features,
                        y=[feature_map.get(feature) for feature in compared_features],
                    ))
                comparison_chart.update_layout(
                    title="Feature rating comparison across experiments",
                    xaxis_title="Feature",
                    yaxis_title="Average rating (out of 5)",
                    yaxis=dict(range=[0, 5]),
                    barmode="group",
                    legend_title="Experiment",
                )
                st.plotly_chart(comparison_chart, use_container_width=True)

                delta_rows = []
                for feature in compared_features:
                    available = [
                        (index, values[feature])
                        for index, values in enumerate(feature_sets)
                        if feature in values
                    ]
                    if len(available) >= 2:
                        first_index, first_rating = available[0]
                        last_index, last_rating = available[-1]
                        delta_rows.append({
                            "Feature": feature,
                            "First selected rating": round(first_rating, 2),
                            "Latest available rating": round(last_rating, 2),
                            "Change": round(last_rating - first_rating, 2),
                            "Compared runs": (
                                f"{selected_runs[first_index].get('name', 'Experiment')} → "
                                f"{selected_runs[last_index].get('name', 'Experiment')}"
                            ),
                        })
                if delta_rows:
                    st.markdown("**Feature rating changes**")
                    st.dataframe(delta_rows, use_container_width=True, hide_index=True)
                    st.download_button(
                        "Download comparison CSV",
                        records_to_csv(delta_rows),
                        "experiment_comparison.csv",
                        "text/csv",
                        key="download_experiment_comparison",
                    )

            st.markdown("**Simulated persona profile comparison**")
            persona_comparison_rows = []
            for run in selected_runs:
                personas_in_run = run.get("personas", [])
                budgets = Counter(
                    str(persona.get("budget", "Unknown") or "Unknown")
                    for persona in personas_in_run if isinstance(persona, dict)
                )
                behaviours = Counter(
                    str(persona.get("behaviour", "Unknown") or "Unknown")
                    for persona in personas_in_run if isinstance(persona, dict)
                )
                persona_comparison_rows.append({
                    "Experiment": run.get("name", "Untitled"),
                    "Budget distribution": dict(budgets),
                    "Behaviour distribution": dict(behaviours),
                    "Gemini enabled": bool(run.get("ai_enabled", False)),
                    "Saved memory records used": run.get("memory", {}).get("memory_records_used", 0),
                })
            st.dataframe(
                persona_comparison_rows,
                use_container_width=True,
                hide_index=True,
            )

            st.markdown("**AI comparison insights**")
            if st.button(
                "✨ Analyse selected experiments with Gemini",
                key="analyse_experiment_comparison",
                type="primary",
            ):
                comparison_client = get_gemini_client()
                if comparison_client is None:
                    st.warning(
                        "Gemini is not configured. Add your API key to the existing "
                        "Streamlit secrets to enable AI comparison."
                    )
                else:
                    comparison_payload = []
                    for run in selected_runs:
                        comparison_payload.append({
                            "name": run.get("name"),
                            "time": run.get("time"),
                            "question": run.get("question"),
                            "features": run.get("features", []),
                            "average_feature_ratings": average_ratings(run.get("testing", [])),
                            "persona_count": len(run.get("personas", [])),
                            "memory_records_used": run.get("memory", {}).get("memory_records_used", 0),
                            "synthetic_interview_responses": [
                                output.get("interview", {}).get("answer", "")
                                for output in run.get("outputs", [])
                            ],
                        })
                    comparison_prompt = (
                        "Compare these product experiments. Every persona, rating and "
                        "interview response is synthetic and must not be described as "
                        "real customer evidence. Identify: (1) changes and consistent "
                        "patterns in feature ratings, (2) possible explanations and "
                        "product opportunities, (3) differences in simulated persona "
                        "or memory patterns, (4) limitations and alternative explanations, "
                        "and (5) three specific questions to validate with real users. "
                        "Do not claim that changes were caused by a product change unless "
                        "the supplied data establishes that.\n\n"
                        + json.dumps(comparison_payload, ensure_ascii=False, indent=2)
                    )
                    try:
                        st.session_state["experiment_comparison_ai_insights"] = (
                            generate_gemini_text(comparison_client, comparison_prompt)
                        )
                    except Exception as exc:
                        st.error(
                            "Gemini could not analyse the selected experiments. "
                            f"Details: {exc}"
                        )

            saved_comparison_insights = st.session_state.get(
                "experiment_comparison_ai_insights", ""
            )
            if saved_comparison_insights:
                st.info(
                    "AI interpretation of synthetic experiment data only. "
                    "Validate all hypotheses with real users."
                )
                st.markdown(saved_comparison_insights)
        else:
            st.info(
                "Select at least two experiments to compare. Run another experiment "
                "if only one is currently available in this session."
            )

        st.divider()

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
        - Multi-agent research orchestration
        - Text feedback generation and sentiment analysis
        - Persona-sensitive user journey simulation
        - Personalised recommendations using saved memory
        - Gemini-powered synthetic interviews, persona generation, memory and insights
        - Experiment comparison, analytics and PDF/CSV/JSON exports

        ### Important limitation

        Personas, feedback, journeys, ratings and recommendations are synthetic
        simulations. Python-based modules continue to work without Gemini API calls.
        Gemini is used only where explicitly enabled. Outputs are exploratory
        hypotheses, not evidence from real customers.
        """
    )