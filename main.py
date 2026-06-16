"""
Claude + 飞书 集成机器人

本地运行: python main.py
云端部署: Railway 自动检测 Python 项目并运行
"""
import json
import logging
import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from config import FEISHU_VERIFICATION_TOKEN, PORT, NGROK_AUTH_TOKEN, validate
from handlers import handle_event

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Railway 等云平台会设置 PORT 环境变量
is_cloud = bool(os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RENDER"))


def start_ngrok() -> str | None:
    """本地开发时启动 ngrok 隧道，云端跳过"""
    if is_cloud or not NGROK_AUTH_TOKEN:
        return None

    try:
        from pyngrok import ngrok, conf
        conf.get_default().auth_token = NGROK_AUTH_TOKEN
        tunnel = ngrok.connect(PORT, "http")
        url = tunnel.public_url
        logger.info(f"ngrok 隧道已启动: {url}/webhook/event")
        return url
    except Exception as e:
        logger.warning(f"ngrok 启动失败: {e}")
        return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate()
    public_url = start_ngrok()

    if is_cloud:
        railway_url = os.getenv("RAILWAY_PUBLIC_DOMAIN", "")
        if railway_url:
            logger.info(f"Railway 公网地址: https://{railway_url}/webhook/event")
        else:
            logger.info(f"云端服务已启动，端口: {PORT}")
    elif public_url:
        logger.info(f"请在飞书开放平台配置事件回调地址: {public_url}/webhook/event")
    else:
        logger.info(f"本地服务: http://localhost:{PORT}")
        logger.info("如需公网访问，请在 .env 中配置 NGROK_AUTH_TOKEN")
    yield


app = FastAPI(lifespan=lifespan, title="Feishu Claude Bot")


@app.get("/")
async def root():
    return {"status": "ok", "service": "Feishu Claude Bot"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/webhook/event")
async def webhook(request: Request):
    """飞书事件回调入口"""
    body = await request.body()
    json_body = json.loads(body)

    # URL 验证
    if json_body.get("type") == "url_verification":
        challenge = json_body.get("challenge", "")
        logger.info(f"URL 验证，challenge={challenge}")
        return JSONResponse({"challenge": challenge})

    # 处理事件
    try:
        await handle_event(json_body)
    except Exception as e:
        logger.exception(f"处理事件失败: {e}")

    return JSONResponse({"code": 0, "msg": "ok"})


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=PORT, reload=not is_cloud)
