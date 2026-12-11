
import argparse
import hashlib
import json
import sys

from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


# ============================================================
# DEFAULT CONFIGURATION
# ============================================================

DEFAULT_SCHEMA = Path("ml/disease_feature_schema.json")

DEFAULT_DATASET = Path(
    "ml/data/approved_disease_training.csv"
)

DEFAULT_OUTPUT = Path(
    "ml/models/intellitriage_disease_model.joblib"
)

MIN_PATIENTS_PER_CLASS = 5
NUMBER_OF_SPLITS = 5
RANDOM_STATE = 42


# ============================================================
# SHA-256 FILE HASH
# ============================================================

def sha256_file(file_path: Path) -> str:
    """
    Calculate the SHA-256 hash of a file.

    This hash is later used to verify that the model
    registered in Supabase is the same model artifact.
    """

    digest = hashlib.sha256()

    with file_path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


# ============================================================
# LOAD FEATURE SCHEMA
# ============================================================

def load_schema(schema_path: Path) -> dict:
    """
    Load and validate the model feature schema.
    """

    if not schema_path.is_file():
        raise FileNotFoundError(
            f"Feature schema not found: {schema_path}"
        )

    try:
        with schema_path.open(
            "r",
            encoding="utf-8",
        ) as file:
            schema = json.load(file)

    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in feature schema: {exc}"
        ) from exc

    required_keys = [
        "model_version",
        "feature_schema_version",
        "target_column",
        "patient_group_column",
        "features",
    ]

    for key in required_keys:
        if key not in schema:
            raise ValueError(
                f"Feature schema is missing: {key}"
            )

    if not isinstance(schema["model_version"], str):
        raise ValueError("model_version must be text.")

    if not isinstance(
        schema["feature_schema_version"],
        str,
    ):
        raise ValueError(
            "feature_schema_version must be text."
        )

    if not isinstance(schema["features"], list):
        raise ValueError("features must be a list.")

    if not schema["features"]:
        raise ValueError(
            "At least one model feature is required."
        )

    allowed_types = {
        "numeric",
        "binary",
        "categorical",
    }

    allowed_sources = {
        "patient",
        "vital",
        "symptom",
        "observation",
    }

    feature_names = []

    for index, feature in enumerate(schema["features"]):

        if not isinstance(feature, dict):
            raise ValueError(
                f"Feature at position {index} must be an object."
            )

        name = feature.get("name")
        feature_type = feature.get("type")
        source = feature.get("source")

        if not isinstance(name, str) or not name.strip():
            raise ValueError(
                f"Feature at position {index} needs a valid name."
            )

        if feature_type not in allowed_types:
            raise ValueError(
                f"Unsupported type for {name}: {feature_type}"
            )

        if source not in allowed_sources:
            raise ValueError(
                f"Unsupported source for {name}: {source}"
            )

        feature_names.append(name)

    if len(feature_names) != len(set(feature_names)):
        raise ValueError(
            "Feature names must be unique."
        )

    target_column = schema["target_column"]
    group_column = schema["patient_group_column"]

    if target_column in feature_names:
        raise ValueError(
            "The confirmed diagnosis target cannot be a model feature."
        )

    if group_column in feature_names:
        raise ValueError(
            "Patient ID must be used for grouping, not prediction."
        )

    return schema


# ============================================================
# NORMALIZE BINARY VALUES
# ============================================================

def normalize_binary_column(series: pd.Series) -> pd.Series:
    """
    Convert common binary representations into 0 and 1.

    Accepted:
        1, 0
        true, false
        yes, no

    Missing values remain missing.
    """

    text = series.astype("string").str.strip().str.lower()

    replacements = {
        "1": 1,
        "0": 0,
        "true": 1,
        "false": 0,
        "yes": 1,
        "no": 0,
        "": np.nan,
        "nan": np.nan,
        "none": np.nan,
        "null": np.nan,
    }

    normalized = text.map(replacements)

    # Preserve actual numeric binary values.
    original_numeric = pd.to_numeric(
        series,
        errors="coerce",
    )

    normalized = normalized.fillna(original_numeric)

    invalid = normalized.dropna().loc[
        ~normalized.dropna().isin([0, 1])
    ]

    if not invalid.empty:
        raise ValueError(
            "Binary feature contains values other than "
            f"0, 1, YES or NO: {invalid.unique().tolist()}"
        )

    return normalized.astype(float)


# ============================================================
# PREPARE TRAINING DATA
# ============================================================

def prepare_dataset(
    dataset_path: Path,
    schema: dict,
):
    """
    Load the CSV and prepare model features, target labels
    and patient grouping identifiers.
    """

    if not dataset_path.is_file():
        raise FileNotFoundError(
            "\nTraining dataset not found.\n"
            f"Expected location: {dataset_path.resolve()}\n\n"
            "Place the approved, de-identified CSV file at "
            "this location before training."
        )

    try:
        frame = pd.read_csv(dataset_path)
    except Exception as exc:
        raise ValueError(
            f"Unable to read the CSV dataset: {exc}"
        ) from exc

    if frame.empty:
        raise ValueError(
            "The training CSV contains no data rows."
        )

    feature_names = [
        item["name"]
        for item in schema["features"]
    ]

    target_column = schema["target_column"]
    group_column = schema["patient_group_column"]

    required_columns = (
        feature_names
        + [target_column, group_column]
    )

    missing_columns = [
        column
        for column in required_columns
        if column not in frame.columns
    ]

    if missing_columns:
        raise ValueError(
            "The CSV is missing required columns:\n"
            + "\n".join(missing_columns)
            + "\n\nCheck disease_feature_schema.json."
        )

    # Only the declared feature columns, target and patient
    # group are used. Additional CSV columns are ignored.
    frame = frame[required_columns].copy()

    # Normalize confirmed diagnosis labels.
    frame[target_column] = (
        frame[target_column]
        .astype("string")
        .str.strip()
    )

    # Normalize de-identified patient group IDs.
    frame[group_column] = (
        frame[group_column]
        .astype("string")
        .str.strip()
    )

    # Rows without a confirmed diagnosis or patient group
    # cannot be used for supervised training.
    frame = frame.dropna(
        subset=[target_column, group_column]
    )

    frame = frame[
        frame[target_column].ne("")
        & frame[group_column].ne("")
    ].copy()

    if frame.empty:
        raise ValueError(
            "No usable rows remain after checking diagnosis "
            "labels and patient identifiers."
        )

    # Separate features, target and patient groups.
    X = frame[feature_names].copy()

    y = frame[target_column].astype(str).copy()

    groups = frame[group_column].astype(str).copy()

    # Prepare features according to schema types.
    for feature in schema["features"]:

        name = feature["name"]
        feature_type = feature["type"]

        if feature_type == "numeric":

            X[name] = pd.to_numeric(
                X[name],
                errors="coerce",
            )

            X[name] = X[name].replace(
                [np.inf, -np.inf],
                np.nan,
            )

        elif feature_type == "binary":

            X[name] = normalize_binary_column(
                X[name]
            )

        elif feature_type == "categorical":

            X[name] = (
                X[name]
                .astype("string")
                .str.strip()
                .replace("", pd.NA)
                .astype(object)
            )

            X[name] = X[name].where(
                pd.notna(X[name]),
                np.nan,
            )

    # Check that at least two diagnosis categories exist.
    classes = sorted(y.unique().tolist())

    if len(classes) < 2:
        raise ValueError(
            "The dataset requires at least two distinct "
            "confirmed diagnosis categories."
        )

    # Ensure at least five distinct patient groups per
    # target category for the requested five-fold grouped split.
    group_counts = (
        pd.DataFrame({
            "diagnosis": y,
            "patient_group": groups,
        })
        .groupby("diagnosis")["patient_group"]
        .nunique()
    )

    insufficient = group_counts[
        group_counts < MIN_PATIENTS_PER_CLASS
    ]

    if not insufficient.empty:
        raise ValueError(
            "Insufficient distinct patients for grouped evaluation.\n"
            f"Required: at least {MIN_PATIENTS_PER_CLASS} per diagnosis.\n"
            f"Found: {group_counts.to_dict()}"
        )

    return X, y, groups, classes, group_counts


# ============================================================
# BUILD PREPROCESSING AND CLASSIFICATION PIPELINE
# ============================================================

def build_pipeline(features: list) -> Pipeline:
    """
    Build a scikit-learn pipeline.

    Numeric:
        Median imputation.

    Binary:
        Median imputation.

    Categorical:
        Most-frequent imputation and one-hot encoding.

    Classifier:
        Random Forest.
    """

    numeric_features = [
        feature["name"]
        for feature in features
        if feature["type"] == "numeric"
    ]

    binary_features = [
        feature["name"]
        for feature in features
        if feature["type"] == "binary"
    ]

    categorical_features = [
        feature["name"]
        for feature in features
        if feature["type"] == "categorical"
    ]

    transformers = []

    # Numeric features.
    if numeric_features:

        numeric_pipeline = Pipeline([
            (
                "imputer",
                SimpleImputer(
                    strategy="median",
                    keep_empty_features=True,
                ),
            ),
        ])

        transformers.append((
            "numeric",
            numeric_pipeline,
            numeric_features,
        ))

    # Binary features.
    if binary_features:

        binary_pipeline = Pipeline([
            (
                "imputer",
                SimpleImputer(
                    strategy="most_frequent",
                    keep_empty_features=True,
                ),
            ),
        ])

        transformers.append((
            "binary",
            binary_pipeline,
            binary_features,
        ))

    # Categorical features.
    if categorical_features:

        categorical_pipeline = Pipeline([
            (
                "imputer",
                SimpleImputer(
                    strategy="most_frequent",
                    keep_empty_features=True,
                ),
            ),
            (
                "encoder",
                OneHotEncoder(
                    handle_unknown="ignore",
                ),
            ),
        ])

        transformers.append((
            "categorical",
            categorical_pipeline,
            categorical_features,
        ))

    if not transformers:
        raise ValueError(
            "No usable model features were found."
        )

    preprocessor = ColumnTransformer(
        transformers=transformers,
        remainder="drop",
    )

    classifier = RandomForestClassifier(
        n_estimators=300,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )

    return Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", classifier),
    ])


# ============================================================
# PATIENT-GROUPED HOLDOUT EVALUATION
# ============================================================

def evaluate_model(
    X: pd.DataFrame,
    y: pd.Series,
    groups: pd.Series,
    features: list,
    classes: list,
):
    """
    Evaluate using a grouped holdout fold.

    A patient's records cannot appear in both train and test
    partitions.
    """

    splitter = StratifiedGroupKFold(
        n_splits=NUMBER_OF_SPLITS,
        shuffle=True,
        random_state=RANDOM_STATE,
    )

    selected_split = None

    # Find a fold containing all diagnosis classes in both
    # the training and testing partitions.
    for train_indices, test_indices in splitter.split(
        X,
        y,
        groups,
    ):

        train_classes = set(
            y.iloc[train_indices].unique()
        )

        test_classes = set(
            y.iloc[test_indices].unique()
        )

        if (
            train_classes == set(classes)
            and test_classes == set(classes)
        ):
            selected_split = (
                train_indices,
                test_indices,
            )
            break

    if selected_split is None:
        raise ValueError(
            "Could not create a grouped train/test split "
            "containing every diagnosis class in both partitions. "
            "Review the number of distinct patients per diagnosis "
            "and the distribution of records."
        )

    train_indices, test_indices = selected_split

    train_groups = set(
        groups.iloc[train_indices].unique()
    )

    test_groups = set(
        groups.iloc[test_indices].unique()
    )

    # Safety check: no patient overlap.
    if train_groups.intersection(test_groups):
        raise RuntimeError(
            "Patient-level data leakage detected between "
            "training and testing data."
        )

    X_train = X.iloc[train_indices]
    X_test = X.iloc[test_indices]

    y_train = y.iloc[train_indices]
    y_test = y.iloc[test_indices]

    evaluation_pipeline = build_pipeline(features)

    evaluation_pipeline.fit(
        X_train,
        y_train,
    )

    predictions = evaluation_pipeline.predict(
        X_test
    )

    metrics = {
        "accuracy": float(
            accuracy_score(
                y_test,
                predictions,
            )
        ),

        "macro_f1": float(
            f1_score(
                y_test,
                predictions,
                average="macro",
                zero_division=0,
            )
        ),

        "classification_report": classification_report(
            y_test,
            predictions,
            labels=classes,
            zero_division=0,
            output_dict=True,
        ),

        "confusion_matrix": confusion_matrix(
            y_test,
            predictions,
            labels=classes,
        ).tolist(),

        "class_labels": classes,

        "training_records": int(len(train_indices)),
        "testing_records": int(len(test_indices)),

        "training_patient_groups": int(len(train_groups)),
        "testing_patient_groups": int(len(test_groups)),

        "patient_group_overlap": False,

        "patient_groups_per_diagnosis": {
            str(key): int(value)
            for key, value in group_counts.items()
        } if False else None,
    }

    return metrics


# ============================================================
# TRAIN FINAL MODEL AND SAVE ARTIFACT
# ============================================================

def train_final_model(
    X: pd.DataFrame,
    y: pd.Series,
    schema: dict,
):
    """
    Fit the final research model using all supplied records.

    Its status remains RESEARCH_ONLY.
    """

    pipeline = build_pipeline(
        schema["features"]
    )

    pipeline.fit(X, y)

    artifact = {
        "model": pipeline,

        "model_version": schema["model_version"],

        "feature_schema_version": (
            schema["feature_schema_version"]
        ),

        "features": schema["features"],

        "class_labels": sorted(
            y.unique().tolist()
        ),

        "clinical_validation_status": "RESEARCH_ONLY",

        "trained_at": datetime.now(
            timezone.utc
        ).isoformat(),
    }

    return artifact


# ============================================================
# MAIN TRAINING PROCESS
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Train and evaluate the IntelliTriage "
            "research-only disease classification model."
        )
    )

    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET,
        help="Path to the approved de-identified CSV dataset.",
    )

    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_SCHEMA,
        help="Path to the disease feature schema JSON.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Path where the trained model is saved.",
    )

    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("INTELLITRIAGE DISEASE MODEL TRAINING")
    print("=" * 60)

    # --------------------------------------------------------
    # 1. LOAD SCHEMA
    # --------------------------------------------------------

    print("\n[1/6] Loading feature schema...")

    schema = load_schema(args.schema)

    print("Feature schema loaded.")
    print(
        "Model version:",
        schema["model_version"],
    )

    print(
        "Feature schema version:",
        schema["feature_schema_version"],
    )

    # --------------------------------------------------------
    # 2. LOAD DATASET
    # --------------------------------------------------------

    print("\n[2/6] Loading training dataset...")

    X, y, groups, classes, group_counts = (
        prepare_dataset(
            args.dataset,
            schema,
        )
    )

    print("Dataset loaded successfully.")

    print("Total records:", len(X))
    print("Distinct patients:", groups.nunique())
    print("Diagnosis categories:", classes)

    print("\nPatient groups per diagnosis:")

    for label, count in group_counts.items():
        print(f"  {label}: {count}")

    # --------------------------------------------------------
    # 3. EVALUATE MODEL
    # --------------------------------------------------------

    print("\n[3/6] Evaluating model using patient-grouped split...")

    metrics = evaluate_model(
        X,
        y,
        groups,
        schema["features"],
        classes,
    )

    print("\nEvaluation completed.")

    print(
        "Accuracy:",
        round(metrics["accuracy"], 4),
    )

    print(
        "Macro F1:",
        round(metrics["macro_f1"], 4),
    )

    print(
        "Training records:",
        metrics["training_records"],
    )

    print(
        "Testing records:",
        metrics["testing_records"],
    )

    print(
        "Patient group overlap:",
        metrics["patient_group_overlap"],
    )

    # --------------------------------------------------------
    # 4. TRAIN FINAL RESEARCH MODEL
    # --------------------------------------------------------

    print("\n[4/6] Training final research model...")

    artifact = train_final_model(
        X,
        y,
        schema,
    )

    artifact["metrics"] = metrics

    artifact["dataset_sha256"] = sha256_file(
        args.dataset
    )

    # --------------------------------------------------------
    # 5. SAVE MODEL
    # --------------------------------------------------------

    print("\n[5/6] Saving model artifact...")

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    joblib.dump(
        artifact,
        args.output,
        compress=3,
    )

    artifact_hash = sha256_file(
        args.output
    )

    # --------------------------------------------------------
    # 6. SAVE VALIDATION REPORT
    # --------------------------------------------------------

    print("\n[6/6] Creating validation report...")

    report = {
        "model_version": schema["model_version"],

        "feature_schema_version": (
            schema["feature_schema_version"]
        ),

        "clinical_validation_status": "RESEARCH_ONLY",

        "artifact_path": str(
            args.output.resolve()
        ),

        "artifact_sha256": artifact_hash,

        "dataset_sha256": artifact["dataset_sha256"],

        "trained_at": artifact["trained_at"],

        "metrics": metrics,

        "warning": (
            "This is a research model evaluation. "
            "These results do not establish clinical validity "
            "and do not authorize clinical deployment."
        ),
    }

    report_path = args.output.with_suffix(
        ".validation.json"
    )

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with report_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            report,
            file,
            indent=2,
        )

    # --------------------------------------------------------
    # FINAL SUMMARY
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("MODEL TRAINING COMPLETED")
    print("=" * 60)

    print("\nModel file:")
    print(args.output.resolve())

    print("\nValidation report:")
    print(report_path.resolve())

    print("\nSHA-256:")
    print(artifact_hash)

    print("\nClinical status:")
    print("RESEARCH_ONLY")

    print("\nAccuracy:")
    print(round(metrics["accuracy"], 4))

    print("\nMacro F1:")
    print(round(metrics["macro_f1"], 4))

    print(
        "\nIMPORTANT: The model remains research-only. "
        "Independent clinical validation and formal approval "
        "are required before patient-care use."
    )


# ============================================================
# SCRIPT ENTRY POINT
# ============================================================

if __name__ == "__main__":

    try:
        main()

    except (
        FileNotFoundError,
        ValueError,
        RuntimeError,
    ) as exc:

        print(
            "\nTRAINING ERROR:",
            str(exc),
            file=sys.stderr,
        )

        sys.exit(1)

    except Exception as exc:

        print(
            "\nUNEXPECTED TRAINING ERROR:",
            repr(exc),
            file=sys.stderr,
        )

        raise
