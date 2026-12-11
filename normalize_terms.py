import json
import re

QS_PATH = "/Users/kai/Documents/ab100_deploy/data/questions.json"

REPLACEMENTS = [
    ("微软数据宇宙", "Microsoft Dataverse"),
    ("数据宇宙", "Dataverse"),
    ("Microsoft 副驾驶工作室", "Microsoft Copilot Studio"),
    ("微软副驾驶工作室", "Microsoft Copilot Studio"),
    ("副驾驶工作室", "Copilot Studio"),
    ("微软副驾驶", "Microsoft Copilot"),
    ("副驾驶", "Copilot"),
    ("Azure 开放人工智能", "Azure OpenAI"),
    ("开放人工智能", "OpenAI"),
    ("设计成功", "Success by Design"),
    ("Foundry 工具中的 Azure 语言", "Azure Language in Foundry Tools"),
    ("Microsoft 代工", "Microsoft Foundry"),
    ("微软代工", "Microsoft Foundry"),
    ("代工工具", "Foundry Tools"),
    ("代工", "Foundry"),
    ("铸造厂", "Foundry"),
    ("铸造", "Foundry"),
    ("适用于 Azure 的 Microsoft 云采用框架", "Microsoft Cloud Adoption Framework for Azure"),
    ("Microsoft 云采用框架", "Microsoft Cloud Adoption Framework"),
    ("Microsoft Power Platform 架构完善的框架", "Microsoft Power Platform Well-Architected Framework"),
    ("架构完善的框架", "Well-Architected Framework"),
    ("适用于 Microsoft Power Platform 的 ALM 加速器", "ALM Accelerator for Microsoft Power Platform"),
    ("生命周期服务 (LCS)", "Lifecycle Services (LCS)"),
    ("生命周期服务（LCS）", "Lifecycle Services (LCS)"),
    ("生命周期服务", "Lifecycle Services (LCS)"),
]


def norm(text):
    if not isinstance(text, str) or not text:
        return text
    for old, new in REPLACEMENTS:
        text = text.replace(old, new)
    # Clean duplicate spaces around inserted English names
    text = re.sub(r"Microsoft\s+Microsoft\s+", "Microsoft ", text)
    return text


def main():
    with open(QS_PATH, "r", encoding="utf-8") as f:
        qs = json.load(f)

    changed = 0
    for q in qs:
        for k in ("question_ja", "note_ja"):
            v = q.get(k)
            nv = norm(v)
            if nv != v:
                q[k] = nv
                changed += 1
        for o in q.get("options") or []:
            v = o.get("text_ja")
            nv = norm(v)
            if nv != v:
                o["text_ja"] = nv
                changed += 1
        for b in q.get("hotspot_boxes") or []:
            v = b.get("title_ja")
            nv = norm(v)
            if nv != v:
                b["title_ja"] = nv
                changed += 1
            opts = b.get("options_ja") or []
            nopts = [norm(x) for x in opts]
            if nopts != opts:
                b["options_ja"] = nopts
                changed += 1
        for a in q.get("drag_actions") or []:
            v = a.get("text_ja")
            nv = norm(v)
            if nv != v:
                a["text_ja"] = nv
                changed += 1
        for s in q.get("drag_slots") or []:
            v = s.get("label_ja")
            nv = norm(v)
            if nv != v:
                s["label_ja"] = nv
                changed += 1

    with open(QS_PATH, "w", encoding="utf-8") as f:
        json.dump(qs, f, ensure_ascii=False, indent=2)
    print(f"Normalized {changed} fields across {len(qs)} questions.")


if __name__ == "__main__":
    main()
