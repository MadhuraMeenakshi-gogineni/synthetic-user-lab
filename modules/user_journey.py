def simulate_journey(persona):
    # Standard baseline navigation path
    journey = [
        "Open Application",
        "Search Product",
        "Compare Prices",
        "Add to Cart",
        "Checkout",
        "Payment"
    ]

    # Modify path dynamically based on persona traits
    if persona.get("budget") == "Low" or persona.get("behaviour") == "Price Conscious":
        journey.insert(2, "Check Discounts")
    elif persona.get("behaviour") == "Technology Focused":
        journey.insert(2, "Check Tech Specifications")

    return journey