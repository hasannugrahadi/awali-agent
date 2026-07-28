from __future__ import annotations

import time
import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime

from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, recall_score, precision_score

from testing.eval_agent.eval_context import EvalUserContext
from testing.eval_agent.eval_service import create_eval_agent, pick_first_tool_name


@dataclass
class EvalCase:
    query: str
    expected_tool: str
    role: str
    nama: str = "Test"


def load_csv_cases(path: Path) -> list[EvalCase]:
    cases: list[EvalCase] = []

    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)

        for idx, row in enumerate(reader, start=2):  
            cases.append(
                EvalCase(
                    query=row["query"],
                    expected_tool=row["expected_tool"],
                    role=row["role"],
                    nama=row.get("nama", "Test"),
                )
            )

    return cases


def save_predictions(path: Path, rows: list[dict]):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "index",
                "role",
                "query",
                "expected_tool",
                "predicted_tool",
                "is_correct",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def save_confusion_matrix(path: Path, labels: list[str], cm):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["expected\\predicted", *labels])
        for i, label in enumerate(labels):
            writer.writerow([label, *cm[i].tolist()])


def build_context(case: EvalCase, user_id: int) -> EvalUserContext:
    if case.role == "mahasiswa":
        return EvalUserContext(
            user_id=user_id,
            role="mahasiswa",
            nama=case.nama,
            nim="EVAL001",
            id_mahasiswa=1,
            semester=5,
            id_program_studi=1,
        )

    return EvalUserContext(
        user_id=user_id,
        role="dosen_wali",
        nama=case.nama,
        nip="EVALNIP001",
        id_dosen_wali=1,
        id_program_studi=1,
    )


def evaluate(cases: list, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    agents = {
        "mahasiswa": create_eval_agent("mahasiswa"),
        "dosen_wali": create_eval_agent("dosen_wali"),
    }

    y_true: list[str] = []
    y_pred: list[str] = []
    prediction_rows: list[dict] = []

    save_file_path = output_dir / "prediction_save.csv"
    
    fieldnames = ["index", "role", "query", "expected_tool", "predicted_tool", "is_correct"]

    with open(save_file_path, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

    for i, case in enumerate(cases, start=1):
        if case.role not in agents:
            raise ValueError(f"Role tidak didukung: {case.role}")

        ctx = build_context(case, user_id=1000 + i)
        pred_tool = pick_first_tool_name(agents[case.role], case.query, ctx)

        y_true.append(case.expected_tool)
        y_pred.append(pred_tool)
        
        row_data = {
            "index": i,
            "role": case.role,
            "query": case.query,
            "expected_tool": case.expected_tool,
            "predicted_tool": pred_tool,
            "is_correct": pred_tool == case.expected_tool,
        }
        prediction_rows.append(row_data)

        with open(save_file_path, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writerow(row_data)

        print(
            f"[{i}/{len(cases)}] role={case.role} expected={case.expected_tool} "
            f"pred={pred_tool} (Tersimpan sementara)"
        )
        if i < len(cases):
            time.sleep(15)

    labels = sorted(set(y_true) | set(y_pred))
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    metrics = {
        "n_cases": len(cases),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision_macro": float(
            precision_score(
                y_true,
                y_pred,
                labels=labels,
                average="macro",
                zero_division="warn",
            )
        ),
        "f1_macro": float(
            f1_score(
                y_true,
                y_pred,
                labels=labels,
                average="macro",
                zero_division="warn",
            )
        ),
        "recall_macro": float(
            recall_score(
                y_true,
                y_pred,
                labels=labels,
                average="macro",
                zero_division="warn",
            )
        ),
        "labels": labels,
    }

    save_predictions(output_dir / "predictions.csv", prediction_rows)
    save_confusion_matrix(output_dir / "confusion_matrix.csv", labels, cm)
    (output_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluasi kemampuan agent memilih tool (top-1 tool routing)."
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default="testing/tool_calling/dataset_tool_routing.csv",
        help="Path dataset CSV.",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="testing/tool_calling/results",
        help="Folder output metrics/predictions/confusion matrix.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    dataset_path = Path(args.dataset)
    if not dataset_path.exists():
        raise SystemExit(
            f"Dataset tidak ditemukan: {dataset_path}"
        )

    eval_cases = load_csv_cases(dataset_path)
    if not eval_cases:
        raise SystemExit("Dataset kosong.")

    timestamp = datetime.now().strftime("%H:%M:%S")
    
    print(f"evaluasi dimulai: {timestamp}")
    evaluate(eval_cases, Path(args.output_dir))
    print(f"evaluasi selesai: {timestamp}")