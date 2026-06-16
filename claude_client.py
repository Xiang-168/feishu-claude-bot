import anthropic
from config import ANTHROPIC_API_KEY, MAX_MESSAGE_LENGTH

client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """你是一个飞书助手机器人。你可以帮助用户回答问题、撰写文档、分析数据等。
当用户要求生成文档时，你的回复应当结构化且详细。
你的回复将直接显示在飞书中，请注意：
1. 使用 Markdown 格式组织内容
2. 回复尽量简洁清晰
3. 超长内容会自动转为飞书文档，所以不用担心中断"""


async def chat(messages: list[dict]) -> str:
    """调用 Claude API 进行对话，返回文本回复"""
    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=messages,
    )
    text = ""
    for block in response.content:
        if block.type == "text":
            text += block.text
    return text


def should_create_doc(text: str) -> bool:
    """判断回复是否超过长度限制，需要转为文档"""
    return len(text) > MAX_MESSAGE_LENGTH
