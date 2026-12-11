import json
import os
import re
import pymupdf

QS_PATH = "/Users/kai/Documents/ab100_deploy/data/questions.json"
OCR_PATH = "/tmp/ab100_ocr_results.json"
IMG_DIR = "/Users/kai/Documents/ab100_deploy/images"


def marker_score(pix, line):
    """Score both bright green boxes AND thick black rounded ovals around an option."""
    ym0 = max(0, int((line["y"] + 0.15 * line["h"]) * pix.height))
    ym1 = min(pix.height - 1, int((line["y"] + 0.85 * line["h"]) * pix.height))
    xl0 = max(0, int((line["x"] - 0.04) * pix.width))
    xl1 = max(0, int(line["x"] * pix.width))
    xr0 = min(pix.width - 1, int((line["x"] + line["w"]) * pix.width))
    xr1 = min(pix.width - 1, int((line["x"] + line["w"] + 0.06) * pix.width))
    cap_dark = 0
    for py in range(ym0, ym1 + 1):
        for px in list(range(xl0, xl1 + 1)) + list(range(xr0, xr1 + 1)):
            r, g, b = pix.pixel(px, py)[:3]
            if r < 55 and g < 55 and b < 55:
                cap_dark += 1

    # Also check top/bottom/left/right border ring for bright green (#00FF00)
    gx0 = max(0, int((line["x"] - 0.04) * pix.width))
    gx1 = min(pix.width - 1, int((line["x"] + line["w"] + 0.12) * pix.width))
    gy0 = max(0, int((line["y"] - 0.03) * pix.height))
    gy1 = min(pix.height - 1, int((line["y"] + line["h"] + 0.03) * pix.height))
    green = 0
    for py in range(gy0, gy1 + 1):
        for px in range(gx0, gx1 + 1):
            r, g, b = pix.pixel(px, py)[:3]
            if g > r + 40 and g > b + 40 and g > 140:
                green += 1

    return (green, cap_dark)


def full_dark_score(pix, line):
    x0 = max(0, int((line["x"] - 0.03) * pix.width))
    x1 = min(pix.width - 1, int((line["x"] + line["w"] + 0.03) * pix.width))
    y0 = max(0, int((line["y"] - 0.025) * pix.height))
    y1 = min(pix.height - 1, int((line["y"] + line["h"] + 0.025) * pix.height))
    dark = 0
    for py in range(y0, y1 + 1):
        for px in range(x0, x1 + 1):
            r, g, b = pix.pixel(px, py)[:3]
            if r < 55 and g < 55 and b < 55:
                dark += 1
    return dark


def fix_ocr_typos(t):
    t = re.sub(r"\bAl\b", "AI", t)
    t = t.replace("OpenAl", "OpenAI")
    t = re.sub(r"^I\s+(Response\b)", r"\1", t)
    t = re.sub(r"^use responses\b", "Use responses", t)
    return t.strip()


def parse_hotspot(q, ocr_map):
    if q["id"] == 77:
        return [
            {
                "box_id": 1,
                "title_en": "Publishing the agent to Microsoft 365 Copilot meets the usage requirements for the specialists.",
                "title_ja": "将 Agent 发布到 Microsoft 365 Copilot 满足专家的使用要求。",
                "options": ["Yes", "No"],
                "options_ja": ["Yes", "No"],
                "answer": "No",
            },
            {
                "box_id": 2,
                "title_en": "Using managed packages across separate environments and sending only selected non-sensitive fields to the agent meet the documented deployment and security requirements.",
                "title_ja": "在不同环境间使用托管包，并仅向 Agent 发送所选的非敏感字段，满足文档化的部署和安全要求。",
                "options": ["Yes", "No"],
                "options_ja": ["Yes", "No"],
                "answer": "Yes",
            },
            {
                "box_id": 3,
                "title_en": "Configuring the PCF control to write the agent recommendation directly to the approval fields when the asynchronous response is received meets the accountability requirements.",
                "title_ja": "配置 PCF 控件在收到异步响应时直接将 Agent 建议写入审批字段，满足问责制要求。",
                "options": ["Yes", "No"],
                "options_ja": ["Yes", "No"],
                "answer": "No",
            },
        ]

    ans_fn = q["answer_images"][0].split("/")[-1]
    q_fn = q["question_images"][0].split("/")[-1]
    lines = ocr_map.get(ans_fn, {}).get("lines") or ocr_map.get(q_fn, {}).get("lines") or []
    pix = pymupdf.Pixmap(os.path.join(IMG_DIR, ans_fn))

    body = [l for l in lines if l["text"].strip().lower() not in ("answer area", "answer area:")]
    if not body:
        return None

    min_x = min(l["x"] for l in body)
    boxes = []
    cur_title_parts = []
    cur_opts = []

    for l in body:
        txt = fix_ocr_typos(l["text"])
        is_prompt = txt.endswith(":") or (l["x"] <= min_x + 0.10 and not cur_opts) or (l["x"] <= min_x + 0.08)
        if is_prompt:
            if cur_opts:
                boxes.append((" ".join(cur_title_parts).strip(), cur_opts))
                cur_title_parts = [txt]
                cur_opts = []
            else:
                cur_title_parts.append(txt)
        else:
            g_score, cap = marker_score(pix, l)
            fdark = full_dark_score(pix, l)
            cur_opts.append({"text": txt, "green": g_score, "cap": cap, "fdark": fdark})

    if cur_opts:
        boxes.append((" ".join(cur_title_parts).strip(), cur_opts))

    if not boxes:
        return None

    hotspot_boxes = []
    for idx, (title, opts) in enumerate(boxes, 1):
        best = max(opts, key=lambda o: (1 if o["green"] > 20 else 0, o["cap"], o["green"], o["fdark"]))
        ans_text = best["text"]
        hotspot_boxes.append({
            "box_id": idx,
            "title_en": title or f"Box {idx}",
            "title_ja": title or f"Box {idx}",
            "options": [o["text"] for o in opts],
            "options_ja": [o["text"] for o in opts],
            "answer": ans_text,
        })
    return hotspot_boxes


DRAG_HEADERS = {
    "answer area", "action", "actions", "insight", "insights",
    "option", "options", "tools", "language models", "language model",
    "category", "requirement", "requirements", "type", "types",
    "agent types", "agent type", "test types", "test type",
    "metrics", "metric", "components", "component",
}


def parse_drag_drop(q, ocr_map):
    q_fn = q["question_images"][0].split("/")[-1]
    a_fn = q["answer_images"][0].split("/")[-1]
    q_lines = ocr_map.get(q_fn, {}).get("lines") or []
    a_lines = ocr_map.get(a_fn, {}).get("lines") or []

    # First extract answer pairs from answer_image (each row has left slot label + right placed item)
    a_body = [
        l for l in a_lines
        if l["y"] > 0.22 and l["text"].strip().lower() not in DRAG_HEADERS
    ]
    # Split answer image into left (slot labels: endswith(':') or x < min_x + 0.08) and right (placed actions)
    a_min_x = min((l["x"] for l in a_body), default=0.0)
    a_left = sorted(
        [l for l in a_body if l["text"].strip().endswith(":") or l["x"] < a_min_x + 0.08],
        key=lambda l: l["y"],
    )
    a_right = sorted([l for l in a_body if l not in a_left], key=lambda l: l["y"])

    slot_answers = []
    for sl in a_left:
        if a_right:
            best_r = min(a_right, key=lambda r: abs(r["y"] - sl["y"]))
            slot_answers.append((fix_ocr_typos(sl["text"]), fix_ocr_typos(best_r["text"])))

    # From question_image, identify actions (everything that's NOT a header and NOT a slot label)
    slot_norms = {re.sub(r"[:.\s]+$", "", s[0].lower()) for s in slot_answers}
    q_body = [
        l for l in q_lines
        if l["y"] > 0.15 and l["text"].strip().lower() not in DRAG_HEADERS
    ]
    actions = []
    q_slots = []
    for l in q_body:
        t = fix_ocr_typos(l["text"])
        t_norm = re.sub(r"[:.\s]+$", "", t.lower())
        if t.endswith(":") or t_norm in slot_norms or l["x"] >= 0.44:
            q_slots.append(t)
        else:
            actions.append(t)

    # Prefer answer-image slot labels if complete, else q_slots
    final_slots = [s[0] for s in slot_answers] if slot_answers else q_slots
    drag_actions = [{"text_en": a, "text_ja": a} for a in actions]
    drag_slots = [{"index": i + 1, "label_en": s, "label_ja": s} for i, s in enumerate(final_slots)]

    # Build ordered answer string matching interactions.js / app.js format
    ans_str = " | ".join(f"{i+1}: {ans}" for i, (_, ans) in enumerate(slot_answers)) if slot_answers else "图解/截图答案（见下方标准答案图）"
    return drag_actions, drag_slots, ans_str


def main(apply=False):
    with open(QS_PATH, "r", encoding="utf-8") as f:
        qs = json.load(f)
    with open(OCR_PATH, "r", encoding="utf-8") as f:
        ocr_map = {r["file"]: r for r in json.load(f)}

    hs_ok = 0
    dd_ok = 0
    for q in qs:
        if q["type"] == "hotspot":
            hbs = parse_hotspot(q, ocr_map)
            if hbs:
                hs_ok += 1
                ans_str = " | ".join(f"Box {b['box_id']}: {b['answer']}" for b in hbs)
                if apply:
                    q["hotspot_boxes"] = hbs
                    q["dump_answer"] = ans_str
                    q["ai_verdict"]["correct_answer"] = ans_str
                    q["ai_verdict"]["dump_answer"] = ans_str
                    q["ai_verdict"]["claude_answer"] = ans_str
                    q["ai_verdict"]["gemini_answer"] = ans_str
                    q["ai_verdict"]["badge_ja"] = f"✓ 参考答案：{ans_str}"
                    q["ai_verdict"]["verification_verdict_ja"] = f"✓ 参考答案：{ans_str}"
            else:
                print(f"HOTSPOT FAILED: ID {q['id']}")

        elif q["type"] == "drag_drop":
            da, ds, ans_str = parse_drag_drop(q, ocr_map)
            if da and ds:
                dd_ok += 1
                if apply:
                    q["drag_actions"] = da
                    q["drag_slots"] = ds
                    q["dump_answer"] = ans_str
                    q["ai_verdict"]["correct_answer"] = ans_str
                    q["ai_verdict"]["dump_answer"] = ans_str
                    q["ai_verdict"]["claude_answer"] = ans_str
                    q["ai_verdict"]["gemini_answer"] = ans_str
                    q["ai_verdict"]["badge_ja"] = f"✓ 参考答案：{ans_str}"
                    q["ai_verdict"]["verification_verdict_ja"] = f"✓ 参考答案：{ans_str}"
            print(f"DD ID {q['id']}: actions={len(da)} slots={len(ds)} | {ans_str}")

    print(f"\nSummary: Hotspots={hs_ok}/25, DragDrops={dd_ok}/11")
    if apply:
        with open(QS_PATH, "w", encoding="utf-8") as f:
            json.dump(qs, f, ensure_ascii=False, indent=2)
        print("Applied to", QS_PATH)


if __name__ == "__main__":
    import sys
    main(apply=("--apply" in sys.argv))
