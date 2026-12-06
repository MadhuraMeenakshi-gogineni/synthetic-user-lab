from modules.persona import generate_persona
from modules.behavior_mapping import generate_behaviour
from modules.user_journey import simulate_journey
from modules.product_testing import simulate_product_testing


def run_pipeline_orchestrator():
    # 1. Generate core demographic profile
    raw_user = generate_persona()

    # 2. Map behaviors
    profile = generate_behaviour(raw_user)

    # 3. Build journey flow
    journey = simulate_journey(profile)

    # 4. Generate system feedback rating
    feedback = simulate_product_testing(profile)

    return {
        "user_profile": profile,
        "journey_flow": journey,
        "feature_feedback": feedback
    }