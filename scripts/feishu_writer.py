#!/usr/bin/env python3
"""
Feishu文档写入模块
直接调用飞书API，不依赖有bug的markdown转换接口
"""
import os, json, requests

FEISHU_API = "https://open.feishu.cn/open-apis"


def get_token() -> tuple[str, str]:
    cfg_path = os.path.expanduser("~/.openclaw/openclaw.json")
    with open(cfg_path) as f:
        cfg = json.load(f)
    feishu = cfg.get("channels", {}).get("feishu", {})
    app_id = feishu.get("appId")
    app_secret = feishu.get("appSecret")
    r = requests.post(
        f"{FEISHU_API}/auth/v3/tenant_access_token/internal",
        json={"app_id": app_id, "app_secret": app_secret}, timeout=10
    )
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"获取token失败: {data.get('msg')}")
    return data["tenant_access_token"], app_id


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# ── Feishu块构造 ──────────────────────────────────

def _text(content: str, bold: bool = False) -> dict:
    if bold:
        return {
            "block_type": 2,
            "text": {
                "elements": [{"text_run": {"content": content, "text_element_style": {"bold": True}}}],
                "style": {},
            },
        }
    return {"block_type": 2, "text": {"elements": [{"text_run": {"content": content}}], "style": {}}}


def _heading(content: str, level: int) -> dict:
    bt = {1: 3, 2: 4, 3: 5}.get(level, 3)
    key = f"heading{level}"
    return {"block_type": bt, key: {"elements": [{"text_run": {"content": content}}], "style": {}}}


def _bullet(content: str) -> dict:
    return {
        "block_type": 12,
        "bullet": {
            "elements": [{"text_run": {"content": content}}],
            "style": {"align": 1, "indent_level": 1},
        },
    }


def _divider() -> dict:
    return {"block_type": 13, "divider": {}}


def md_to_blocks(md: str) -> list[dict]:
    """Markdown -> Feishu块"""
    blocks = []
    in_code, code_lines = False, []

    for raw in md.split("\n"):
        line = raw.strip()

        if line.startswith("```"):
            if not in_code:
                in_code, code_lines = True, []
            else:
                blocks.append({
                    "block_type": 11,
                    "code": {"elements": [{"text_run": {"content": "\n".join(code_lines)}}], "style": {"language": 1}},
                })
                in_code, code_lines = False, []
            continue
        if in_code:
            code_lines.append(raw)
            continue

        if line.startswith("---") or line.startswith("***"):
            blocks.append(_divider())
        elif line.startswith("#### "):
            blocks.append(_heading(line[5:], 4))
        elif line.startswith("### "):
            blocks.append(_heading(line[4:], 3))
        elif line.startswith("## "):
            blocks.append(_heading(line[3:], 2))
        elif line.startswith("# "):
            blocks.append(_heading(line[2:], 1))
        elif line.startswith("- ") or line.startswith("* "):
            blocks.append(_bullet(line[2:]))
        elif line:
            # 处理粗体
            parts, rest = [], line
            while "**" in rest:
                i = rest.index("**")
                before, rest = rest[:i], rest[i + 2 :]
                if before:
                    parts.append({"text_run": {"content": before}})
                j = rest.index("**")
                parts.append({"text_run": {"content": rest[:j], "text_element_style": {"bold": True}}})
                rest = rest[j + 2 :]
            if rest:
                parts.append({"text_run": {"content": rest}})
            if parts:
                blocks.append({"block_type": 2, "text": {"elements": parts, "style": {}}})

    return blocks


def write_blocks(token: str, doc_token: str, blocks: list[dict]) -> dict:
    """逐块插入到文档末尾"""
    headers = _h(token)
    url = f"{FEISHU_API}/docx/v1/documents/{doc_token}/blocks/{doc_token}/children"
    ok, fail, errors = 0, 0, []

    for block in blocks:
        r = requests.post(url, headers=headers, json={"children": [block]}, timeout=10)
        d = r.json()
        if d.get("code") == 0:
            ok += 1
        else:
            fail += 1
            errors.append(f"{r.status_code}: {d.get('msg', '')}")

    return {"inserted": ok, "failed": fail, "errors": errors}


def write_md(doc_token: str, content: str) -> dict:
    """写入markdown内容到飞书文档"""
    token, _ = get_token()
    blocks = md_to_blocks(content)
    return write_blocks(token, doc_token, blocks)


def send_message(text: str, target: str = "user:ou_aec002efb451a59bea44fccba83b9a2e") -> dict:
    """发送飞书消息"""
    token, _ = get_token()
    headers = _h(token)
    r = requests.post(
        f"{FEISHU_API}/im/v1/messages?receive_id_type=user_id",
        headers=headers,
        json={
            "receive_id": "ou_aec002efb451a59bea44fccba83b9a2e",
            "msg_type": "text",
            "content": json.dumps({"text": text}),
        },
        timeout=10,
    )
    return r.json()


def send_image(image_path: str, receive_id: str = None) -> dict:
    """
    发送图片到飞书（用户 open_id）
    流程: 上传图片 → 拿 image_key → 发 image 消息
    """
    if receive_id is None:
        receive_id = "ou_aec002efb451a59bea44fccba83b9a2e"

    token = get_token()[0]
    url = "https://open.feishu.cn/open-apis/im/v1/images"
    headers = {"Authorization": f"Bearer {token}"}

    with open(image_path, "rb") as f:
        files = {
            "image_type": (None, "message"),
            "image": (os.path.basename(image_path), f.read(), "image/png"),
        }
        r = requests.post(url, headers=headers, files=files)

    if r.status_code != 200:
        return {"code": r.status_code, "msg": r.text}

    result = r.json()
    if result.get("code") != 0:
        return result

    image_key = result["data"]["image_key"]
    return send_image_by_key(image_key, receive_id)


def send_image_by_key(image_key: str, receive_id: str = None) -> dict:
    """用 image_key 发图片消息"""
    if receive_id is None:
        receive_id = "ou_aec002efb451a59bea44fccba83b9a2e"

    token = get_token()[0]
    url = "https://open.feishu.cn/open-apis/im/v1/messages"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {
        "receive_id": receive_id,
        "msg_type": "image",
        "content": json.dumps({"image_key": image_key}),
    }
    params = {"receive_id_type": "open_id"}
    r = requests.post(url, headers=headers, json=payload, params=params)
    return r.json()


def send_file(file_path: str, receive_id: str = None, file_name: str = None) -> dict:
    """
    发送文件到飞书（PDF等）
    流程: 上传文件 → 拿 file_key → 发 file 消息
    """
    if receive_id is None:
        receive_id = "ou_aec002efb451a59bea44fccba83b9a2e"
    if file_name is None:
        file_name = os.path.basename(file_path)

    token = get_token()[0]
    url = "https://open.feishu.cn/open-apis/im/v1/files"
    headers = {"Authorization": f"Bearer {token}"}

    with open(file_path, "rb") as f:
        files = {
            "file_type": (None, "pdf"),
            "file_name": (None, file_name),
            "file": (file_name, f.read(), "application/pdf"),
        }
        r = requests.post(url, headers=headers, files=files)

    if r.status_code != 200:
        return {"code": r.status_code, "msg": r.text}

    result = r.json()
    if result.get("code") != 0:
        return result

    file_key = result["data"]["file_key"]

    # 发文件消息
    msg_url = "https://open.feishu.cn/open-apis/im/v1/messages"
    msg_headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    msg_payload = {
        "receive_id": receive_id,
        "msg_type": "file",
        "content": json.dumps({"file_key": file_key}),
    }
    msg_params = {"receive_id_type": "open_id"}
    r2 = requests.post(msg_url, headers=msg_headers, json=msg_payload, params=msg_params)
    return r2.json()
