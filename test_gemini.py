import tomllib
from pathlib import Path
from google import genai

# Read the API key from Streamlit secrets
secrets_path = Path(".streamlit/secrets.toml")
with secrets_path.open("rb") as file:
    secrets = tomllib.load(file)

client = genai.Client(api_key=secrets["GEMINI_API_KEY"])

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Reply with: Gemini API connection successful."
)

print(response.text)