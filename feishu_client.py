import json
import time
import httpx
from config import FEISHU_APP_ID, FEISHU_APP_SECRET, FEISHU_MSG_LIMIT

BASE_URL = "https://open.feishu.cn/open-apis"

# 缓存的 tenant_access_token
_token_cache = {"token": "", "expires_at": 0}


async def _get_token() -> str:
    """获取 tenant_access_token，带缓存"""
    now = time.time()
    if _token_cache["token"] and now < _token_cache["expires_at"] - 60:
        return _token_cache["token"]

    async with httpx.AsyncClient() as http:
        resp = await http.post(
            f"{BASE_URL}/auth/v3/tenant_access_token/internal",
            json={"app_id": FEISHU_APP_ID, "app_secret": FEISHU_APP_SECRET},
        )
        data = resp.json()
        if data.get("code") != 0:
            raise RuntimeError(f"获取飞书 token 失败: {data}")

        _token_cache["token"] = data["tenant_access_token"]
        _token_cache["expires_at"] = now + data.get("expire", 3600)
        return _token_cache["token"]


async def _request(method: str, path: str, **kwargs) -> dict:
    """通用飞书 API 请求"""
    token = await _get_token()
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {token}"
    headers["Content-Type"] = "application/json; charset=utf-8"

    async with httpx.AsyncClient() as http:
        resp = await http.request(method, f"{BASE_URL}{path}", headers=headers, **kwargs)
        return resp.json()


async def reply_text(msg_id: str, text: str) -> dict:
    """回复用户文本消息"""
    content = json.dumps({"text": text})
    return await _request(
        "POST",
        f"/im/v1/messages/{msg_id}/reply",
        json={"content": content, "msg_type": "text"},
    )


async def reply_with_doc_link(msg_id: str, text: str, doc_title: str, doc_url: str) -> dict:
    """回复用户并附带文档链接"""
    body = {
        "msg_type": "post",
        "content": json.dumps({
            "zh_cn": {
                "title": f"📄 已生成文档",
                "content": [
                    [{"tag": "text", "text": text[:FEISHU_MSG_LIMIT] + ("" if len(text) <= FEISHU_MSG_LIMIT else "...")}],
                    [{"tag": "a", "text": f"📎 查看完整文档: {doc_title}", "href": doc_url}],
                ]
            }
        })
    }
    return await _request("POST", f"/im/v1/messages/{msg_id}/reply", json=body)


def _get_msg_text(event: dict) -> str:
    """从飞书事件中提取纯文本内容"""
    # text 类型消息
    content = event.get("message", {}).get("content", "{}")
    try:
        parsed = json.loads(content)
        return parsed.get("text", "")
    except (json.JSONDecodeError, AttributeError):
        return ""


async def create_doc(title: str, content: str) -> dict:
    """创建飞书文档，返回文档 URL"""
    # 创建文档
    result = await _request(
        "POST",
        "/docx/v1/documents",
        json={"title": title},
    )
    doc_id = result.get("data", {}).get("document", {}).get("document_id", "")

    if not doc_id:
        raise RuntimeError(f"创建文档失败: {result}")

    # 写入内容 - 将 Markdown 内容转为飞书 Doc block
    blocks = markdown_to_feishu_blocks(content)
    await _request(
        "PATCH",
        f"/docx/v1/documents/{doc_id}/blocks/{doc_id}/children",
        json={
            "children": blocks,
            "index": 0,
        },
    )

    return {
        "doc_id": doc_id,
        "title": title,
        "url": f"https://bytedance.feishu.cn/docx/{doc_id}",
    }


def markdown_to_feishu_blocks(md_text: str) -> list[dict]:
    """将 Markdown 文本转为飞书文档 blocks"""
    lines = md_text.split("\n")
    blocks = []
    block_id = 0

    for line in lines:
        block_id += 1
        bid = f"block_{block_id}"

        if not line.strip():
            continue

        if line.startswith("## "):
            blocks.append({
                "block_id": bid,
                "block_type": 3,  # heading2
                "heading2": {
                    "elements": [{"text_run": {"content": line[3:]}}],
                    "style": {},
                },
            })
        elif line.startswith("### "):
            blocks.append({
                "block_id": bid,
                "block_type": 4,  # heading3
                "heading3": {
                    "elements": [{"text_run": {"content": line[4:]}}],
                    "style": {},
                },
            })
        elif line.startswith("- ") or line.startswith("* "):
            blocks.append({
                "block_id": bid,
                "block_type": 6,  # unordered list
                "bullet": {
                    "elements": [
                        {"text_run": {"content": line[2:]}}
                    ],
                    "style": {},
                },
            })
        elif line.startswith("1. "):
            blocks.append({
                "block_id": bid,
                "block_type": 7,  # ordered list
                "ordered": {
                    "elements": [
                        {"text_run": {"content": line[3:]}}
                    ],
                    "style": {},
                },
            })
        elif line.startswith("> "):
            blocks.append({
                "block_id": bid,
                "block_type": 8,  # quote
                "quote": {
                    "elements": [
                        {"text_run": {"content": line[2:]}}
                    ],
                },
            })
        elif line == "---":
            blocks.append({
                "block_id": bid,
                "block_type": 11,  # divider
                "divider": {},
            })
        else:
            # 检查是否包含行内格式
            elements = parse_inline_markdown(line)
            blocks.append({
                "block_id": bid,
                "block_type": 2,  # text
                "text": {
                    "elements": elements,
                    "style": {},
                },
            })

    return blocks


def parse_inline_markdown(text: str) -> list[dict]:
    """解析行内 Markdown 格式（粗体、代码等）"""
    import re

    elements = []
    # 匹配: **bold**, `code`, 普通文本
    pattern = r"(\*\*(.+?)\*\*)|(`(.+?)`)|([^`*]+)"
    # 简化处理：直接返回纯文本
    for match in re.finditer(r"(\*\*(.+?)\*\*)|(`(.+?)`)", text):
        pass

    # 简单处理：整段作为纯文本
    elements.append({"text_run": {"content": text}})
    return elements


async def get_message_text(tenant_access_token: str, msg_id: str) -> str:
    """获取飞书消息内容（备选方案，使用 token 直接获取）"""
    headers = {
        "Authorization": f"Bearer {tenant_access_token}",
        "Content-Type": "application/json; charset=utf-8",
    }
    async with httpx.AsyncClient() as http:
        resp = await http.get(
            f"{BASE_URL}/im/v1/messages/{msg_id}",
            headers=headers,
        )
        data = resp.json()
        items = data.get("data", {}).get("items", [])
        if items:
            content = items[0].get("body", {}).get("content", "{}")
            try:
                return json.loads(content).get("text", "")
            except (json.JSONDecodeError, AttributeError):
                return ""
        return ""
