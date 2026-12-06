
import os
import tempfile
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image
)


def generate_analytics_report(personas, feedback, output_path="analytics_report.pdf",
                              experiment_info=None):

    # Convert data into DataFrames
    user_df = pd.DataFrame(personas)
    feedback_df = pd.DataFrame(feedback)

    # Calculate statistics
    average_ratings = feedback_df.groupby("feature")["rating"].mean()
    total_users = len(user_df)
    total_feedback = len(feedback_df)

    findings = [
        f"Total synthetic users: {total_users}",
        f"Total feedback records: {total_feedback}"
    ]

    recommendations = []

    if not average_ratings.empty:
        best_feature = average_ratings.idxmax()
        worst_feature = average_ratings.idxmin()

        findings.append(
            f"Highest rated feature: {best_feature} "
            f"({average_ratings.max():.2f}/5)"
        )
        findings.append(
            f"Lowest rated feature: {worst_feature} "
            f"({average_ratings.min():.2f}/5)"
        )

        recommendations.append(
            f"Maintain the performance of {best_feature}."
        )
        recommendations.append(
            f"Improve {worst_feature} based on user feedback."
        )

    budget_counts = user_df["budget"].value_counts()

    if not budget_counts.empty:
        common_budget = budget_counts.idxmax()
        findings.append(f"Most common user budget: {common_budget}")

        recommendations.append(
            f"Consider the needs of users with {common_budget} budgets."
        )

    # Generate bar chart
    with tempfile.TemporaryDirectory() as temp_dir:
        chart_path = os.path.join(temp_dir, "ratings_chart.png")

        average_ratings.plot(kind="bar", figsize=(7, 4))
        plt.title("Average Feature Ratings")
        plt.xlabel("Features")
        plt.ylabel("Average Rating")
        plt.ylim(0, 5)
        plt.xticks(rotation=15)
        plt.tight_layout()
        plt.savefig(chart_path)
        plt.close()

        # Create PDF
        document = SimpleDocTemplate(
            output_path,
            pagesize=A4
        )

        styles = getSampleStyleSheet()
        content = []

        content.append(
            Paragraph("Synthetic User Analytics Report", styles["Title"])
        )
        content.append(Spacer(1, 15))

        # Experiment information
        content.append(
            Paragraph("Experiment Information", styles["Heading2"])
        )

        experiment_info = experiment_info or {
            "Project": "Synthetic User Generation & Product Testing",
            "Sample Size": total_users,
            "Status": "Completed"
        }

        experiment_data = [["Property", "Value"]]

        for key, value in experiment_info.items():
            experiment_data.append([str(key), str(value)])

        content.append(Table(experiment_data))
        content.append(Spacer(1, 15))

        # User statistics
        content.append(
            Paragraph("Synthetic User Statistics", styles["Heading2"])
        )

        user_data = [["Name", "Age", "Occupation", "Budget", "Behaviour"]]

        for _, user in user_df.iterrows():
            user_data.append([
                user.get("name", ""),
                user.get("age", ""),
                user.get("occupation", ""),
                user.get("budget", ""),
                user.get("behaviour", "")
            ])

        content.append(Table(user_data))
        content.append(Spacer(1, 15))

        # Feature ratings
        content.append(
            Paragraph("Feature Rating Analysis", styles["Heading2"])
        )

        rating_data = [["Feature", "Average Rating"]]

        for feature, rating in average_ratings.items():
            rating_data.append([feature, f"{rating:.2f}/5"])

        content.append(Table(rating_data))
        content.append(Spacer(1, 15))

        # Chart
        content.append(
            Paragraph("Feature Rating Chart", styles["Heading2"])
        )
        content.append(Image(chart_path, width=420, height=240))
        content.append(Spacer(1, 15))

        # Findings
        content.append(
            Paragraph("Key Findings", styles["Heading2"])
        )

        for finding in findings:
            content.append(Paragraph("- " + finding, styles["Normal"]))

        content.append(Spacer(1, 15))

        # Recommendations
        content.append(
            Paragraph("Recommendations", styles["Heading2"])
        )

        for recommendation in recommendations:
            content.append(
                Paragraph("- " + recommendation, styles["Normal"])
            )

        document.build(content)

    return {
        "report_path": output_path,
        "total_users": total_users,
        "total_feedback": total_feedback,
        "average_ratings": average_ratings.to_dict(),
        "findings": findings,
        "recommendations": recommendations
    }
