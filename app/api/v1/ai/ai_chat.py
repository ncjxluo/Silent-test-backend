# -*- coding: utf-8 -*-
# @Time    : 2026/5/15 16:17
# @Author  : lwc
# @File    : ai_chat.py
# @Description :

import os
from fastapi import APIRouter, Form, UploadFile, File, Depends
from fastapi.responses import StreamingResponse
from app.schemas.ai.ai_schema import ChatRequest, AiMarkToCaseRequest
from typing import List
import json
import asyncio
from app.services.systems.llms_services import LlmService
from openai import AsyncOpenAI
from app.utils.myaes import decrypt_with_password
from app.utils.helper import get_storage_ai_path
from app.schemas.base import ApiResponse
from app.core.dependencies import get_current_user
import base64

router = APIRouter()

# @router.post("/add_api_project",response_model=ApiResponse)
# async def add_api_project(obj:AddApiProjectRequest, current_user_key: str = Depends(get_current_user)):
#     res = await ApiManagerService.add_api_project(obj.project_name,obj.project_desc,current_user_key)
#     return ApiResponse(data=res) # type: ignore

@router.post("/ai_upload_file", response_model=ApiResponse)
async def ai_upload_file(
    file_name: str = Form(...),
    file: UploadFile = File(...),
    current_user_key: str = Depends(get_current_user)
):
    file_path = os.path.join(get_storage_ai_path(), file_name)
    with open(file_path, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            print(f"保存进度: {file.content_type}")
            f.write(chunk)
    return ApiResponse(data={"file_path": file_path}) # type: ignore


@router.post("/aiChat")
async def ai_chat(obj:ChatRequest):
    # print(f"传递类型：{obj}")
    # print(f"您选择的模型为：{obj.model}")
    llm_config = await LlmService.get_llm(obj.model)
    print(f"您选择的模型配置为：{llm_config}")
    if not llm_config or not llm_config[0].llm_info:
        return StreamingResponse(
            error_generator("未找到该模型配置或配置无效"),
            media_type="text/event-stream"
        )
    try:
        config_dict = json.loads(llm_config[0].llm_info)
        api_key = decrypt_with_password(config_dict.get("api_key"))
        base_url = config_dict.get("base_url")
        # model_name = config_dict.get("model")
    except Exception as e:
        return StreamingResponse(
            error_generator(f"解析模型配置失败: {str(e)}"),
            media_type="text/event-stream"
        )
    if not api_key or not base_url:
        return StreamingResponse(
            error_generator("模型配置缺少 api_key 或 base_url"),
            media_type="text/event-stream"
        )
    client = AsyncOpenAI(
        api_key=api_key,
        base_url=base_url,
    )
    message = await generate_message(obj.messages, obj.files_list)
    # print(f"消息 {message}")
    return StreamingResponse(
        real_stream_generator(client, config_dict, message),
        # fake_stream_generator(obj.model, []),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

async def real_stream_generator(client: AsyncOpenAI, model_setting: dict, messages: List):
    """真正的流式生成器"""
    try:
        stream = await client.chat.completions.create(
            model=model_setting.get("model"),
            messages=messages,  # 直接传前端发来的 messages
            temperature=model_setting.get("temperature"),
            stream=True,  # 开启流式
            # enable_thinking=True,     # 如果你的 qwen-plus 支持思考模式，可以打开
        )

        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content is not None:
                print(f"后端收到 chunk: {chunk.choices[0].delta.content}")
                content = chunk.choices[0].delta.content
                data = {
                    "id": chunk.id,
                    "object": "chat.completion.chunk",
                    "model": model_setting.get("model"),
                    "choices": [{"delta": {"content": content}}]
                }
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
        # 结束标志
        yield "data: [DONE]\n\n"
    except Exception as e:
        print(f"流式调用出错: {e}")
        yield f"data: {json.dumps({'error': str(e)})}\n\n"
        yield "data: [DONE]\n\n"


async def error_generator(error_msg: str):
    """错误时的流式返回"""
    data = {
        "id": "error",
        "object": "chat.completion.chunk",
        "model": "error",
        "choices": [{"delta": {"content": f"❌ {error_msg}"}}]
    }
    yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    yield "data: [DONE]\n\n"
    # return StreamingResponse(
    #     fake_stream_generator(obj.model, obj.messages),
    #     media_type="text/event-stream",
    #     headers={
    #         "Cache-Control": "no-cache",
    #         "Connection": "keep-alive",
    #         "X-Accel-Buffering": "no"
    #     }
    # )


async def fake_stream_generator(model: str, messages: List):
    try:
        # 模拟 AI 分段返回
        reply_content = [
            "✅ 后端接口已成功接收消息！\n",
            "\n正在分析你的测试报告...\n",
            "\n【失败原因定位】\n",
            "1. 断言结果不匹配 → 预期值与实际返回不一致\n",
            "2. 接口返回数据为空 → 可能是查询条件错误\n",
            "\n【解决方案】\n",
            "• 检查 SQL 是否正确\n",
            "• 检查请求参数是否完整\n",
            "• 检查测试数据是否存在\n"
        ]

        for content in reply_content:
            # 👇 这是前端 AI 组件必须要的标准格式！
            data = {
                "id": "fake-id",
                "object": "chat.completion.chunk",
                "model": model,
                "choices": [{"delta": {"content": content}}]
            }
            yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
            await asyncio.sleep(0.1)

        # 结束标志
        yield "data: [DONE]\n\n"

    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n"
        yield "data: [DONE]\n\n"

async def generate_message(messages: List, file_list: List):

    if not file_list:
        return messages
    result = [msg.copy() for msg in messages]
    if result:
        last_msg = result[-1]
        content = []
        for f in file_list:
            path = f.get('id')
            mime = f.get('fileType')
            if path and os.path.exists(path):
                with open(path, "rb") as img:
                    b64 = base64.b64encode(img.read()).decode()
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{b64}"}
                })
        content.append({"type": "text", "text": last_msg.get('content', '')})
        last_msg["content"] = content
    return result

@router.post("/aiMartToCase", response_model=ApiResponse)
async def ai_mart_to_case(obj:AiMarkToCaseRequest):
    # print(f"传递类型：{obj}")
    # print(f"您选择的模型为：{obj.model}")
    llm_config = await LlmService.get_llm(obj.model)
    print(f"您选择的模型配置为：{llm_config}")
    if not llm_config or not llm_config[0].llm_info:
        return ApiResponse(data={"msg": f"调用大模型失败: 未找到该模型配置或配置无效"})  # type: ignore
    try:
        config_dict = json.loads(llm_config[0].llm_info)
        api_key = decrypt_with_password(config_dict.get("api_key"))
        base_url = config_dict.get("base_url")
        # model_name = config_dict.get("model")
    except Exception as e:
        return ApiResponse(data={"msg": f"调用大模型失败: 解析模型配置失败 {str(e)}"})  # type: ignore
    if not api_key or not base_url:
        return ApiResponse(data={"msg": f"调用大模型失败: 模型配置缺少 api_key 或 base_url"}) # type: ignore

    messages = [
        {"role": "system", "content": obj.system_prompt},
        {"role": "user", "content": obj.messages}
    ]
    try:
        client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=240.0
        )
        completion = await client.chat.completions.create(model=config_dict.get("model"), messages=messages, temperature=config_dict.get("temperature"),stream=False) # type: ignore
        # 取出大模型返回的纯文本 JSON
        result_content = completion.choices[0].message.content.strip()
        # 在 result_content 取值后加清洗逻辑
        # result_content = completion.choices[0].message.content.strip()
        # 移除 markdown 代码块标记
        if result_content.startswith("```json"):
            result_content = result_content.replace("```json", "").replace("```", "").strip()
        if result_content.startswith("```"):
            result_content = result_content.replace("```", "").strip()
        print(f"转换接口返回: {result_content}")
        return ApiResponse(data={"msg": result_content}) # type: ignore
    except Exception as e:
        print(f"转换接口异常: {e}")
        return ApiResponse(data={"msg": f"调用大模型失败: {str(e)}"}) # type: ignore


    #
    # stream = await client.chat.completions.create(
    #     model=config_dict.get("model"),
    #     messages=obj.messages,
    #     temperature=config_dict.get("temperature"),
    #     stream=False,  # 开启流式
    #     # enable_thinking=True,     # 如果你的 qwen-plus 支持思考模式，可以打开
    # )
    # return stream
    # message = await generate_message(obj.messages, obj.files_list)
    # print(f"消息 {message}")

    # return StreamingResponse(
    #     real_stream_generator(client, config_dict, message),
    #     # fake_stream_generator(obj.model, []),
    #     media_type="text/event-stream",
    #     headers={
    #         "Cache-Control": "no-cache",
    #         "Connection": "keep-alive",
    #         "X-Accel-Buffering": "no"
    #     }
    # )