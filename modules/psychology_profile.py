import random


def generate_psychology_profile(persona):
    """Generate psychological traits based on persona attributes."""
    risk_taking = (
        "High"
        if persona.get("behaviour") == "Technology Focused"
        else random.choice(["Low", "Medium", "High"])
    )

    price_sensitivity = (
        "Low"
        if persona.get("budget") == "High"
        else "High"
        if persona.get("budget") == "Low"
        else "Medium"
    )

    return {
        "risk_taking": risk_taking,
        "price_sensitivity": price_sensitivity,
        "brand_loyalty": random.choice(["Low", "Medium", "High"]),
        "technology_adoption": (
            "High"
            if persona.get("occupation") == "Software Engineer"
            else random.choice(["Low", "Medium", "High"])
        ),
    }