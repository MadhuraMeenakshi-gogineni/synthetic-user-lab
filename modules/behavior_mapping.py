def generate_behaviour(persona):
    """Add a behavior pattern based on the user's occupation."""
    if persona["occupation"] == "Student":
        behaviour = "Price Conscious"
    elif persona["occupation"] == "Software Engineer":
        behaviour = "Technology Focused"
    elif persona["occupation"] == "Business Owner":
        behaviour = "Value Focused"
    else:
        behaviour = "Convenience Focused"

    persona["behaviour"] = behaviour
    return persona