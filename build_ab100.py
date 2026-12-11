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


CASE_SUMMARIES = {
    1: {
        "zh": "🎯 要问什么：为 Fabrikam 的「销售周期赋能（Sales Cycle Enablement）」AI Agent 选定应使用的框架（Hotspot）。\n📌 案例关键条件：\n• 对话式用户体验须遵循微软官方推荐规范。\n• 必须有合规检查清单（Checklist）确保符合微软部署最佳实践。\n• 答：Microsoft Power Platform Well-Architected Framework。",
        "ja": "🎯 設問の要点：Fabrikam の営業サイクル支援（Sales Cycle Enablement）AI エージェントに適用すべきフレームワークを選ぶ（Hotspot）。\n📌 ケース内の関連条件：\n• 会話型 UX は Microsoft の推奨事項に従う必要がある。\n• コンプライアンスおよび展開チェックリストを満たす必要がある。",
        "en": "🎯 Core Question: Which framework should you use to meet the AI agent requirements for sales cycle enablement?\n📌 Key Case Constraints:\n• Conversational user experience must follow Microsoft recommendations.\n• A designated checklist must ensure compliant Microsoft deployment recommendations."
    },
    2: {
        "zh": "🎯 要问什么：为 Fabrikam 的「基础设施迁移到 Azure」选择应使用的官方方法论框架。\n📌 案例关键条件：\n• 未来所有基础设施工作负载必须运行在 Azure。\n• 必须遵循微软推荐的云端基础设施迁移方法论。\n• 需计算切换后的投资回报率（ROI）供干系人签字。",
        "ja": "🎯 設問の要点：インフラのクラウド移行（Azure）に使用すべき Microsoft の方法論フレームワークを選ぶ。\n📌 ケース内の関連条件：\n• 今後のインフラワークロードはすべて Azure を使用する。\n• クラウド移行に関する Microsoft 推奨手法に従う必要がある。",
        "en": "🎯 Core Question: Which framework should you use for the infrastructure migration?\n📌 Key Case Constraints:\n• Azure must be used for all future infrastructure workloads.\n• Must follow Microsoft-recommended methodologies for cloud infrastructure migration."
    },
    31: {
        "zh": "🎯 要问什么：CFO 在做季度 Agent 成本/ROI 评估时，需要重点看自定义 AI Agent 设计中的哪两个组件？（选两项）\n📌 案例关键条件：\n• CFO 关注大量中途放弃会话（abandoned sessions）是否造成 Copilot Studio 额度（credits）低效消耗。\n• 影响信用点消耗的核心设计因素：所使用的 GPT 模型 + Agent 编排方式（Orchestration）。",
        "ja": "🎯 設問の要点：CFO の四半期エージェント評価で、カスタム AI エージェント設計のどの 2 つのコンポーネントを評価すべきか。\n📌 ケース内の関連条件：\n• 放棄セッションによる Copilot Studio クレジット消費の非効率性を把握したい。",
        "en": "🎯 Core Question: Which two components in the custom AI agent design should the CFO evaluate in the quarterly agent analysis?\n📌 Key Case Constraints:\n• CFO wants to track abandoned vs. resolved sessions to evaluate Copilot Studio credit efficiency."
    },
    32: {
        "zh": "🎯 要问什么：为 Contoso 的自定义 AI Agent 配置哪种编排方式？\n📌 案例关键条件：\n• 根据主题描述（description）而不是固定触发短语来路由选择主题。\n• 支持更自然的多轮对话体验，自动匹配工具与知识源。",
        "ja": "🎯 設問の要点：Contoso のカスタム AI エージェントに構成すべきオーケストレーション方式はどれか。\n📌 ケース内の関連条件：\n• トリガーフレーズではなく説明文に基づいてトピックを自動選択する必要がある。",
        "en": "🎯 Core Question: What should you configure for the custom AI agent?\n📌 Key Case Constraints:\n• Select topics based on descriptions (not trigger phrases) and provide conversational routing."
    },
    47: {
        "zh": "🎯 要问什么：为销售主管（Sales executives）创建免提语音交互的 AI Agent，应使用哪个模板？\n📌 案例关键条件：\n• 销售主管需使用免提耳机（handsfree headsets）与 AI Agent 语音交互，查询内部政策或客户数据。",
        "ja": "🎯 設問の要点：営業幹部がハンズフリーヘッドセットで対話する AI エージェントに使うテンプレートはどれか。\n📌 ケース内の関連条件：\n• 音声通話／ハンズフリー対応の Copilot Studio テンプレートが必要。",
        "en": "🎯 Core Question: Which template should you use for the AI agent to meet the requirements for the sales executives?\n📌 Key Case Constraints:\n• Sales executives must use handsfree headsets to interact with an AI agent about internal policies or customer data."
    },
    48: {
        "zh": "🎯 要问什么：在 Dynamics 365 Sales 中用什么工具帮助销售团队更高效地与潜在客户沟通？\n📌 案例关键条件：\n• 销售团队必须使用 Dynamics 365 Sales 比现在更快、更高效地与潜在客户（prospects）通信（写邮件等）。",
        "ja": "🎯 設問の要点：Dynamics 365 Sales で見込み顧客と迅速・効率的にやり取りするために使うツールはどれか。\n📌 ケース内の関連条件：\n• Dynamics 365 Sales 上での見込み客とのメール等のコミュニケーション効率化が必要。",
        "en": "🎯 Core Question: Which tool should you use for the prospect communication requirements in Dynamics 365 Sales?\n📌 Key Case Constraints:\n• The sales team must use Dynamics 365 Sales to correspond with prospects more quickly and efficiently."
    },
    49: {
        "zh": "🎯 要问什么：为满足 Fabrikam「销售周期赋能」各子需求（升级/转接人工、遥测、审计等），分别选用哪几个组件？（Hotspot）\n📌 案例关键条件：\n• 连续两次失败后自动转接人工代表（Escalation）。\n• 为首个 AI Agent 记录详细遥测以排查优化。",
        "ja": "🎯 設問の要点：Fabrikam の営業サイクル支援要件を満たすために使用する各コンポーネントを選ぶ（Hotspot）。\n📌 ケース内の関連条件：\n• 2回失敗後の有人エスカレーション、詳細なテレメトリ記録など。",
        "en": "🎯 Core Question: Which components should you use to meet the sales cycle enablement requirements?\n📌 Key Case Constraints:\n• Reroute to a live representative after two failed attempts; log detailed telemetry for troubleshooting."
    },
    74: {
        "zh": "🎯 要问什么：协助 Contoso 的 CTO 在选择预构建 Agent（prebuilt agent）时，推荐在哪个界面/工具中查看与管理？\n📌 案例关键条件：\n• CTO 需要为公司挑选并管理微软预构建的 AI Agent（在 Power Platform / Dynamics 365 管理生态内）。",
        "ja": "🎯 設問の要点：CTO の事前構築済みエージェント（prebuilt agent）選定を支援するために推奨すべきものはどれか。\n📌 ケース内の関連条件：\n• 利用可能な事前構築済みエージェントの一元管理・確認が必要。",
        "en": "🎯 Core Question: What should you recommend to assist the CTO with the prebuilt agent selection process?\n📌 Key Case Constraints:\n• Support selection and management of prebuilt AI agents for the organization."
    },
    81: {
        "zh": "🎯 要问什么：为解决销售流程中“AI Agent 共享敏感信息（用户 ID、姓名等）必须留痕供未来审计”的问题，应推荐哪个工具？\n📌 案例关键条件：\n• 通过 AI Agent 分享的任何敏感信息（如 User ID、姓名）必须被追踪记录以供后续审计（Application Insights）。",
        "ja": "🎯 設問の要点：AI エージェント経由で共有された機密情報（ユーザーID・氏名など）を将来の監査向けに追跡するツールはどれか。\n📌 ケース内の関連条件：\n• 機密データのやり取りを監査用テレメトリとして記録・追跡する必要がある。",
        "en": "🎯 Core Question: Which tool should you recommend to address the sensitive information concerns in the sales process?\n📌 Key Case Constraints:\n• Any sensitive information (user IDs, names) shared via the AI agent must be tracked for future auditing."
    },
    82: {
        "zh": "🎯 要问什么：用哪个现有工具和指标数据来收集干系人签字所需的 AI Agent ROI 数据？（Hotspot）\n📌 案例关键条件：\n• 计算切换前后的投资回报率（ROI）供干系人审批签字。",
        "ja": "🎯 設問の要点：ステークホルダー承認用の ROI 指標を収集するために使う既存ツールとデータはどれか（Hotspot）。\n📌 ケース内の関連条件：\n• AI エージェント導入による ROI 算出と効果測定が必要。",
        "en": "🎯 Core Question: Which existing tool and data should you use to gather the required metrics for stakeholder signoff for the AI agents?\n📌 Key Case Constraints:\n• Calculate ROI of switching from the current process to the future process for stakeholder sign off."
    },
    83: {
        "zh": "🎯 要问什么：销售经理每月向干系人汇报 AI Agent 采用率以争取后续开发预算，应推荐哪个工具？\n📌 案例关键条件：\n• 销售经理需按月向 Fabrikam 关键干系人汇报 AI Agent 采用情况（Copilot Studio 的 Analytics 选项卡）。",
        "ja": "🎯 設問の要点：今後の AI エージェント開発予算確保のために、月次の採用状況レポートに推奨すべきツールはどれか。\n📌 ケース内の関連条件：\n• 営業マネージャーが月次でステークホルダーへ利用状況・採用率を報告する必要がある。",
        "en": "🎯 Core Question: Which tool should you recommend to help secure funding for future AI agent development?\n📌 Key Case Constraints:\n• Sales managers must report on AI agent adoption to key stakeholders on a monthly basis."
    },
    119: {
        "zh": "🎯 要问什么：在 Contoso 自定义 AI Agent 的 ALM（应用生命周期管理）流程中，必须包含哪两个打包组件？（选两项）\n📌 案例关键条件：\n• 解决方案同时涉及 Copilot Studio / Power Platform Agent 与 Dynamics 365 F&O 业务逻辑（Power Platform solution + X++ model）。",
        "ja": "🎯 設問の要点：カスタム AI エージェントの ALM プロセスに含めるべき 2 つのコンポーネントはどれか（2つ選択）。\n📌 ケース内の関連条件：\n• Copilot Studio / Power Platform と Dynamics 365 F&O（X++）の両方が関係する。",
        "en": "🎯 Core Question: Which two components for the custom AI agent should you include in the ALM process?\n📌 Key Case Constraints:\n• Covers both Power Platform/Copilot Studio artifacts and Dynamics 365 F&O extensions."
    },
    121: {
        "zh": "🎯 要问什么：协助 Contoso 的 CEO 按季度使用微软推荐工具评估可靠性、可解释性、公平性与合规性，应推荐什么？\n📌 案例关键条件：\n• 评估工具必须为微软官方推荐，且能够验证可靠性（reliability）、可解释性（interpretability）、公平性（fairness）与合规性（compliance）→ Responsible AI dashboard。",
        "ja": "🎯 設問の要点：CEO が信頼性・解釈可能性・公平性・コンプライアンスを四半期評価するために推奨すべきツールはどれか。\n📌 ケース内の関連条件：\n• Microsoft 推奨ツールで、信頼性・解釈可能性・公平性・コンプライアンスを検証できる必要がある。",
        "en": "🎯 Core Question: What should you recommend to assist the CEO with their specific responsibilities?\n📌 Key Case Constraints:\n• Must be Microsoft-recommended and verify reliability, interpretability, fairness, and compliance."
    },
}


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

        # Determine type (normalize whitespace first so line wraps don't break detection)
        q_flat = re.sub(r"\s+", " ", q_text)
        if q_text.startswith("HOTSPOT") or "[Case Study] HOTSPOT" in q_text[:30]:
            qtype = "hotspot"
        elif q_text.startswith("DRAG DROP") or "[Case Study] DRAG DROP" in q_text[:30]:
            qtype = "drag_drop"
        elif options and (
            re.search(r"Choose\s+(two|three|four)", q_flat, re.I)
            or "Each correct answer presents" in q_flat
        ):
            qtype = "multi_choice"
        elif options:
            qtype = "single_choice"
        else:
            qtype = "hotspot"

        # Extract NOTE line cleanly into note_en
        note_en = ""
        m_note = re.search(r"(?m)^NOTE:\s*(.+)$", q_text)
        if m_note:
            note_en = "NOTE: " + m_note.group(1).strip()
            q_text = re.sub(r"(?m)^NOTE:\s*.+\n?", "", q_text).strip()

        # Parse tail text for Correct Answer, Community votes, Comments
        tail_lines = [e[4] for e in tail_events if e[0] == "text"]
        tail_text = "\n".join(tail_lines)

        dump_ans = ""
        if qtype in ("single_choice", "multi_choice"):
            m_ca = re.search(r"(?m)^Correct Answer:\s*([A-F]+)\s*$", tail_text)
            if m_ca:
                dump_ans = "".join(sorted(m_ca.group(1))) if qtype == "multi_choice" else m_ca.group(1)
        else:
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
            "note_en": note_en,
            "note_ja": note_en,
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
        if qid in CASE_SUMMARIES:
            q_obj["case_summary"] = CASE_SUMMARIES[qid]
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
