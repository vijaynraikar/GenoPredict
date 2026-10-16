"""GenomeAI - Pre-Training Feature Selection Experiment for Objective 3

Performs pre-training feature selection on the 201-bp genomic sequence window
using Mutual Information / Chi-Square criteria fitted ONLY on the training dataset.

Evaluates 5 input feature subset sizes:
- 201 features (Full Input)
- 150 features
- 100 features
- 75 features
- 50 features

Trains the Multi-Scale SE-ResCNN architecture on each subset under strictly consistent
hyperparameters and dataset splits, avoiding data leakage.
"""

import ast
import json
import os
import sys
import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import tensorflow as tf
from sklearn.feature_selection import chi2, mutual_info_classif
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)

# Project paths
BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.ai.class_weights import get_class_weights
from backend.ai.cnn_model import build_se_rescnn_model
from backend.ai.data_loader import load_data
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint, ReduceLROnPlateau
from tensorflow.keras.utils import to_categorical

# Output Directories
MODELS_DIR = BASE_DIR / "trained_models" / "feature_selection"
REPORTS_DIR = BASE_DIR / "reports" / "feature_selection"
ARTIFACT_DIR = Path(r"C:\Users\Suhani\.gemini\antigravity-ide\brain\1a127854-69f5-458f-b6ac-1d342898f695")

MODELS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)


def run_feature_selection_experiments():
    print("=" * 80)
    print("GENOMEAI OBJECTIVE 3: FEATURE SELECTION EXPERIMENTAL SUITE")
    print("=" * 80)

    # 1. Fix Random Seeds for Reproducibility
    np.random.seed(42)
    tf.random.set_seed(42)

    # 2. Load Dataset Split (Strict 70% Train, 15% Val, 15% Test)
    print("\nLoading dataset splits...")
    X_train, X_val, X_test, y_train, y_val, y_test = load_data(return_val=True)
    num_classes = 10

    # Categorical targets
    y_train_cat = to_categorical(y_train, num_classes=num_classes)
    y_val_cat = to_categorical(y_val, num_classes=num_classes)
    y_test_cat = to_categorical(y_test, num_classes=num_classes)

    class_weights = get_class_weights(y_train)

    print(f"\nTraining set size   : {X_train.shape[0]} samples, {X_train.shape[1]} features")
    print(f"Validation set size : {X_val.shape[0]} samples")
    print(f"Test set size       : {X_test.shape[0]} samples")

    # 3. Compute Feature Selection Scores on Training Set ONLY (Zero Leakage)
    print("\n" + "=" * 80)
    print("COMPUTING FEATURE IMPORTANCE SCORES (Mutual Information & Chi-Square)")
    print("Fitted ONLY on X_train (Zero Data Leakage)")
    print("=" * 80)

    mi_scores = mutual_info_classif(
        X_train, y_train, discrete_features=True, random_state=42
    )

    chi2_scores, _ = chi2(X_train, y_train)

    mi_norm = mi_scores / (np.max(mi_scores) + 1e-12)
    chi2_norm = chi2_scores / (np.max(chi2_scores) + 1e-12)
    combined_scores = 0.5 * mi_norm + 0.5 * chi2_norm

    ranked_indices_desc = np.argsort(combined_scores)[::-1]

    print("\nTop 15 Most Informative Nucleotide Positions (1-based index):")
    for r in range(15):
        pos = ranked_indices_desc[r]
        print(f" Rank {r+1:2d}: Position {pos+1:3d} | Combined Score: {combined_scores[pos]:.4f} (MI: {mi_scores[pos]:.4f}, Chi2: {chi2_scores[pos]:.1f})")

    feature_scores_data = []
    for pos in range(201):
        feature_scores_data.append({
            "position_0based": int(pos),
            "position_1based": int(pos + 1),
            "mutual_info_score": round(float(mi_scores[pos]), 6),
            "chi2_score": round(float(chi2_scores[pos]), 4),
            "combined_score": round(float(combined_scores[pos]), 6),
            "rank": int(np.where(ranked_indices_desc == pos)[0][0] + 1)
        })

    with open(MODELS_DIR / "feature_scores.json", "w") as f:
        json.dump(feature_scores_data, f, indent=2)

    # 4. Run Model Training across Feature Subsets
    feature_subsets = [201, 150, 100, 75, 50]
    experiment_results = {}

    for k in feature_subsets:
        print("\n" + "=" * 80)
        print(f"EXPERIMENT: FEATURE SUBSET SIZE K = {k}")
        print("=" * 80)

        if k == 201:
            selected_indices = list(range(201))
            X_tr_sub = X_train
            X_val_sub = X_val
            X_te_sub = X_test
        else:
            top_k_indices = ranked_indices_desc[:k]
            selected_indices = sorted(top_k_indices)
            X_tr_sub = X_train[:, selected_indices]
            X_val_sub = X_val[:, selected_indices]
            X_te_sub = X_test[:, selected_indices]

        print(f"Selected feature indices count: {len(selected_indices)}")
        print(f"Input tensor shape: {X_tr_sub.shape}")

        model = build_se_rescnn_model(input_length=k, num_classes=num_classes)

        checkpoint_path = MODELS_DIR / f"best_cnn_model_{k}features.keras"

        callbacks = [
            EarlyStopping(
                monitor="val_accuracy",
                patience=10,
                restore_best_weights=True,
                verbose=1,
            ),
            ModelCheckpoint(
                checkpoint_path,
                monitor="val_accuracy",
                save_best_only=True,
                verbose=1,
            ),
            ReduceLROnPlateau(
                monitor="val_loss",
                factor=0.5,
                patience=4,
                min_lr=1e-6,
                verbose=1,
            ),
        ]

        print(f"\nTraining SE-ResCNN with {k} features...")
        t_start = time.time()
        history = model.fit(
            X_tr_sub,
            y_train_cat,
            validation_data=(X_val_sub, y_val_cat),
            epochs=35,
            batch_size=128,
            class_weight=class_weights,
            callbacks=callbacks,
            verbose=1,
        )
        t_elapsed = round(time.time() - t_start, 2)

        print(f"\nLoading best model checkpoint for K={k}...")
        best_model = tf.keras.models.load_model(checkpoint_path)

        # Evaluate on holdout test set
        y_pred_probs = best_model.predict(X_te_sub, verbose=0)
        y_pred = np.argmax(y_pred_probs, axis=1)

        test_acc = float(accuracy_score(y_test, y_pred))
        bal_acc = float(balanced_accuracy_score(y_test, y_pred))

        prec_w, rec_w, f1_w, _ = precision_recall_fscore_support(
            y_test, y_pred, average="weighted", zero_division=0
        )
        prec_m, rec_m, f1_m, _ = precision_recall_fscore_support(
            y_test, y_pred, average="macro", zero_division=0
        )

        final_train_loss = float(history.history["loss"][-1])
        final_val_loss = float(history.history["val_loss"][-1])
        final_train_acc = float(history.history["accuracy"][-1])
        peak_val_acc = float(np.max(history.history["val_accuracy"]))

        res = {
            "num_features": k,
            "selected_feature_indices_1based": [int(idx + 1) for idx in selected_indices],
            "test_accuracy": round(test_acc * 100.0, 2),
            "balanced_accuracy": round(bal_acc * 100.0, 2),
            "weighted_precision": round(float(prec_w) * 100.0, 2),
            "weighted_recall": round(float(rec_w) * 100.0, 2),
            "weighted_f1": round(float(f1_w) * 100.0, 2),
            "macro_precision": round(float(prec_m) * 100.0, 2),
            "macro_recall": round(float(rec_m) * 100.0, 2),
            "macro_f1": round(float(f1_m) * 100.0, 2),
            "final_train_loss": round(final_train_loss, 4),
            "final_val_loss": round(final_val_loss, 4),
            "final_train_accuracy": round(final_train_acc * 100.0, 2),
            "peak_val_accuracy": round(peak_val_acc * 100.0, 2),
            "training_time_seconds": t_elapsed,
            "total_epochs_trained": len(history.history["loss"]),
            "train_accuracy_history": [round(float(x)*100.0, 2) for x in history.history["accuracy"]],
            "val_accuracy_history": [round(float(x)*100.0, 2) for x in history.history["val_accuracy"]],
        }

        experiment_results[str(k)] = res

        print(f"\n---> RESULTS FOR K={k} FEATURES:")
        print(f"     Test Accuracy     : {res['test_accuracy']}%")
        print(f"     Weighted F1-Score : {res['weighted_f1']}%")
        print(f"     Macro F1-Score    : {res['macro_f1']}%")
        print(f"     Balanced Accuracy : {res['balanced_accuracy']}%")
        print(f"     Training Time     : {t_elapsed}s")

    # 5. Save Complete Experiment JSON
    with open(MODELS_DIR / "experiment_results.json", "w") as f:
        json.dump(experiment_results, f, indent=2)

    # 6. Generate PPT Presentation Graphs
    generate_presentation_graphs(experiment_results, feature_scores_data)

    print("\n" + "=" * 80)
    print("ALL EXPERIMENTS & GRAPH GENERATION COMPLETED SUCCESSFULLY!")
    print("=" * 80)


def generate_presentation_graphs(results, feature_scores):
    plt.style.use('default')

    ks = [201, 150, 100, 75, 50]
    test_accs = [results[str(k)]["test_accuracy"] for k in ks]
    weighted_f1s = [results[str(k)]["weighted_f1"] for k in ks]
    macro_f1s = [results[str(k)]["macro_f1"] for k in ks]

    # -------------------------------------------------------------
    # GRAPH 1: Effect of Feature Selection on Test Accuracy
    # -------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=300)
    fig.patch.set_facecolor('#FFFFFF')
    ax.set_facecolor('#FFFFFF')

    ax.plot(
        ks, test_accs,
        marker='o', markersize=9, markerfacecolor='#1E40AF', markeredgecolor='#FFFFFF', markeredgewidth=1.5,
        color='#2563EB', linewidth=3.0, label='Test Accuracy (%)', zorder=3
    )

    for k, acc in zip(ks, test_accs):
        ax.annotate(
            f"{acc:.2f}%",
            xy=(k, acc),
            xytext=(0, 10 if acc >= 70 else -18),
            textcoords="offset points",
            ha='center', fontsize=11, fontweight='bold', color='#1E293B',
            bbox=dict(boxstyle='round,pad=0.3', facecolor='#F1F5F9', edgecolor='#CBD5E1', alpha=0.9)
        )

    ax.set_title("Effect of Feature Selection on Test Accuracy", fontsize=14, fontweight='bold', color='#0F172A', pad=15)
    ax.set_xlabel("Number of Selected Features", fontsize=12, fontweight='bold', color='#1E293B', labelpad=10)
    ax.set_ylabel("Test Accuracy (%)", fontsize=12, fontweight='bold', color='#1E293B', labelpad=10)

    ax.set_xlim(40, 210)
    ax.set_ylim(min(test_accs) - 8, max(test_accs) + 8)
    ax.invert_xaxis()  # 201 -> 50

    ax.grid(True, linestyle='--', linewidth=0.7, color='#E2E8F0', alpha=0.8, zorder=1)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#94A3B8')
    ax.spines['bottom'].set_color('#94A3B8')

    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "test_accuracy_vs_features.png", dpi=300, facecolor='#FFFFFF')
    plt.savefig(ARTIFACT_DIR / "test_accuracy_vs_features.png", dpi=300, facecolor='#FFFFFF')
    plt.close()

    # -------------------------------------------------------------
    # GRAPH 2: Feature Selection vs Model Performance (Multi-Metric)
    # -------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10, 6), dpi=300)
    fig.patch.set_facecolor('#FFFFFF')
    ax.set_facecolor('#FFFFFF')

    x_labels = [f"{k} Features" for k in ks]
    x_indices = np.arange(len(ks))
    bar_width = 0.25

    rects1 = ax.bar(x_indices - bar_width, test_accs, bar_width, label='Test Accuracy (%)', color='#2563EB', edgecolor='#1E40AF', linewidth=1)
    rects2 = ax.bar(x_indices, weighted_f1s, bar_width, label='Weighted F1 (%)', color='#059669', edgecolor='#047857', linewidth=1)
    rects3 = ax.bar(x_indices + bar_width, macro_f1s, bar_width, label='Macro F1 (%)', color='#D97706', edgecolor='#B45309', linewidth=1)

    for rects in [rects1, rects2, rects3]:
        for rect in rects:
            height = rect.get_height()
            ax.annotate(
                f'{height:.1f}%',
                xy=(rect.get_x() + rect.get_width() / 2, height),
                xytext=(0, 3), textcoords="offset points",
                ha='center', va='bottom', fontsize=9.5, fontweight='bold', color='#1E293B'
            )

    ax.set_title("Feature Selection vs Model Performance Metrics", fontsize=14, fontweight='bold', color='#0F172A', pad=15)
    ax.set_xlabel("Input Feature Subset Dimension", fontsize=12, fontweight='bold', color='#1E293B', labelpad=10)
    ax.set_ylabel("Performance (%)", fontsize=12, fontweight='bold', color='#1E293B', labelpad=10)
    ax.set_xticks(x_indices)
    ax.set_xticklabels(x_labels, fontsize=11, fontweight='bold')
    ax.set_ylim(0, 100)

    ax.legend(loc='lower right', fontsize=11, framealpha=0.95, edgecolor='#CBD5E1')
    ax.grid(True, axis='y', linestyle='--', linewidth=0.7, color='#E2E8F0', alpha=0.8, zorder=1)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#94A3B8')
    ax.spines['bottom'].set_color('#94A3B8')

    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "multi_metric_comparison.png", dpi=300, facecolor='#FFFFFF')
    plt.savefig(ARTIFACT_DIR / "multi_metric_comparison.png", dpi=300, facecolor='#FFFFFF')
    plt.close()

    # -------------------------------------------------------------
    # GRAPH 3: Top 25 Most Informative Nucleotide Positions (Feature Importance)
    # -------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(11, 5.5), dpi=300)
    fig.patch.set_facecolor('#FFFFFF')
    ax.set_facecolor('#FFFFFF')

    sorted_features = sorted(feature_scores, key=lambda x: x["combined_score"], reverse=True)[:25]
    pos_labels = [f"Pos {item['position_1based']}" for item in sorted_features]
    scores = [item["combined_score"] for item in sorted_features]

    bars = ax.bar(pos_labels, scores, color='#4F46E5', edgecolor='#3730A3', linewidth=1)

    for i in range(min(3, len(bars))):
        bars[i].set_color('#7C3AED')
        bars[i].set_edgecolor('#5B21B6')

    ax.set_title("Top 25 Most Informative Nucleotide Positions (Pre-Training Feature Selection)", fontsize=13.5, fontweight='bold', color='#0F172A', pad=15)
    ax.set_xlabel("Genomic Sequence Position (1-201 bp)", fontsize=11.5, fontweight='bold', color='#1E293B', labelpad=10)
    ax.set_ylabel("Feature Importance Score (MI + Chi2)", fontsize=11.5, fontweight='bold', color='#1E293B', labelpad=10)
    plt.xticks(rotation=45, ha='right', fontsize=9.5, fontweight='bold')

    ax.grid(True, axis='y', linestyle='--', linewidth=0.7, color='#E2E8F0', alpha=0.8, zorder=1)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#94A3B8')
    ax.spines['bottom'].set_color('#94A3B8')

    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "feature_importance_scores.png", dpi=300, facecolor='#FFFFFF')
    plt.savefig(ARTIFACT_DIR / "feature_importance_scores.png", dpi=300, facecolor='#FFFFFF')
    plt.close()

    print(f"\nGraphs saved to:\n - {REPORTS_DIR}\n - {ARTIFACT_DIR}")


if __name__ == "__main__":
    run_feature_selection_experiments()
