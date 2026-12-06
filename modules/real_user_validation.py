import sqlite3
from pathlib import Path

import streamlit as st


DATABASE_PATH = Path(__file__).resolve().parent.parent / "Synthetic_users.db"


def initialize_real_user_table():
    """Create the real-user feedback table if it does not already exist."""
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute(
            """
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
            """
        )


def render_real_user_validation():
    """Display a form for real users to submit product feedback."""
    initialize_real_user_table()

    st.header("Real User Validation")
    st.write(
        "Share your feedback to help compare real-user responses "
        "with synthetic-user results. Please do not enter personal "
        "identifying information in the comments."
    )

    with st.form("real_user_validation_form"):
        age_range = st.selectbox(
            "Age range",
            ["Under 18", "18–24", "25–34", "35–44", "45+"],
        )

        occupation = st.selectbox(
            "Occupation",
            [
                "Student",
                "Software Engineer",
                "Teacher",
                "Business Owner",
                "Other",
                "Prefer not to say",
            ],
        )

        budget = st.selectbox(
            "Budget",
            ["Low", "Medium", "High", "Prefer not to say"],
        )

        st.subheader("Rate these features")
        free_delivery_rating = st.slider("Free Delivery", 1, 5, 3)
        cash_on_delivery_rating = st.slider("Cash On Delivery", 1, 5, 3)
        ai_recommendation_rating = st.slider("AI Recommendation", 1, 5, 3)

        comments = st.text_area("Optional comments")
        consent = st.checkbox(
            "I agree to submit these responses for product testing."
        )

        submitted = st.form_submit_button("Submit feedback")

    if submitted:
        if not consent:
            st.warning("Please provide consent before submitting.")
            return

        with sqlite3.connect(DATABASE_PATH) as connection:
            connection.execute(
                """
                INSERT INTO real_user_feedback (
                    age_range,
                    occupation,
                    budget,
                    free_delivery_rating,
                    cash_on_delivery_rating,
                    ai_recommendation_rating,
                    comments
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    age_range,
                    occupation,
                    budget,
                    free_delivery_rating,
                    cash_on_delivery_rating,
                    ai_recommendation_rating,
                    comments.strip() or None,
                ),
            )

        st.success("Thank you! Your feedback has been submitted.")