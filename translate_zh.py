import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

DATA_PATH = "/Users/kai/Documents/ab100_deploy/data/questions.json"


def tr(text):
    text = (text or "").strip()
    if not text:
        return ""
    # Split long text by lines/chunks <= 1400 chars
    chunks = []
    cur = []
    cur_len = 0
    for line in text.split("\n"):
        if cur_len + len(line) + 1 > 1400 and cur:
            chunks.append("\n".join(cur))
            cur = [line]
            cur_len = len(line)
        else:
            cur.append(line)
            cur_len += len(line) + 1
    if cur:
        chunks.append("\n".join(cur))

    out = []
    for ch in chunks:
        for attempt in range(3):
            try:
                url = (
                    "https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=zh-CN&dt=t&q="
                    + urllib.parse.quote(ch)
                )
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=12) as r:
                    data = json.loads(r.read().decode("utf-8"))
                out.append("".join(seg[0] for seg in data[0] if seg[0]))
                break
            except Exception:
                time.sleep(0.5 * (attempt + 1))
        else:
            out.append(ch)
    return "\n".join(out)


def translate_question(q):
    # For Case Studies, translate only the final question prompt (after last newline Question)
    # and keep case_summary.zh for the summary box; or translate full text for regular questions.
    q_en = q.get("question_en") or ""
    if q.get("case_study_group"):
        # Find the final question sentence(s)
        idx = max(
            q_en.rfind("\nWhich "),
            q_en.rfind("\nWhat "),
            q_en.rfind("\nHow "),
            q_en.rfind("You need to"),
        )
        if idx > 0:
            prompt_en = q_en[idx:].strip()
            q["question_ja"] = "【设问】" + tr(prompt_en)
        else:
            q["question_ja"] = tr(q_en)
    else:
        q["question_ja"] = tr(q_en)

    if q.get("note_en"):
        q["note_ja"] = tr(q["note_en"])

    for opt in q.get("options") or []:
        opt["text_ja"] = tr(opt.get("text_en") or "")

    for box in q.get("hotspot_boxes") or []:
        box["title_ja"] = tr(box.get("title_en") or "")
        box["options_ja"] = [tr(o) for o in (box.get("options") or [])]

    for act in q.get("drag_actions") or []:
        act["text_ja"] = tr(act.get("text_en") or "")

    for slot in q.get("drag_slots") or []:
        if slot.get("label_en"):
            slot["label_ja"] = tr(slot["label_en"])

    return q["id"]


def main():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        qs = json.load(f)

    done = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(translate_question, q) for q in qs]
        for fut in as_completed(futs):
            fut.result()
            done += 1
            if done % 25 == 0 or done == len(qs):
                print(f"Translated {done}/{len(qs)}")

    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(qs, f, ensure_ascii=False, indent=2)
    print("Saved translated questions.json")


if __name__ == "__main__":
    main()
