import csv
import io
import sqlite3
from pathlib import Path

import streamlit as st

DATABASE_PATH = Path(__file__).resolve().parent.parent / "Synthetic_users.db"
FEATURE_COLUMNS = {
    "Free Delivery": "free_delivery_rating",
    "Cash On Delivery": "cash_on_delivery_rating",
    "AI Recommendation": "ai_recommendation_rating",
}


def records_to_csv(records):
    if not records:
        return ""
    fieldnames = list(dict.fromkeys(key for row in records for key in row))
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue()


def initialize_real_user_table():
    """Create the table and add expanded fields without deleting old responses."""
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS real_user_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                age_range TEXT NOT NULL,
                occupation TEXT NOT NULL,
                budget TEXT NOT NULL,
                free_delivery_rating INTEGER NOT NULL,
                cash_on_delivery_rating INTEGER NOT NULL,
                ai_recommendation_rating INTEGER NOT NULL,
                comments TEXT,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        existing = {row[1] for row in connection.execute(
            "PRAGMA table_info(real_user_feedback)"
        ).fetchall()}
        for column in ("shopping_frequency", "most_useful_feature", "rating_reason"):
            if column not in existing:
                connection.execute(
                    f"ALTER TABLE real_user_feedback ADD COLUMN {column} TEXT"
                )


def load_real_user_feedback():
    query = """
        SELECT id, age_range AS 'Age range', occupation AS Occupation,
            shopping_frequency AS 'Shopping frequency', budget AS Budget,
            free_delivery_rating AS 'Free Delivery',
            cash_on_delivery_rating AS 'Cash On Delivery',
            ai_recommendation_rating AS 'AI Recommendation',
            most_useful_feature AS 'Most useful feature',
            rating_reason AS 'Reason for ratings', comments AS Comments,
            submitted_at AS 'Submitted at'
        FROM real_user_feedback ORDER BY id DESC
    """
    with sqlite3.connect(DATABASE_PATH) as connection:
        cursor = connection.execute(query)
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def render_survey_form():
    with st.form("real_user_validation_form", clear_on_submit=True):
        st.subheader("Add a real-user survey")
        st.caption("One submission represents one real user. Submit again to add another.")
        st.markdown("#### 1. User profile")
        left, right = st.columns(2)
        with left:
            age = st.selectbox("Age range", [
                "Select age range", "Under 18", "18–24", "25–34", "35–44", "45+", "Prefer not to say"
            ])
            occupation = st.selectbox("Occupation", [
                "Select occupation", "Student", "Software Engineer", "Teacher",
                "Business Owner", "Other", "Prefer not to say"
            ])
        with right:
            frequency = st.selectbox("How often do you shop online?", [
                "Select frequency", "Daily", "Weekly", "Monthly", "Rarely", "Never"
            ])
            budget = st.selectbox("Typical shopping budget", [
                "Select budget", "Low", "Medium", "High", "Prefer not to say"
            ])

        st.markdown("#### 2. Rate the features")
        st.caption("1 = Not important · 3 = Neutral · 5 = Very important")
        rating_cols = st.columns(3)
        with rating_cols[0]:
            free_rating = st.slider("Free Delivery", 1, 5, 3)
        with rating_cols[1]:
            cod_rating = st.slider("Cash On Delivery", 1, 5, 3)
        with rating_cols[2]:
            ai_rating = st.slider("AI Recommendation", 1, 5, 3)

        st.markdown("#### 3. Feature preference")
        favorite = st.radio("Which feature would be most useful to you?",
                            list(FEATURE_COLUMNS), horizontal=True)
        reason = st.text_area("Main reason for your ratings",
                              placeholder="For example: Free delivery helps me save money...",
                              max_chars=500)
        comments = st.text_area("Additional comments (optional)",
                                placeholder="Other feedback about the shopping experience...",
                                max_chars=1000)
        consent = st.checkbox("I agree to submit these responses for product testing.")
        submitted = st.form_submit_button("Save survey response", type="primary")

    if not submitted:
        return
    required = {"Age range": age, "Occupation": occupation,
                "Shopping frequency": frequency, "Budget": budget}
    missing = [label for label, value in required.items() if value.startswith("Select")]
    if missing:
        st.error("Please complete: " + ", ".join(missing) + ".")
        return
    if not reason.strip():
        st.error("Please add a short reason for your ratings.")
        return
    if not consent:
        st.warning("Please provide consent before submitting.")
        return

    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute("""
            INSERT INTO real_user_feedback (
                age_range, occupation, shopping_frequency, budget,
                free_delivery_rating, cash_on_delivery_rating,
                ai_recommendation_rating, most_useful_feature,
                rating_reason, comments
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (age, occupation, frequency, budget, free_rating, cod_rating,
              ai_rating, favorite, reason.strip(), comments.strip() or None))
    st.success("Survey saved successfully. You can add another response.")


def get_synthetic_feedback():
    rows = []
    for run in st.session_state.get("runs", []):
        for item in run.get("testing", []):
            feature, rating = item.get("feature"), item.get("rating")
            if feature not in FEATURE_COLUMNS or rating is None:
                continue
            try:
                rows.append({
                    "Feature": feature,
                    "Synthetic rating": float(rating),
                    "Experiment": run.get("name", "Unnamed experiment"),
                })
            except (TypeError, ValueError):
                continue
    return rows


def render_comparison(real_feedback):
    st.subheader("Real-user vs. synthetic-user comparison")
    synthetic = get_synthetic_feedback()
    if not real_feedback:
        st.info("Submit at least one real-user survey response to start comparing.")
        return

    comparison = []
    for feature in FEATURE_COLUMNS:
        real_values = []
        for row in real_feedback:
            try:
                real_values.append(float(row.get(feature)))
            except (TypeError, ValueError):
                pass
        if not real_values:
            continue
        synth_values = [row["Synthetic rating"] for row in synthetic if row["Feature"] == feature]
        real_avg = sum(real_values) / len(real_values)
        synth_avg = sum(synth_values) / len(synth_values) if synth_values else None
        difference = real_avg - synth_avg if synth_avg is not None else None
        comparison.append({
            "Feature": feature,
            "Real-user average": round(real_avg, 2),
            "Real responses": len(real_values),
            "Synthetic average": round(synth_avg, 2) if synth_avg is not None else "—",
            "Synthetic ratings": len(synth_values),
            "Difference (real - synthetic)": round(difference, 2) if difference is not None else "—",
        })

    if not synthetic:
        st.info("Real-user responses are saved. Run a synthetic-user experiment to populate the comparison.")
    st.dataframe(comparison, use_container_width=True, hide_index=True)
    st.caption("Positive differences mean real users rated the feature higher; negative differences mean synthetic users rated it higher. Synthetic ratings are simulated, not real-user evidence.")

    st.markdown("**Interpretation**")
    for row in comparison:
        difference = row["Difference (real - synthetic)"]
        if not isinstance(difference, (int, float)):
            continue
        if abs(difference) < 0.25:
            message = "Real and synthetic averages are close."
        elif difference > 0:
            message = f"Real users rated it {difference:.2f} points higher on average."
        else:
            message = f"Synthetic users rated it {abs(difference):.2f} points higher on average."
        st.write(f"- **{row['Feature']}:** {message}")
    st.warning("Treat this as descriptive comparison, not proof that synthetic users represent real users. Review response counts and comments before drawing conclusions.")


def render_real_user_validation():
    initialize_real_user_table()
    st.header("Real User Validation")
    st.write("Record one survey per real user, add as many responses as needed, and compare real-user ratings with synthetic-user experiments. Avoid entering personally identifying information.")
    render_survey_form()
    feedback = load_real_user_feedback()
    st.divider()
    st.subheader("Collected real-user responses")
    st.metric("Total survey responses", len(feedback))
    if feedback:
        st.dataframe(feedback, use_container_width=True, hide_index=True)
        st.download_button("Download real-user surveys (CSV)",
                           records_to_csv(feedback).encode("utf-8"),
                           "real_user_surveys.csv", "text/csv")
    st.divider()
    render_comparison(feedback)
