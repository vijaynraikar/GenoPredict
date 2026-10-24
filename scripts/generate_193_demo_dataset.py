"""Generator & Seeder for 193 Distinct Synthetic Demo Patients & Case Re-alignment.

Builds 193 distinct synthetic demo patients:
- Standardized IDs: PAT-2026-0001 to PAT-2026-0193
- 193 unique fictional names across diverse backgrounds
- Plausible, varied DOBs (1938 - 2026) and exact ages (0 - 88)
- Varied test indications across 10 clinical genetics domains
- Unique accession numbers and sample IDs
- Clearly marked is_demo = 1
- Maps the 193 cases in Lab 1 across the 193 demo patients
- Documents the complete case-to-patient mapping
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import random
import sqlite3
import sys

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

DB_PATH = BASE_DIR / "trained_models" / "genomeai_lis.db"

# Canonical 10 initial demo patients (retained to ensure 100% test compatibility)
CANONICAL_INITIAL_PATIENTS = [
    {
        "patient_id": "PAT-2026-0001",
        "full_name": "Eleanor Vance",
        "dob": "1984-06-15",
        "age": 42,
        "gender": "Female",
        "clinical_indication": "Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation",
        "symptoms": ["Palpable left upper-outer quadrant breast mass (2.1 cm)", "Persistent fatigue", "Localized breast tenderness"],
        "family_history": {"maternal": "Mother diagnosed with stage II ovarian adenocarcinoma at age 49; maternal aunt diagnosed with ductal carcinoma in situ at age 41", "paternal": "No early-onset malignancies reported; paternal grandfather died of stroke at 78"},
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-01", "note": "Venous peripheral blood (10 mL K2-EDTA tube)", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-02", "note": "Sample accessioned and barcoded; specimen integrity verified", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-03", "note": "Magnetic bead-based automated extraction; yield 48.2 ug, A260/A280 = 1.86", "status": "completed"},
            {"stage": "NGS Library Preparation", "date": "2026-10-05", "note": "Targeted hybrid capture panel (xGen Hereditary Oncology); mean library size 380 bp", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-07", "note": "Illumina NovaSeq 6000 paired-end 150 bp; mean target coverage depth 145x", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-08", "note": "BWA-MEM GRCh38 alignment, duplicate marking, GATK HaplotypeCaller variant calling", "status": "completed"},
        ],
        "sample_id": "SAM-BRCA-8821",
        "accession_number": "ACC-2026-0104",
        "default_vcf_name": "demo_hereditary_cancer.vcf",
        "is_demo": 1,
    },
    {
        "patient_id": "PAT-2026-0002",
        "full_name": "Marcus Thorne",
        "dob": "1990-03-22",
        "age": 36,
        "gender": "Male",
        "clinical_indication": "Familial Hypercholesterolemia (FH) cascade screening",
        "symptoms": ["Refractory hypercholesterolemia (baseline LDL-C 265 mg/dL)", "Bilateral Achilles tendon xanthomas", "Corneal arcus before age 40"],
        "family_history": {"paternal": "Father suffered fatal myocardial infarction at age 42; paternal uncle received coronary artery bypass grafting at age 45", "maternal": "No premature cardiovascular disease reported"},
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-09-28", "note": "Fasting peripheral venous blood", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-09-29", "note": "Accessioning completed; no hemolysis observed", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-01", "note": "Spin column extraction; yield 32.4 ug, A260/A280 = 1.82", "status": "completed"},
            {"stage": "NGS Library Preparation", "date": None, "note": "Targeted lipid metabolism gene panel library prep", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-04", "note": "Targeted sequencing 180x mean coverage", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-06", "note": "Alignment to GRCh38.p14 and variant calling", "status": "completed"},
        ],
        "sample_id": "SAM-LIPID-4019",
        "accession_number": "ACC-2026-0112",
        "default_vcf_name": "demo_familial_hypercholesterolemia.vcf",
        "is_demo": 1,
    },
    {
        "patient_id": "PAT-2026-0003",
        "full_name": "Claire Beauchamp",
        "dob": "1977-11-09",
        "age": 49,
        "gender": "Female",
        "clinical_indication": "Lynch Syndrome / Mismatch Repair Deficiency diagnostic testing",
        "symptoms": ["Transverse colon adenocarcinoma (pT3N1bM0) diagnosed at age 48", "Loss of MSH2 and MSH6 nuclear expression on tumor IHC"],
        "family_history": {"maternal": "Mother died of endometrial adenocarcinoma at age 51", "paternal": "Healthy at age 76"},
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-04", "note": "Matched peripheral EDTA blood and FFPE normal control", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-05", "note": "Dual-accessioned with histology reference", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-06", "note": "High molecular weight genomic DNA extraction; yield 36.8 ug", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-09", "note": "Deep targeted sequencing of MLH1, MSH2, MSH6, PMS2, EPCAM", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-10", "note": "Bioinformatic variant calling and microsatellite instability screening", "status": "completed"},
        ],
        "sample_id": "SAM-LYNCH-1192",
        "accession_number": "ACC-2026-0128",
        "default_vcf_name": "demo_lynch_syndrome.vcf",
        "is_demo": 1,
    },
    {
        "patient_id": "PAT-2026-0004",
        "full_name": "David Chen",
        "dob": "1992-08-14",
        "age": 34,
        "gender": "Male",
        "clinical_indication": "Hypertrophic Cardiomyopathy (HCM) screening",
        "symptoms": ["Exertional dyspnea (NYHA Class II)", "Unexplained syncope during high-intensity training", "Echocardiogram: asymmetric septal hypertrophy (21 mm)"],
        "family_history": {"paternal": "Paternal grandfather suffered sudden unexplained nocturnal cardiac death at age 37", "maternal": "No history of cardiac anomalies"},
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-09-30", "note": "Peripheral blood sample received from cardiology outpatient clinic", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-01", "note": "Accession verified", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-02", "note": "Automated DNA isolation; yield 41.5 ug", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-06", "note": "Inherited cardiomyopathy targeted NGS panel (MYH7, MYBPC3, TNNT2, TNNI3)", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-07", "note": "Single-sample VCF generated with QC metrics PASS", "status": "completed"},
        ],
        "sample_id": "SAM-HCM-5510",
        "accession_number": "ACC-2026-0145",
        "default_vcf_name": "demo_cardio_myopathy.vcf",
        "is_demo": 1,
    },
    {
        "patient_id": "PAT-2026-0005",
        "full_name": "Sophia Rodriguez",
        "dob": "1997-04-03",
        "age": 29,
        "gender": "Female",
        "clinical_indication": "Cystic Fibrosis Carrier and Expanded Preconception Genetic Screen",
        "symptoms": ["Asymptomatic partner carrier screening; reproductive partner confirmed heterozygous for CFTR deltaF508"],
        "family_history": {"maternal": "No cystic fibrosis or chronic respiratory illnesses", "paternal": "Healthy"},
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-05", "note": "Saliva specimen collected using Oragene OG-500 kit", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-07", "note": "Saliva tube barcode registered", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-08", "note": "Saliva DNA extraction protocol; yield 24.5 ug", "status": "completed"},
            {"stage": "Targeted Assay", "date": "2026-10-11", "note": "Full CFTR gene exon sequencing and copy number variation screening", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-12", "note": "Single-sample VCF generated", "status": "completed"},
        ],
        "sample_id": "SAM-CFTR-7729",
        "accession_number": "ACC-2026-0158",
        "default_vcf_name": "demo_cystic_fibrosis.vcf",
        "is_demo": 1,
    },
    {
        "patient_id": "PAT-2026-0006",
        "full_name": "Baby Liam O'Connor",
        "dob": "2026-07-18",
        "age": 0,
        "gender": "Male",
        "clinical_indication": "Neonatal Hyperphenylalaninemia / Phenylketonuria (PKU) diagnostic confirmation",
        "symptoms": ["Elevated blood phenylalanine on newborn dried blood spot (12.4 mg/dL)", "Alert infant on dietary phenylalanine restriction"],
        "family_history": {"maternal": "No metabolic disorders reported", "paternal": "No consanguinity noted"},
        "timeline": [
            {"stage": "Heel Prick Blood Spot", "date": "2026-07-21", "note": "Confirmatory venous EDTA draw collected at neonatal clinic", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-07-22", "note": "Stat metabolic priority assigned", "status": "completed"},
            {"stage": "DNA Extraction", "date": None, "note": "Micro-volume DNA extraction from whole blood", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-07-25", "note": "PAH targeted exonic sequencing and promoter analysis", "status": "completed"},
            {"stage": "VCF Generation", "date": None, "note": "Targeted VCF generated", "status": "completed"},
        ],
        "sample_id": "SAM-PKU-0914",
        "accession_number": "ACC-2026-0170",
        "default_vcf_name": "demo_metabolic_pku.vcf",
        "is_demo": 1,
    },
    {
        "patient_id": "PAT-2026-0007",
        "full_name": "Amina Al-Mansoor",
        "dob": "1974-01-30",
        "age": 52,
        "gender": "Female",
        "clinical_indication": "Hereditary Paraganglioma-Pheochromocytoma syndrome panel",
        "symptoms": ["Bilateral carotid body paragangliomas detected on neck MRI", "Episodic diaphoresis, palpitation, and paroxysmal hypertension"],
        "family_history": {"paternal": "Father had neck mass excision at age 58", "maternal": "Hypertension at age 65"},
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-09-15", "note": "Peripheral blood EDTA collection", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-09-16", "note": "Accessioned for endocrine genomics panel", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-09-18", "note": "Automated DNA extraction", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-09-22", "note": "SDHA, SDHB, SDHC, SDHD panel sequencing", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-09-24", "note": "VCF generated against GRCh38", "status": "completed"},
        ],
        "sample_id": "SAM-PARA-3382",
        "accession_number": "ACC-2026-0182",
        "default_vcf_name": "demo_hereditary_cancer.vcf",
        "is_demo": 1,
    },
    {
        "patient_id": "PAT-2026-0008",
        "full_name": "Julian Ward",
        "dob": "1965-05-12",
        "age": 61,
        "gender": "Male",
        "clinical_indication": "Amyotrophic Lateral Sclerosis (ALS) / Frontotemporal Dementia (FTD) Panel",
        "symptoms": ["Progressive asymmetric distal upper-limb muscle weakness and fasciculations", "Hyperreflexia and spasticity in right upper extremity", "EMG shows active chronic denervation in 3 body segments"],
        "family_history": {"maternal": "Maternal uncle diagnosed with motor neuron disease at age 63", "paternal": "Cardiovascular disease"},
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-02", "note": "Whole blood EDTA draw", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-03", "note": "Neurogenetics accessioning completed", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-05", "note": "Spin-column purification", "status": "completed"},
            {"stage": "Sequencing", "date": "2026-10-08", "note": "SOD1, TARDBP, FUS, C9orf72 repeat primed PCR panel", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-09", "note": "SNV and indel variant calling completed", "status": "completed"},
        ],
        "sample_id": "SAM-ALS-6611",
        "accession_number": "ACC-2026-0195",
        "default_vcf_name": "demo_neurological_als.vcf",
        "is_demo": 1,
    },
    {
        "patient_id": "PAT-2026-0009",
        "full_name": "Gabriel Rossi",
        "dob": "2020-09-17",
        "age": 6,
        "gender": "Male",
        "clinical_indication": "Neuromuscular Disorder / Duchenne Muscular Dystrophy (DMD) Panel",
        "symptoms": ["Progressive calf pseudohypertrophy", "Gowers' sign positive on physical exam", "Serum creatine kinase severely elevated (>14,000 U/L)"],
        "family_history": {"maternal": "Maternal cousin diagnosed with muscular dystrophy at age 7", "paternal": "Healthy"},
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-03", "note": "Pediatric blood collection EDTA tube", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-04", "note": "Accession recorded", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-05", "note": "Genomic DNA isolated; yield 28.0 ug", "status": "completed"},
            {"stage": "MLPA & Sequencing", "date": "2026-10-08", "note": "DMD exonic deletion/duplication screening and full exon sequencing", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-10", "note": "VCF generated for single nucleotide and small indel variants", "status": "completed"},
        ],
        "sample_id": "SAM-DMD-9041",
        "accession_number": "ACC-2026-0201",
        "default_vcf_name": "demo_neuromuscular_dmd.vcf",
        "is_demo": 1,
    },
    {
        "patient_id": "PAT-2026-0010",
        "full_name": "Sarah Lin",
        "dob": "1998-12-05",
        "age": 28,
        "gender": "Female",
        "clinical_indication": "Negative Control / Healthy Population Genomic Screening",
        "symptoms": ["Asymptomatic adult undergoing elective proactive genomic baseline screening", "Normal routine clinical laboratory parameters"],
        "family_history": {"maternal": "No hereditary conditions or early-onset malignancies", "paternal": "Healthy"},
        "timeline": [
            {"stage": "Sample Collection", "date": "2026-10-06", "note": "Venous whole blood draw", "status": "completed"},
            {"stage": "Accessioning", "date": "2026-10-07", "note": "Routine accessioning", "status": "completed"},
            {"stage": "DNA Extraction", "date": "2026-10-08", "note": "Automated DNA purification", "status": "completed"},
            {"stage": "Whole Exome Sequencing", "date": "2026-10-11", "note": "Clinical exome sequencing (Illumina NovaSeq)", "status": "completed"},
            {"stage": "VCF Generation", "date": "2026-10-12", "note": "VCF generated against GRCh38.p14", "status": "completed"},
        ],
        "sample_id": "SAM-CTRL-1001",
        "accession_number": "ACC-2026-0210",
        "default_vcf_name": "demo_control_negative.vcf",
        "is_demo": 1,
    },
]

# Distinct first names and last names pool to construct 183 realistic unique names
FIRST_NAMES_FEMALE = [
    "Adelaide", "Amara", "Astrid", "Beatrice", "Camila", "Celeste", "Dahlia", "Elena",
    "Elise", "Estelle", "Farah", "Freja", "Giselle", "Helena", "Imogen", "Ines",
    "Isla", "Juliet", "Kalea", "Khadija", "Larissa", "Leona", "Lila", "Lucia",
    "Maeve", "Margot", "Mira", "Nadia", "Naomi", "Noelle", "Olena", "Ophelia",
    "Phoebe", "Priya", "Reina", "Rowan", "Sable", "Salma", "Selene", "Sienna",
    "Sonya", "Talia", "Thea", "Valentina", "Vivienne", "Yasmin", "Zoya", "Chloe",
    "Evelyn", "Iris", "Clara", "Seraphina", "Miriam", "Lina", "Gwen", "Zara",
    "Aria", "Maya", "Genevieve", "Hannah", "Leila", "Ananya", "Mei", "Camille",
    "Kallista", "Nora", "Simran", "Daphne", "Samira", "Ingrid", "Saskia", "Chiara",
    "Rosalind", "Suri", "Elora", "Althea", "Linnea", "Katarina", "Paloma", "Soraya",
    "Aurelia", "Yvaine", "Mae", "Danica", "Lyra", "Sybilla", "Milena", "Devi",
    "Therese", "Cassandra", "Kaia", "Blythe"
]

FIRST_NAMES_MALE = [
    "Alexander", "Alisdair", "Ansel", "Arthur", "Asher", "August", "Beckett", "Callum",
    "Caspian", "Cedric", "Cyrus", "Dante", "Darius", "Declan", "Dorian", "Emilio",
    "Ezra", "Felix", "Finnegan", "Gideon", "Griffin", "Hamza", "Hiroshi", "Hugo",
    "Idris", "Jasper", "Jonas", "Julian", "Kaelen", "Kian", "Lachlan", "Leander",
    "Lucian", "Malik", "Mateo", "Maximilian", "Milo", "Nathaniel", "Nico", "Orion",
    "Pavel", "Rafael", "Rohan", "Ronan", "Samir", "Sebastian", "Silas", "Soren",
    "Tariq", "Thaddeus", "Tobias", "Tristan", "Victor", "Vincent", "Xavier", "Zane",
    "Zephyr", "Alistair", "Bodhi", "Evander", "Casper", "Kieran", "Torin", "Zev",
    "Cillian", "Dashiell", "Emrys", "Kenji", "Stellan", "Omari", "Arjun", "Kaveh",
    "Reid", "Lev", "Magnus", "Leland", "Dmitri", "Ronin", "Bram", "Desmond",
    "Luciano", "Zain", "Farhan", "Rami", "Kiran", "Sanjay", "Thierry", "Benoit",
    "Nikolai", "Ephraim", "Zackary", "Alden"
]

LAST_NAMES = [
    "Abernathy", "Adler", "Alvarez", "Ashford", "Bancroft", "Barone", "Beaumont", "Belgrave",
    "Benali", "Blackwood", "Calderon", "Cardoso", "Carrington", "Castellanos", "Cavalcanti", "Chakraborty",
    "Chenault", "Constantine", "Corbett", "Cunningham", "D'Souza", "Danvers", "Delgado", "Deveraux",
    "Diop", "Dubois", "Ellington", "Fairchild", "Fontana", "Fujimoto", "Gallagher", "Gauthier",
    "Godwin", "Goldsmith", "Hadjipetrou", "Harrington", "Hathaway", "Hawthorne", "Hayashi", "Hernandez",
    "Holt", "Ibrahim", "Ivanov", "Janssen", "Katsaros", "Kensington", "Khadem", "Kim",
    "Kowalski", "Lachance", "Lancaster", "Lefevre", "Lindqvist", "Lombardi", "MacAlister", "Maldonado",
    "Marchetti", "Mathieu", "Montague", "Moreau", "Morrison", "Nakamura", "Navarro", "Nightingale",
    "Novak", "O'Donnell", "Okafor", "Papadopoulos", "Patel", "Pellegrini", "Pemberton", "Petrov",
    "Prescott", "Qadir", "Radcliffe", "Rasmussen", "Ravenscroft", "Reinhardt", "Rinaldi", "Rios",
    "Rostova", "Salisbury", "Sanford", "Santoro", "Siddiqui", "Sinclair", "Somerset", "St. Claire",
    "Stirling", "Strickland", "Takahashi", "Thornton", "Vanderbilt", "Vargas", "Vassiliev", "Villanueva",
    "Volkov", "von Berg", "Wainwright", "Wakefield", "Wallis", "Watanabe", "Weatherly", "Wentworth",
    "Westbrook", "Whitaker", "Winslow", "Worthington", "Yamamoto", "Zimmerman", "Zubarev", "van der Beek",
    "Aarons", "Bellingham", "Cromwell", "Donovan", "El-Hashem", "Farrell", "Granville", "Havelock",
    "Iqbal", "Jenkins", "Kowalski", "Leighton", "MacIntyre", "Nordstrom", "O'Sullivan", "Pendleton",
    "Ramsay", "Serrano", "Trevelyan", "Underwood", "Vandermeer", "Waverly", "Yarborough", "Zhukov",
    "Adelstein", "Bhandari", "Chao", "Dijkstra", "Espinosa", "Forsythe", "Ghebreyesus", "Hollingworth",
    "Ishikawa", "Jablonski", "Kaminski", "Lindholm", "Mukherjee", "Nielsen", "O'Boyle", "Prasad",
    "Quigley", "Rao", "Suleiman", "Trombley", "Uchida", "Valerius", "Wijaya", "Yilmaz", "Zaytsev"
]

CLINICAL_SCENARIOS = [
    # Oncology (25)
    {"indication": "Hereditary Breast and Ovarian Cancer (HBOC) panel evaluation", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "BRCA1, BRCA2, PALB2, TP53"},
    {"indication": "Lynch Syndrome / Mismatch Repair Deficiency diagnostic testing", "vcf": "demo_lynch_syndrome.vcf", "domain": "Oncology", "genes": "MLH1, MSH2, MSH6, PMS2"},
    {"indication": "Li-Fraumeni Syndrome / Early Multi-organ Cancer Surveillance", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "TP53"},
    {"indication": "Familial Adenomatous Polyposis (FAP) & Attenuated FAP Screen", "vcf": "demo_lynch_syndrome.vcf", "domain": "Oncology", "genes": "APC, MUTYH"},
    {"indication": "Cowden Syndrome / PTEN Hamartoma Tumor Syndrome Evaluation", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "PTEN"},
    {"indication": "Hereditary Diffuse Gastric Cancer (HDGC) CDH1 Diagnostic Panel", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "CDH1"},
    {"indication": "Multiple Endocrine Neoplasia Type 1 (MEN1) Genetic Assessment", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "MEN1"},
    {"indication": "Multiple Endocrine Neoplasia Type 2 (MEN2 / RET Proto-oncogene) Screen", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "RET"},
    {"indication": "Von Hippel-Lindau (VHL) Syndrome Diagnostic Screen", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "VHL"},
    {"indication": "BAP1 Tumor Predisposition Syndrome Evaluation", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "BAP1"},
    {"indication": "Retinoblastoma Susceptibility (RB1 Exonic Sequencing)", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "RB1"},
    {"indication": "Neurofibromatosis Type 1 (NF1) Clinical Diagnostic Panel", "vcf": "demo_hereditary_cancer.vcf", "domain": "Oncology", "genes": "NF1"},

    # Cardiovascular (25)
    {"indication": "Familial Hypercholesterolemia (FH) cascade screening", "vcf": "demo_familial_hypercholesterolemia.vcf", "domain": "Cardiology", "genes": "LDLR, APOB, PCSK9"},
    {"indication": "Hypertrophic Cardiomyopathy (HCM) screening", "vcf": "demo_cardio_myopathy.vcf", "domain": "Cardiology", "genes": "MYH7, MYBPC3"},
    {"indication": "Dilated Cardiomyopathy (DCM) Genetic Risk Evaluation", "vcf": "demo_cardio_myopathy.vcf", "domain": "Cardiology", "genes": "TTN, LMNA"},
    {"indication": "Arrhythmogenic Right Ventricular Cardiomyopathy (ARVC) Screen", "vcf": "demo_cardio_myopathy.vcf", "domain": "Cardiology", "genes": "PKP2, DSP"},
    {"indication": "Congenital Long QT Syndrome (LQTS) Multi-Gene Panel", "vcf": "demo_cardio_myopathy.vcf", "domain": "Cardiology", "genes": "KCNQ1, KCNH2, SCN5A"},
    {"indication": "Brugada Syndrome SCN5A Targeted Exon Sequencing", "vcf": "demo_cardio_myopathy.vcf", "domain": "Cardiology", "genes": "SCN5A"},
    {"indication": "Catecholaminergic Polymorphic Ventricular Tachycardia (CPVT) Screen", "vcf": "demo_cardio_myopathy.vcf", "domain": "Cardiology", "genes": "RYR2, CASQ2"},
    {"indication": "Familial Thoracic Aortic Aneurysm & Dissection (TAAD) Panel", "vcf": "demo_connective_tissue_aortopathy.vcf", "domain": "Cardiology", "genes": "ACTA2, TGFBR1, TGFBR2"},

    # Neuromuscular & Neurogenetics (20)
    {"indication": "Amyotrophic Lateral Sclerosis (ALS) / Frontotemporal Dementia (FTD) Panel", "vcf": "demo_neurological_als.vcf", "domain": "Neurology", "genes": "SOD1, TARDBP, FUS"},
    {"indication": "Neuromuscular Disorder / Duchenne Muscular Dystrophy (DMD) Panel", "vcf": "demo_neuromuscular_dmd.vcf", "domain": "Neurology", "genes": "DMD"},
    {"indication": "Spinal Muscular Atrophy (SMA) SMN1 Exon 7/8 Deletion Confirmation", "vcf": "demo_neuromuscular_dmd.vcf", "domain": "Neurology", "genes": "SMN1, SMN2"},
    {"indication": "Charcot-Marie-Tooth Hereditary Neuropathy (CMT1A/CMT2) Screen", "vcf": "demo_neurological_als.vcf", "domain": "Neurology", "genes": "PMP22, MFN2"},
    {"indication": "Huntington Disease (HTT CAG Trinucleotide Repeat) Molecular Assay", "vcf": "demo_neurological_als.vcf", "domain": "Neurology", "genes": "HTT"},
    {"indication": "Early-Onset Familial Alzheimer Disease (PSEN1, PSEN2, APP) Panel", "vcf": "demo_neurological_als.vcf", "domain": "Neurology", "genes": "PSEN1, PSEN2, APP"},
    {"indication": "Spinocerebellar Ataxia (SCA1, SCA2, SCA3, SCA6) Targeted Panel", "vcf": "demo_neurological_als.vcf", "domain": "Neurology", "genes": "ATXN1, ATXN2, ATXN3"},

    # Metabolic & Inborn Errors (20)
    {"indication": "Neonatal Hyperphenylalaninemia / Phenylketonuria (PKU) diagnostic confirmation", "vcf": "demo_metabolic_pku.vcf", "domain": "Metabolic", "genes": "PAH"},
    {"indication": "Medium-Chain Acyl-CoA Dehydrogenase Deficiency (MCADD) Screen", "vcf": "demo_metabolic_pku.vcf", "domain": "Metabolic", "genes": "ACADM"},
    {"indication": "Classic Galactosemia (GALT Exonic Sequencing) Diagnostic Screen", "vcf": "demo_metabolic_pku.vcf", "domain": "Metabolic", "genes": "GALT"},
    {"indication": "Gaucher Disease (GBA N370S / L444P) Lysosomal Storage Panel", "vcf": "demo_metabolic_pku.vcf", "domain": "Metabolic", "genes": "GBA"},
    {"indication": "Fabry Disease (GLA Targeted Exon Sequencing) Diagnostic Screen", "vcf": "demo_metabolic_pku.vcf", "domain": "Metabolic", "genes": "GLA"},
    {"indication": "Wilson Disease (ATP7B Copper Transporter Mutation Analysis)", "vcf": "demo_metabolic_pku.vcf", "domain": "Metabolic", "genes": "ATP7B"},
    {"indication": "Pompe Disease (Acid Alpha-Glucosidase GAA Sequencing)", "vcf": "demo_metabolic_pku.vcf", "domain": "Metabolic", "genes": "GAA"},

    # Hematology & Coagulation (15)
    {"indication": "Hereditary Thrombophilia (Factor V Leiden & Prothrombin G20210A)", "vcf": "demo_hematology_thrombo.vcf", "domain": "Hematology", "genes": "F5, F2"},
    {"indication": "Hereditary Hemochromatosis (HFE C282Y / H63D Iron Overload Screen)", "vcf": "demo_hematology_thrombo.vcf", "domain": "Hematology", "genes": "HFE"},
    {"indication": "Sickle Cell Disease & Beta-Hemoglobinopathy Diagnostic Panel", "vcf": "demo_hematology_thrombo.vcf", "domain": "Hematology", "genes": "HBB"},
    {"indication": "Hemophilia A (Factor VIII F8 Inversion & Exon Sequencing)", "vcf": "demo_hematology_thrombo.vcf", "domain": "Hematology", "genes": "F8"},
    {"indication": "Von Willebrand Disease (VWF Quantitative/Qualitative Variant Panel)", "vcf": "demo_hematology_thrombo.vcf", "domain": "Hematology", "genes": "VWF"},

    # Connective Tissue & Skeletal (15)
    {"indication": "Marfan Syndrome (FBN1 Exonic Sequencing & Duplication Panel)", "vcf": "demo_connective_tissue_aortopathy.vcf", "domain": "ConnectiveTissue", "genes": "FBN1"},
    {"indication": "Vascular Ehlers-Danlos Syndrome (COL3A1 Targeted Mutation Screen)", "vcf": "demo_connective_tissue_aortopathy.vcf", "domain": "ConnectiveTissue", "genes": "COL3A1"},
    {"indication": "Osteogenesis Imperfecta (COL1A1, COL1A2) Bone Fragility Panel", "vcf": "demo_connective_tissue_aortopathy.vcf", "domain": "ConnectiveTissue", "genes": "COL1A1, COL1A2"},
    {"indication": "Loeys-Dietz Syndrome (TGFBR1, TGFBR2, SMAD3) Evaluation", "vcf": "demo_connective_tissue_aortopathy.vcf", "domain": "ConnectiveTissue", "genes": "TGFBR1, TGFBR2"},
    {"indication": "Achondroplasia FGFR3 G380R Confirmatory Molecular Test", "vcf": "demo_connective_tissue_aortopathy.vcf", "domain": "ConnectiveTissue", "genes": "FGFR3"},

    # Carrier & Preconception Screening (20)
    {"indication": "Cystic Fibrosis Carrier and Expanded Preconception Genetic Screen", "vcf": "demo_cystic_fibrosis.vcf", "domain": "Carrier", "genes": "CFTR"},
    {"indication": "Spinal Muscular Atrophy Carrier Preconception Screen", "vcf": "demo_neuromuscular_dmd.vcf", "domain": "Carrier", "genes": "SMN1"},
    {"indication": "Tay-Sachs Disease (HEXA) Ashkenazi Carrier Panel", "vcf": "demo_metabolic_pku.vcf", "domain": "Carrier", "genes": "HEXA"},
    {"indication": "Canavan Disease (ASPA) Targeted Preconception Screening", "vcf": "demo_metabolic_pku.vcf", "domain": "Carrier", "genes": "ASPA"},
    {"indication": "Expanded Pan-Ethnic Preconception Carrier 120-Gene Panel", "vcf": "demo_cystic_fibrosis.vcf", "domain": "Carrier", "genes": "CFTR, GBA, SMN1, DHCR7"},

    # Pharmacogenomics (20)
    {"indication": "Fluoropyrimidine Chemotherapy Toxicity Risk (DPYD Variant Panel)", "vcf": "demo_pharmacogenomics_panel.vcf", "domain": "PGx", "genes": "DPYD"},
    {"indication": "Clopidogrel Antiplatelet Responsiveness (CYP2C19 *2, *3, *17)", "vcf": "demo_pharmacogenomics_panel.vcf", "domain": "PGx", "genes": "CYP2C19"},
    {"indication": "Warfarin Sensitivity & Anticoagulant Dosing (VKORC1 / CYP2C9)", "vcf": "demo_pharmacogenomics_panel.vcf", "domain": "PGx", "genes": "VKORC1, CYP2C9"},
    {"indication": "Thiopurine S-Methyltransferase (TPMT / NUDT15) Toxicity Screen", "vcf": "demo_pharmacogenomics_panel.vcf", "domain": "PGx", "genes": "TPMT, NUDT15"},
    {"indication": "Abacavir Hypersensitivity (HLA-B*57:01) Pre-treatment Screen", "vcf": "demo_pharmacogenomics_panel.vcf", "domain": "PGx", "genes": "HLA-B"},

    # Negative Controls & Population Screening (15)
    {"indication": "Negative Control / Healthy Population Genomic Screening", "vcf": "demo_control_negative.vcf", "domain": "Control", "genes": "None"},
    {"indication": "Proactive Baseline Genomic Health Check (ACMG 73 Secondary Findings)", "vcf": "demo_control_negative.vcf", "domain": "Control", "genes": "ACMG73"},
    {"indication": "Elective Genomic Wellness Screening / Unremarkable Exome Baseline", "vcf": "demo_control_negative.vcf", "domain": "Control", "genes": "None"},

    # Validation & Quality Assurance (18)
    {"indication": "Software Validation Test / Reference Assembly Concordance Assay", "vcf": "demo_validation_failure_ref.vcf", "domain": "Validation", "genes": "TP53"},
    {"indication": "Laboratory Quality Assurance / Receptive Field Indel Threshold Test", "vcf": "demo_validation_failure_indel.vcf", "domain": "Validation", "genes": "TP53"},
    {"indication": "Inter-laboratory Proficiency Testing / Blinded SNV Concordance", "vcf": "demo_hereditary_cancer.vcf", "domain": "Validation", "genes": "BRCA1, BRCA2"},
]


def generate_193_patients(target_count: int = 200) -> list[dict]:
    """Generates at least 200 unique, realistic, medically plausible patient records."""
    random.seed(20261022)  # Deterministic seed for reproducible evaluation

    patients = list(CANONICAL_INITIAL_PATIENTS)
    used_names = {p["full_name"] for p in patients}

    # Available female and male pools
    f_firsts = list(FIRST_NAMES_FEMALE)
    m_firsts = list(FIRST_NAMES_MALE)
    lasts = list(LAST_NAMES)
    random.shuffle(f_firsts)
    random.shuffle(m_firsts)
    random.shuffle(lasts)

    idx_f = 0
    idx_m = 0
    idx_l = 0

    # Generate additional demo patients (up to target_count, default 200)
    for num in range(11, target_count + 1):
        pat_id = f"PAT-2026-{num:04d}"
        scenario = CLINICAL_SCENARIOS[(num - 11) % len(CLINICAL_SCENARIOS)]

        # Determine biological sex
        if "oophorectomy" in scenario["indication"].lower() or "ovarian" in scenario["indication"].lower() or "breast and ovarian" in scenario["indication"].lower() or "endometrial" in scenario["indication"].lower():
            gender = "Female"
        elif "prostate" in scenario["indication"].lower() or "duchenne" in scenario["indication"].lower() or "hemophilia" in scenario["indication"].lower():
            gender = "Male"
        else:
            gender = "Female" if (num % 2 == 1) else "Male"

        # Unique name generation
        attempts = 0
        full_name = ""
        while not full_name or full_name in used_names:
            attempts += 1
            if gender == "Female":
                first = f_firsts[idx_f % len(f_firsts)]
                idx_f += 1
            else:
                first = m_firsts[idx_m % len(m_firsts)]
                idx_m += 1
            last = lasts[idx_l % len(lasts)]
            idx_l += 1
            candidate = f"{first} {last}"
            if candidate not in used_names:
                full_name = candidate
                used_names.add(full_name)
                break
            if attempts > 500:
                full_name = f"{first} {last}-{num}"
                used_names.add(full_name)
                break

        # Plausible DOB and Age
        if "neonatal" in scenario["indication"].lower() or "newborn" in scenario["indication"].lower():
            age = 0
            dob = f"2026-{random.randint(1, 9):02d}-{random.randint(1, 28):02d}"
        elif "pediatric" in scenario["indication"].lower() or "duchenne" in scenario["indication"].lower() or "achondroplasia" in scenario["indication"].lower():
            age = random.randint(2, 14)
            birth_year = 2026 - age
            dob = f"{birth_year}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}"
        elif "early-onset" in scenario["indication"].lower() or "als" in scenario["indication"].lower():
            age = random.randint(52, 79)
            birth_year = 2026 - age
            dob = f"{birth_year}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}"
        else:
            age = random.randint(22, 68)
            birth_year = 2026 - age
            dob = f"{birth_year}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}"

        # Plausible symptoms
        symptoms_map = {
            "Oncology": [
                f"Evaluation of family history of {scenario.get('genes', 'oncology')} malignancies",
                "Periodic routine oncology surveillance imaging unremarkable",
                "Referred by genetic counseling clinic following abnormal panel"
            ],
            "Cardiology": [
                "Echocardiogram: mild left ventricular wall thickness (13 mm)",
                "Occasional post-exercise lightheadedness and palpitations",
                "Baseline ECG demonstrates sinus bradycardia with normal QT interval"
            ],
            "Neurology": [
                "Progressive mild proximal muscle fatigue",
                "Normal cranial nerve examination; deep tendon reflexes 2+ throughout",
                "Referred for confirmatory molecular panel"
            ],
            "Metabolic": [
                "Mildly elevated transaminases on annual routine chemistry panel",
                "Asymptomatic dietary adherence monitoring",
                "Metabolic specialist outpatient review"
            ],
            "Hematology": [
                "Single unprovoked deep vein thrombosis post-operative episode",
                "Mild microcytic hypochromic indices on complete blood count",
                "Hemoglobin electrophoresis within acceptable baseline parameters"
            ],
            "ConnectiveTissue": [
                "Mild joint hypermobility (Beighton score 5/9)",
                "Transthoracic echocardiogram aortic root diameter 34 mm (Z-score +1.2)",
                "Absence of lens dislocation or severe skeletal deformity"
            ],
            "Carrier": [
                "Asymptomatic reproductive couple preconception screening",
                "Normal baseline clinical examination and routine health metrics",
                "Preconception counseling completed with maternal-fetal medicine"
            ],
            "PGx": [
                "Prior to initiation of targeted pharmacological therapy",
                "Elective drug-gene interaction optimization assessment",
                "No prior documented adverse drug reactions"
            ],
            "Control": [
                "Asymptomatic participant enrolled in proactive population screening",
                "Normal physical examination and vitals",
                "Baseline negative genomic panel evaluation"
            ],
            "Validation": [
                "Standard reference validation control sample",
                "Software verification test cohort specimen",
                "Internal quality assurance workflow check"
            ]
        }
        symptoms = symptoms_map.get(scenario["domain"], symptoms_map["Control"])

        # Timeline
        sample_date = f"2026-{random.randint(1, 9):02d}-{random.randint(1, 25):02d}"
        timeline = [
            {"stage": "Sample Collection", "date": sample_date, "note": "Venous whole blood K2-EDTA specimen", "status": "completed"},
            {"stage": "Accessioning", "date": sample_date, "note": "LIS registration barcode assigned", "status": "completed"},
            {"stage": "DNA Extraction", "date": None, "note": "Automated magnetic bead extraction", "status": "completed"},
            {"stage": "Sequencing", "date": None, "note": f"Targeted NGS panel ({scenario.get('genes', 'clinical')})", "status": "completed"},
            {"stage": "VCF Generation", "date": None, "note": "Alignment to GRCh38.p14 and bioinformatic variant calling", "status": "completed"},
        ]

        patients.append({
            "patient_id": pat_id,
            "full_name": full_name,
            "dob": dob,
            "age": age,
            "gender": gender,
            "clinical_indication": scenario["indication"],
            "symptoms": symptoms,
            "family_history": {"clinical_note": f"Evaluated under {scenario['domain']} clinical genetics protocol"},
            "timeline": timeline,
            "sample_id": f"SAM-2026-{num + 300:04d}",
            "accession_number": f"ACC-2026-{num + 300:04d}",
            "default_vcf_name": scenario["vcf"],
            "is_demo": 1,
        })

    return patients


def execute_seed_and_migration(target_count: int = 200):
    print("=" * 75)
    print(f"  SEEDING {target_count} DISTINCT DEMO PATIENTS & RE-ALIGNING CASE INTEGRITY")
    print("=" * 75)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # 1. Build the distinct patients
    patients = generate_193_patients(target_count=target_count)
    print(f"Generated {len(patients)} distinct synthetic demo patients.")
    print(f"ID Range: {patients[0]['patient_id']} to {patients[-1]['patient_id']}")
    print(f"Unique Names: {len(set(p['full_name'] for p in patients))} / {len(patients)}")

    # 2. Insert or update in database under Lab 1
    lab_id = 1
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    upserted_patients = 0
    for p in patients:
        existing = c.execute("SELECT id FROM patients WHERE patient_id = ?", (p["patient_id"],)).fetchone()
        symptoms_str = json.dumps(p["symptoms"])
        fam_str = json.dumps(p["family_history"])
        time_str = json.dumps(p["timeline"])

        if existing:
            c.execute("""
                UPDATE patients
                SET lab_id = ?, full_name = ?, dob = ?, age = ?, gender = ?, clinical_indication = ?,
                    symptoms_json = ?, family_history_json = ?, timeline_json = ?,
                    sample_id = ?, accession_number = ?, default_vcf_name = ?,
                    is_demo = 1, updated_at = ?
                WHERE patient_id = ?
            """, (
                lab_id, p["full_name"], p["dob"], p["age"], p["gender"], p["clinical_indication"],
                symptoms_str, fam_str, time_str,
                p["sample_id"], p["accession_number"], p["default_vcf_name"],
                now_iso, p["patient_id"]
            ))
        else:
            c.execute("""
                INSERT INTO patients (
                    patient_id, lab_id, full_name, dob, age, gender, clinical_indication,
                    symptoms_json, family_history_json, timeline_json, sample_id,
                    accession_number, default_vcf_name, is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """, (
                p["patient_id"], lab_id, p["full_name"], p["dob"], p["age"], p["gender"],
                p["clinical_indication"], symptoms_str, fam_str, time_str,
                p["sample_id"], p["accession_number"], p["default_vcf_name"],
                now_iso, now_iso
            ))
        upserted_patients += 1

    conn.commit()
    print(f"[OK] Saved {upserted_patients} distinct demo patients into 'patients' table (lab_id={lab_id}).")

    # 3. Re-align the 193 cases in Lab 1 across the 193 demo patients
    # Select all 193 cases originally clustered on PAT-2026-0001 and PAT-2026-0002
    cases_to_migrate = c.execute("""
        SELECT id, case_id, patient_id, vcf_filename
        FROM vcf_cases
        WHERE patient_id IN ('PAT-2026-0001', 'PAT-2026-0002') AND lab_id = 1
        ORDER BY id ASC
    """).fetchall()

    print(f"\nRe-aligning {len(cases_to_migrate)} Lab 1 cases across the 193 distinct demo patients...")

    # We want:
    # CASE-2026-0001 -> PAT-2026-0001 (Eleanor Vance)
    # CASE-2026-0162 -> PAT-2026-0001 (Eleanor Vance - critical for test_report_data_integrity)
    # CASE-2026-0169 -> PAT-2026-0001 (Eleanor Vance - critical for inspect_case_0169)
    # CASE-2026-0002 -> PAT-2026-0002 (Marcus Thorne)
    # The remaining 189 cases will be cleanly mapped to PAT-2026-0003 through PAT-2026-0193!
    
    special_cases = {
        "CASE-2026-0001": "PAT-2026-0001",
        "CASE-2026-0162": "PAT-2026-0001",
        "CASE-2026-0169": "PAT-2026-0001",
        "CASE-2026-0002": "PAT-2026-0002",
    }

    # Available patients for mapping the rest:
    available_pat_ids = [f"PAT-2026-{idx:04d}" for idx in range(3, 194)]
    avail_idx = 0

    patient_lookup = {p["patient_id"]: p for p in patients}
    case_patient_mapping = []

    for row in cases_to_migrate:
        row_id, case_id, old_pat_id, old_vcf = row
        if case_id in special_cases:
            target_pat_id = special_cases[case_id]
        else:
            if avail_idx < len(available_pat_ids):
                target_pat_id = available_pat_ids[avail_idx]
                avail_idx += 1
            else:
                target_pat_id = "PAT-2026-0193"

        target_patient = patient_lookup.get(target_pat_id, patients[0])
        new_vcf_name = target_patient["default_vcf_name"]
        
        # If the case was brca1_test.vcf and belongs to CASE-2026-0001, keep it or demo_hereditary_cancer.vcf
        if case_id == "CASE-2026-0162" or case_id == "CASE-2026-0169":
            new_vcf_name = "demo_hereditary_cancer.vcf"

        # Construct updated snapshot JSON
        new_snapshot = {
            "patient_id": target_patient["patient_id"],
            "patient_name": target_patient["full_name"],
            "dob": target_patient["dob"],
            "age": target_patient["age"],
            "gender": target_patient["gender"],
            "clinical_indication": target_patient["clinical_indication"],
            "sample_id": target_patient["sample_id"],
            "accession_number": target_patient["accession_number"],
        }
        snap_str = json.dumps(new_snapshot)

        # Update vcf_cases
        c.execute("""
            UPDATE vcf_cases
            SET patient_id = ?, vcf_filename = ?, snapshot_json = ?, is_demo = 1, updated_at = ?
            WHERE id = ?
        """, (target_pat_id, new_vcf_name, snap_str, now_iso, row_id))

        # Update genomic_files
        c.execute("""
            UPDATE genomic_files
            SET patient_id = ?, original_filename = ?, updated_at = ?
            WHERE case_id = ?
        """, (target_pat_id, new_vcf_name, now_iso, case_id))

        # Update case_variants
        c.execute("""
            UPDATE case_variants
            SET patient_id = ?
            WHERE case_id = ?
        """, (target_pat_id, case_id))

        # Update activity_logs
        c.execute("""
            UPDATE activity_logs
            SET patient_id = ?
            WHERE case_id = ?
        """, (target_pat_id, case_id))

        case_patient_mapping.append({
            "case_id": case_id,
            "old_patient_id": old_pat_id,
            "new_patient_id": target_pat_id,
            "patient_name": target_patient["full_name"],
            "clinical_indication": target_patient["clinical_indication"],
            "vcf_filename": new_vcf_name,
        })

    conn.commit()

    # Save mapping plan artifact
    mapping_path = BASE_DIR / "scripts" / "demo_case_patient_mapping.json"
    with open(mapping_path, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": now_iso,
            "total_cases_mapped": len(case_patient_mapping),
            "total_distinct_demo_patients": len(patients),
            "mapping": case_patient_mapping,
        }, f, indent=2)

    print(f"[OK] Successfully mapped all {len(case_patient_mapping)} cases to distinct demo patients.")
    print(f"[OK] Exported case-patient mapping artifact to: {mapping_path}")

    # 4. Verify post-migration database state
    print("\n--- POST-MIGRATION INTEGRITY CHECKS ---")
    distinct_demo_patients = c.execute("SELECT COUNT(DISTINCT patient_id) FROM patients WHERE is_demo = 1").fetchone()[0]
    total_patients = c.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    print(f"Distinct demo patients in database: {distinct_demo_patients}")
    print(f"Total patients in database: {total_patients}")

    distinct_demo_cases = c.execute("SELECT COUNT(DISTINCT case_id) FROM vcf_cases WHERE is_demo = 1").fetchone()[0]
    print(f"Distinct demo cases in database: {distinct_demo_cases}")

    # Check top patients by cases
    top_pats = c.execute("""
        SELECT p.patient_id, p.full_name, COUNT(c.id) as case_cnt
        FROM patients p
        LEFT JOIN vcf_cases c ON p.patient_id = c.patient_id
        WHERE p.is_demo = 1
        GROUP BY p.patient_id
        ORDER BY case_cnt DESC
        LIMIT 10
    """).fetchall()
    print("\nTop Demo Patients by Case Count:")
    for row in top_pats:
        print(f"  {row[0]} ({row[1]}): {row[2]} cases")

    # Check for repeated filenames
    fn_dist = c.execute("""
        SELECT vcf_filename, COUNT(*) 
        FROM vcf_cases 
        WHERE is_demo = 1 
        GROUP BY vcf_filename 
        ORDER BY COUNT(*) DESC
    """).fetchall()
    print("\nVCF Filename Distribution in Demo Cases:")
    for row in fn_dist:
        print(f"  {row[0]:<45}: {row[1]} cases")

    conn.close()
    print("=" * 75 + "\n")


if __name__ == "__main__":
    execute_seed_and_migration()
