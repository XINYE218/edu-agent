"""edu-agent AI 服务：用户画像抽取接口（FastAPI + LangChain）。

设计原则：大模型只负责抽取数据，缺失判断、追问话术、状态组装全部由 Python 代码完成。
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Literal, Optional

from dotenv import load_dotenv
from fastapi import FastAPI
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.output_parsers import PydanticOutputParser
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

# override=True：以 .env 为准，避免终端里残留的旧同名环境变量覆盖新 key
load_dotenv(override=True)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("edu_agent_ai")

app = FastAPI(title="edu-agent-ai")

# 大模型调用超时时间（秒）
TIMEOUT_SECONDS = float(os.getenv("AI_TIMEOUT_SECONDS", "60"))

# 参与“缺失判断”的 6 个维度（learning_goal_text 为附属字段，不单独追问）
DIMENSIONS = [
    "major",
    "knowledge_level",
    "cognitive_style",
    "weak_points",
    "learning_goal",
    "learning_habit",
]

# 写死的第一人称追问模板，按维度顺序取第一个缺失项提问
QUESTION_TEMPLATES = {
    "major": "你目前学的是什么专业，或者从事什么方向？",
    "knowledge_level": "你在这块内容上目前是什么基础？零基础、入门、中等还是比较好？",
    "cognitive_style": "你平时更喜欢看文字材料、看视频，还是直接上手写代码？",
    "weak_points": "你觉得自己哪部分最容易出错？",
    "learning_goal": "你学这个主要是为了什么？通过考试、拿高分、找工作、兴趣还是做项目？",
    "learning_habit": "学习新知识时，你更习惯先看视频、先读文档、先写代码，还是先刷题？",
}


class Profile(BaseModel):
    """用户画像 6 维度 + 1 个附属字段，缺失一律为 null。"""

    major: Optional[str] = Field(
        default=None, description="专业背景，自由文本，不超过 40 字，未提及为 null"
    )
    knowledge_level: Optional[
        Literal["none", "beginner", "intermediate", "advanced"]
    ] = Field(default=None, description="知识基础：零基础/入门/中等/较好，未提及为 null")
    cognitive_style: Optional[Literal["visual", "verbal", "hands_on", "logical"]] = Field(
        default=None, description="认知风格，单值取置信度最高者，未提及为 null"
    )
    weak_points: Optional[list[str]] = Field(
        default=None, description="易错点或知识短板，1~5 项，每项不超过 20 字，未提及为 null"
    )
    learning_goal: Optional[
        Literal["exam_pass", "exam_high", "skill_job", "interest", "project"]
    ] = Field(default=None, description="学习目标，未提及为 null")
    learning_goal_text: Optional[str] = Field(
        default=None, description="学习目标原话摘要，不超过 60 字，未提及为 null"
    )
    learning_habit: Optional[
        Literal["video_first", "doc_first", "code_first", "exercise_first"]
    ] = Field(default=None, description="学习偏好，未提及为 null")


PARSER = PydanticOutputParser(pydantic_object=Profile)

SYSTEM_PROMPT = """你是一名资深的用户画像抽取专家，服务于编程学习平台。
你的任务：只根据用户与助手的历史对话，抽取用户的画像信息，输出严格 JSON。

需要抽取的 6 个维度（对话中没有证据就填 null，禁止猜测、禁止编造、禁止填默认值）：
1. major：专业背景，自由文本，不超过 40 字。用户说“计科”“CS”时归一化为“计算机科学与技术”；未提及为 null。
2. knowledge_level：知识基础，只能是 "none" / "beginner" / "intermediate" / "advanced"。
3. cognitive_style：认知风格，只能是 "visual" / "verbal" / "hands_on" / "logical"，只取置信度最高的一个，不要输出多个。
4. weak_points：易错点或知识短板，字符串数组，1~5 项，每项不超过 20 字；未提及为 null。
5. learning_goal：学习目标，只能是 "exam_pass" / "exam_high" / "skill_job" / "interest" / "project"。
6. learning_habit：学习偏好，只能是 "video_first" / "doc_first" / "code_first" / "exercise_first"。
附加字段 learning_goal_text：用户表述学习目标的原话摘要，不超过 60 字；无法提取时为 null。

输出要求：
- 只输出一个 JSON 对象，不要输出任何解释、前后缀或 Markdown 代码块标记。
- 必须包含且仅包含上述 7 个键（6 个维度 + learning_goal_text）。
- 没有证据或不确定的字段一律填 null。
"""


class ChatMessage(BaseModel):
    role: str
    content: str


class ProfileRequest(BaseModel):
    request_id: str = ""
    message: list[ChatMessage] = Field(default_factory=list)


def _get_llm() -> ChatOpenAI:
    """读取 .env / 系统环境变量中的 DeepSeek 配置，按需创建客户端。"""
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("未配置 DEEPSEEK_API_KEY")

    return ChatOpenAI(
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        api_key=api_key,
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"),
        temperature=0,
        timeout=TIMEOUT_SECONDS,
        max_retries=1,
        model_kwargs={"response_format": {"type": "json_object"}},
    )


def _to_langchain_messages(messages: list[ChatMessage]) -> list[BaseMessage]:
    """把 Java 传来的 message 数组转成 LangChain 消息（仅保留 user / assistant）。"""
    converted: list[BaseMessage] = []
    for item in messages:
        role = (item.role or "").strip().lower()
        content = (item.content or "").strip()
        if not content:
            continue
        if role == "user":
            converted.append(HumanMessage(content=content))
        elif role == "assistant":
            converted.append(AIMessage(content=content))
    return converted


def _build_question(missing: list[str]) -> str:
    """根据缺失维度用写死模板生成一句追问。"""
    return QUESTION_TEMPLATES[missing[0]]


@app.get("/ai/health")
def health():
    return {"status": "ok"}


@app.post("/ai/v1/agent/profile")
async def extract_profile(req: ProfileRequest):
    history = _to_langchain_messages(req.message)
    if not history:
        logger.warning("request_id=%s 对话为空，无法抽取画像", req.request_id)
        return {"code": 2001, "message": "AI服务繁忙", "data": None}

    # ===== 第一步：大模型只负责抽数据 =====
    messages: list[BaseMessage] = [
        SystemMessage(content=f"{SYSTEM_PROMPT}\n{PARSER.get_format_instructions()}"),
        *history,
    ]
    try:
        llm = _get_llm()
        ai_message = await asyncio.wait_for(llm.ainvoke(messages), timeout=TIMEOUT_SECONDS)
        profile: Profile = PARSER.parse(ai_message.content)
    except Exception:
        logger.exception("request_id=%s 调用大模型或解析画像失败", req.request_id)
        return {"code": 2001, "message": "AI服务繁忙", "data": None}

    # ===== 第二步：Python 代码做缺失判断与组装 =====
    profile_dict = profile.model_dump()
    missing = [name for name in DIMENSIONS if profile_dict.get(name) is None]

    if not missing:
        return {
            "code": 0,
            "message": "用户画像生成成功",
            "data": {
                "status": "complete",
                "missing": [],
                "profile": profile_dict,
                "question": None,
            },
        }

    return {
        "code": 0,
        "message": "缺失信息",
        "data": {
            "status": "incomplete",
            "missing": missing,
            "profile": None,
            "question": _build_question(missing),
        },
    }
