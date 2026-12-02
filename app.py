import streamlit as st
import random
import pandas as pd
import plotly.express as px
import json
from datetime import datetime

st.set_page_config(page_title="Synthetic User Lab", page_icon="🧪", layout="wide")

# -------------------- CORE LOGIC (adapted from notebook) --------------------
OCCUPATIONS = ["Student", "Software Engineer", "Business Owner", "Teacher", "Home Maker"]
INTERESTS = ["Technology", "Shopping", "Education", "Finance", "Healthcare"]
BEHAVIOURS = ["Price Conscious", "Quality Focused", "Technology Focused", "Convenience Focused"]
LEVELS = ["Low", "Medium", "High"]
FEATURES = ["Free Delivery", "Cash On Delivery", "AI Recommendation", "Discount Offers", "Easy Checkout", "Advanced Features"]

def generate_persona():
    return {
        "name": f"User_{random.randint(1000, 9999)}",
        "age": random.randint(18, 64),
        "gender": random.choice(["Male", "Female", "Other"]),
        "occupation": random.choice(OCCUPATIONS),
        "interest": random.choice(INTERESTS),
        "budget": random.choice(LEVELS),
        "behaviour": random.choice(BEHAVIOURS),
        "risk_taking": random.choice(LEVELS),
        "price_sensitivity": random.choice(LEVELS),
        "brand_loyalty": random.choice(LEVELS),
        "technology_adoption": random.choice(LEVELS),
    }

def generate_multiple_personas(count):
    return [generate_persona() for _ in range(count)]

def generate_behaviour(persona):
    # Occupation-based behavioural tendency from the notebook, with a consistent label.
    occupation_behaviour = {
        "Student": "Price Conscious",
        "Software Engineer": "Technology Focused",
        "Business Owner": "Quality Focused",
        "Teacher": "Convenience Focused",
        "Home Maker": "Convenience Focused",
        "Engineer": "Technology Focused",
    }
    persona["behaviour"] = occupation_behaviour.get(persona["occupation"], persona.get("behaviour", "Convenience Focused"))
    return persona

def generate_psychology():
    return {
        "risk_taking": random.choice(LEVELS),
        "price_sensitivity": random.choice(LEVELS),
        "brand_loyalty": random.choice(LEVELS),
        "technology_adoption": random.choice(LEVELS),
    }

def simulate_interview(persona, question):
    answers = {
        "Price Conscious": "I prefer affordable pricing, transparent costs, and attractive discounts.",
        "Quality Focused": "I prefer reliable, high-quality products and services.",
        "Convenience Focused": "I prefer a simple process with fewer steps and convenient options.",
        "Technology Focused": "I prefer advanced features and a smooth digital experience.",
    }
    return {"user": persona["name"], "question": question, "answer": answers.get(persona["behaviour"], answers["Convenience Focused"])}

def simulate_product_testing(persona, features):
    results = []
    for feature in features:
        f = feature.lower()
        behaviour = persona.get("behaviour", "")
        if behaviour == "Price Conscious":
            rating = 5 if any(k in f for k in ("discount", "free", "price", "affordable")) else random.randint(3, 4)
        elif behaviour == "Quality Focused":
            rating = 5 if any(k in f for k in ("quality", "reliable", "secure")) else random.randint(3, 4)
        elif behaviour == "Convenience Focused":
            rating = 5 if any(k in f for k in ("convenience", "easy", "delivery", "checkout")) else random.randint(3, 4)
        else:
            rating = 5 if any(k in f for k in ("advanced", "ai", "feature", "smooth")) else random.randint(3, 4)
        results.append({"user": persona["name"], "feature": feature, "rating": rating})
    return results

def simulate_journey(persona):
    journey = ["Open Application", "Search Product", "Compare Prices", "Add to Cart", "Checkout", "Payment"]
    if persona["behaviour"] == "Price Conscious":
        journey.insert(2, "Check Discounts")
    elif persona["behaviour"] == "Quality Focused":
        journey.insert(2, "Check Product Quality")
    elif persona["behaviour"] == "Convenience Focused":
        journey.insert(2, "Check Convenience")
    else:
        journey.insert(2, "Explore Advanced Features")
    return journey

def generate_recommendation(persona, psychology, memory):
    choices = {
        "Technology": ["Smartphone", "Laptop", "Smart Watch"],
        "Shopping": ["Clothing", "Fashion Accessories", "Footwear"],
        "Education": ["Online Courses", "E-books", "Learning Applications"],
        "Finance": ["Budget Planner", "Investment Tools", "Financial Courses"],
        "Healthcare": ["Fitness Tracker", "Health Monitoring App", "Wellness Products"],
    }
    recommendations = list(choices.get(persona["interest"], []))
    if persona["budget"] == "Low":
        recommendations = recommendations[:2]
    elif persona["budget"] == "Medium":
        recommendations = recommendations[:3]
    if psychology["price_sensitivity"].lower() == "high":
        recommendations = ["Affordable " + item for item in recommendations]
    preferred = memory.get("preferred_category", "").strip()
    if preferred:
        recommendations.insert(0, preferred + " Products")
    return list(dict.fromkeys(recommendations))

def run_simulation(persona, question, features, memory):
    psychology = generate_psychology()
    interview = simulate_interview(persona, question)
    testing = simulate_product_testing(persona, features)
    journey = simulate_journey(persona)
    recommendations = generate_recommendation(persona, psychology, memory)
    return {"persona": persona, "psychology": psychology, "interview": interview,
            "testing": testing, "journey": journey, "recommendations": recommendations}

# -------------------- SESSION STATE --------------------
if "runs" not in st.session_state:
    st.session_state.runs = []
if "persona" not in st.session_state:
    st.session_state.persona = None

# -------------------- SIDEBAR --------------------
st.sidebar.title("🧪 Synthetic User Lab")
page = st.sidebar.radio("Navigation", ["Dashboard", "Generate Personas", "Run Product Experiment", "Analytics", "About"])
st.sidebar.caption("Simulate user profiles, preferences and product interactions.")

# -------------------- DASHBOARD --------------------
if page == "Dashboard":
    st.title("🧪 Synthetic User Generation & Product Testing")
    st.write("Generate synthetic personas and simulate interviews, feature feedback, journeys and personalized recommendations.")
    a, b, c = st.columns(3)
    a.metric("Experiments in this session", len(st.session_state.runs))
    c.metric("Features in test library", len(FEATURES))
    b.metric("Personas generated", sum(len(r.get("personas", [])) for r in st.session_state.runs))
    st.subheader("Quick start")
    st.markdown("1. **Generate Personas** to create synthetic profiles.\n2. **Run Product Experiment** to simulate interview responses and feature ratings.\n3. **Analytics** to inspect feature ratings and experiment history.")
    st.info("All users and ratings are simulated. They are not real customer data or validated market research.")
    if st.session_state.runs:
        st.subheader("Recent runs")
        rows = []
        for r in st.session_state.runs[-5:][::-1]:
            rows.append({"Time": r["time"], "Experiment": r["name"], "Personas": len(r["personas"])})
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# -------------------- PERSONAS --------------------
elif page == "Generate Personas":
    st.title("👥 Persona Generator")
    count = st.slider("Number of personas", 1, 100, 5)
    if st.button("Generate personas", type="primary"):
        st.session_state.personas = generate_multiple_personas(count)
    personas = st.session_state.get("personas", [])
    if personas:
        df = pd.DataFrame(personas)
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Download personas CSV", df.to_csv(index=False), "personas.csv", "text/csv")
        st.download_button("Download personas JSON", json.dumps(personas, indent=2), "personas.json", "application/json")
        st.subheader("Persona distribution")
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(px.histogram(df, x="occupation", title="Occupations"), use_container_width=True)
        with col2:
            st.plotly_chart(px.histogram(df, x="interest", title="Interests"), use_container_width=True)

# -------------------- EXPERIMENT --------------------
elif page == "Run Product Experiment":
    st.title("🔬 Run a Product Experiment")
    with st.form("experiment_form"):
        experiment_name = st.text_input("Experiment name", "Shopping App Feature Test")
        question = st.text_input("Interview question", "What do you expect from this shopping app?")
        count = st.slider("Number of simulated users", 1, 50, 5)
        selected_features = st.multiselect("Features to test", FEATURES, default=FEATURES[:3])
        preferred_category = st.text_input("Memory: preferred category (optional)", "Electronics")
        memory_budget = st.text_input("Memory: budget / spending limit (optional)", "")
        submitted = st.form_submit_button("Run experiment", type="primary")
    if submitted:
        if not selected_features:
            st.warning("Select at least one feature to test.")
        else:
            personas = generate_multiple_personas(count)
            memory = {"preferred_category": preferred_category, "budget": memory_budget}
            outputs = [run_simulation(p, question, selected_features, memory) for p in personas]
            test_rows = [row for out in outputs for row in out["testing"]]
            record = {
                "name": experiment_name, "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "personas": personas, "outputs": outputs, "testing": test_rows,
                "features": selected_features, "question": question, "memory": memory,
            }
            st.session_state.runs.append(record)
            st.session_state.latest = record
            st.success(f"Experiment completed for {count} simulated users.")
    record = st.session_state.get("latest")
    if record:
        st.subheader(f"Results: {record['name']}")
        df_test = pd.DataFrame(record["testing"])
        st.dataframe(df_test, use_container_width=True, hide_index=True)
        avg = df_test.groupby("feature", as_index=False)["rating"].mean().sort_values("rating", ascending=False)
        st.plotly_chart(px.bar(avg, x="feature", y="rating", title="Average feature rating", range_y=[0, 5]), use_container_width=True)
        with st.expander("Individual simulated profiles and responses"):
            for out in record["outputs"]:
                st.markdown(f"**{out['persona']['name']}** · {out['persona']['occupation']} · {out['persona']['behaviour']}")
                st.json(out["persona"])
                st.write("**Interview response:**", out["interview"]["answer"])
                st.write("**Psychology:**", out["psychology"])
                st.write("**Recommendations:**", ", ".join(out["recommendations"]))
                st.write("**Journey:**", " → ".join(out["journey"]))
        st.download_button("Download experiment results CSV", df_test.to_csv(index=False), "experiment_feedback.csv", "text/csv")
        st.download_button("Download experiment JSON", json.dumps(record, indent=2), "experiment.json", "application/json")

# -------------------- ANALYTICS --------------------
elif page == "Analytics":
    st.title("📊 Experiment Analytics")
    if not st.session_state.runs:
        st.info("Run an experiment first to populate analytics.")
    else:
        all_rows = [row for run in st.session_state.runs for row in run.get("testing", [])]
        df = pd.DataFrame(all_rows)
        st.metric("Total simulated ratings", len(df))
        avg = df.groupby("feature", as_index=False)["rating"].mean().sort_values("rating", ascending=False)
        st.plotly_chart(px.bar(avg, x="feature", y="rating", title="Average rating by feature", range_y=[0, 5]), use_container_width=True)
        st.plotly_chart(px.box(df, x="feature", y="rating", title="Rating spread by feature"), use_container_width=True)
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Download all feedback CSV", df.to_csv(index=False), "all_experiment_feedback.csv", "text/csv")
        history = [{"Experiment": r["name"], "Time": r["time"], "Users": len(r["personas"])} for r in st.session_state.runs]
        st.subheader("Experiment history")
        st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
        if st.button("Clear session experiment history"):
            st.session_state.runs = []
            st.session_state.pop("latest", None)
            st.rerun()

# -------------------- ABOUT --------------------
elif page == "About":
    st.title("ℹ️ About this project")
    st.markdown("""
### Purpose
A prototype for generating synthetic user personas and simulating product research.

### Existing notebook modules incorporated
- Persona generation (occupation, age, gender, interest and budget)
- Behaviour and psychology traits
- Interview response simulation
- Feature rating simulation
- User memory / preferred category
- Personalized recommendations
- Simulated customer journey
- Multi-persona generation
- Experiment aggregation and charts

### Important limitation
This prototype uses rule-based Python logic and random synthetic profiles/ratings. It **does not connect to an LLM API** yet, despite the notebook's introductory LLM section. Outputs should be treated as demonstrations, not real user insights.
""")
