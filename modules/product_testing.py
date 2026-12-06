import random


def simulate_product_testing(persona):
    """Generate feature ratings based on the persona's behavior."""
    features = ["Free Delivery", "Cash on Delivery", "AI Recommendation"]
    results = []
    behaviour = persona.get("behaviour", "Convenience Focused")

    for feature in features:
        if behaviour == "Price Conscious" and feature == "Free Delivery":
            rating = random.randint(4, 5)
        elif behaviour == "Technology Focused" and feature == "AI Recommendation":
            rating = random.randint(4, 5)
        elif behaviour == "Convenience Focused" and feature == "Cash on Delivery":
            rating = random.randint(3, 5)
        else:
            rating = random.randint(1, 4)

        results.append({
            "user": persona.get("name", "Unknown"),
            "feature": feature,
            "rating": rating,
        })

    return results