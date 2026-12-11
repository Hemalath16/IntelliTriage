# IntelliTriage Disease Prediction Model

Purpose
This folder contains the disease prediction model training pipeline
and the model feature schema.
Files
- disease_feature_schema.json: Defines the expected model features.
- train_disease_model.py: Trains and evaluates a research model.
- data/approved_disease_training.csv: Approved, de-identified labelled data.
- models/: Stores the trained model artifact and validation report.
Training data requirements
The CSV must contain:
- Every feature listed in disease_feature_schema.json.
- confirmed_diagnosis as the target column.
- patient_id as a grouping identifier.
Do not use identifiable patient data in the training dataset.

Do not include diagnosis-derived information or doctor decisions
as model input features.
Training command
Run from src/backend:

python -m ml.train_disease_model --dataset ml/data/approved_disease_training.csv --schema ml/disease_feature_schema.json --output ml/models/intellitriage_disease_model.joblib
Output
The training script creates:
- models/intellitriage_disease_model.joblib
- models/intellitriage_disease_model.validation.json
Clinical status
Every newly trained model is marked RESEARCH_ONLY.

Training metrics do not establish clinical validity.

A model must undergo independent clinical validation and formal
approval before it can be enabled for patient-care use.