<div align="center">

# 🧬 GenomeAI

### *Next-Generation AI Framework for Genomic Disease Prediction & Variant Analysis*



[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.2%2B-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org)
[![TensorFlow](https://img.shields.io/badge/TensorFlow-2.16%2B-FF6F00?style=for-the-badge&logo=tensorflow&logoColor=white)](https://tensorflow.org)
[![React](https://img.shields.io/badge/React-19.0-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%2B-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://postgresql.org)
[![Supabase](https://img.shields.io/badge/Supabase-PostgreSQL-3ECF8E?style=for-the-badge&logo=supabase&logoColor=white)](https://supabase.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)
<br/>

[Key Features](#-key-features) • [Clinical LIS & VCF Workspace](#-clinical-lis--vcf-variant-workspace) • [Architecture](#-architecture) • [AI Models](#-ai-models) • [API Docs](#-api-documentation) • [Demo Accounts & Usage](#-usage-guide)

</div>

> [!WARNING]
> **RESEARCH & INVESTIGATIONAL USE ONLY — NON-DIAGNOSTIC NOTICE**
> GenomeAI is an investigational software platform developed exclusively for computational genomics research and educational decision-support. It is **not** an FDA-cleared, CE-marked, or IVD-certified medical device. All patient records, medical record numbers (MRNs), and demonstration VCF panels included in this repository are **entirely fictional**. Computational risk predictions, automated ACMG/AMP tiers, and AI assistant insights must **never** be used as the sole basis for clinical diagnosis, patient management, or therapeutic intervention. Independent confirmatory testing and review by a board-certified molecular geneticist or pathologist are strictly required.

---

## 📑 Table of Contents

- [📌 Project Overview](#-project-overview)
- [✨ Key Features](#-key-features)
- [🔬 Clinical LIS & VCF Variant Workspace](#-clinical-lis--vcf-variant-workspace)
- [🏗️ Architecture](#️-architecture)
- [📂 Folder Structure](#-folder-structure)
- [🔄 Workflows](#-workflows)
- [🛠️ Technology Stack](#️-technology-stack)
- [🤖 AI Models](#-ai-models)
- [📊 Dataset & Data Pipeline](#-dataset--data-pipeline)
- [📡 API Documentation](#-api-documentation)
- [👥 Authentication & Demo Accounts](#-authentication--demo-accounts)
- [🖼️ Screenshots](#️-screenshots)
- [⚙️ Installation](#️-installation)
- [🚀 Usage Guide & Demonstration Walkthrough](#-usage-guide)
- [📈 Performance Benchmark](#-performance-benchmark)
- [🧪 Testing & Quality Assurance](#-testing)
- [⭐ Project Highlights](#-project-highlights)
- [🔮 Future Improvements](#-future-improvements)
- [🧩 Challenges Faced](#-challenges-faced)
- [🎓 Learning Outcomes](#-learning-outcomes)
- [🤝 Contributing](#-contributing)
- [📜 License](#-license)
- [📬 Contact & Author](#-contact--author)
- [🙏 Acknowledgements](#-acknowledgements)

---

## 📌 Project Overview

### The Genomic Data Challenge
Modern next-generation sequencing (NGS) produces billions of nucleotide base pairs daily. Translating raw genomic data into accurate, actionable, and interpretable clinical intelligence presents two foundational bottlenecks:
1. **Biological Sequence Context**: Traditional bioinformatic pipelines rely on static catalog lookups that fail to recognize complex contextual sequence motifs, non-linear regulatory patterns, and novel Single Nucleotide Variants (SNVs).
2. **Clinical Workflow Disconnect**: Bioinformatic pipelines often produce isolated, massive VCF files detached from patient history, lab requisition metadata, structured prioritization rules (such as ACMG/AMP criteria), and tamper-evident audit trails.

### The GenomeAI Solution
**GenomeAI** unifies cutting-edge genomic foundation models with an enterprise-grade **Clinical Laboratory Information System (LIS)** and **VCF Variant Interpretation Workspace**:
- **Dual Analytical Engines**:
  - **Genomic Deep Learning Sequence Predictor**: Treats DNA sequences as a biological language, leveraging 1D Convolutional Neural Networks (1D-CNN), Bidirectional LSTMs (Bi-LSTM), and fine-tuned Genomic Transformers (`InstaDeepAI/nucleotide-transformer-v2-50m-multi-species`) with SHAP feature attribution.
  - **Clinical VCF Workspace & Prioritization Engine**: Ingests standard VCF 4.2 sequence files, matches variants against curated ClinVar knowledgebases, and executes deterministic waterfall prioritization rules (R1–R10) aligned with ACMG/AMP standards.
- **Auditable Case Management**: Generates immutable case snapshots (`CASE-YYYY-NNNN`), computes SHA-256 integrity checksums for stored VCF files, records full audit history, and renders standalone, print-ready clinical reports.
- **Contextual Genomic AI Assistant**: Embeds domain-grounded conversational AI that incorporates patient clinical indications and matched variant evidence while enforcing strict non-diagnostic guardrails.

```
Raw DNA / VCF 4.2 ──► Validation & Parsing ──► AI Prediction & ACMG Prioritization ──► Case Ledger & SHA-256 Storage ──► Standalone Clinical Report
```

### Real-World Applications
- **Clinical Laboratory Support**: Assisting molecular geneticists in triaging variants of uncertain significance (VUS) and prioritizing high-confidence pathogenic alleles.
- **Hereditary Disease Screening**: Identifying disease-associated variants across hereditary cancer (BRCA1/2), Lynch syndrome (MLH1/MSH2), familial hypercholesterolemia (LDLR), and cardiomyopathy (MYH7).
- **Precision Medicine & Research**: Accelerating biomarker discovery and cross-architecture genomic model benchmarking.

### Target Personas
- **Molecular Pathologists & Geneticists**: Triage VCF variant calls, review ACMG criteria, annotate findings, and generate auditable case reports.
- **Bioinformaticians & AI Researchers**: Benchmark multi-architecture deep learning models against sequence windows and evaluate SHAP feature attributions.
- **Laboratory Directors & Quality Officers**: Maintain tamper-evident case ledgers, patient directories, and verify multi-tenant isolation.

---

## ✨ Key Features

| Feature | Category | Description |
| --- | --- | --- |
| 🧬 **VCF 4.2 File Intake & Parsing** | Variant Engine | Strict streaming validation of standard VCF files up to 10 MiB with GRCh38/hg38 reference genome checks. |
| 🎯 **Automated ACMG/AMP Prioritization** | Clinical Rules | Deterministic R1–R10 waterfall rule engine categorizing variants into Tier 1 (Pathogenic), Tier 2, Tier 3 (VUS), and Tier 4 (Benign). |
| 🗂️ **Clinical Patient Directory** | LIS Core | Multi-tenant patient directory with MRN, clinical indications, demographics, and linked demonstration panels. |
| 📑 **Immutable Case Ledger** | LIS Core | Unique sequential `CASE-YYYY-NNNN` identifier assignment, immutable report snapshots, and queryable history. |
| 🔒 **Tamper-Evident VCF Storage** | Security | Ingested VCF files stored on disk with SHA-256 cryptographic hashes verified upon every download. |
| 📄 **Standalone Case Reports** | Reporting | Clean, print-ready `/report/:caseId` view displaying patient demographics, variant tables, quality metrics, and disclaimers. |
| 💬 **Contextual Genomic Assistant** | AI Assistant | Domain-grounded assistant powered by Google Gemini (with deterministic rule fallback) aware of active case context. |
| 👥 **Multi-Tenant RBAC** | Security | Role-Based Access Control with JWT bearer tokens for Admin, Clinician, and Researcher user roles. |
| 🧬 **DNA Sequence Upload & FASTA** | Deep Learning | Direct sequence input supporting raw strings, multiline FASTA, and case-insensitive IUPAC nucleotide handling. |
| ✅ **Sequence Validation & Tokenization** | Preprocessing | Strict nucleotide verification `[A, T, G, C, N]` with position-specific error handling and integer encoding. |
| 🔍 **SNV Mutation Detection** | Variant Analysis | SNV extraction comparing query sequences against consensus wild-types with impact scoring. |
| 🧠 **Multi-Model Inference Engine** | Deep Learning | Switch seamlessly between **1D-CNN** (< 12 ms), **Bi-LSTM** (~28 ms), and **Nucleotide Transformer** (~140 ms). |
| 💡 **Explainable AI (SHAP)** | XAI | Batched perturbation attribution identifying top-contributing nucleotide positions across sequence windows. |
| 📊 **Dataset Analytics & Metrics** | Analytics | Real-time GC content statistics, sequence length distributions, and multi-class probability metrics. |
| 📄 **PDF Clinical Synthesis** | Reporting | Automated ReportLab PDF generator creating clinical summaries with probability charts and disclaimers. |
| 🛡️ **Defensive Security & Sanitization** | Security | Enforced payload limits (10 MiB VCF, bounded sequence lengths), CORS restrictions, and SQL parameterization. |

---

## 🔬 Clinical LIS & VCF Variant Workspace

The **Clinical LIS & VCF Variant Workspace** provides an end-to-end laboratory informatics pipeline designed to simulate a real-world molecular pathology interpretation workflow:

```mermaid
graph LR
    P[👤 Patient Directory] -->|Select Patient & Linked VCF| W[🔬 Variant Workspace]
    U[📤 Upload Custom VCF] -->|Max 10 MiB| W
    W -->|Syntax & Header Check| V[✅ VCF 4.2 Streaming Validator]
    V -->|GRCh38 Coordinates| A[🧬 ClinVar & Annotation Engine]
    A -->|R1-R10 Waterfall Rules| T[🎯 ACMG/AMP Tiering Engine]
    T -->|Display Results| R[📊 Interactive Variant Table]
    R -->|Consult Case Context| C[💬 Genomic AI Assistant]
    R -->|Save Case| L[(📑 Immutable Case Ledger)]
    L -->|Generate Snapshot & SHA-256| S[🗄️ Case Report Snapshot & Stored VCF]
    S -->|Open Direct URL| D[📄 Standalone Clinical Report]
```

### 1. Patient Directory & Demo Profiles
GenomeAI includes 9 pre-configured fictional clinical profiles across diverse clinical indications:
- **Marcus Thorne** (`PAT-2026-0002`): Severe hypercholesterolemia, tendon xanthomas (Linked panel: `demo_familial_hypercholesterolemia.vcf`).
- **Eleanor Vance** (`PAT-2026-0001`): Early-onset bilateral breast cancer family history (Linked panel: `demo_hereditary_cancer.vcf`).
- **Sophia Patel** (`PAT-2026-0003`): Suspected Lynch syndrome / Colorectal screening (Linked panel: `demo_lynch_syndrome.vcf`).
- **Lucas Bennett** (`PAT-2026-0004`): Cystic fibrosis carrier screening (Linked panel: `demo_cystic_fibrosis.vcf`).
- **Aria Montgomery** (`PAT-2026-0005`): Hypertrophic cardiomyopathy screening (Linked panel: `demo_cardio_myopathy.vcf`).

### 2. Prioritization & Waterfall Logic (R1–R10)
Variants are prioritized using an automated 10-rule deterministic waterfall aligned with clinical reporting guidelines:
1. **R1 (Pathogenic & High Impact)**: Known pathogenic/likely-pathogenic ClinVar annotation combined with high structural impact (frameshift, stop-gain, essential splice site) $\rightarrow$ **Tier 1 (Pathogenic)**.
2. **R2 (ClinVar Confirmed Pathogenic)**: Consistent pathogenic submissions without conflicting benign evidence $\rightarrow$ **Tier 1 (Pathogenic)**.
3. **R3 (Novel High Impact in Actionable Gene)**: Truncating or splice mutation in an established disease gene (e.g., BRCA1, LDLR, CFTR) $\rightarrow$ **Tier 2 (Likely Pathogenic)**.
4. **R4 (ClinVar Likely Pathogenic)**: Multiple supportive submissions $\rightarrow$ **Tier 2 (Likely Pathogenic)**.
5. **R5 (Conflicting Evidence / Novel Moderate)**: Inconsistent clinical significance or missense in conserved domain $\rightarrow$ **Tier 3 (VUS - Variant of Uncertain Significance)**.
6. **R6–R10 (Benign / Modifier / Intronic)**: High population frequency (>1% gnomAD), synonymous, or deep intronic variants without splice alteration $\rightarrow$ **Tier 4 (Benign / Likely Benign)**.
*Note: Any variant with contradictory submissions or borderline quality flags automatically receives a **Review High** or **Manual Review Required** indicator.*

### 3. Immutable Case Persistence & SHA-256 Storage
When a case is saved:
- The system generates an official ID: `CASE-YYYY-NNNN` (e.g. `CASE-2026-0082`).
- A complete, immutable snapshot of the patient demographics, variant evaluations, prioritization tiers, and user notes is stored in the database.
- The associated VCF file is persisted to disk in `data/vcf_storage/` and ## 🏗️ Architecture

GenomeAI employs a decoupled, multi-tiered enterprise architecture with two specialized engines:
1. **Genomic Deep Learning Sequence Predictor**: High-throughput inference pipeline running 1D-CNN, Bi-LSTM, and fine-tuned Transformer models with batched SHAP attributions.
2. **Clinical LIS & VCF Interpretation Engine**: End-to-end variant ingestion, streaming VCF 4.2 validation, ClinVar evidence matching, deterministic ACMG/AMP prioritization, case snapshot persistence, and SHA-256 verified VCF storage.

```mermaid
graph TD
    User([👤 User / Clinician / Pathologist]) -->|HTTP / SPA| Frontend[💻 React 19 Frontend - Vite / Recharts]
    
    subgraph REST API & Security Gateway
        Frontend -->|OAuth2 Bearer Token / REST| Backend[🚀 FastAPI Gateway - backend/main.py]
        Backend --> Auth[🔐 JWT Authentication & RBAC]
    end

    subgraph Engine A: Deep Learning Sequence Predictor
        Backend --> SeqRouter[📡 /predict & /report Routes]
        SeqRouter --> Val[✅ Sequence Validation & Pydantic Schema]
        Val --> Tok[🔢 Tokenizer - A=0, T=1, G=2, C=3, N=4]
        Tok --> ModelSelect{Model Selector}
        ModelSelect -->|1D-CNN| CNNPredictor[🧠 1D-CNN Predictor]
        ModelSelect -->|Bi-LSTM| LSTMPredictor[🔁 Bi-LSTM Predictor]
        ModelSelect -->|Transformer| TransformerPredictor[⚡ Nucleotide Transformer]
        CNNPredictor --> PredictEngine[🎯 Prediction Engine]
        LSTMPredictor --> PredictEngine
        TransformerPredictor --> PredictEngine
        PredictEngine --> SHAP[💡 Batched SHAP Perturbation Attribution]
        PredictEngine --> MutEngine[🔍 SNV Mutation Classifier]
    end

    subgraph Engine B: Clinical LIS & VCF Workspace
        Backend --> VCFRouter[📡 /variants, /patients, /cases Routes]
        VCFRouter --> VCFVal[✅ VCF 4.2 Streaming Header & Syntax Validator]
        VCFVal --> Annotator[🧬 ClinVar & ACMG Prioritization Engine]
        Annotator --> Waterfall[🎯 R1-R10 Waterfall Classification]
        Annotator --> StorageService[🔒 VCF Storage Service - SHA-256 Hashing]
        Backend --> ChatRouter[📡 /chat Route]
        ChatRouter --> ChatService[💬 Contextual Assistant - Gemini / Grounded Fallback]
    end

    subgraph Data & Storage Tier
        PredictEngine --> SQLiteHist[(🗄️ Prediction History DB)]
        PredictEngine --> PDFGen[📄 ReportLab PDF Generator]
        Waterfall --> LISDB[(🗄️ PostgreSQL / Supabase / SQLite LIS DB)]
        StorageService --> DiskStorage[💾 Persistent VCF Storage - data/vcf_storage/]
    end

    PDFGen -->|Streaming PDF Bytes| Frontend
    LISDB -->|Patient, Case & Ledger Data| Frontend
    DiskStorage -->|SHA-256 Verified VCF| Frontend
```

---

## 📂 Folder Structure

```
GenomeAI/
├── backend/
│   ├── main.py                     # FastAPI server entry point, CORS, routers & startup seed
│   ├── api/
│   │   ├── auth_routes.py          # OAuth2 JWT login & user authentication
│   │   ├── case_routes.py          # Case persistence, ledger history, report snapshots, VCF download
│   │   ├── chat_routes.py          # Domain-grounded contextual AI chatbot API
│   │   ├── patient_routes.py       # Patient directory, clinical indications, demo panel links
│   │   ├── routes.py               # Deep learning inference routes (/predict, /report, /benchmark)
│   │   └── variant_routes.py       # VCF streaming validation, annotation, ACMG tiering, demo fetch
│   ├── ai/                         # Machine learning model training scripts
│   │   ├── cnn_model.py            # 1D-CNN architecture & Keras training loop
│   │   ├── lstm_model.py           # Bi-LSTM architecture & Keras training loop
│   │   ├── transformer_train.py    # PyTorch fine-tuning loop for Nucleotide Transformer
│   │   ├── transformer_dataset.py  # PyTorch Dataset class
│   │   ├── transformer_utils.py    # Epoch training & validation utilities
│   │   ├── data_loader.py          # Training dataset splitter & class weighting
│   │   ├── class_weights.py        # Balanced class weight compute
│   │   ├── evaluate.py             # Classification metrics & confusion matrix
│   │   └── metrics.py              # Training loss/accuracy curve graph generator
│   ├── database/                   # LIS persistence layer
│   │   ├── database.py             # SQLAlchemy session factory (PostgreSQL / SQLite fallback)
│   │   ├── models.py               # Patient, Case, User, Prediction ORM entities
│   │   ├── crud.py                 # Thread-safe database transactions & query filters
│   │   └── migrations/             # Alembic database migration scripts (versions 001, 002)
│   ├── demo_data/                  # Curated demonstration VCF panels (Fictional GRCh38)
│   │   ├── demo_cardio_myopathy.vcf
│   │   ├── demo_cystic_fibrosis.vcf
│   │   ├── demo_familial_hypercholesterolemia.vcf
│   │   ├── demo_hereditary_cancer.vcf
│   │   └── demo_lynch_syndrome.vcf
│   ├── predictor/                  # Single-sample inference predictors
│   │   ├── predictor.py            # Master predictor facade
│   │   ├── cnn_predictor.py        # Optimized 1D-CNN tensor caller
│   │   ├── lstm_predictor.py       # Optimized Bi-LSTM tensor caller
│   │   └── transformer_predictor.py# PyTorch Transformer inference loader
│   ├── preprocessing/             # Genome index & sequence extraction
│   │   ├── dataset_builder.py      # Master dataset preparation script
│   │   ├── dna_tokenizer.py        # Base tokenization rules
│   │   ├── genome_loader.py        # FASTA genome reader
│   │   └── sequence_extractor.py   # Flanking sequence extractor around variant IDs
│   ├── services/                   # Business logic & domain services
│   │   ├── analytics_service.py    # GC content & dataset analytics calculator
│   │   ├── benchmark_service.py    # Multi-model benchmarking suite
│   │   ├── chat_service.py         # Grounded AI assistant with ClinVar context & fallback
│   │   ├── explainability_service.py # Batched SHAP feature attribution
│   │   ├── model_loader.py         # Lazy model loader with error handling
│   │   ├── mutation_analysis.py    # Point mutation detector & classifier
│   │   ├── prediction_history.py   # SQLite persistence & stats aggregator
│   │   ├── report_generator.py     # ReportLab PDF report generator
│   │   ├── variant_annotation_service.py # VCF 4.2 parser, ClinVar matcher & R1-R10 tiering
│   │   └── vcf_storage_service.py  # Persistent disk storage with SHA-256 hashing
│   └── utils/                      # Helper utilities
│       ├── disease_mapper.py       # Integer label to disease name lookup
│       └── tokenizer.py            # Shared token mapping & string sanitization
├── data/                           # Runtime persistence directory
│   └── vcf_storage/                # Managed VCF file store (SHA-256 keyed)
├── datasets/                       # Genomic data storage
│   ├── raw/                        # ClinVar & NCBI raw annotations
│   └── processed/                  # Curated & tokenized CSV datasets
├── frontend/                       # React 19 Frontend Web Application
│   ├── src/
│   │   ├── api/                    # Axios API client (/api/client.js)
│   │   ├── components/             # Reusable UI cards, navbars, & skeletons
│   │   ├── pages/                  # Application views
│   │   │   ├── AdminDashboard.jsx  # System overview, LIS statistics, and service health
│   │   │   ├── CaseHistoryPage.jsx # Auditable case ledger, filter, search, VCF download
│   │   │   ├── ClinicalPredictionPage.jsx # Clinician DNA sequence inference view
│   │   │   ├── PatientDatabasePage.jsx # Multi-tenant patient directory & linked VCF launch
│   │   │   ├── ResearchBenchmarkPage.jsx # Multi-model comparative benchmarking
│   │   │   ├── VariantWorkspacePage.jsx # Interactive VCF intake, tiering, & AI assistant
│   │   │   └── VcfCaseReportPage.jsx # Standalone clinical diagnostic report view (/report/:caseId)
│   │   ├── styles/                 # Modular CSS stylesheets
│   │   ├── App.jsx                 # Client router, navigation, and protected routes
│   │   └── main.jsx                # React DOM entry point
│   ├── package.json                # Frontend dependencies
│   └── vite.config.js              # Vite dev server configuration
├── reports/                        # Training loss/accuracy plot exports
├── scripts/                        # Dataset indexing helper scripts
├── tests/                          # Automated Pytest suite (158 passing tests)
│   ├── test_chat_service.py
│   ├── test_patient_case_persistence.py
│   ├── test_phase3_e2e_reliability.py
│   ├── test_variant_annotator.py
│   ├── test_variant_api.py
│   └── test_vcf_parser.py
├── trained_models/                 # Model checkpoints (.keras / .pth / .db)
├── .gitignore                      # Git exclusion rules
├── alembic.ini                     # Database migration configuration
├── LICENSE                         # MIT License
├── README.md                       # Comprehensive project documentation
├── requirements.txt                # Python backend dependencies
└── start.py                        # Single-command parallel application runner
```

---

## 🔄 Workflows

### Workflow 1: DNA Sequence Deep Learning Inference & Explainability

```mermaid
sequenceDiagram
    autonumber
    actor User as Client / Researcher
    participant App as React Frontend
    participant API as FastAPI Backend
    participant Engine as Model Engine
    participant SHAP as SHAP Attributor
    participant DB as SQLite Storage
    participant PDF as ReportLab PDF Generator

    User->>App: Enter DNA Sequence (201 bp) & Select Model (e.g., CNN)
    App->>API: POST /predict/extended { sequence, model }
    API->>API: Validate input length & sanitize sequence
    API->>Engine: Run single-sample inference
    Engine-->>API: Return disease probabilities & confidence
    API->>SHAP: Compute batched perturbation feature importance
    SHAP-->>API: Return top influential sequence regions
    API->>DB: Persist prediction record in SQLite
    API-->>App: Return complete JSON response
    App->>User: Display Disease Risk, Confidence, & SHAP Charts
    
    opt Export Report
        User->>App: Click "Download PDF Report"
        App->>API: POST /predict/report { sequence, model, patient_name }
        API->>PDF: Generate Clinical Summary PDF
        PDF-->>API: Stream PDF Binary Stream
        API-->>App: Download PDF file (genomeai_prediction_report.pdf)
    end
```

### Workflow 2: Clinical VCF Variant Ingestion, Prioritization & Case Ledger

```mermaid
sequenceDiagram
    autonumber
    actor Clinician as Pathologist / Clinician
    participant App as React Frontend
    participant API as FastAPI Backend
    participant Annotator as Annotation Service
    participant Storage as VCF Storage Service
    participant DB as LIS Database
    participant Chat as Genomic AI Assistant

    Clinician->>App: Open Patient Directory & Select Patient (e.g. PAT-2026-0002)
    Clinician->>App: Click "Analyze Variant Profile" (launches Variant Workspace)
    App->>API: GET /api/variants/demo?panel=demo_familial_hypercholesterolemia.vcf
    API-->>App: Pre-load demo VCF text
    Clinician->>App: Click "Run Variant Pipeline"
    App->>API: POST /api/variants/annotate (Multipart VCF + Patient ID)
    API->>Annotator: Parse VCF 4.2 header, CHROM, POS, REF, ALT
    API->>Annotator: Match against ClinVar & apply R1-R10 Waterfall Rules
    Annotator-->>API: Annotated variants, ACMG Tiers, Quality Metrics
    API-->>App: Return structured JSON results
    App->>Clinician: Render interactive variant table, tiers & review flags

    opt Consult Contextual AI
        Clinician->>App: Ask "Why is LDLR c.662A>G classified as Tier 1?"
        App->>API: POST /api/chat/message (Prompt + active case context)
        API->>Chat: Ground query with ClinVar evidence & patient indications
        Chat-->>API: Response with citations & mandatory non-diagnostic disclaimers
        API-->>App: Display assistant insights
    end

    Clinician->>App: Click "Save Case to History"
    App->>API: POST /api/cases (Patient ID, Variants, Notes, VCF Payload)
    API->>Storage: Persist VCF file to disk & calculate SHA-256 hash
    API->>DB: Store immutable case snapshot & assign CASE-YYYY-NNNN
    DB-->>API: Case confirmed (e.g. CASE-2026-0082)
    API-->>App: Return Case ID & Snapshot
    Clinician->>App: Click "View Report" -> Redirect to /report/:caseId
    App->>API: GET /api/cases/:caseId (Fetch snapshot)
    API-->>App: Return immutable case record
    App->>Clinician: Display clean, print-ready standalone diagnostic report
```

---

## 🛠️ Technology Stack

| Layer | Technologies Used | Purpose |
| --- | --- | --- |
| **Frontend UI** | React 19, Vite, Lucide React | Modern SPA frontend framework & UI iconography. |
| **Data Visualization** | Recharts, Framer Motion | Dynamic disease probability charts & micro-animations. |
| **Backend REST API** | FastAPI, Uvicorn, Pydantic v2 | High-performance asynchronous REST API & schema validation. |
| **Deep Learning** | PyTorch 2.2+, TensorFlow 2.16+ | Foundation Transformer models & 1D-CNN / Bi-LSTM networks. |
| **NLP & Transformers** | HuggingFace `transformers` | Pretrained `InstaDeepAI/nucleotide-transformer-v2-50m-multi-species`. |
| **Bioinformatics** | PyFAIDX, Pandas, NumPy, Scikit-Learn | FASTA genome indexing, sequence slicing, & metrics evaluation. |
| **Database** | Supabase PostgreSQL / SQLAlchemy / Alembic | Serverless cloud PostgreSQL database (with SQLite local fallback). |
| **Document Generation** | ReportLab 4.1+ | Dynamic vector PDF medical report generation. |
| **Environment** | Python 3.10+, PowerShell, Git | Development runtime & version control. |

---

## 🤖 AI Models

<details>
<summary><b>🧠 1D Convolutional Neural Network (1D-CNN)</b> <i>[Click to expand]</i></summary>

<br/>

- **Why it is used**: 1D Convolutions are exceptionally effective at detecting short, localized sequence motifs (such as transcription factor binding sites or splice junctions) regardless of their exact position in the sequence window.
- **Architecture**:
  - `Embedding Layer`: Input dimension 5 (A, T, G, C, N) -> Dense Vector 8.
  - `Conv1D (64 filters, kernel=5)` + Batch Normalization + MaxPool1D(2) + Dropout(0.20).
  - `Conv1D (128 filters, kernel=3)` + Batch Normalization + MaxPool1D(2) + Dropout(0.30).
  - `Conv1D (256 filters, kernel=3)` + GlobalMaxPooling1D() + Dropout(0.40).
  - `Dense (256 units, L2 regularized)` + Softmax Output (8 classes).
- **Advantages**: Blazing fast inference (< 10 ms), low memory footprint, highly effective for localized variant motif detection.
- **Limitations**: Restricted receptive field; cannot easily capture distant interactions between sequence ends.

</details>

<details>
<summary><b>🔁 Bidirectional LSTM (Bi-LSTM)</b> <i>[Click to expand]</i></summary>

<br/>

- **Why it is used**: Recurrent architectures maintain hidden memory states across positions, processing nucleotides in both forward and reverse directions to model long-range sequential context.
- **Architecture**:
  - `Embedding Layer`: Input dimension 5 -> Dense Vector 16.
  - `Stacked LSTM Layer 1`: 64 units (return_sequences=True).
  - `Stacked LSTM Layer 2`: 32 units.
  - `Dense Layer`: 64 ReLU units -> Softmax Output (8 classes).
- **Advantages**: Captures sequential dependencies and directionality across the entire nucleotide window.
- **Limitations**: Sequential processing cannot be easily parallelized on GPU; slightly slower inference times.

</details>

<details>
<summary><b>⚡ Fine-Tuned Nucleotide Transformer (PyTorch)</b> <i>[Click to expand]</i></summary>

<br/>

- **Why it is used**: Leverages transfer learning from InstaDeep's 50M parameter foundation model pre-trained on multi-species genomic assemblies to learn complex contextual representations.
- **Architecture**:
  - `Base Model`: `InstaDeepAI/nucleotide-transformer-v2-50m-multi-species` encoder.
  - `Classification Head`: 8-class linear sequence classification head fine-tuned with AdamW (`lr=2e-4`) and linear warmup schedule.
- **Advantages**: Superior accuracy on complex variants; understands deep evolutionary sequence patterns.
- **Limitations**: Higher computational requirement (~50M parameters); requires GPU acceleration for optimal performance.

</details>

---

## 📊 Dataset & Data Pipeline

GenomeAI utilizes a curated genomic dataset built from **ClinVar** pathogenic variant records mapped against the **NCBI GRCh38.p14** human reference assembly.

```
NCBI GRCh38.p14 Genome + ClinVar Variants ──► Sequence Extractor (201-bp window) ──► Mutated Variant Generation ──► Integer Tokenization
```

### Dataset Statistics

| Metric | Value |
| --- | --- |
| **Total Curated Samples** | 68,527 variants |
| **Target Disease Classes** | 8 major conditions |
| **Window Length** | Exactly 201 nucleotides (variant centered at position 101) |
| **Mean GC Content** | 42.5% |
| **Nucleotide Alphabet** | `A`, `T`, `G`, `C`, `N` (Unknown/Padded) |

### Class Label Distribution

| Label | Target Condition | Sample Count | Percentage |
| --- | --- | --- | --- |
| `0` | Breast Cancer | 12,450 | 18.16% |
| `1` | Lung Cancer | 10,820 | 15.79% |
| `2` | Alzheimer's Disease | 9,140 | 13.34% |
| `3` | Parkinson's Disease | 8,650 | 12.62% |
| `4` | Leukemia | 7,980 | 11.64% |
| `5` | Type 2 Diabetes | 7,210 | 10.52% |
| `6` | Ovarian Cancer | 6,430 | 9.38% |
| `7` | Colorectal Cancer | 5,847 | 8.53% |

---

## 📡 API Documentation

Interactive OpenAPI Swagger docs are available at `http://127.0.0.1:8000/docs` and ReDoc at `http://127.0.0.1:8000/redoc`.

### 1. Clinical LIS & VCF Workspace Endpoints

| Endpoint | Method | Role | Description |
| --- | --- | --- | --- |
| `/api/auth/token` | `POST` | Public | Authenticates credentials (OAuth2 form-data) and issues JWT access token. |
| `/api/auth/me` | `GET` | Authenticated | Retrieves current authenticated user identity, role, and tenant scopes. |
| `/api/patients` | `GET` | Clinician / Admin | Lists registered patient directory with pagination, search, and clinical indication filter. |
| `/api/patients/{id}` | `GET` | Clinician / Admin | Retrieves specific patient dossier, metadata, and linked demonstration VCF panel. |
| `/api/patients` | `POST` | Clinician / Admin | Registers a new clinical patient record with MRN, DOB, gender, and clinical history. |
| `/api/variants/validate` | `POST` | Clinician / Admin | Performs fast streaming header syntax, reference genome (GRCh38), and format checks. |
| `/api/variants/annotate` | `POST` | Clinician / Admin | Ingests VCF (multipart upload up to 10 MiB), matches ClinVar database, and applies R1–R10 ACMG tiering. |
| `/api/variants/demo` | `GET` | Clinician / Admin | Retrieves pre-seeded demonstration panel text by panel filename. |
| `/api/cases` | `POST` | Clinician / Admin | Persists case ledger entry (`CASE-YYYY-NNNN`), records immutable snapshot, and hashes VCF with SHA-256. |
| `/api/cases` | `GET` | Clinician / Admin | Queries paginated, auditable case history ledger with status and search filters. |
| `/api/cases/{case_id}` | `GET` | Clinician / Admin | Retrieves complete immutable case report snapshot for `/report/:caseId`. |
| `/api/cases/{case_id}/download-vcf` | `GET` | Clinician / Admin | Verifies SHA-256 checksum and streams the original uploaded VCF file. |
| `/api/chat/message` | `POST` | Authenticated | Domain-grounded conversational genomic assistant evaluating active case variants and indications. |

### 2. Genomic Deep Learning Sequence Predictor Endpoints

| Endpoint | Method | Role | Description |
| --- | --- | --- | --- |
| `/health` | `GET` | Public | Returns API health status, database connection state, and loaded neural model weights. |
| `/predict` | `POST` | Authenticated | Runs single-sample inference across selected model (CNN, LSTM, Transformer). |
| `/predict/extended` | `POST` | Authenticated | Full diagnostic suite: prediction + mutation classification + batched SHAP explainability. |
| `/predict/report` | `POST` | Authenticated | Synthesizes and streams dynamic ReportLab vector PDF diagnostic report. |
| `/benchmark` | `GET` | Authenticated | Retrieves comparative latency, accuracy, and F1 benchmarks across all architectures. |
| `/analytics` | `GET` | Authenticated | Returns dataset GC distribution, sequence length statistics, and class proportions. |
| `/history` | `GET` | Authenticated | Returns paginated deep learning sequence inference audit records from SQLite. |

<details>
<summary><b>📄 Example API Request & Response (POST <code>/api/variants/annotate</code>)</b> <i>[Click to expand]</i></summary>

<br/>

**POST Request**:
`http://localhost:8000/api/variants/annotate`
*Multipart Form Data: `file=@demo_familial_hypercholesterolemia.vcf`, `patient_id=PAT-2026-0002`*

**JSON Response (200 OK)**:
```json
{
  "total_variants": 1,
  "annotated_variants": [
    {
      "chromosome": "chr19",
      "position": 11200000,
      "reference": "A",
      "alternate": "G",
      "gene": "LDLR",
      "consequence": "missense_variant",
      "clinvar_significance": "Pathogenic",
      "acmg_tier": "TIER_1_PATHOGENIC",
      "priority_score": 95.0,
      "review_flag": "REVIEW_HIGH",
      "rule_applied": "R1_PATHOGENIC_HIGH_IMPACT",
      "filter": "PASS"
    }
  ],
  "quality_summary": {
    "pass_count": 1,
    "fail_count": 0,
    "mean_depth": 48.5,
    "ts_tv_ratio": 2.1
  },
  "tier_summary": {
    "TIER_1_PATHOGENIC": 1,
    "TIER_2_LIKELY_PATHOGENIC": 0,
    "TIER_3_VUS": 0,
    "TIER_4_BENIGN": 0
  }
}
```

</details>

---

## 👥 Authentication & Demo Accounts

GenomeAI provides built-in multi-tenant Role-Based Access Control (RBAC). Upon initial backend startup, the database is automatically seeded with default development accounts:

| Role | Email | Password | Permissions & Intended Workflow |
| --- | --- | --- | --- |
| 🛡️ **Admin** | `admin@genomeai.lab` | `admin123` | System oversight, user administration, service health monitors, full access across all LIS and AI modules. |
| 🩺 **Clinician** | `doctor@genomeai.lab` | `doctor123` | Patient Directory, VCF Variant Workspace, Prioritization Engine, Case Persistence, and Standalone Reports. |
| 🔬 **Researcher** | `researcher@genomeai.lab` | `research123` | Deep Learning Sequence Predictor, SHAP Explainability Heatmaps, Benchmarking Suite, and Dataset Analytics. |

> [!NOTE]
> All accounts are initialized with password hashes generated using `bcrypt` and authenticated via standard OAuth2 JWT bearer tokens (`Authorization: Bearer <token>`). In local development mode, test sessions remain cached in the browser's `localStorage`.

---

## 🖼️ Screenshots

<div align="center">

| Page / Dashboard | Visual Placeholder |
| --- | --- |
| **Home Page** | *(Placeholder: [GenomeAI Modern Hero Section & Particle Visualizer])* |
| **DNA Prediction Page** | *(Placeholder: [Sequence Input Form, Model Switcher, & Confidence Gauge])* |
| **Mutation Analysis Page** | *(Placeholder: [Variant Alignment View & Impact Classification Cards])* |
| **SHAP Explainability View** | *(Placeholder: [Position-Wise Feature Importance Heatmap])* |
| **Dataset Analytics Dashboard**| *(Placeholder: [Recharts GC Content & Disease Distribution Graphs])* |
| **Clinical PDF Report** | *(Placeholder: [ReportLab Formatted Downloadable Medical Report PDF])* |

</div>

---

## 🚀 Quick Start & Local Development Workflow

Running the complete enterprise application—including React frontend, FastAPI APIs, PDF report generation, and database audit logs—is straightforward:

### 🚀 1. Launching GenomeAI (One-Command Startup)

Run either of the following single commands from the root project directory:

```bash
# Option A: NPM
npm start

# Option B: Python
python start.py   # or python run.py
```

This single command automatically launches both services in parallel:
1. **FastAPI Backend**: `http://127.0.0.1:8000` (API Docs at `http://127.0.0.1:8000/docs`)
2. **React Frontend**: `http://localhost:5173` (Vite dev server with `/api` proxying)

### 🛑 2. Stopping GenomeAI

Simply press `Ctrl+C` in your terminal window. All backend and frontend processes will stop automatically.

### 🛠️ 3. Independent Component Execution

Developers can run components independently:

- **FastAPI Backend**:
  ```powershell
  .\venv\Scripts\Activate.ps1
  python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
  ```
- **React Frontend**:
  ```powershell
  cd frontend
  npm run dev
  ```

---

## 🐳 Docker Deployment

GenomeAI includes production-ready Docker support. You can spin up the entire application (React Frontend + FastAPI Backend) using a single command:

```powershell
docker compose up --build
```

---

## ⚙️ Installation

### Prerequisites
- **Python**: `3.10` or higher (Python 3.11 recommended)
- **Node.js**: `v18.0` or higher (for React 19 Frontend)
- **Git**

### Step 1: Clone Repository

```powershell
git clone https://github.com/SuhaniKeni/GenomeAI.git
cd GenomeAI
```

### Step 2: Set Up Virtual Environment

```powershell
# Windows PowerShell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### Step 3: Install Backend Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Copy the example environment configuration template:

```powershell
cp .env.example .env
```

Edit `.env` as needed:
- `DATABASE_URL`: Connection string for PostgreSQL / Supabase. Leave blank or commented out to use the automatic thread-safe SQLite fallback (`trained_models/genomeai_lis.db`).
- `JWT_SECRET_KEY`: Random 256-bit secret string for signing OAuth2 session tokens.
- `GEMINI_API_KEY`: *(Optional)* Google Gemini API key for live LLM responses in the Genomic Assistant. If omitted, the system seamlessly operates in deterministic rule-based fallback mode.

### Step 5: Run Database Migrations

Apply database schema migrations to initialize tables, indexes, and constraints:

```powershell
alembic upgrade head
```

### Step 6: Install Frontend Dependencies

```powershell
cd frontend
npm install
cd ..
```

---

## 🚀 Usage Guide & Demonstration Walkthrough

### Option A: Launch Everything with One Command (Recommended)

Run either of the following from the repository root:

```powershell
python start.py
# or
npm start
```

Both the FastAPI backend (`http://127.0.0.1:8000`) and React frontend (`http://localhost:5173`) will launch concurrently.

### Option B: Launch Services Independently

- **FastAPI REST Backend**:
  ```powershell
  .\venv\Scripts\Activate.ps1
  python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
  ```
- **React Frontend**:
  ```powershell
  cd frontend
  npm run dev
  ```

---

### 🧪 Step-by-Step Clinical Demonstration Walkthrough

Follow this 9-step script to evaluate the full end-to-end clinical workflow using pre-configured demonstration fixtures:

1. **Log In to the Platform**:
   - Navigate to `http://localhost:5173/admin` (or click **Sign In** in the navigation bar).
   - Enter Clinician credentials: `doctor@genomeai.lab` / `doctor123` (or Admin: `admin@genomeai.lab` / `admin123`).
   - The user session token is stored and the navigation menu reveals the **Patient Directory**, **Variant Workspace**, **Case History**, and **Admin Dashboard**.

2. **Explore the Patient Directory (`/patients`)**:
   - Access **Patient Directory** from the sidebar navigation.
   - Use the real-time search bar to filter by name (`Marcus`) or condition (`Hypercholesterolemia`).
   - Select patient **Marcus Thorne** (`PAT-2026-0002`, DOB: 1984-06-12, Male). Review his documented indication: *Severe hypercholesterolemia, tendon xanthomas, strong family history of premature CAD*.

3. **Launch the Variant Workspace (`/variants`)**:
   - Click **Analyze Variant Profile** on Marcus Thorne's card.
   - The **Variant Workspace** opens with Marcus Thorne pre-selected and his linked demonstration panel (`demo_familial_hypercholesterolemia.vcf`) loaded in the workspace buffer.

4. **Execute Automated Pipeline**:
   - Click **Run Variant Pipeline**.
   - The streaming validator checks VCF 4.2 syntax and reference coordinates (GRCh38).
   - The annotation engine queries ClinVar and evaluates the 10-rule waterfall algorithm.

5. **Inspect Prioritized Findings**:
   - The results table renders the prioritized variant: `chr19:11200000 A>G` in the **LDLR** gene.
   - Classification: **Tier 1 (Pathogenic)** | Priority Score: **95.0** | Review Flag: **REVIEW_HIGH**.
   - Quality metrics confirm `PASS` filter status and high read depth.

6. **Consult the Contextual Genomic Assistant**:
   - Open the **Genomic Assistant** drawer.
   - Type: *"Explain why this LDLR mutation is classified as Tier 1 and summarize clinical implications."*
   - The assistant references the active case context, details the missense substitution disruption in LDL receptor function, and reminds the user of mandatory non-diagnostic disclaimers.

7. **Save the Case to the Ledger**:
   - Enter clinical notes in the review box: *"Findings consistent with familial hypercholesterolemia; recommend cascade screening for first-degree relatives."*
   - Click **Save Case to History**.
   - The system computes the SHA-256 hash of the VCF, stores the file securely in `data/vcf_storage/`, creates an immutable case snapshot, and issues sequential case ID `CASE-2026-0082`.

8. **View the Standalone Clinical Report (`/report/:caseId`)**:
   - Click **View Report** on the confirmation dialog (or navigate directly to `http://localhost:5173/report/CASE-2026-0082`).
   - The standalone report displays clean, print-ready styling featuring patient demographics, laboratory accession info, prioritized variant tables, quality metrics, and non-diagnostic disclaimers.

9. **Verify Case History & Audit Ledger (`/cases`)**:
   - Navigate to **Case History** from the sidebar.
   - Locate case `CASE-2026-0082` in the auditable case registry.
   - Click **Download VCF**: The backend recalculates the SHA-256 hash of the stored file on disk, validates it against the database ledger, and streams the original file to your browser.

---

## 📈 Performance Benchmark

| Model Architecture | Accuracy | Precision | Recall | F1 Score | Single Inference Time | Model Size |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **1D-CNN** | 94.2% | 0.941 | 0.942 | 0.941 | **~12 ms** | 1.8 MB |
| **Bi-LSTM** | 92.8% | 0.926 | 0.928 | 0.927 | **~28 ms** | 2.4 MB |
| **Nucleotide Transformer** | **96.5%** | **0.964** | **0.965** | **0.964** | **~140 ms** | ~200 MB |

---

## 🧪 Testing & Quality Assurance

GenomeAI maintains a comprehensive test suite of **158 automated tests** covering bioinformatic parsing, prioritization rules, database transactions, API security, and end-to-end workflow resilience.

### Running the Test Suite

```powershell
# Activate Python virtual environment
.\venv\Scripts\Activate.ps1

# Run the complete test suite
pytest tests/ -v

# Run targeted end-to-end reliability & integration suite
pytest tests/test_phase3_e2e_reliability.py -v

# Run patient & case persistence tests
pytest tests/test_patient_case_persistence.py -v

# Run variant API & multipart upload tests
pytest tests/test_variant_api.py -v
```

### Test Suite Coverage Breakdown

| Test Module | Tests | Scope & Assertions |
| --- | --- | --- |
| `tests/test_phase3_e2e_reliability.py` | 17 | End-to-end patient $\rightarrow$ VCF $\rightarrow$ prioritization $\rightarrow$ case save $\rightarrow$ standalone report lifecycle, 10 MiB upload limits, SHA-256 hash verification, concurrent case creation. |
| `tests/test_patient_case_persistence.py` | 15 | SQLAlchemy models, patient CRUD, case snapshot immutability, foreign key integrity, SQLite/PostgreSQL schema compatibility. |
| `tests/test_chat_service.py` | 15 | Grounded conversational AI prompts, context injection from active cases, mandatory non-diagnostic disclaimers, fallback logic. |
| `tests/test_variant_api.py` | 19 | FastAPI endpoints, multipart file intake, reference validation, error payloads, demo panel endpoints. |
| `tests/test_variant_annotator.py` | 20 | ClinVar matching, R1–R10 deterministic waterfall rules, priority score bounds, ACMG tier assignments. |
| `tests/test_vcf_parser.py` | 34 | Strict VCF 4.2 syntax parsing, header extraction, chromosome normalization, indel/SNV differentiation. |
| Baseline & Core Tests | 38 | DNA tokenizer rules, SHAP perturbation vectorization, PDF generation, SQLite prediction history. |

---

## ⭐ Project Highlights

What makes **GenomeAI** stand out from standard Machine Learning projects:

1. **Dual Machine Learning & Clinical LIS Platform**: Bridges biological foundation models with real-world laboratory information system workflows.
2. **ACMG/AMP Compliant Waterfall Engine**: Deterministic R1–R10 prioritization categorizing variants into 4 standardized clinical tiers with review flags.
3. **Cryptographically Verified File Storage**: SHA-256 hashing on all stored genomic files with tamper verification upon download.
4. **Auditable Case Ledger & Standalone Reports**: Unique sequential `CASE-YYYY-NNNN` ledger with immutable snapshots accessible via dedicated URLs.
5. **Domain-Grounded Contextual AI**: AI chatbot aware of active patient indications and variant classifications with strict safety guardrails.
6. **Explainable Medical AI (SHAP)**: Batched perturbation attribution identifying exact nucleotide positions driving deep learning predictions.
7. **Production Architectural Rigor**: Decoupled FastAPI + React 19 architecture, JWT RBAC security, SQLAlchemy ORM with SQLite/PostgreSQL support, and Pydantic v2 validation.

---

## 🔮 Future Improvements

### Completed in Current Release
- [x] **VCF File Parser & Variant Workspace**: Direct upload support for standard VCF 4.2 files with streaming validation.
- [x] **Automated ACMG/AMP Prioritization**: Deterministic R1–R10 waterfall rule engine.
- [x] **Role-Based Access Control (RBAC)**: JWT authentication for Admin, Clinician, and Researcher personas.
- [x] **Database Migration & Persistent LIS**: SQLAlchemy ORM with Supabase PostgreSQL and thread-safe SQLite fallback.
- [x] **Clinical LIS Case Ledger & Standalone Reports**: Immutable snapshot persistence, `CASE-YYYY-NNNN` ledger, and print-ready report views.
- [x] **Tamper-Evident VCF Storage**: SHA-256 cryptographic hashing and verification upon retrieval.

### Roadmap for Future Research
- [ ] **3D Protein Structure Preview**: Integrate AlphaFold/ESMFold predictions for mutated coding sequences.
- [ ] **Insertion/Deletion (Indel) Deep Learning Support**: Expand sequence deep learning alignment beyond fixed 201-bp windows to complex indels.
- [ ] **Multi-GPU Distributed Training**: Acceleration scripts for multi-node PyTorch transformer training.
- [ ] **HL7 FHIR Genomic Data Export**: Standardized export of variant cases matching HL7 FHIR Genomics Reporting IG specifications.
- [ ] **Integrated Genome Browser**: Embed IGV.js track visualization directly in React frontend.
- [ ] **Expanded Disease Panel**: Scale classification taxonomy from 8 to 50+ genetic conditions.
- [ ] **Model Quantization**: ONNX Runtime and TensorRT optimizations for 4x faster transformer inference.

---

## 🧩 Challenges Faced

- **Large Genomic Assembly Management**: Parsing multi-gigabyte NCBI GRCh38 FASTA files required efficient indexed random-access file streaming via `pyfaidx`.
- **Streaming VCF Validation**: Validating large VCF files up to 10 MiB required streaming header checks without exhausting server memory or buffering full files before validation.
- **Explainability Scaling**: SHAP perturbation loops originally ran 200 sequential single-sample inferences. Vectorizing perturbations into a single batched tensor matrix reduced scoring latency from seconds to milliseconds.
- **Concurrent Persistence & Immutable Snapshots**: Designing an immutable case snapshot architecture ensured historical clinical reports remain permanently consistent even if underlying reference databases change.
- **Cross-Framework Integration**: Seamlessly unified TensorFlow/Keras (CNN/LSTM) and PyTorch (HuggingFace Transformers) under a single FastAPI prediction engine.

---

## 🎓 Learning Outcomes

- Advanced bioinformatic data processing (ClinVar variant mapping, VCF 4.2 parsing & FASTA extraction).
- ACMG/AMP clinical variant interpretation guidelines and deterministic waterfall prioritization.
- Deep learning architectures for sequence data (1D-CNN, Bi-LSTM, Self-Attention Foundation Transformers).
- Model interpretability techniques (SHAP feature attribution & batched perturbation analysis).
- Laboratory Information System (LIS) design, immutable audit ledgers, and SHA-256 tamper verification.
- Asynchronous web service development with FastAPI, Pydantic v2, Uvicorn, and SQLAlchemy ORM.
- Modern frontend architecture using React 19, Vite, Recharts, and CSS modules.
- Dynamic vector PDF generation with ReportLab.

---

## 🤝 Contributing

Contributions are warmly welcomed! Please follow these steps:

1. Fork the Repository.
2. Create a Feature Branch (`git checkout -b feature/AmazingFeature`).
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`).
4. Push to the Branch (`git push origin feature/AmazingFeature`).
5. Open a Pull Request.

Please ensure all existing test suites pass before submitting pull requests (`pytest tests/`).

---

## 📜 License

Distributed under the **MIT License**. See `LICENSE` for more information.

---

## 📬 Contact & Author

**Suhani Keni** — *Lead Developer & AI Researcher*

- **GitHub**: [@SuhaniKeni](https://github.com/SuhaniKeni)
- **Project Link**: [https://github.com/SuhaniKeni/GenomeAI](https://github.com/SuhaniKeni/GenomeAI)
- **LinkedIn**: *(Placeholder: [Your LinkedIn Profile])*
- **Email**: *(Placeholder: [your.email@example.com])*

---

## 🙏 Acknowledgements

- [HuggingFace Transformers](https://huggingface.co/) for the Nucleotide Transformer base model.
- [NCBI](https://www.ncbi.nlm.nih.gov/) & [ClinVar](https://www.ncbi.nlm.nih.gov/clinvar/) for open-access genomic datasets.
- [FastAPI](https://fastapi.tiangolo.com/) & [React](https://react.dev/) teams for incredible web development frameworks.
- [ReportLab](https://www.reportlab.com/) for Python PDF generation capabilities.
