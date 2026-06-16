import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
FEISHU_APP_ID = os.getenv("FEISHU_APP_ID", "")
FEISHU_APP_SECRET = os.getenv("FEISHU_APP_SECRET", "")
FEISHU_VERIFICATION_TOKEN = os.getenv("FEISHU_VERIFICATION_TOKEN", "")
NGROK_AUTH_TOKEN = os.getenv("NGROK_AUTH_TOKEN", "")
PORT = int(os.getenv("PORT", "8000"))

# 超过此长度的回复将自动创建为飞书文档
MAX_MESSAGE_LENGTH = 2000

# 飞书消息单条最大长度（含富文本）
FEISHU_MSG_LIMIT = 4000


def validate():
    missing = []
    for key, val in [
        ("ANTHROPIC_API_KEY", ANTHROPIC_API_KEY),
        ("FEISHU_APP_ID", FEISHU_APP_ID),
        ("FEISHU_APP_SECRET", FEISHU_APP_SECRET),
    ]:
        if not val:
            missing.append(key)
    if missing:
        raise RuntimeError(f"缺少环境变量: {', '.join(missing)}，请检查 .env 文件")
