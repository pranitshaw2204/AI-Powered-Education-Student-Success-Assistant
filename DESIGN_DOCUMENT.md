# Design Document

## 1. High-Level Architecture

The Student Success Assistant is a multi-agent system composed of a modern React frontend and a Python FastAPI backend. It utilizes a hybrid retrieval-augmented generation (RAG) system, an internal SQLite database for logging and authorization, and the Google Gemini API for powerful language modeling and high-dimensional semantic embeddings.

Please see [ARCHITECTURE.md](./ARCHITECTURE.md) for a detailed diagram of the system graph.

## 2. Design Decisions & Technology Choices

### Frontend
- **React + Vite**: Chosen for fast development, hot-module replacement, and lightweight bundling. It avoids heavy Create-React-App overhead.
- **Vanilla CSS + Glassmorphism**: We deliberately avoided complex UI libraries (like Tailwind or Material UI) in favor of Vanilla CSS using modern glassmorphism design trends. This allows absolute styling freedom while maintaining a premium, distinctive aesthetic that relies on backdrop-filters and semi-transparent layers.

### Backend Microservice
- **FastAPI**: Selected over Flask or Django for its native asynchronous capabilities, automatic Swagger UI documentation, and strict data validation via Pydantic. It's incredibly well-suited to handling long-polling ML and LLM API requests.
- **Scikit-Learn (XGBoost / Random Forest Classifier)**: Used for the offline risk-predictor model. 
  - *Metrics:* The model achieves exceptionally strong performance on the student performance dataset (**Accuracy: 98.0%**, **Precision: 97.8%**, **Recall: 99.6%**, **F1 Score: 98.7%**, **ROC-AUC: 0.998**). 
  - *Why not deep learning (e.g., Neural Networks)?* Neural networks require larger datasets and act as "black boxes." Tree-based models (like XGBoost/Random Forests) operate effectively on smaller, structured tabular data and natively expose local feature importance, fulfilling our "Explainable AI (XAI)" requirement directly out of the box.

### Agents & Generative AI Stack
- **Google Gemini API**:
  - We use Gemini for embeddings (`text-embedding-004` or similar) and text generation (`gemini-1.5-flash` or `gemini-pro`).
  - *Why Gemini over Hugging Face Serverless API?* While Hugging Face was considered (and originally prototyped), the free serverless tier suffers from severe cold starts, strict model loading limits, and inconsistent reliability. The Gemini API offers a highly robust developer tier, larger context windows, and exceptional adherence to complex JSON-formatting instructions vital for our multi-agent pipelines.
- **Hybrid Search**: We combine semantic embeddings (via Gemini) with keyword search (TF-IDF vectorizer). 
  - *Why not purely vector search?* Vector embeddings capture semantics but often miss exact substring matches (e.g., specific course codes or exact failure counts). TF-IDF ensures keyword precision while Gemini guarantees conceptual retrieval. Furthermore, TF-IDF acts as a fully offline fallback if the Gemini API quotas are exhausted.

### Multi-Agent Advisory Workflow
The system employs a specific chained agent workflow for robust intervention planning:
1. **Classifier**: Ingests raw data and determines baseline academic risk.
2. **Recommender**: Uses historical cases retrieved from the RAG subsystem as few-shot examples to draft realistic, proven intervention strategies.
3. **LLM-as-Judge**: Independently evaluates the generated intervention for safety, clarity, and actionability before the response ever reaches the user.
  - *Why an LLM-as-Judge?* Hallucinations in educational and mental health interventions are high-risk. A distinct judge agent enforces strict guardrails that cannot be easily bypassed by the primary generating agent.

## 3. Comprehensive Trade-offs and Scalability Considerations

Below is an exhaustive list of architectural decisions, what we used, what alternatives were considered, and exactly why those alternatives were rejected for this POC.

### 1. Machine Learning Model (XAI)
- **Decision:** Scikit-Learn XGBoost / Random Forest.
- **Alternatives:** Deep Learning (Neural Networks), Logistic Regression.
- **Why Alternatives Rejected:** Deep Learning requires massive datasets (100k+ records) to prevent overfitting, whereas our dataset is ~1,000 rows. More importantly, Neural Networks act as a "black box." The core requirement was "Explainable AI" so advisors trust the system; Tree-based models natively provide local feature importance out of the box. Logistic Regression is explainable but lacks the non-linear capacity to capture complex feature interactions (e.g., high absences + low study time compounding).

### 2. Generative AI Provider
- **Decision:** Google Gemini API.
- **Alternatives:** Local Open-Source LLMs (Llama 3), Hugging Face Serverless API.
- **Why Alternatives Rejected:** Hosting local models (like Llama-3-8B) requires heavy GPU compute which violates the "lightweight POC" constraint. Hugging Face Serverless API was originally prototyped but suffered from severe cold starts, strict payload limits, and unreliable JSON adherence. Gemini provided a generous free tier, larger context windows for RAG, and near-perfect JSON extraction crucial for the multi-agent pipeline.

### 3. Vector Search Engine
- **Decision:** FAISS (In-Memory) with local Pickle caching.
- **Alternatives:** Dedicated Vector Databases (Pinecone, Qdrant, Milvus, pgvector).
- **Why Alternatives Rejected:** A standalone Vector DB introduces unnecessary network latency, API configuration overhead, and DevOps complexity. Since the POC only processes ~1,000 student records, a FAISS index easily fits into a few megabytes of RAM and executes similarity searches in milliseconds locally. (A Vector DB becomes mandatory around the 50,000+ record threshold).

### 4. RAG Architecture
- **Decision:** Hybrid Search (TF-IDF Keyword Matching + Semantic Embeddings).
- **Alternatives:** Pure Semantic Vector Search.
- **Why Alternatives Rejected:** Semantic search understands concepts but struggles with exact substring matches (e.g., searching specifically for "STU_MAT_12" or exactly "3 failures"). Adding TF-IDF guarantees exact keyword retrieval. Furthermore, TF-IDF acts as a fully offline fallback: if the Gemini API rate limits are exceeded, the application gracefully degrades to keyword matching rather than crashing entirely.

### 5. Backend Framework
- **Decision:** FastAPI (Python).
- **Alternatives:** Django, Flask, Express.js (Node).
- **Why Alternatives Rejected:** Django is too monolithic and heavy for an API-only microservice. Flask lacks native async support. Express.js splits the stack (forcing ML models to run in Python while routing in Node). FastAPI natively supports Python ML libraries, provides out-of-the-box async I/O (essential for long LLM network calls), and utilizes Pydantic for strict schema validation.

### 6. Relational Database
- **Decision:** SQLite.
- **Alternatives:** PostgreSQL, MySQL, MongoDB.
- **Why Alternatives Rejected:** Setting up PostgreSQL/MySQL requires Docker or cloud instances, increasing friction for reviewers trying to run the POC. SQLite is self-contained in a single file and perfectly adequate for storing lightweight feedback logs and user hashes. (For production deployment with high-concurrency writes, PostgreSQL is the immediate next step).

### 7. Authentication
- **Decision:** Custom JWT Bearer Auth built natively in FastAPI.
- **Alternatives:** OAuth2, Auth0, Firebase Auth.
- **Why Alternatives Rejected:** Integrating Auth0 or Firebase requires third-party accounts, external API keys, and internet access just to log in. For a POC requiring a rigid 2-role system (Admin vs Student), a hand-rolled local JWT solution allows reviewers to instantly test both roles without registering external accounts.

### 8. Frontend Framework & Styling
- **Decision:** React (Vite) with Vanilla CSS (Glassmorphism).
- **Alternatives:** Next.js (SSR), Create-React-App (CRA), Tailwind CSS, Material UI.
- **Why Alternatives Rejected:** CRA is deprecated and extremely slow compared to Vite. Next.js Server-Side Rendering is overkill because the app doesn't require SEO; it sits behind a login screen. Tailwind CSS and MUI enforce rigid design paradigms that would have made achieving the bespoke, highly-visual "Glassmorphism" aesthetic much more difficult and bloated. Vanilla CSS ensured absolute pixel-perfect control over the premium UI.
