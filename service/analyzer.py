# service/analyzer.py —— F12 规则引擎：关键词 → 错因归类 + 讲解模板
from dao import error_type_dao

RULES = [
    {
        "code": "CONCEPT",
        "keywords": [
            "混淆",
            "概念",
            "定义",
            "定理",
            "记错",
            "误用",
            "不成立",
            "性质",
            "公式记",
            "理解错",
            "适用条件",
        ],
        "weight": 3,
        "advice": "回到教材核对定义与定理的适用条件，先用自己的话复述概念，再做 2~3 道同类基础题巩固。",
    },
    {
        "code": "CALC",
        "keywords": [
            "算错",
            "计算",
            "符号",
            "移项",
            "通分",
            "化简",
            "小数点",
            "抄错",
            "展开",
            "加减",
            "乘除",
            "数值",
        ],
        "weight": 2,
        "advice": "把每步运算单独写一行并标注符号变化，完成后代回原式验算；建议限时做 5 道计算专项训练。",
    },
    {
        "code": "READ",
        "keywords": [
            "看错",
            "漏看",
            "忽略",
            "题目要求",
            "单位",
            "没有注意",
            "错把",
            "至少",
            "至多",
            "不属于",
            "不正确",
            "求的是",
        ],
        "weight": 2,
        "advice": "读题时圈出限定词（至少/至多/不正确/单位），答题前再核对一遍题目到底要求什么。",
    },
]

EMPTY_ANSWER_HINTS = ["不会", "没思路", "空白", "未作答", "不知道", "无"]


def analyze(title, my_answer="", correct_answer=""):
    """返回 (错因名称, 命中说明, 讲解建议)"""
    text = f"{title or ''} {my_answer or ''}"
    scores, hits = {}, {}
    for rule in RULES:
        matched = [kw for kw in rule["keywords"] if kw in text]
        if matched:
            scores[rule["code"]] = len(matched) * rule["weight"]
            hits[rule["code"]] = matched

    # 关键词命中优先；只有都未命中且未作答/明确表示不会时，才归类为「不会做」
    answer = (my_answer or "").strip()
    if scores:
        code = max(scores, key=scores.get)
        rule = next((r for r in RULES if r["code"] == code), None)
        hit_text = "命中关键词：" + "、".join(hits[code])
        advice = rule["advice"]
    elif not answer or any(h in answer for h in EMPTY_ANSWER_HINTS):
        code = "UNKNOWN"
        hit_text = "我的答案为空或明确表示不会"
        advice = (
            "该题属于知识盲区，建议先复习对应章节与知识点，再对照正确答案分步重做。"
        )
    else:
        code = "OTHER"
        hit_text = "未匹配到典型关键词"
        advice = "建议补充完整解题过程与错误位置，再对照答案定位是概念、计算还是审题环节出错。"

    name_by_code = {r[1]: r[2] for r in error_type_dao.list_all()}  # 从字典表取名称
    return name_by_code.get(code, "其他"), hit_text, advice
