# Problem 2 - Job Portal Candidate-Job Matching and Application Assistant

## 1) Problem Statement
A job portal hosts thousands of new job postings daily and millions of candidate profiles. Job seekers struggle to find relevant jobs quickly, while recruiters receive many low-fit applications. Manual search and filtering creates poor user experience and weak match quality.

Current issues:
- Candidates miss suitable jobs because keywords do not match exactly.
- Recruiters spend time screening irrelevant applications.
- Application drop-off is high due to complex or repetitive forms.
- Job recommendations are generic and not personalized enough.

Business impact:
- Lower application completion rate.
- Lower recruiter satisfaction and slower hiring cycles.
- Reduced retention of both candidates and employers on the platform.

## 2) Why Agent-Based Approach Fits
This problem involves continuous matching, profile understanding, job parsing, and adaptive guidance. It benefits from multiple collaborating agents.

Why agents fit:
- Separate agents can parse resumes, understand jobs, score fit, and assist applications.
- Agents can react to profile updates and newly posted jobs in real time.
- Human reviewer can be inserted for sensitive decisions (e.g., shortlist explanations).
- Agent memory enables personalization over time.

Expected outcomes:
- Better candidate-job match precision.
- Higher application completion rate.
- Faster recruiter shortlisting.

## 3) Agent Flow Diagram (Draw.io)
Paste the Mermaid block below into Draw.io (`Arrange -> Insert -> Advanced -> Mermaid`).

```mermaid
flowchart TD
    A[Candidate Profile/Resume Uploaded] --> B[Profile Parsing Agent]
    C[New Job Posted] --> D[Job Parsing Agent]
    B --> E[Skills & Experience Graph Agent]
    D --> E
    E --> F[Match Scoring Agent]
    F --> G{Fit Score >= Threshold?}
    G -- Yes --> H[Recommendation Agent]
    H --> I[Application Assistant Agent]
    I --> J[Form Autofill + Tailored CV/Intro Suggestions]
    J --> K[Submit Application]
    K --> L[Status Tracking Agent]
    G -- No --> M[Gap Analysis Agent]
    M --> N[Upskilling/Alternative Role Suggestions]
    L --> O[Recruiter Feedback Agent]
    O --> P[Continuous Learning Agent]
    P --> F
```

## 4) Tools / LLMs Required

### Core tools
- ATS/job platform backend (custom DB, Greenhouse, Lever integrations)
- Resume parser and document processing pipeline
- Search/vector DB: Elasticsearch/OpenSearch + pgvector/Pinecone
- Messaging/notifications: Email, push notifications, in-app alerts
- Orchestration: LangGraph or Temporal
- Analytics stack: BigQuery/Snowflake + BI dashboard

### LLMs (example stack)
- Semantic matching and explanation model: GPT-4.1
- Fast extraction/ranking support: GPT-4o-mini
- Optional enterprise/local model: Llama 3.1 70B or Mixtral

### Controls
- Bias/fairness checks on recommendations
- Explainability logs for why jobs were recommended
- Human override workflow for recruiter-facing shortlist decisions
