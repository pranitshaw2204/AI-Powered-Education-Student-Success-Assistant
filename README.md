# AI-Powered Education Student Success Assistant

The Student Success Assistant is a hybrid multi-agent platform designed to help academic advisors identify at-risk students, retrieve similar historical cases, and generate personalized intervention strategies using Explainable AI and LLM validation. It also includes a robust Student Portal where students can view their academic profile, predicted pass probability, and chat with an AI Success Coach.

## Architecture & Design

Please see the [DESIGN_DOCUMENT.md](./DESIGN_DOCUMENT.md) for design decisions and trade-offs, and [ARCHITECTURE.md](./ARCHITECTURE.md) for the system architecture diagram.

## Setup Instructions

### 1. Prerequisites
- Python 3.9+
- Node.js v16+
- A Google Gemini API Key

### 2. Backend Setup
Navigate to the backend directory and install the requirements:
```bash
cd backend
pip install -r requirements.txt
```

Run the backend server:
```bash
python run.py
```
*The server will start on `http://127.0.0.1:8000`.*

### 3. Frontend Setup
Open a new terminal, navigate to the frontend directory, and install the dependencies:
```bash
cd frontend
npm install
```

Start the Vite development server:
```bash
npm run dev
```
*The UI will typically be accessible at `http://localhost:5173`.*

### 4. Configuration
1. Open the Frontend UI and login as the default Admin (Username: `admin`, Password: `adminpassword`).
2. Navigate to the **Security Settings** tab.
3. Enter your **Google Gemini API Key** to unlock semantic RAG search, LLM multi-agent pipelines, and the Student AI Coach.

*(If a key is not provided, or you run out of API quota, the application degrades gracefully to use TF-IDF keyword matching and template-based interventions offline).*

---

## Access Roles

The system uses Role-Based Access Control (RBAC):
- **Admin/Advisor (`admin`)**: Access to the Advisory Agents Workbench, Urgent Interventions List, User Management, and Feedback Hub.
- **Students (e.g., `STU_MAT_0`)**: Access to their own academic overview, risk predictor visualizations, and the AI Success Coach chatbot.

## Core Features

- **Explainable AI (XAI)**: A Random Forest predictor calculates the pass probability of students while showing exactly *which* features (like high absences or low study time) influenced the risk score the most.
- **Hybrid RAG Search**: Semantically maps current students to historical datasets to find exact precedents.
- **Multi-Agent Interventions**: Generates an actionable intervention plan using Gemini and immediately validates it against safety guidelines using an independent LLM-as-Judge agent.
- **Continuous Feedback Loop**: Advisors can rate interventions (Thumbs Up/Down) and leave explicit comments, closing the loop. Students can view and reply to interventions directly.
