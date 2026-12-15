# Synthetic User Lab

### AI-Powered Synthetic User Generation and Product Research Simulation Platform

Synthetic User Lab is a Streamlit-based application that helps product teams and researchers explore early-stage product ideas using AI-generated synthetic personas, simulated interviews, behavioural analysis, psychology-based decision profiles, user memory, and product experiment analytics.

The platform combines **Google Gemini LLM integration** with Python-based simulation modules to generate richer synthetic user profiles and analyse simulated product feedback.

It is designed to support early-stage product exploration, identify possible user needs, and generate hypotheses that can later be validated with real users.

> **Important:** All generated personas, interviews, ratings, and simulated feedback are fictional. They are not actual customer responses or validated market research.

---

## 1. Problem Statement

Traditional product research often requires recruiting participants, conducting interviews, collecting feedback, and analysing user behaviour. These activities can take considerable time and resources, particularly during the early stages of product development.

Product teams may need an initial understanding of possible user preferences, motivations, pain points, and reactions before conducting formal user research.

Synthetic User Lab addresses this challenge by providing a platform to generate fictional user personas and simulate product research workflows using AI and rule-based methods.

## 2. Proposed Solution

Synthetic User Lab provides an interactive environment where users can:

- Generate multiple synthetic user personas based on a product or research context.
- Simulate interviews with fictional users.
- Explore behavioural patterns and consumer decision-making profiles.
- Store and reuse synthetic user preferences through a memory system.
- Simulate product feature ratings and feedback.
- Analyse experiment results and compare different experiments.
- Generate research insights using the Gemini LLM API.
- Export experiment results and reports for further analysis.

The application uses a hybrid architecture combining LLM-powered generation with deterministic Python-based functionality.

## 3. Key Features

### 3.1 AI-Powered Synthetic Persona Generation

Generate fictional user profiles using Google Gemini or the built-in Python generator.

Persona attributes include:

- Name, age, gender, and occupation.
- Interests and budget levels.
- Behavioural characteristics.
- Risk-taking and price sensitivity.
- Brand loyalty and technology adoption.
- Goals, motivations, and pain points.
- Preferred communication channels.
- Purchase triggers and decision factors.

Users can provide a product or research context to guide Gemini in generating more relevant personas.

If Gemini is unavailable or returns incomplete results, the application uses Python-based persona generation as a fallback.

### 3.2 Behaviour Mapping

Explore likely behavioural patterns based on synthetic persona characteristics.

The application includes Python-based behaviour mapping and an optional AI-generated behavioural profile that can describe:

- Decision-making processes.
- Engagement styles.
- Likely user actions.
- Potential friction points.
- Recommended product approaches.

### 3.3 Psychology Profile

Generate non-clinical consumer decision-making profiles.

The profile can include:

- Risk-taking.
- Price sensitivity.
- Brand loyalty.
- Technology adoption.
- Decision-making style.
- Primary motivations.
- Trust factors.
- Purchase barriers.
- Responses to promotions.
- Product adoption likelihood.

Gemini can generate richer explanatory profiles. The application also supports Python-based profile generation.

These are simulated consumer decision hypotheses, not psychological or medical diagnoses.

### 3.4 Synthetic Interviews

Simulate interviews between a researcher and fictional synthetic users.

The system considers:

- Persona characteristics.
- Interview questions.
- Previously saved synthetic memories.
- Relevant preferences and interaction history.

When Gemini is enabled, it generates natural-language first-person responses. Otherwise, the built-in Python fallback generates predefined responses based on behavioural characteristics.

### 3.5 User Memory Management

Maintain reusable preferences and information associated with each synthetic persona.

The memory system supports:

- Manually saving user preferences.
- Storing answers to research questions.
- Extracting reusable memories from pasted interaction notes using Gemini.
- Generating AI summaries of saved memories.
- Reusing relevant memories during subsequent simulated interviews.

This helps maintain consistency across interactions with the same synthetic persona.

### 3.6 Multi-Agent Research Workflow

Coordinate multiple Python-based research operations through an integrated workflow.

The workflow combines:

- Persona information.
- Behavioural characteristics.
- Psychology attributes.
- Synthetic text feedback.
- Sentiment analysis.
- Personalised recommendations.

This integrated workflow is Python-first and does not require Gemini API calls.

### 3.7 Text Feedback and Sentiment Analysis

Generate fictional product feedback based on persona behaviour.

The application also includes a transparent, lexicon-based sentiment analyser that classifies feedback as:

- Positive
- Negative
- Neutral

Sentiment scores are calculated using predefined positive and negative word sets.

This component is rule-based rather than LLM-powered.

### 3.8 Personalised Recommendations

Generate product or category recommendations using:

- Persona interests.
- Budget level.
- Behavioural characteristics.
- Price sensitivity.
- Previously saved preferences.

Recommendations are generated using Python-based rules and saved synthetic memory.

### 3.9 Product Experiment Simulation

Run product experiments with multiple synthetic users.

Users can configure an experiment, select features, and provide research questions.

The system generates:

- Synthetic interview responses.
- Feature-level ratings.
- Behaviour and psychology information.
- Personalised recommendations.
- Simulated user journey information.
- Optional Gemini-generated experiment insights.

Gemini insights analyse simulated outputs and identify possible patterns, opportunities, limitations, and questions for real-user validation.

### 3.10 Experiment Analytics and Comparison

Explore experiment results through interactive analytics.

Available analysis includes:

- Average feature ratings.
- Behaviour-versus-feature comparisons.
- Rating distributions.
- Age and budget distributions.
- Experiment history.
- Comparison of selected experiments.
- Gemini-powered experiment comparison insights.

### 3.11 Real User Validation

Provides a separate research area for working with real-user validation information.

This is important because synthetic research outputs should eventually be compared with actual feedback from users.

### 3.12 Reports and Data Export

The application supports:

- CSV downloads.
- JSON experiment exports.
- PDF experiment reports.
- Experiment comparison CSV exports.
- Analytics visualisations.

---

## 4. Large Language Model (LLM) Integration

A major component of Synthetic User Lab is its integration with the **Google Gemini API**.

The application uses Google's `google-genai` Python SDK to communicate with Gemini models.

### API integration

The application creates a Gemini client using the API key stored in Streamlit secrets.

The central integration uses:

```python
from google import genai

client = genai.Client(api_key=api_key)

response = client.models.generate_content(
    model=model,
    contents=prompt
)

generated_text = response.text
```

The model can be configured through the `GEMINI_MODEL` setting. The application has a default model configured in its code.

### Where Gemini is used

| Application feature    | Gemini's role                                          |
| ---------------------- | ------------------------------------------------------ |
| Persona generation     | Creates enriched fictional personas                    |
| Behaviour mapping      | Generates detailed behavioural hypotheses              |
| Psychology profile     | Produces explanatory consumer decision profiles        |
| Synthetic interviews   | Generates natural-language interview responses         |
| User memory extraction | Extracts reusable preferences from interaction notes   |
| Memory summarisation   | Summarises saved synthetic memories                    |
| Experiment analysis    | Identifies patterns and possible product opportunities |
| Experiment comparison  | Analyses differences across selected experiments       |

### How the LLM workflow operates

1. The user selects an AI-enabled feature.
2. The application gathers the relevant persona, research context, question, or experiment data.
3. A structured prompt is constructed in Python.
4. The prompt is sent to the Gemini API using the configured model.
5. Gemini generates a response.
6. The application processes the response and displays or stores the result.
7. Where applicable, the application validates structured JSON output and uses Python fallback logic if generation fails.

### Hybrid AI and rule-based architecture

Not every application operation requires an LLM call.

The application deliberately combines two approaches:

**LLM-powered operations**

- Context-aware text generation.
- Enriched persona creation.
- Synthetic interview responses.
- AI-generated behavioural and psychology profiles.
- Memory extraction and summarisation.
- Experiment insights and comparisons.

**Python-based operations**

- Basic persona generation.
- Behaviour mapping rules.
- Feature rating simulation.
- Synthetic text feedback templates.
- Lexicon-based sentiment analysis.
- Personalised recommendation rules.
- Analytics calculations and visualisations.
- PDF, CSV, and JSON generation.
- Multi-agent research orchestration.

This hybrid design keeps the application functional even when Gemini is not configured or an API request fails.

---

## 5. System Architecture

The application follows a modular architecture.

```text
                 USER
                   |
                   v
          STREAMLIT WEB INTERFACE
                   |
          GOOGLE OIDC LOGIN
                   |
                   v
          APPLICATION CONTROLLER
                   |
          +--------+---------+
          |                  |
          v                  v
    PYTHON MODULES       GEMINI API
          |                  |
          |             LLM RESPONSES
          |                  |
          +--------+---------+
                   |
                   v
           RESEARCH OUTPUTS
                   |
          +--------+---------+
          |                  |
          v                  v
      ANALYTICS          USER MEMORY
          |                  |
          v                  v
     VISUALISATIONS     SAVED PREFERENCES
          |
          v
     REPORT GENERATION
       PDF / CSV / JSON
```

### Architecture components

| Component                | Responsibility                                    |
| ------------------------ | ------------------------------------------------- |
| Streamlit                | User interface and application navigation         |
| Python                   | Simulation logic, processing, and orchestration   |
| Google Gemini API        | AI-based text generation and research insights    |
| Google OIDC              | User authentication                               |
| SQLite / database module | Local application data and memory storage         |
| Plotly                   | Interactive charts and analytics                  |
| ReportLab                | PDF report generation                             |
| CSV and JSON             | Data export and structured experiment information |

---

## 6. Technology Stack

| Technology        | Purpose                                    |
| ----------------- | ------------------------------------------ |
| Python            | Core programming language                  |
| Streamlit         | Web application framework                  |
| Google Gemini API | Large Language Model integration           |
| Google Gen AI SDK | Gemini API communication                   |
| Google OIDC       | Authentication                             |
| SQLite            | Local database storage                     |
| Plotly            | Interactive data visualisation             |
| Pandas            | Data handling, where used                  |
| ReportLab         | PDF report generation                      |
| JSON              | Structured data processing                 |
| CSV               | Experiment data export                     |
| Git and GitHub    | Version control and source-code management |

---

## 7. Project Structure

```text
synthetic-user-lab/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── modules/
│   ├── __init__.py
│   ├── analytics_report.py
│   ├── behavior_mapping.py
│   ├── database.py
│   ├── experiment_config.py
│   ├── feedback_sentiment.py
│   ├── interview.py
│   ├── orchestrator.py
│   ├── persona.py
│   ├── product_testing.py
│   ├── psychology_profile.py
│   ├── real_user_validation.py
│   ├── recommendation.py
│   ├── user_journey.py
│   └── user_memory.py
│
└── .streamlit/
    └── config.toml
```

`app.py` integrates the application interface, Gemini client, and research workflows. The modules folder contains the reusable components of the application.

---

## 8. Installation and Setup

### Prerequisites

- Python 3.9 or a compatible version supported by the installed dependencies.
- Git.
- A Google Gemini API key for AI-powered features.
- Google OAuth credentials for the configured login functionality.

### Step 1: Clone the repository

```bash
git clone https://github.com/MadhuraMeenakshi-gogineni/synthetic-user-lab.git

cd synthetic-user-lab
```

### Step 2: Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\activate
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Streamlit secrets

Create the following local file:

```text
.streamlit/secrets.toml
```

Add your own Google OAuth and Gemini configuration using the secret names and structure expected by the application.

Example of the Gemini settings:

```toml
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
GEMINI_MODEL = "YOUR_SUPPORTED_GEMINI_MODEL"
```

Do not commit this file to GitHub.

### Step 5: Run the application

```bash
streamlit run app.py
```

The application will open in your browser.

---

## 9. Security and Configuration

The application uses Streamlit secrets for sensitive configuration.

Security practices include:

- API keys are not hardcoded into application source code.
- Secrets files are excluded through `.gitignore`.
- Google authentication is handled through Streamlit's authentication functionality.
- Gemini credentials are configured separately from the source code.

Never publish API keys, OAuth client secrets, or other credentials in the repository.

---

## 10. Limitations

Synthetic User Lab is an exploratory research simulation platform, not a replacement for real user research.

Current limitations include:

- Synthetic personas do not represent verified individuals.
- Simulated ratings and feedback are not actual customer opinions.
- LLM outputs may contain inaccuracies or inconsistencies.
- Gemini usage depends on API availability, quotas, and configuration.
- Rule-based simulations are limited by their predefined logic.
- Experiment results should not be interpreted as statistically representative market research.
- Local storage and deployment persistence depend on the configured database environment.

All AI-generated and rule-based outputs should be validated against real user feedback before making important product decisions.

---

## 11. Future Enhancements

Potential future improvements include:

- Integration with additional LLM providers.
- More advanced multi-agent research coordination.
- Improved persona consistency across long-term experiments.
- Persistent cloud database integration.
- Real-user feedback ingestion and comparison.
- Advanced experiment evaluation and statistical analysis.
- Improved prompt evaluation and AI output quality measurement.
- Team collaboration and experiment sharing.
- Enhanced research report generation.

---

## 12. Project Objective

The objective of Synthetic User Lab is to make early-stage product research more accessible through a combination of synthetic user generation, LLM-powered analysis, behavioural simulation, and structured experimentation.

By combining AI-generated insights with transparent rule-based methods, the platform provides an environment for exploring product ideas and preparing better questions for real-world user validation.

---

## Disclaimer

Synthetic User Lab generates fictional personas and simulated research outputs. These outputs must not be presented as real customer interviews, verified user preferences, or actual market research findings.

**Built with Python, Streamlit, and Google Gemini API.**
