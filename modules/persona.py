import random


def generate_persona():
    """Generate a synthetic user demographic profile."""
    occupations = [
        "Student",
        "Software Engineer",
        "Business Owner",
        "Teacher",
        "Home Maker",
    ]
    interests = [
        "Technology",
        "Shopping",
        "Education",
        "Finance",
        "Healthcare",
    ]

    return {
        "name": f"User_{random.randint(100, 999)}",
        "age": int(random.uniform(18, 65)),
        "gender": random.choice(["Male", "Female"]),
        "occupation": random.choice(occupations),
        "interest": random.choice(interests),
        "budget": random.choice(["Low", "Medium", "High"]),
    }
