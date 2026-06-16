import json
import asyncio
from claude_client import chat, should_create_doc
from feishu_client import reply_text, reply_with_doc_link, create_doc, _get_msg_text

# 简单的对话历史缓存：{user_id: [{"role": "user/assistant", "content": "..."}]}
conversations: dict[str, list[dict]] = {}


async def handle_message(event: dict) -> None:
    """处理飞书消息事件"""
    msg_id = event.get("message", {}).get("message_id", "")
    user_id = event.get("sender", {}).get("sender_id", {}).get("user_id", "")
    msg_type = event.get("message", {}).get("message_type", "text")

    if msg_type != "text":
        await reply_text(msg_id, "暂不支持非文本消息，请发送文字。")
        return

    user_text = _get_msg_text(event)
    if not user_text.strip():
        return

    # 管理对话历史
    history = conversations.get(user_id, [])
    history.append({"role": "user", "content": user_text})

    # 判断是否为 /doc 命令
    force_doc = user_text.strip().startswith("/doc")
    if force_doc:
        prompt = user_text.strip()[5:].strip() or user_text.strip()
        history[-1]["content"] = prompt
    else:
        prompt = user_text

    # 调用 Claude
    try:
        reply = await chat(history)
    except Exception as e:
        await reply_text(msg_id, f"Claude API 调用失败: {str(e)}")
        return

    history.append({"role": "assistant", "content": reply})

    # 限制历史长度，防止上下文过长
    if len(history) > 20:
        conversations[user_id] = history[-20:]
    else:
        conversations[user_id] = history

    # 判断回复方式
    if force_doc or should_create_doc(reply):
        # 创建飞书文档
        title = _extract_title(user_text) or "Claude 生成的文档"
        try:
            doc = await create_doc(title, reply)
            await reply_with_doc_link(
                msg_id,
                reply[:200] + "...",
                title,
                doc["url"],
            )
        except Exception as e:
            # 文档创建失败，降级为直接回复
            await reply_text(msg_id, reply)
    else:
        await reply_text(msg_id, reply)


def _extract_title(text: str) -> str:
    """从用户输入中提取文档标题"""
    text = text.strip()
    # 取前 50 字作为标题
    title = text[:50].replace("\n", " ")
    if len(text) > 50:
        title += "..."
    return title


async def handle_event(json_body: dict) -> None:
    """处理飞书事件分发"""
    event = json_body.get("event", {})
    event_type = event.get("type", "")

    if event_type == "im.message.receive_v1":
        # 异步处理，不阻塞 webhook 响应
        asyncio.create_task(handle_message(event))
    else:
        # 其他事件类型暂不处理
        pass
