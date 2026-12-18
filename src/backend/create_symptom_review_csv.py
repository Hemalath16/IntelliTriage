#!/usr/bin/env python3
"""
IntelliTriage Phase 2 symptom-review CSV repair/helper.

- Rebuilds inherited_symptom_feature_review.csv in the exact order of
  ml/disease_feature_schema.json (126 symptoms expected).
- Preserves existing review entries from the target CSV.
- Adds draft definitions and candidate key suggestions for reviewer consideration.
- Candidate keys are written ONLY to notes, never to approved_canonical_symptom_key.
- Never approves/excludes a feature or invents reviewer metadata.

Run from src/backend:
    python .\\create_symptom_review_csv.py
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

COLUMNS = [
    "legacy_dataset_column",
    "inherited_normalized_key",
    "reviewed_definition",
    "approved_canonical_symptom_key",
    "review_status",
    "clinical_review_basis",
    "reviewed_by",
    "reviewed_at",
    "notes",
]

# Drafts are suggestions only. They are not clinically approved terminology.
DRAFT_ROWS: list[dict[str, str]] = [
  {
    "legacy_dataset_column": "Itching",
    "inherited_normalized_key": "itching",
    "draft_definition": "Unpleasant skin sensation that creates an urge to scratch.",
    "candidate_key": "itching",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "SkinRash",
    "inherited_normalized_key": "skin_rash",
    "draft_definition": "Visible change or eruption affecting the skin; morphology and distribution are not specified by this label.",
    "candidate_key": "skin_rash",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "NodalSkinEruptions",
    "inherited_normalized_key": "nodal_skin_eruptions",
    "draft_definition": "The phrase is unclear; the source definition is needed before it can be interpreted.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "ContinuousSneezing",
    "inherited_normalized_key": "continuous_sneezing",
    "draft_definition": "Repeated or persistent episodes of sneezing.",
    "candidate_key": "continuous_sneezing",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Shivering",
    "inherited_normalized_key": "shivering",
    "draft_definition": "Involuntary trembling or shaking of the body.",
    "candidate_key": "shivering",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Chills",
    "inherited_normalized_key": "chills",
    "draft_definition": "Subjective feeling of coldness, sometimes accompanied by shivering.",
    "candidate_key": "chills",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "JointPain",
    "inherited_normalized_key": "joint_pain",
    "draft_definition": "Pain in one or more joints.",
    "candidate_key": "joint_pain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "StomachPain",
    "inherited_normalized_key": "stomach_pain",
    "draft_definition": "Pain reported in the stomach or upper abdominal region; exact anatomical site is not specified.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "Acidity",
    "inherited_normalized_key": "acidity",
    "draft_definition": "The label may refer to acid-related discomfort such as heartburn; exact intended symptom is unclear.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "UlcersOnTongue",
    "inherited_normalized_key": "ulcers_on_tongue",
    "draft_definition": "Ulcerative sores affecting the tongue.",
    "candidate_key": "ulcers_on_tongue",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "MuscleWasting",
    "inherited_normalized_key": "muscle_wasting",
    "draft_definition": "Reduction in muscle bulk or mass.",
    "candidate_key": "muscle_wasting",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Vomiting",
    "inherited_normalized_key": "vomiting",
    "draft_definition": "Expulsion of stomach contents through the mouth.",
    "candidate_key": "vomiting",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "BurningMicturition",
    "inherited_normalized_key": "burning_micturition",
    "draft_definition": "Burning or painful sensation during urination.",
    "candidate_key": "burning_micturition",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "SpottingUrination",
    "inherited_normalized_key": "spotting_urination",
    "draft_definition": "The phrase is unclear and may refer to blood spotting or another urinary symptom.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "Fatigue",
    "inherited_normalized_key": "fatigue",
    "draft_definition": "Subjective feeling of tiredness or reduced energy.",
    "candidate_key": "fatigue",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "WeightGain",
    "inherited_normalized_key": "weight_gain",
    "draft_definition": "Increase in body weight over time.",
    "candidate_key": "weight_gain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Anxiety",
    "inherited_normalized_key": "anxiety",
    "draft_definition": "Feeling of worry, fear, or unease.",
    "candidate_key": "anxiety",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "ColdHandsAndFeet",
    "inherited_normalized_key": "cold_hands_and_feet",
    "draft_definition": "Reported or observed coldness of the hands and feet.",
    "candidate_key": "cold_hands_and_feet",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "MoodSwings",
    "inherited_normalized_key": "mood_swings",
    "draft_definition": "Noticeable changes in mood over time.",
    "candidate_key": "mood_swings",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "WeightLoss",
    "inherited_normalized_key": "weight_loss",
    "draft_definition": "Decrease in body weight over time.",
    "candidate_key": "weight_loss",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Restlessness",
    "inherited_normalized_key": "restlessness",
    "draft_definition": "Difficulty remaining still or a subjective sense of agitation.",
    "candidate_key": "restlessness",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Lethargy",
    "inherited_normalized_key": "lethargy",
    "draft_definition": "Marked tiredness, reduced energy, or diminished alertness.",
    "candidate_key": "lethargy",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "PatchesInThroat",
    "inherited_normalized_key": "patches_in_throat",
    "draft_definition": "Visible patches or areas of discoloration on the throat or tonsillar region.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "IrregularSugarLevel",
    "inherited_normalized_key": "irregular_sugar_level",
    "draft_definition": "An abnormal or fluctuating blood glucose measurement; this is a laboratory finding rather than a symptom.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "Cough",
    "inherited_normalized_key": "cough",
    "draft_definition": "Forceful expulsion of air from the lungs, often as a protective reflex.",
    "candidate_key": "cough",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "HighFever",
    "inherited_normalized_key": "high_fever",
    "draft_definition": "Reported or measured elevated body temperature.",
    "candidate_key": "high_fever",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "SunkenEyes",
    "inherited_normalized_key": "sunken_eyes",
    "draft_definition": "Eyes that appear unusually recessed within the orbital sockets.",
    "candidate_key": "sunken_eyes",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "Breathlessness",
    "inherited_normalized_key": "breathlessness",
    "draft_definition": "Subjective sensation of difficult or uncomfortable breathing.",
    "candidate_key": "breathlessness",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Sweating",
    "inherited_normalized_key": "sweating",
    "draft_definition": "Production of perspiration beyond the expected baseline or in a reported episode.",
    "candidate_key": "sweating",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Dehydration",
    "inherited_normalized_key": "dehydration",
    "draft_definition": "A state of insufficient body water; not itself a specific symptom.",
    "candidate_key": "dehydration",
    "review_flag": "Condition/state, not clearly a symptom — clinician must decide eligibility"
  },
  {
    "legacy_dataset_column": "Indigestion",
    "inherited_normalized_key": "indigestion",
    "draft_definition": "Upper abdominal discomfort or digestive symptoms after eating; exact symptom pattern is unspecified.",
    "candidate_key": "indigestion",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Headache",
    "inherited_normalized_key": "headache",
    "draft_definition": "Pain or discomfort in the head.",
    "candidate_key": "headache",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "YellowishSkin",
    "inherited_normalized_key": "yellowish_skin",
    "draft_definition": "Yellow discoloration of the skin.",
    "candidate_key": "yellowish_skin",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "DarkUrine",
    "inherited_normalized_key": "dark_urine",
    "draft_definition": "Urine that appears darker than the person's usual urine color.",
    "candidate_key": "dark_urine",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Nausea",
    "inherited_normalized_key": "nausea",
    "draft_definition": "Subjective feeling of needing to vomit.",
    "candidate_key": "nausea",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "LossOfAppetite",
    "inherited_normalized_key": "loss_of_appetite",
    "draft_definition": "Reduced desire to eat.",
    "candidate_key": "loss_of_appetite",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "PainBehindTheEyes",
    "inherited_normalized_key": "pain_behind_the_eyes",
    "draft_definition": "Pain perceived behind or around the eyes.",
    "candidate_key": "pain_behind_the_eyes",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "BackPain",
    "inherited_normalized_key": "back_pain",
    "draft_definition": "Pain located in the back.",
    "candidate_key": "back_pain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Constipation",
    "inherited_normalized_key": "constipation",
    "draft_definition": "Infrequent or difficult passage of stool.",
    "candidate_key": "constipation",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "AbdominalPain",
    "inherited_normalized_key": "abdominal_pain",
    "draft_definition": "Pain located in the abdomen.",
    "candidate_key": "abdominal_pain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Diarrhea",
    "inherited_normalized_key": "diarrhea",
    "draft_definition": "Loose or watery stools, often with increased frequency.",
    "candidate_key": "diarrhea",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "MildFever",
    "inherited_normalized_key": "mild_fever",
    "draft_definition": "Reported or measured mildly elevated body temperature.",
    "candidate_key": "mild_fever",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "YellowUrine",
    "inherited_normalized_key": "yellow_urine",
    "draft_definition": "Urine described as yellow; this may be normal and is not sufficiently specific by itself.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "YellowingOfEyes",
    "inherited_normalized_key": "yellowing_of_eyes",
    "draft_definition": "Yellow discoloration of the whites of the eyes.",
    "candidate_key": "yellowing_of_eyes",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "AcuteLiverFailure",
    "inherited_normalized_key": "acute_liver_failure",
    "draft_definition": "Acute loss of liver function; this is a serious clinical condition/diagnosis, not a symptom.",
    "candidate_key": "acute_liver_failure",
    "review_flag": "Condition/state, not clearly a symptom — clinician must decide eligibility"
  },
  {
    "legacy_dataset_column": "SwellingOfStomach",
    "inherited_normalized_key": "swelling_of_stomach",
    "draft_definition": "Visible or reported swelling in the stomach or abdominal area.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "SwelledLymphNodes",
    "inherited_normalized_key": "swelled_lymph_nodes",
    "draft_definition": "Enlargement of one or more lymph nodes.",
    "candidate_key": "swelled_lymph_nodes",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "Malaise",
    "inherited_normalized_key": "malaise",
    "draft_definition": "General feeling of discomfort, illness, or being unwell.",
    "candidate_key": "malaise",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "BlurredAndDistortedVision",
    "inherited_normalized_key": "blurred_and_distorted_vision",
    "draft_definition": "Vision that appears blurred, distorted, or out of focus.",
    "candidate_key": "blurred_and_distorted_vision",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Phlegm",
    "inherited_normalized_key": "phlegm",
    "draft_definition": "Mucus coughed up or cleared from the respiratory tract.",
    "candidate_key": "phlegm",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "ThroatIrritation",
    "inherited_normalized_key": "throat_irritation",
    "draft_definition": "Irritating or scratchy sensation in the throat.",
    "candidate_key": "throat_irritation",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "RednessOfEyes",
    "inherited_normalized_key": "redness_of_eyes",
    "draft_definition": "Visible redness of the eye or conjunctival surface.",
    "candidate_key": "redness_of_eyes",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "SinusPressure",
    "inherited_normalized_key": "sinus_pressure",
    "draft_definition": "Subjective pressure or fullness around the sinus areas of the face.",
    "candidate_key": "sinus_pressure",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "RunnyNose",
    "inherited_normalized_key": "runny_nose",
    "draft_definition": "Nasal discharge or fluid running from the nose.",
    "candidate_key": "runny_nose",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Congestion",
    "inherited_normalized_key": "congestion",
    "draft_definition": "Blockage or stuffiness; the affected body site is not specified.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "ChestPain",
    "inherited_normalized_key": "chest_pain",
    "draft_definition": "Pain or discomfort in the chest.",
    "candidate_key": "chest_pain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "WeaknessInLimbs",
    "inherited_normalized_key": "weakness_in_limbs",
    "draft_definition": "Reduced strength or a feeling of weakness affecting one or more limbs.",
    "candidate_key": "weakness_in_limbs",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "FastHeartRate",
    "inherited_normalized_key": "fast_heart_rate",
    "draft_definition": "Heart rate above the expected range for the relevant context.",
    "candidate_key": "fast_heart_rate",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "PainDuringBowelMovements",
    "inherited_normalized_key": "pain_during_bowel_movements",
    "draft_definition": "Pain occurring during passage of stool.",
    "candidate_key": "pain_during_bowel_movements",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "PainInAnalRegion",
    "inherited_normalized_key": "pain_in_anal_region",
    "draft_definition": "Pain located in or around the anus.",
    "candidate_key": "pain_in_anal_region",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "BloodyStool",
    "inherited_normalized_key": "bloody_stool",
    "draft_definition": "Visible blood in or on stool.",
    "candidate_key": "bloody_stool",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "IrritationInAnus",
    "inherited_normalized_key": "irritation_in_anus",
    "draft_definition": "Irritation, itching, or discomfort around the anus; exact sensation is not specified.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "NeckPain",
    "inherited_normalized_key": "neck_pain",
    "draft_definition": "Pain located in the neck.",
    "candidate_key": "neck_pain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Dizziness",
    "inherited_normalized_key": "dizziness",
    "draft_definition": "A subjective sensation such as light-headedness or spinning; the exact experience is not specified.",
    "candidate_key": "dizziness",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Cramps",
    "inherited_normalized_key": "cramps",
    "draft_definition": "Sudden involuntary muscle tightening or painful contraction; body location is not specified.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "Bruising",
    "inherited_normalized_key": "bruising",
    "draft_definition": "Discoloration of the skin caused by bleeding beneath the skin after small-vessel injury.",
    "candidate_key": "bruising",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "Obesity",
    "inherited_normalized_key": "obesity",
    "draft_definition": "Excess body fat classified using an accepted clinical measure; this is a condition, not a symptom.",
    "candidate_key": "obesity",
    "review_flag": "Condition/state, not clearly a symptom — clinician must decide eligibility"
  },
  {
    "legacy_dataset_column": "SwollenLegs",
    "inherited_normalized_key": "swollen_legs",
    "draft_definition": "Swelling affecting one or both legs.",
    "candidate_key": "swollen_legs",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "SwollenBloodVessels",
    "inherited_normalized_key": "swollen_blood_vessels",
    "draft_definition": "Visible or palpable enlargement of blood vessels; exact vessel type and site are unclear.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "PuffyFaceAndEyes",
    "inherited_normalized_key": "puffy_face_and_eyes",
    "draft_definition": "Visible puffiness or swelling of the face and around the eyes.",
    "candidate_key": "puffy_face_and_eyes",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "EnlargedThyroid",
    "inherited_normalized_key": "enlarged_thyroid",
    "draft_definition": "Enlargement of the thyroid gland.",
    "candidate_key": "enlarged_thyroid",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "BrittleNails",
    "inherited_normalized_key": "brittle_nails",
    "draft_definition": "Nails that break, split, or fragment unusually easily.",
    "candidate_key": "brittle_nails",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "SwollenExtremeties",
    "inherited_normalized_key": "swollen_extremeties",
    "draft_definition": "Swelling affecting the hands, feet, arms, or legs; exact sites are not specified.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "ExcessiveHunger",
    "inherited_normalized_key": "excessive_hunger",
    "draft_definition": "Unusually increased sensation or drive to eat.",
    "candidate_key": "excessive_hunger",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "DryingAndTinglingLips",
    "inherited_normalized_key": "drying_and_tingling_lips",
    "draft_definition": "Dryness and tingling sensations affecting the lips.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "SlurredSpeech",
    "inherited_normalized_key": "slurred_speech",
    "draft_definition": "Speech that is unclear or poorly articulated.",
    "candidate_key": "slurred_speech",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "KneePain",
    "inherited_normalized_key": "knee_pain",
    "draft_definition": "Pain located in or around the knee joint.",
    "candidate_key": "knee_pain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "HipJointPain",
    "inherited_normalized_key": "hip_joint_pain",
    "draft_definition": "Pain located in or around the hip joint.",
    "candidate_key": "hip_joint_pain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "MuscleWeakness",
    "inherited_normalized_key": "muscle_weakness",
    "draft_definition": "Reduced muscle strength or a subjective feeling of reduced strength.",
    "candidate_key": "muscle_weakness",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "StiffNeck",
    "inherited_normalized_key": "stiff_neck",
    "draft_definition": "Reduced neck movement or a sensation of neck stiffness.",
    "candidate_key": "stiff_neck",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "SwellingJoints",
    "inherited_normalized_key": "swelling_joints",
    "draft_definition": "Swelling affecting one or more joints.",
    "candidate_key": "swelling_joints",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "MovementStiffness",
    "inherited_normalized_key": "movement_stiffness",
    "draft_definition": "Difficulty or reduced ease of movement due to stiffness.",
    "candidate_key": "movement_stiffness",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "SpinningMovements",
    "inherited_normalized_key": "spinning_movements",
    "draft_definition": "The phrase may describe a spinning sensation or involuntary movement; source meaning is unclear.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "LossOfBalance",
    "inherited_normalized_key": "loss_of_balance",
    "draft_definition": "Difficulty maintaining postural stability.",
    "candidate_key": "loss_of_balance",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Unsteadiness",
    "inherited_normalized_key": "unsteadiness",
    "draft_definition": "Feeling or observation of instability while standing or walking.",
    "candidate_key": "unsteadiness",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "WeaknessOfOneBodySide",
    "inherited_normalized_key": "weakness_of_one_body_side",
    "draft_definition": "Weakness affecting one side of the body.",
    "candidate_key": "weakness_of_one_body_side",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "LossOfSmell",
    "inherited_normalized_key": "loss_of_smell",
    "draft_definition": "Reduced or absent ability to detect odors.",
    "candidate_key": "loss_of_smell",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "BladderDiscomfort",
    "inherited_normalized_key": "bladder_discomfort",
    "draft_definition": "Discomfort perceived in the bladder or lower pelvic region.",
    "candidate_key": "bladder_discomfort",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "FoulSmellOfUrine",
    "inherited_normalized_key": "foul_smell_of_urine",
    "draft_definition": "Urine reported or observed to have an unusually unpleasant odor.",
    "candidate_key": "foul_smell_of_urine",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "ContinuousFeelOfUrine",
    "inherited_normalized_key": "continuous_feel_of_urine",
    "draft_definition": "The phrase may mean persistent urge to urinate or a continuous urinary sensation; exact meaning is unclear.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "PassageOfGases",
    "inherited_normalized_key": "passage_of_gases",
    "draft_definition": "Passing intestinal gas through the rectum.",
    "candidate_key": "passage_of_gases",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "InternalItching",
    "inherited_normalized_key": "internal_itching",
    "draft_definition": "Itching perceived internally; the anatomical site is not specified.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "ToxicLook_Typhos",
    "inherited_normalized_key": "toxic_look_typhos",
    "draft_definition": "The phrase appears to describe a toxic appearance associated with typhoid, but the source meaning is uncertain.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "Depression",
    "inherited_normalized_key": "depression",
    "draft_definition": "Persistent low mood or loss of interest may be intended; the label does not specify whether symptom or diagnosis.",
    "candidate_key": "depression",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Irritability",
    "inherited_normalized_key": "irritability",
    "draft_definition": "Increased tendency to become annoyed, frustrated, or easily upset.",
    "candidate_key": "irritability",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "MusclePain",
    "inherited_normalized_key": "muscle_pain",
    "draft_definition": "Pain affecting one or more muscles.",
    "candidate_key": "muscle_pain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "AlteredSensorium",
    "inherited_normalized_key": "altered_sensorium",
    "draft_definition": "Change from usual awareness, responsiveness, or mental state.",
    "candidate_key": "altered_sensorium",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "RedSpotsOverBody",
    "inherited_normalized_key": "red_spots_over_body",
    "draft_definition": "Visible red spots or lesions over the body.",
    "candidate_key": "red_spots_over_body",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "BellyPain",
    "inherited_normalized_key": "belly_pain",
    "draft_definition": "Pain described in the belly or abdomen.",
    "candidate_key": "belly_pain",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "AbnormalMenstruation",
    "inherited_normalized_key": "abnormal_menstruation",
    "draft_definition": "Menstrual pattern that differs from the expected pattern; the specific abnormality is not stated.",
    "candidate_key": "abnormal_menstruation",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "DischromicPatches",
    "inherited_normalized_key": "dischromic_patches",
    "draft_definition": "Patches of skin with altered pigmentation or color.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "WateringFromEyes",
    "inherited_normalized_key": "watering_from_eyes",
    "draft_definition": "Excessive tearing or watery discharge from the eyes.",
    "candidate_key": "watering_from_eyes",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "IncreasedAppetite",
    "inherited_normalized_key": "increased_appetite",
    "draft_definition": "Greater-than-usual desire to eat.",
    "candidate_key": "increased_appetite",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "Polyuria",
    "inherited_normalized_key": "polyuria",
    "draft_definition": "Production of an abnormally large volume of urine.",
    "candidate_key": "polyuria",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "MucoidSputum",
    "inherited_normalized_key": "mucoid_sputum",
    "draft_definition": "Sputum with a mucus-like character.",
    "candidate_key": "mucoid_sputum",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "RustySputum",
    "inherited_normalized_key": "rusty_sputum",
    "draft_definition": "Sputum described as rust-colored.",
    "candidate_key": "rusty_sputum",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "LackOfConcentration",
    "inherited_normalized_key": "lack_of_concentration",
    "draft_definition": "Difficulty maintaining attention or focus.",
    "candidate_key": "lack_of_concentration",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "VisualDisturbances",
    "inherited_normalized_key": "visual_disturbances",
    "draft_definition": "A broad label for changes in vision; the specific disturbance is not stated.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "Coma",
    "inherited_normalized_key": "coma",
    "draft_definition": "Deep state of unresponsiveness; this is a critical clinical state, not a symptom.",
    "candidate_key": "coma",
    "review_flag": "Condition/state, not clearly a symptom — clinician must decide eligibility"
  },
  {
    "legacy_dataset_column": "StomachBleeding",
    "inherited_normalized_key": "stomach_bleeding",
    "draft_definition": "The phrase may refer to bleeding in the stomach or gastrointestinal tract; source meaning is unclear.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "DistentionOfAbdomen",
    "inherited_normalized_key": "distention_of_abdomen",
    "draft_definition": "Visible or measurable enlargement/fullness of the abdomen.",
    "candidate_key": "distention_of_abdomen",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "fluid_overload",
    "inherited_normalized_key": "fluid_overload",
    "draft_definition": "Excess accumulation of fluid in the body; this is a clinical condition/state, not a symptom.",
    "candidate_key": "fluid_overload",
    "review_flag": "Condition/state, not clearly a symptom — clinician must decide eligibility"
  },
  {
    "legacy_dataset_column": "BloodInSputum",
    "inherited_normalized_key": "blood_in_sputum",
    "draft_definition": "Blood present in coughed-up sputum.",
    "candidate_key": "blood_in_sputum",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "ProminentVeinsOnCalf",
    "inherited_normalized_key": "prominent_veins_on_calf",
    "draft_definition": "Unusually visible or enlarged veins over the calf.",
    "candidate_key": "prominent_veins_on_calf",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "Palpitations",
    "inherited_normalized_key": "palpitations",
    "draft_definition": "Subjective awareness of heartbeat, such as pounding, racing, or irregular beats.",
    "candidate_key": "palpitations",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "PainfulWalking",
    "inherited_normalized_key": "painful_walking",
    "draft_definition": "Pain or discomfort occurring during walking; body location is not specified.",
    "candidate_key": "painful_walking",
    "review_flag": "Draft interpretation — verify against source dataset and clinical terminology"
  },
  {
    "legacy_dataset_column": "PusFilledPimples",
    "inherited_normalized_key": "pus_filled_pimples",
    "draft_definition": "Pimple-like skin lesions containing visible pus.",
    "candidate_key": "pus_filled_pimples",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "Blackheads",
    "inherited_normalized_key": "blackheads",
    "draft_definition": "Open comedones with a dark surface plug.",
    "candidate_key": "blackheads",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "Scurring",
    "inherited_normalized_key": "scurring",
    "draft_definition": "The inherited label is unclear and may be misspelled; source documentation is required.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "SkinPeeling",
    "inherited_normalized_key": "skin_peeling",
    "draft_definition": "Shedding or peeling of the outer skin layer.",
    "candidate_key": "skin_peeling",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "SilverLikeDusting",
    "inherited_normalized_key": "silver_like_dusting",
    "draft_definition": "A silvery dust-like scale or appearance on the skin; precise morphology is unclear.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "SmallDentsInNails",
    "inherited_normalized_key": "small_dents_in_nails",
    "draft_definition": "Small pits or depressions on the nail surface.",
    "candidate_key": "small_dents_in_nails",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "InflammatoryNails",
    "inherited_normalized_key": "inflammatory_nails",
    "draft_definition": "Inflammation or inflammatory changes around or involving the nails; exact finding is unclear.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  },
  {
    "legacy_dataset_column": "Blister",
    "inherited_normalized_key": "blister",
    "draft_definition": "A raised skin lesion containing fluid.",
    "candidate_key": "blister",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "RedSoreAroundNose",
    "inherited_normalized_key": "red_sore_around_nose",
    "draft_definition": "A red sore or lesion around the nose.",
    "candidate_key": "red_sore_around_nose",
    "review_flag": "Clinical sign/observation — confirm scope and feature definition"
  },
  {
    "legacy_dataset_column": "YellowCrustOoze",
    "inherited_normalized_key": "yellow_crust_ooze",
    "draft_definition": "Yellow crusting or discharge from a skin lesion.",
    "candidate_key": "",
    "review_flag": "Unclear source term — obtain source definition/clinical clarification"
  }
]

DRAFTS: dict[str, dict[str, str]] = {row["legacy_dataset_column"]: row for row in DRAFT_ROWS}


def locate_backend_root() -> Path:
    script_dir = Path(__file__).resolve().parent
    if (script_dir / "ml" / "disease_feature_schema.json").is_file():
        return script_dir
    cwd = Path.cwd()
    if (cwd / "ml" / "disease_feature_schema.json").is_file():
        return cwd
    raise FileNotFoundError(
        "Cannot find ml/disease_feature_schema.json. "
        "Place this script inside src/backend and run it there."
    )


def read_existing(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    result: dict[str, dict[str, str]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "legacy_dataset_column" not in reader.fieldnames:
            raise ValueError(f"Existing CSV has an invalid header: {path}")
        for line_number, raw in enumerate(reader, start=2):
            name = (raw.get("legacy_dataset_column") or "").strip()
            if not name:
                continue
            if name in result:
                raise ValueError(f"Duplicate symptom {name!r} in existing CSV row {line_number}")
            result[name] = {col: (raw.get(col) or "").strip() for col in COLUMNS}
    return result


def main() -> int:
    backend = locate_backend_root()
    schema_path = backend / "ml" / "disease_feature_schema.json"
    target = backend / "ml" / "data" / "multimodal_v2" / "phase2_review" / "inherited_symptom_feature_review.csv"
    target.parent.mkdir(parents=True, exist_ok=True)

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    features = [
        item for item in schema.get("input_features", [])
        if isinstance(item, dict)
        and item.get("input_source") == "visit_symptoms_or_clinical_observations"
    ]
    names = [item.get("dataset_column", "") for item in features]
    if len(names) != 126 or any(not name for name in names) or len(set(names)) != 126:
        raise ValueError(f"Expected 126 unique symptom definitions in source schema; found {len(names)}.")

    existing = read_existing(target)
    unknown = sorted(set(existing) - set(names))
    if unknown:
        raise ValueError("Existing CSV contains symptoms absent from source schema: " + ", ".join(unknown))

    output_rows: list[dict[str, str]] = []
    for feature in features:
        name = feature["dataset_column"]
        old = existing.get(name, {})
        draft = DRAFTS.get(name, {})

        definition = old.get("reviewed_definition", "") or draft.get("draft_definition", "")
        notes = old.get("notes", "")
        candidate = draft.get("candidate_key", "")
        review_flag = draft.get("review_flag", "Draft definition requires clinical review.")

        if candidate:
            marker = f"Draft candidate key: {candidate} (NOT APPROVED)."
        else:
            marker = "No candidate key proposed; source meaning requires clinical clarification."
        if marker not in notes:
            notes = (marker + " " + notes).strip()

        status = old.get("review_status", "") or "needs_review"
        # Preserve any actual decision already entered, but never create one here.
        row = {
            "legacy_dataset_column": name,
            "inherited_normalized_key": feature.get("normalized_input_key", ""),
            "reviewed_definition": definition,
            "approved_canonical_symptom_key": old.get("approved_canonical_symptom_key", ""),
            "review_status": status,
            "clinical_review_basis": old.get("clinical_review_basis", ""),
            "reviewed_by": old.get("reviewed_by", ""),
            "reviewed_at": old.get("reviewed_at", ""),
            "notes": (review_flag + " " + notes).strip(),
        }
        output_rows.append(row)

    if len(output_rows) != 126:
        raise RuntimeError("Internal row-count check failed.")

    backup = None
    if target.exists():
        backup = target.with_name(
            target.stem + ".backup-" + datetime.now().strftime("%Y%m%d_%H%M%S") + target.suffix
        )
        shutil.copy2(target, backup)

    temp = target.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(output_rows)
    temp.replace(target)

    with target.open("r", encoding="utf-8-sig", newline="") as handle:
        check = list(csv.DictReader(handle))

    if len(check) != 126 or list(check[0].keys()) != COLUMNS:
        raise RuntimeError("Saved CSV failed verification.")
    if [row["legacy_dataset_column"] for row in check] != names:
        raise RuntimeError("Saved CSV order does not match disease_feature_schema.json.")

    with_definitions = sum(bool(row["reviewed_definition"].strip()) for row in check)
    pending = sum(row["review_status"].strip().lower() == "needs_review" for row in check)
    print("SYMPTOM REVIEW CSV READY")
    print(f"CSV: {target}")
    print(f"Rows: {len(check)} (expected 126)")
    print(f"Definitions populated: {with_definitions} / 126")
    print(f"Rows still needing clinical review: {pending}")
    print("Canonical approval fields were not auto-filled.")
    print("Review statuses and reviewer metadata were not fabricated.")
    if backup:
        print(f"Backup: {backup}")
    print("NOTE: Draft wording and candidate keys require qualified clinical review.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
