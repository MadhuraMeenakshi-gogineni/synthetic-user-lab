import json


def create_experiment_config(pipeline_result, experiment_id=102,
                             product="Digital E-Commerce Application",
                             status="Completed"):
    user_profile = pipeline_result["user_profile"]

    return {
        "experiment_id": experiment_id,
        "product": product,
        "sample_size": 1,
        "active_user_simulated": user_profile["name"],
        "user_behavior_type": user_profile["behaviour"],
        "status": status,
        "saved_features_evaluated": [
            feature["feature"]
            for feature in pipeline_result["feature_feedback"]
        ]
    }


def save_experiment_config(config, file_path="experiment.json"):
    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(config, file, indent=4)


def load_experiment_config(file_path="experiment.json"):
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)