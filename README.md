# ServiceDesk-AI

### An Autonomous Multi-Agent Assistant for Enterprise IT Operations

ServiceDesk-AI is a college mini-project that demonstrates an intelligent IT support workflow using a local knowledge base, custom NLP components, workflow orchestration, and ticket management.

The system is designed to help users troubleshoot common IT issues, retrieve relevant support documentation, create and manage tickets, and escalate issues that require human assistance.

---

## Project Overview

Traditional IT support teams spend significant time handling repetitive issues such as Wi-Fi connectivity, VPN access, account lockouts, software installation, and printer problems.

ServiceDesk-AI provides a first-line support assistant that combines:

- Custom NLP-based intent classification and triage
- BM25-based knowledge retrieval
- LangGraph workflow orchestration
- Optional local Qwen language-model integration
- Ticket lifecycle and conversation management
- Role-based authentication and authorization
- Human-in-the-loop approval workflows
- Audit logging and simulated IT actions

The project is intended for demonstration and academic purposes. It is not a production enterprise help-desk deployment.

---

## Features

| Feature | Description |
|---|---|
| Conversational IT Support | Users can describe IT problems through a chat interface. |
| Intent Classification | Custom NLP components classify user queries and support routing. |
| Knowledge Retrieval | BM25 retrieves relevant content from local troubleshooting documents. |
| Local Qwen Integration | Optional Qwen2.5-3B-Instruct integration can rephrase retrieved responses. |
| Workflow Orchestration | LangGraph coordinates the support workflow. |
| Ticket Management | Tickets can be created, tracked, updated, and resolved. |
| Authentication | JWT-based authentication with password hashing. |
| Role-Based Access Control | Access is managed according to user roles. |
| Approval Workflow | Selected actions can require human approval. |
| Simulated IT Actions | Demonstrates controlled IT action execution without connecting to real enterprise systems. |
| Audit Logging | Records relevant system and administrative events. |
| Knowledge Base | Includes troubleshooting guides for common enterprise IT issues. |

---

## Architecture

A simplified workflow:

```text
User
 |
 v
Frontend Chat Interface
 |
 v
FastAPI Backend
 |
 v
LangGraph Workflow
 |
 +--> Intent Classification and Triage
 |
 +--> Knowledge Retrieval
 |       |
 |       v
 |   BM25 Search
 |       |
 |       v
 |   Local Knowledge Base
 |
 +--> Response Generation
 |       |
 |       +--> Custom Extractive Response
 |       |
 |       +--> Optional Local Qwen Rephrasing
 |
 +--> Ticket / Approval / Action Workflow
 |
 v
Response to User
```

The local Qwen integration is optional. The application can use its custom NLP and retrieval components when Qwen is disabled or unavailable.

---

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| Workflow Orchestration | LangGraph |
| NLP | Custom Naive Bayes and rule-based components |
| Information Retrieval | BM25 |
| Optional Language Model | Qwen2.5-3B-Instruct |
| Local LLM Runtime | llama-cpp-python |
| Database | SQLite, SQLAlchemy |
| Authentication | JWT, bcrypt |
| Data Validation | Pydantic |
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Testing | pytest, FastAPI TestClient |

---

## Project Structure

```text
ServiceDesk-AI/
├── backend/
│   ├── app/
│   │   ├── db/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── services/
│   │   │   ├── actions/
│   │   │   ├── intent_engine/
│   │   │   ├── llm_providers/
│   │   │   ├── nlp/
│   │   │   ├── rag/
│   │   │   └── workflow/
│   │   ├── utils/
│   │   ├── config.py
│   │   └── main.py
│   └── requirements.txt
│
├── frontend/
│   ├── index.html
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
│
├── data/
│   ├── config/
│   ├── eval/
│   ├── index/
│   ├── knowledge_base/
│   ├── models/
│   └── training/
│
├── docs/
├── tests/
├── scripts/
├── reports/
├── .env.example
├── .gitignore
├── MENTOR_DEMO.md
├── LICENSE
└── README.md
```

---

## Prerequisites

- Python 3.11 or later
- Git
- pip

For optional local Qwen inference:

- A compatible GGUF model file
- `llama-cpp-python`
- Sufficient system RAM and, if using GPU acceleration, compatible CUDA and build configuration

---

## Installation

### 1. Clone the repository

```powershell
git clone https://github.com/Er-Devanshi/ai-it-support-service-desk.git
cd ai-it-support-service-desk
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

Activate it in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can use the environment's Python executable directly instead of changing your execution policy.

### 3. Install backend dependencies

```powershell
pip install -r backend\requirements.txt
```

### 4. Configure environment variables

Copy the example configuration:

```powershell
Copy-Item .env.example .env
```

Review `.env` and update settings where required.

**Do not commit your actual `.env` file or secret keys.**

---

## Running the Backend

From the repository root:

```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The backend will be available at:

- API: `http://127.0.0.1:8000`
- Swagger documentation: `http://127.0.0.1:8000/docs`
- OpenAPI schema: `http://127.0.0.1:8000/openapi.json`

---

## Running the Frontend

Open the frontend HTML file in your browser:

```powershell
Start-Process ..\frontend\index.html
```

Make sure the backend is running before using chat, authentication, or ticket features.

---

## Optional: Local Qwen Integration

ServiceDesk-AI includes an optional local Qwen provider:

```text
backend/app/services/llm_providers/qwen_local.py
```

The integration uses **Qwen2.5-3B-Instruct** in GGUF format through `llama-cpp-python`.

The model is used for response rephrasing. It is not trained from scratch as part of this project.

### Configuration

The relevant environment variables are:

| Variable | Purpose |
|---|---|
| `QWEN_ENABLED` | Enables or disables local Qwen inference |
| `QWEN_MODEL_PATH` | Absolute path to the local GGUF model |
| `QWEN_N_THREADS` | Number of CPU threads |
| `QWEN_MAX_TOKENS` | Maximum generated response length |
| `QWEN_TEMPERATURE` | Generation temperature |
| `QWEN_TIMEOUT` | Configured inference timeout |

Example configuration:

```env
QWEN_ENABLED=true
QWEN_MODEL_PATH=C:/Users/your-user/models/qwen2.5-3b-instruct-q4_k_m.gguf
```

Use the actual path to your downloaded model.

The GGUF model file is large and is not included in this repository. Download it separately from the official Qwen model collection on Hugging Face.

GPU acceleration depends on the installed `llama-cpp-python` build and the available CUDA environment. CPU inference may also be used.

If Qwen is disabled or unavailable, the application can fall back to its extractive response path.

---

## Knowledge Base and Retrieval

The project contains local IT troubleshooting documents under:

```text
data/knowledge_base/
```

Examples include:

- Wi-Fi and wireless networking
- VPN and remote access
- Account lockout and security
- MFA authentication
- Printer troubleshooting
- Outlook and email issues
- Software installation and licensing
- Hardware and peripherals
- Computer performance

The retrieval pipeline uses BM25 ranking to identify relevant knowledge-base content.

The project also contains local retrieval index and evaluation data under `data/index/` and `data/eval/`.

---

## Testing

Run the test suite from the repository root:

```powershell
python -m pytest tests/ -v
```

Tests cover application components and API workflows.

Test results may depend on the current environment and optional native dependencies. Run the tests locally to verify the latest code.

---

## Security and Limitations

- IT actions are simulated; no real enterprise directory or infrastructure is connected.
- The project is an academic prototype, not a production-ready help desk.
- Local Qwen inference requires a separately downloaded model and compatible runtime.
- Model performance depends on hardware and inference configuration.
- Knowledge retrieval is based on BM25 lexical ranking; it does not inherently provide semantic embedding search.
- Production deployment would require additional security, monitoring, rate limiting, HTTPS, and operational configuration.

---

## Future Scope

Potential improvements include:

- Adaptive troubleshooting with branching diagnostic questions
- Recurring incident detection across related tickets
- Resolution verification after a suggested fix
- Improved semantic or hybrid retrieval
- Production deployment and containerization
- Enhanced ticket analytics and monitoring

---

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.