def generate_answer(question, persona):
    """Generate an interview answer based on the persona's behavior."""
    behaviour = persona.get("behaviour", "Convenience Focused")

    if behaviour == "Price Conscious":
        answer = "I prefer affordable pricing and attractive discounts."
    elif behaviour == "Technology Focused":
        answer = "I prefer advanced features and a smooth digital experience."
    else:
        answer = "I prefer a simple and convenient application."

    return {
        "user": persona.get("name", "Unknown"),
        "question": question,
        "answer": answer,
    }