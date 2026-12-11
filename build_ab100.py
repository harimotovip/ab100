import json
import os
import re
from collections import Counter
import pymupdf

PDF_PATH = "/Users/kai/Downloads/AB-100_en_with_discussion.pdf"
OUT_DIR = "/Users/kai/Documents/ab100_deploy"
IMG_DIR = os.path.join(OUT_DIR, "images")
DATA_PATH = os.path.join(OUT_DIR, "data", "questions.json")

os.makedirs(IMG_DIR, exist_ok=True)
os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)

NOISE_LINES = {
    "淘宝/闲鱼: IT认证轻松过，微信: Examtopics",
    "IT认证轻松过",
}

CASE_BOILERPLATE_RE = re.compile(
    r"Case study\s*-\s*This is a case study\..*?select the \"Question\" button to[^\n]*\n?",
    re.S | re.I,
)


def clean_text_lines(lines):
    out = []
    for l in lines:
        s = l.strip()
        if not s or s in NOISE_LINES or s.startswith("淘宝/闲鱼:"):
            continue
        out.append(l.rstrip())
    return "\n".join(out).strip()


def extract_events(doc):
    """Extract ordered stream of text lines and image placements across pages 2..N."""
    events = []
    saved_xrefs = {}
    img_counter = 0

    for pno in range(1, len(doc)):  # skip cover page 0
        page = doc[pno]
        # Text blocks with y0, x0
        tdict = page.get_text("dict")
        for block in tdict.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                x0, y0 = line["bbox"][0], line["bbox"][1]
                txt = "".join(span.get("text", "") for span in line.get("spans", []))
                if txt.strip() in NOISE_LINES or txt.strip().startswith("淘宝/闲鱼:"):
                    continue
                events.append(("text", pno, round(y0 / 3.0) * 3.0, x0, txt))

        # Images with y0
        for img_info in page.get_images(full=True):
            xref = img_info[0]
            rects = page.get_image_rects(xref)
            if not rects:
                continue
            x0, y0 = rects[0].x0, rects[0].y0
            if xref not in saved_xrefs:
                pix = doc.extract_image(xref)
                ext = pix.get("ext", "png")
                img_counter += 1
                fname = f"ab100_img_{img_counter:03d}.{ext}"
                fpath = os.path.join(IMG_DIR, fname)
                with open(fpath, "wb") as f:
                    f.write(pix["image"])
                saved_xrefs[xref] = f"images/{fname}"
            events.append(("image", pno, round(y0 / 3.0) * 3.0, x0, saved_xrefs[xref]))

    events.sort(key=lambda e: (e[1], e[2], e[3], 0 if e[0] == "text" else 1))
    return events


def parse_comments(comment_lines):
    text = "\n".join(comment_lines)
    # Match headers like: "omath 6 months, 1 days ago" or "NeneJung Most Recent 8 days ago"
    header_re = re.compile(
        r"^([A-Za-z0-9_.-]+)\s+(?:Most Recent\s+)?(\d+\s+(?:year|month|week|day|hour|minute)s?(?:,\s*\d+\s+(?:year|month|week|day|hour|minute)s?)?\s+ago)\s*$",
        re.M,
    )
    matches = list(header_re.finditer(text))
    comments = []
    for i, m in enumerate(matches):
        user = m.group(1)
        time_str = m.group(2)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()

        sel = ""
        ms = re.search(r"Selected Answer:\s*([A-F]+)", body)
        if ms:
            sel = ms.group(1)
            body = re.sub(r"Selected Answer:\s*[A-F]+\s*\n?", "", body, count=1).strip()

        upvotes = 0
        mu = re.search(r"upvoted\s+(\d+)\s+times?", body)
        if mu:
            upvotes = int(mu.group(1))
            body = re.sub(r"\n?upvoted\s+\d+\s+times?\s*", "\n", body).strip()

        # Trim trailing Correct Answer / Community vote lines if leaked into last comment
        body = re.split(r"\n(?:Correct Answer:|Community vote distribution)", body)[0].strip()
        if body or sel:
            comments.append({
                "user": user,
                "time": time_str,
                "selected_answer": sel,
                "upvotes": upvotes,
                "text": body,
            })
    return comments


def parse_questions(events):
    # Find question start indices
    q_starts = []
    for idx, ev in enumerate(events):
        if ev[0] == "text" and re.match(r"^Topic\s+(\d+)\s*$", ev[4].strip()):
            for j in range(max(0, idx - 2), min(idx + 4, len(events))):
                if j != idx and events[j][0] == "text":
                    mq = re.match(r"^Question\s+#(\d+)\s*$", events[j][4].strip())
                    if mq:
                        topic_num = int(re.match(r"^Topic\s+(\d+)\s*$", ev[4].strip()).group(1))
                        q_num = int(mq.group(1))
                        q_starts.append((min(idx, j), max(idx, j), topic_num, q_num))
                        break

    questions = []
    for qi, (start_idx, qnum_idx, topic_num, q_num) in enumerate(q_starts):
        end_idx = q_starts[qi + 1][0] if qi + 1 < len(q_starts) else len(events)
        q_events = events[qnum_idx + 1 : end_idx]

        # Find split point between question body and comments/answer
        split_idx = len(q_events)
        ans_idx = None
        for k, ev in enumerate(q_events):
            if ev[0] == "text":
                s = ev[4].strip()
                if s == "Comments" and split_idx == len(q_events):
                    split_idx = k
                elif s.startswith("Correct Answer:") and ans_idx is None:
                    ans_idx = k
                    if split_idx == len(q_events):
                        split_idx = k

        body_events = q_events[:split_idx]
        tail_events = q_events[split_idx:]

        body_lines = [e[4] for e in body_events if e[0] == "text"]
        all_q_imgs = [e[4] for e in q_events if e[0] == "image"]
        if len(all_q_imgs) >= 2:
            q_images = [all_q_imgs[0]]
            ans_images = all_q_imgs[1:]
        else:
            q_images = [e[4] for e in body_events if e[0] == "image"]
            ans_images = [e[4] for e in tail_events if e[0] == "image"]

        # Parse question text & options
        raw_body = "\n".join(body_lines)
        # Split options: lines starting with "A. ", "B. ", ...
        opt_re = re.compile(r"(?m)^([A-F])\.\s+")
        opt_matches = list(opt_re.finditer(raw_body))

        if opt_matches:
            q_text = raw_body[: opt_matches[0].start()].strip()
            options = []
            most_voted = ""
            for oi, om in enumerate(opt_matches):
                key = om.group(1)
                o_start = om.end()
                o_end = opt_matches[oi + 1].start() if oi + 1 < len(opt_matches) else len(raw_body)
                o_txt = re.sub(r"\s+", " ", raw_body[o_start:o_end]).strip()
                if "Most Voted" in o_txt:
                    o_txt = o_txt.replace("Most Voted", "").strip()
                    most_voted += key
                options.append({"key": key, "text_en": o_txt, "text_ja": o_txt})
        else:
            q_text = raw_body.strip()
            options = []
            most_voted = ""

        # Strip boilerplate case study intro if present
        is_case = "Case study -" in q_text[:200]
        case_study_group = None
        if is_case:
            q_text_clean = CASE_BOILERPLATE_RE.sub("", q_text).strip()
            if q_text_clean:
                q_text = "[Case Study] " + q_text_clean
            if "Fabrikam" in raw_body:
                case_study_group = "fabrikam"
            elif "Contoso" in raw_body:
                case_study_group = "contoso"
            else:
                case_study_group = "other"

        # Determine type
        if q_text.startswith("HOTSPOT"):
            qtype = "hotspot"
        elif q_text.startswith("DRAG DROP"):
            qtype = "drag_drop"
        elif options and (
            re.search(r"Choose\s+(two|three|four)", q_text, re.I)
            or "Each correct answer presents" in q_text
        ):
            qtype = "multi_choice"
        elif options:
            qtype = "single_choice"
        else:
            qtype = "hotspot"

        # Parse tail text for Correct Answer, Community votes, Comments
        tail_lines = [e[4] for e in tail_events if e[0] == "text"]
        tail_text = "\n".join(tail_lines)

        dump_ans = ""
        m_ca = re.search(r"Correct Answer:\s*([A-F]+)", tail_text)
        if m_ca:
            dump_ans = "".join(sorted(m_ca.group(1))) if qtype == "multi_choice" else m_ca.group(1)
        elif qtype in ("hotspot", "drag_drop"):
            dump_ans = "图解/截图答案（见下方标准答案图）"

        # Community vote distribution
        comm_votes = {}
        m_cv = re.search(r"Community vote distribution\s*\n([^\n]+)", tail_text)
        if m_cv:
            for pair in re.findall(r"([A-F]+)\s*\((\d+%)\)", m_cv.group(1)):
                comm_votes[pair[0]] = pair[1]

        comments = parse_comments(tail_lines)

        # Community answer from most_voted or top comment or votes
        comm_ans = most_voted
        if not comm_ans and comm_votes:
            comm_ans = max(comm_votes.items(), key=lambda kv: int(kv[1].rstrip("%")))[0]

        correct_ans = dump_ans or comm_ans or "见下方讨论/截图"
        if qtype == "multi_choice" and len(correct_ans) > 1 and all(c in "ABCDEF" for c in correct_ans):
            correct_ans = "".join(sorted(correct_ans))

        # Build helpful analysis from top upvoted comment
        sorted_comments = sorted(comments, key=lambda c: c["upvotes"], reverse=True)
        top_comment_txt = ""
        if sorted_comments:
            top_c = sorted_comments[0]
            top_comment_txt = f"[{top_c['user']} · 👍{top_c['upvotes']}] {top_c['text'][:450]}"

        is_diff = bool(comm_ans and dump_ans and all(c in "ABCDEF" for c in dump_ans) and comm_ans != dump_ans)
        badge_en = "Community Note: Check Votes" if is_diff else "Official & Community Reference"
        badge_ja = f"⚠️ 社区高票倾向【{comm_ans}】 vs 题库【{dump_ans}】" if is_diff else f"✓ 参考答案：【{correct_ans}】"

        qid = len(questions) + 1
        topic_names = {
            1: "Topic 1: Plan & Design AI Solutions",
            2: "Topic 2: Agents, Prompts & Foundry",
            3: "Topic 3: Governance, Security & ALM",
        }

        q_obj = {
            "id": qid,
            "topic": topic_num,
            "topic_name_ja": topic_names.get(topic_num, f"Topic {topic_num}"),
            "q_num": q_num,
            "title": f"Topic {topic_num} - Question #{q_num}",
            "type": qtype,
            "note_en": "",
            "note_ja": "",
            "question_en": q_text,
            "question_ja": q_text,
            "options": options,
            "dump_answer": dump_ans,
            "community_answer": comm_ans,
            "community_votes": comm_votes,
            "case_study_group": case_study_group,
            "ai_verdict": {
                "correct_answer": correct_ans,
                "dump_answer": dump_ans,
                "agreement_type": "ai_split" if is_diff else "all_agree",
                "dump_status": "disputed" if is_diff else "accurate",
                "badge_en": badge_en,
                "badge_ja": badge_ja,
                "concept_en": "AB-100: Agentic AI Business Solutions Architect",
                "concept_ja": "AB-100: Agentic AI Business Solutions Architect",
                "analysis_en": top_comment_txt or "Refer to the official answer and community discussion below.",
                "analysis_ja": top_comment_txt or "请结合下方答案截图与社区高赞讨论进行记忆。",
                "is_dump_wrong": is_diff,
                "verification_verdict_ja": badge_ja,
                "verification_verdict_en": badge_en,
                "strategy_ja": "",
                "strategy_en": "",
                "trap_clarification_ja": "",
                "trap_clarification_en": "",
                "claude_answer": comm_ans or correct_ans,
                "gemini_answer": dump_ans or correct_ans,
            },
            "explanation_en": "",
            "explanation_ja": "",
            "reference_urls": [],
            "comments": comments,
            "question_images": q_images,
            "answer_images": ans_images,
            "hotspot_boxes": None,
            "drag_actions": None,
            "drag_slots": None,
        }
        questions.append(q_obj)

    return questions


def main():
    doc = pymupdf.open(PDF_PATH)
    events = extract_events(doc)
    questions = parse_questions(events)
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(questions, f, ensure_ascii=False, indent=2)

    topic_counts = Counter(q["topic"] for q in questions)
    topic_names = {
        1: "Topic 1 (Part 1)",
        2: "Topic 2 (Part 2)",
        3: "Topic 3 (Part 3)",
    }
    topics_data = [
        {"id": t, "name_ja": topic_names.get(t, f"Topic {t}"), "total_questions": topic_counts[t]}
        for t in sorted(topic_counts)
    ]
    topics_path = os.path.join(os.path.dirname(DATA_PATH), "topics.json")
    with open(topics_path, "w", encoding="utf-8") as f:
        json.dump(topics_data, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(questions)} questions to {DATA_PATH} and {len(topics_data)} topics to {topics_path}")
    print("Type counts:", Counter(q["type"] for q in questions))
    print("Case study counts:", Counter(q["case_study_group"] for q in questions if q["case_study_group"]))
    print("Questions with q_images:", sum(1 for q in questions if q["question_images"]))
    print("Questions with answer_images:", sum(1 for q in questions if q["answer_images"]))
    print("Hotspot/DragDrop missing answer_images:", [q["id"] for q in questions if q["type"] in ("hotspot", "drag_drop") and not q["answer_images"]])
    print("Choice missing correct_answer:", [q["id"] for q in questions if q["type"] in ("single_choice", "multi_choice") and not q["dump_answer"] and not q["community_answer"]])


if __name__ == "__main__":
    main()
