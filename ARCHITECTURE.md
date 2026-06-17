# Architecture Diagram

The Student Success Assistant employs a microservice-based architecture centered around a modern frontend and a machine-learning-infused backend.

```mermaid
graph TD
    %% Define Nodes
    User(("User (Admin/Advisor)"))
    Student(("User (Student)"))
    Frontend["React UI (Vite)"]
    end
    
    subgraph FastAPI Backend Environment
        API["FastAPI App / Router"]
        
        subgraph AI Orchestration Layer
            Pred["Scikit-Learn (Random Forest)"]
            DataManager["Hybrid RAG Manager"]
            Classifier["Classifier Agent"]
            Recommender["Recommender Agent"]
            Judge["Judge Agent"]
            Chatbot["Chatbot Logic"]
        end
    end
    
    Gemini["Google Gemini API\n(Embeddings & Generation)"]

    %% Connections
    User <-->|HTTP/REST (JWT)| Frontend
    Student <-->|HTTP/REST (JWT)| Frontend
    Frontend <-->|HTTP/JSON| API
    
    API <--> SQLite
    API --> Pred
    API --> DataManager
    
    DataManager --> Cache
    DataManager -.->|Read| CSV
    
    API --> Classifier
    API --> Recommender
    API --> Judge
    API --> Chatbot
    
    Classifier <--> Gemini
    Recommender <--> Gemini
    Judge <--> Gemini
    Chatbot <--> Gemini
    DataManager <--> Gemini
```

### Key Components:
- **Client (Frontend):** React SPA using Vite, communicating via JWT-authenticated REST endpoints.
- **Backend Environment (FastAPI):** Python server providing core routing and hosting the **AI Orchestration Layer**. The agents (Classifier, Recommender, Judge, Chatbot) are logical Python modules/functions executed internally by the FastAPI application, not separate deployed microservices.
- **Data Persistence:** SQLite for relational state (Users, Feedback loops, Chats), augmented by CSV static dataset injection.
- **Machine Learning Layer:** Scikit-Learn Random Forest models loaded from `.pkl` files to provide fast, explainable risk prediction.
- **Generative AI Layer:** Google Gemini API utilized extensively for vector embeddings (RAG), text generation, conversational agents, and LLM-as-Judge validation. Fallbacks to local TF-IDF processing exist to prevent downtime when quotas are exceeded.
