import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st


DATABASE_PATH = Path(__file__).resolve().parent.parent / "Synthetic_users.db"

FEATURE_COLUMNS = {
    "Free Delivery": "Free Delivery",
    "Cash On Delivery": "Cash On Delivery",
    "AI Recommendation": "AI Recommendation",
}

def initialize_real_user_table():
    """Create the feedback table and safely add fields to an existing database."""
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute(
            '''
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
            '''
        )

        # Add new survey fields without deleting or changing existing responses.
        existing_columns = {
            row[1] for row in connection.execute(
                "PRAGMA table_info(real_user_feedback)"
            ).fetchall()
        }
        additions = {
            "shopping_frequency": "TEXT",
            "most_useful_feature": "TEXT",
            "rating_reason": "TEXT",
        }
        for column, data_type in additions.items():
            if column not in existing_columns:
                connection.execute(
                    f"ALTER TABLE real_user_feedback ADD COLUMN {column} {data_type}"
                )


def load_real_user_feedback():
    """Return all submitted real-user surveys, including the expanded profile fields."""
    with sqlite3.connect(DATABASE_PATH) as connection:
        return pd.read_sql_query(
            '''
            SELECT
                id,
                age_range AS 'Age range',
                occupation AS Occupation,
                shopping_frequency AS 'Shopping frequency',
                budget AS Budget,
                free_delivery_rating AS 'Free Delivery',
                cash_on_delivery_rating AS 'Cash On Delivery',
                ai_recommendation_rating AS 'AI Recommendation',
                most_useful_feature AS 'Most useful feature',
                rating_reason AS 'Reason for ratings',
                comments AS Comments,
                submitted_at AS 'Submitted at'
            FROM real_user_feedback
            ORDER BY id DESC
            ''',
            connection,
        )


def render_survey_form():
    """Collect one response per form submission; repeated submissions add more surveys."""
    with st.form("real_user_validation_form", clear_on_submit=True):
        st.subheader("Add a real-user survey")
        st.caption("One submission represents one real user. Submit again to add another.")

        st.markdown("#### 1. User profile")
        profile_col1, profile_col2 = st.columns(2)
        with profile_col1:
            age_range = st.selectbox(
                "Age range",
                ["Select age range", "Under 18", "18–24", "25–34", "35–44", "45+", "Prefer not to say"],
            )
            occupation = st.selectbox(
                "Occupation",
                ["Select occupation", "Student", "Software Engineer", "Teacher",
                 "Business Owner", "Other", "Prefer not to say"],
            )
        with profile_col2:
            shopping_frequency = st.selectbox(
                "How often do you shop online?",
                ["Select frequency", "Daily", "Weekly", "Monthly", "Rarely", "Never"],
            )
            budget = st.selectbox(
                "Typical shopping budget",
                ["Select budget", "Low", "Medium", "High", "Prefer not to say"],
            )

        st.markdown("#### 2. Rate the features")
        st.caption("Use a 1–5 scale: 1 = Not important, 3 = Neutral, 5 = Very important.")
        rating_col1, rating_col2, rating_col3 = st.columns(3)
        with rating_col1:
            free_delivery_rating = st.slider("Free Delivery", 1, 5, 3)
        with rating_col2:
            cash_on_delivery_rating = st.slider("Cash On Delivery", 1, 5, 3)
        with rating_col3:
            ai_recommendation_rating = st.slider("AI Recommendation", 1, 5, 3)

        st.markdown("#### 3. Feature preference")
        most_useful_feature = st.radio(
            "Which feature would be most useful to you?",
            list(FEATURE_COLUMNS.keys()),
            horizontal=True,
        )
        rating_reason = st.text_area(
            "What is the main reason for your ratings?",
            placeholder="For example: Free delivery helps me save money...",
            max_chars=500,
        )
        comments = st.text_area(
            "Additional comments (optional)",
            placeholder="Any other feedback about the shopping experience...",
            max_chars=1000,
        )
        consent = st.checkbox("I agree to submit these responses for product testing.")
        submitted = st.form_submit_button("Save survey response", type="primary")

    if submitted:
        required_choices = {
            "Age range": age_range,
            "Occupation": occupation,
            "Shopping frequency": shopping_frequency,
            "Budget": budget,
        }
        missing = [field for field, value in required_choices.items()
                   if value.startswith("Select")]
        if missing:
            st.error("Please complete: " + ", ".join(missing) + ".")
            return
        if not rating_reason.strip():
            st.error("Please add a short reason for your ratings.")
            return
        if not consent:
            st.warning("Please provide consent before submitting.")
            return

        with sqlite3.connect(DATABASE_PATH) as connection:
            connection.execute(
                '''
                INSERT INTO real_user_feedback (
                    age_range, occupation, shopping_frequency, budget,
                    free_delivery_rating, cash_on_delivery_rating,
                    ai_recommendation_rating, most_useful_feature,
                    rating_reason, comments
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    age_range, occupation, shopping_frequency, budget,
                    free_delivery_rating, cash_on_delivery_rating,
                    ai_recommendation_rating, most_useful_feature,
                    rating_reason.strip(), comments.strip() or None,
                ),
            )
        st.success("Survey saved successfully. You can add another response.")

def get_synthetic_feedback():
    """Collect compatible feature ratings from completed synthetic experiments."""
    rows = []
    for run in st.session_state.get("runs", []):
        for row in run.get("testing", []):
            feature = row.get("feature")
            rating = row.get("rating")
            if feature in FEATURE_COLUMNS and rating is not None:
                try:
                    rows.append(
                        {
                            "Feature": feature,
                            "Synthetic rating": float(rating),
                            "Experiment": run.get("name", "Unnamed experiment"),
                        }
                    )
                except (TypeError, ValueError):
                    continue

    return pd.DataFrame(rows)


def render_comparison(real_feedback):
    """Compare real-user survey averages with synthetic experiment averages."""
    st.subheader("Real-user vs. synthetic-user comparison")
    synthetic_feedback = get_synthetic_feedback()

    if real_feedback.empty:
        st.info("Submit at least one real-user survey response to start comparing.")
        return

    real_rows = []
    for feature, column in FEATURE_COLUMNS.items():
        if column not in real_feedback.columns:
            continue
        values = pd.to_numeric(real_feedback[column], errors="coerce").dropna()
        if not values.empty:
            real_rows.append(
                {
                    "Feature": feature,
                    "Real-user average": values.mean(),
                    "Real responses": int(values.count()),
                }
            )

    real_summary = pd.DataFrame(real_rows)

    if synthetic_feedback.empty:
        st.info(
            "Real-user responses are saved. Run a synthetic-user experiment "
            "from **Run Product Experiment** to populate the comparison."
        )
        st.dataframe(real_summary, use_container_width=True, hide_index=True)
        return

    synthetic_summary = (
        synthetic_feedback.groupby("Feature", as_index=False)
        .agg(
            **{
                "Synthetic average": ("Synthetic rating", "mean"),
                "Synthetic ratings": ("Synthetic rating", "count"),
            }
        )
    )
    if real_summary.empty or "Feature" not in real_summary.columns:
        st.info(
            "No usable real-user ratings are available for comparison yet. "
            "Submit a real-user survey response first."
        )
        return

    if synthetic_summary.empty or "Feature" not in synthetic_summary.columns:
        st.info(
            "No synthetic ratings are available for comparison yet. "
            "Run a product experiment first."
        )
        return

    comparison = real_summary.merge(synthetic_summary, on="Feature", how="left")
    comparison["Difference (real - synthetic)"] = (
        comparison["Real-user average"] - comparison["Synthetic average"]
    )

    st.dataframe(
    comparison.round(2),
    use_container_width=True,
    hide_index=True,
    )

    st.caption(
        "Ratings use a 1–5 scale. Positive differences mean real users rated "
        "the feature higher; negative differences mean synthetic users rated "
        "it higher. Synthetic ratings are simulated, not real-user evidence."
    )

    st.markdown("**Interpretation**")
    comparable = comparison.dropna(subset=["Synthetic average"])
    if comparable.empty:
        st.info("No matching features are available in the synthetic experiment data.")
        return

    for _, row in comparable.iterrows():
        difference = row["Difference (real - synthetic)"]
        feature = row["Feature"]
        if abs(difference) < 0.25:
            message = "Real and synthetic averages are close."
        elif difference > 0:
            message = f"Real users rated this {difference:.2f} points higher on average."
        else:
            message = f"Synthetic users rated this {abs(difference):.2f} points higher on average."

        st.write(f"- **{feature}:** {message}")

    st.warning(
        "Treat this as a descriptive comparison, not proof that the synthetic "
        "users represent real users. Review response counts and comments before "
        "drawing conclusions."
    )


def render_real_user_validation():
    """Collect multiple real-user surveys and compare them with synthetic results."""
    initialize_real_user_table()

    st.header("Real User Validation")
    st.write(
        "Record one survey per real user, add as many responses as needed, "
        "and compare real-user ratings with completed synthetic-user experiments. "
        "Avoid entering personally identifying information."
    )

    render_survey_form()

    real_feedback = load_real_user_feedback()
    st.divider()
    st.subheader("Collected real-user responses")
    st.metric("Total survey responses", len(real_feedback))

    if not real_feedback.empty:
        st.dataframe(
            real_feedback,
            use_container_width=True,
            hide_index=True,
        )
        csv_data = real_feedback.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download real-user surveys (CSV)",
            csv_data,
            "real_user_surveys.csv",
            "text/csv",
        )
        st.divider()
    render_comparison(real_feedback)
