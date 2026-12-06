def generate_recommendation(persona, psychology, memory):
    recommendations = []

    # Recommendation based on user interest
    interest = persona["interest"]

    if interest == "Technology":
        recommendations = [
            "Smartphone",
            "Laptop",
            "Smart Watch"
        ]
    elif interest == "Shopping":
        recommendations = [
            "Clothing",
            "Fashion Accessories",
            "Footwear"
        ]
    elif interest == "Education":
        recommendations = [
            "Online Courses",
            "E-books",
            "Learning Applications"
        ]
    elif interest == "Finance":
        recommendations = [
            "Budget Planner",
            "Investment Tools",
            "Financial Courses"
        ]
    elif interest == "Healthcare":
        recommendations = [
            "Fitness Tracker",
            "Health Monitoring App",
            "Wellness Products"
        ]

    if persona["budget"] == "Low":
        recommendations = recommendations[:2]
    elif persona["budget"] == "Medium":
        recommendations = recommendations[:3]

    if psychology["price_sensitivity"].lower() == "high":
        recommendations = [
            "Affordable " + item
            for item in recommendations
        ]

    for item in memory.show_memory():
        if item["question"] == "Preferred category":
            preferred = item["answer"]
            recommendations.insert(0, preferred + " Products")

    return recommendations