import os
import sys
from pathlib import Path

os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

import tensorflow as tf
import torch
import pandas as pd
import json

BASE_DIR = Path(__file__).resolve().parents[1]
MODELS_DIR = BASE_DIR / "trained_models"

print("=" * 70)
print("1. INSPECTING DATASET LABELS & CLASSES")
print("=" * 70)

csv_path = BASE_DIR / "datasets" / "processed" / "ai_training_tokenized.csv"
if csv_path.exists():
    df = pd.read_csv(csv_path)
    print(f"Dataset File: {csv_path.name}")
    print(f"Total Rows  : {len(df)}")
    print(f"Unique Labels in 'Label' column: {sorted(df['Label'].unique().tolist())}")
    print(f"Total Unique Classes: {len(df['Label'].unique())}")
    print("\nExact Label -> Disease breakdown:")
    grp = df.groupby(['Label', 'Disease']).size().reset_index(name='count')
    for _, row in grp.iterrows():
        print(f"  Class {row['Label']}: {row['Disease']} (samples: {row['count']})")
else:
    print(f"File not found: {csv_path}")

print("\n" + "=" * 70)
print("2. INSPECTING KERAS MODELS IN trained_models/")
print("=" * 70)

for f in sorted(MODELS_DIR.glob("*.keras")):
    try:
        m = tf.keras.models.load_model(str(f), compile=False)
        out_layer = m.layers[-1]
        out_shape = m.output_shape
        units = getattr(out_layer, 'units', 'N/A')
        print(f"\nModel File: {f.name}")
        print(f"  Architecture: {m.name}")
        print(f"  Input Shape : {m.input_shape}")
        print(f"  Output Shape: {out_shape}")
        print(f"  Num Classes : {units}")
        print(f"  Output Layer: {out_layer.name} ({out_layer.__class__.__name__}), activation={getattr(out_layer, 'activation', None).__name__ if hasattr(out_layer, 'activation') else 'N/A'}")
    except Exception as e:
        print(f"Model File: {f.name} -> ERROR: {e}")

print("\n" + "=" * 70)
print("3. INSPECTING FEATURE SELECTION KERAS MODELS")
print("=" * 70)
fs_dir = MODELS_DIR / "feature_selection"
if fs_dir.exists():
    for f in sorted(fs_dir.glob("*.keras")):
        try:
            m = tf.keras.models.load_model(str(f), compile=False)
            out_layer = m.layers[-1]
            units = getattr(out_layer, 'units', 'N/A')
            print(f"  {f.name}: input={m.input_shape}, output={m.output_shape}, classes={units}")
        except Exception as e:
            print(f"  {f.name}: ERROR {e}")

print("\n" + "=" * 70)
print("4. INSPECTING PYTORCH MODELS IN trained_models/")
print("=" * 70)

for f in sorted(MODELS_DIR.glob("*.pth")):
    try:
        state = torch.load(str(f), map_location='cpu', weights_only=False)
        print(f"\nModel File: {f.name}")
        if isinstance(state, dict):
            print(f"  State Dict Keys: {len(state)} tensor weights")
            # Look for classifier/head weights
            for k, v in state.items():
                if any(w in k.lower() for w in ['classifier', 'dense', 'fc', 'head', 'out_proj', 'linear', 'prediction']):
                    print(f"    {k}: shape {list(v.shape)}")
        else:
            print(f"  Object Type: {type(state)}")
    except Exception as e:
        print(f"Model File: {f.name} -> ERROR: {e}")

print("\n" + "=" * 70)
print("INSPECTION COMPLETE")
print("=" * 70)
