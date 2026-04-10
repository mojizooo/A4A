import csv
import os
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

INPUT_DIR = Path("splited-data")


def normalize_text(value: str) -> str:
    if value is None:
        return ""
    text = str(value).replace("\ufeff", "")
    text = text.replace("\r", " ").replace("\n", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def parse_number(value: str):
    text = normalize_text(value)
    if text == "":
        return None
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return None


def format_decimal(num: Decimal) -> str:
    normalized = num.normalize()
    if normalized == normalized.to_integral():
        return str(normalized.quantize(Decimal("1")))
    return format(normalized, "f").rstrip("0").rstrip(".")


def load_rows(file_path: Path):
    rows = []
    with file_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        for row in reader:
            rows.append([normalize_text(cell) for cell in row])

    # Trim trailing empty columns globally.
    max_cols = 0
    for row in rows:
        last_non_empty = 0
        for idx, cell in enumerate(row, start=1):
            if cell != "":
                last_non_empty = idx
        max_cols = max(max_cols, last_non_empty)

    if max_cols == 0:
        return []

    trimmed = [row[:max_cols] + [""] * (max_cols - len(row)) for row in rows]
    # Drop completely empty rows.
    return [row for row in trimmed if any(cell != "" for cell in row)]


def detect_condition_type(rows):
    sample = " ".join(" ".join(row) for row in rows[:8])
    if "比例" in sample:
        return "ratio"
    if "浓度" in sample:
        return "concentration"
    return "condition"


def find_condition_row(rows):
    best_idx = None
    best_score = -1

    search_limit = min(len(rows), 10)
    for idx in range(search_limit):
        row = rows[idx]
        if len(row) < 3:
            continue

        numeric_count = 0
        nonempty_count = 0
        for cell in row[1:]:
            if cell == "":
                continue
            nonempty_count += 1
            if parse_number(cell) is not None:
                numeric_count += 1

        if nonempty_count < 2:
            continue

        score = numeric_count / nonempty_count
        if score > best_score:
            best_score = score
            best_idx = idx

    if best_idx is None or best_score < 0.7:
        raise ValueError("无法识别条件行")

    return best_idx


def extract_conditions(row):
    values = []
    for cell in row[1:]:
        num = parse_number(cell)
        if num is None:
            # Skip non-numeric artifacts in condition row.
            continue
        values.append(format_decimal(num))

    if len(values) < 2:
        raise ValueError("条件列数量不足")

    return values


def extract_data_rows(rows, start_idx, cond_count):
    data_rows = []

    for row in rows[start_idx:]:
        if len(row) < 2:
            continue

        wavelength_num = parse_number(row[0])
        if wavelength_num is None:
            continue

        metrics = []
        numeric_metrics = 0

        for i in range(cond_count):
            cell = row[i + 1] if i + 1 < len(row) else ""
            metric_num = parse_number(cell)
            if metric_num is None:
                metrics.append("")
            else:
                metrics.append(format_decimal(metric_num))
                numeric_metrics += 1

        # Require at least one numeric metric to keep this wavelength row.
        if numeric_metrics == 0:
            continue

        wavelength = format_decimal(wavelength_num)
        data_rows.append([wavelength] + metrics)

    if not data_rows:
        raise ValueError("未提取到有效数据行")

    return data_rows


def clean_file(file_path: Path):
    rows = load_rows(file_path)
    if not rows:
        raise ValueError("文件为空")

    condition_type = detect_condition_type(rows)
    condition_row_idx = find_condition_row(rows)
    conditions = extract_conditions(rows[condition_row_idx])
    data_rows = extract_data_rows(rows, condition_row_idx + 1, len(conditions))

    output_rows = []
    output_rows.append(["condition_type"] + [condition_type] * len(conditions))
    output_rows.append(["wavelength_nm"] + conditions)
    output_rows.extend(data_rows)

    with file_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerows(output_rows)

    return len(data_rows), len(conditions), condition_type


def main():
    if not INPUT_DIR.exists():
        raise FileNotFoundError(f"目录不存在: {INPUT_DIR}")

    files = sorted([p for p in INPUT_DIR.iterdir() if p.is_file() and p.suffix.lower() == ".csv"])
    if not files:
        raise FileNotFoundError("未找到 CSV 文件")

    print(f"发现 {len(files)} 个 CSV 文件，开始清洗...")
    for file_path in files:
        rows, conds, ctype = clean_file(file_path)
        print(f"[OK] {file_path.name} -> type={ctype}, 条件数={conds}, 数据行={rows}")

    print("全部文件清洗完成。")


if __name__ == "__main__":
    main()
