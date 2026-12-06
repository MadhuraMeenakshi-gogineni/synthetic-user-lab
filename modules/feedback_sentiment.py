import random


def generate_text_feedback(persona, feature):
    """Generate simulated feedback based on user behavior and feature."""
    behavior = persona.get("behaviour", "Convenience Focused")

    feedbacks = {
        "Price Conscious": {
            "Free Delivery": [
                "Great! Free shipping saved me a lot of money.",
                "Love free delivery, keep this feature!"
            ],
            "AI Recommendation": [
                "Seems okay, but I prefer seeing discounts first.",
                "A bit expensive options shown here."
            ]
        },
        "Quality Focused": {
            "Free Delivery": [
                "Delivery was fine, but packaging quality could be better.",
                "On-time delivery, satisfied with service."
            ],
            "AI Recommendation": [
                "Excellent suggestions matching high-tier products.",
                "Highly relevant and premium choices!"
            ]
        }
    }

    default_feedbacks = [
        "It was a good experience overall.",
        "The app works fine, no complaints."
    ]

    behavior_group = feedbacks.get(behavior, {})
    options = behavior_group.get(feature, default_feedbacks)

    return random.choice(options)


def analyze_sentiment(text):
    """Categorize text as Positive, Negative, or Neutral."""
    positive_words = [
        "great", "love", "excellent", "satisfied",
        "saved", "relevant", "good"
    ]
    negative_words = ["expensive", "better", "slow", "bad"]

    text_lower = text.lower()
    pos_count = sum(1 for word in positive_words if word in text_lower)
    neg_count = sum(1 for word in negative_words if word in text_lower)

    if pos_count > neg_count:
        return "Positive"
    elif neg_count > pos_count:
        return "Negative"
    else:
        return "Neutral"