import os
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

TARGET_FILE = "data/vision_result.jsonl"
file_path = os.path.join(BASE_DIR, TARGET_FILE)

empty_intro_ids = []
empty_plot_ids = []
empty_both_ids = []

with open(file_path, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip():
            continue

        item = json.loads(line)

        plot = item.get("plot")
        intro = item.get("intro")

        plot_empty = not plot or not plot.strip()
        intro_empty = not intro or not intro.strip()

        if intro_empty and plot_empty:
            empty_both_ids.append(item.get("id"))

        elif intro_empty:
            empty_intro_ids.append(item.get("id"))

        elif plot_empty:
            empty_plot_ids.append(item.get("id"))


print(f"\n[{TARGET_FILE}]")

print(f"\n[intro만 빈 공연] {len(empty_intro_ids)}개")
print(empty_intro_ids)

print(f"\n[plot만 빈 공연] {len(empty_plot_ids)}개")
print(empty_plot_ids)

print(f"\n[intro와 plot 모두 빈 공연] {len(empty_both_ids)}개")
print(empty_both_ids)