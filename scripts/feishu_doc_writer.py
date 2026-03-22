"""
Feishu文档写入工具
直接调用飞书API，绕过不存在的markdown转换接口
"""
import os, json, requests

FEISHU_DOCX_API = "https://open.feishu.cn/open-apis"


def get_token() -> tuple[str, str]:
    """获取tenant_access_token"""
    config_path = os.path.expanduser("~/.openclaw/openclaw.json")
    with open(config_path) as f:
        cfg = json.load(f)
    feishu = cfg.get("channels", {}).get("feishu", {})
    app_id = feishu.get("appId")
    app_secret = feishu.get("appSecret")
    r = requests.post(
        f"{FEISHU_DOCX_API}/auth/v3/tenant_access_token/internal",
        json={"app_id": app_id, "app_secret": app_secret},
        timeout=10,
    )
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"获取token失败: {data.get('msg')}")
    return data["tenant_access_token"], app_id


def _make_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def _text_block(content: str, bold: bool = False) -> dict:
    """纯文本块"""
    style = {"bold": bold} if bold else {}
    return {
        "block_type": 2,
        "text": {
            "elements": [{"text_run": {"content": content, **( {"text_element_style": {"bold": True}} if bold else {})}}],
            "style": {},
        },
    }


def _heading_block(content: str, level: int = 1) -> dict:
    """标题块 (1-3)"""
    bt = {1: 3, 2: 4, 3: 5}.get(level, 3)
    return {
        "block_type": bt,
        "heading1": {"elements": [{"text_run": {"content": content}}], "style": {}}
    } if bt == 3 else {
        "block_type": bt,
        f"heading{level}": {"elements": [{"text_run": {"content": content}}], "style": {}}
    }


def _bullet_block(content: str) -> dict:
    """无序列表块"""
    return {
        "block_type": 12,
        "bullet": {
            "elements": [{"text_run": {"content": content}}],
            "style": {"align": 1, "indent_level": 1},
        },
    }


def _code_block(content: str) -> dict:
    """代码块"""
    return {
        "block_type": 11,
        "code": {
            "elements": [{"text_run": {"content": content}}],
            "style": {"language": 1},
        },
    }


def _divider_block() -> dict:
    """分割线"""
    return {"block_type": 13, "divider": {}}


def md_to_blocks(md: str) -> list[dict]:
    """将markdown文本转换为Feishu块列表"""
    blocks = []
    code_block_content = []
    in_code_block = False

    for line in md.split("\n"):
        stripped = line.strip()

        # 代码块
        if stripped.startswith("```"):
            if not in_code_block:
                in_code_block = True
                code_block_content = []
            else:
                in_code_block = False
                blocks.append(_code_block("\n".join(code_block_content)))
                code_block_content = []
            continue

        if in_code_block:
            code_block_content.append(line)
            continue

        # 分割线
        if stripped.startswith("---") or stripped.startswith("***"):
            blocks.append(_divider_block())
            continue

        # 标题
        if stripped.startswith("#### "):
            blocks.append(_heading_block(stripped[5:], 4))
        elif stripped.startswith("### "):
            blocks.append(_heading_block(stripped[4:], 3))
        elif stripped.startswith("## "):
            blocks.append(_heading_block(stripped[3:], 2))
        elif stripped.startswith("# "):
            blocks.append(_heading_block(stripped[2:], 1))

        # 无序列表
        elif stripped.startswith("- ") or stripped.startswith("* "):
            blocks.append(_bullet_block(stripped[2:]))

        # 普通文本行（非空）
        elif stripped:
            # 处理粗体 **text**
            parts = []
            remaining = stripped
            while "**" in remaining:
                idx = remaining.index("**")
                before = remaining[:idx]
                end = remaining.index("**", idx + 2)
                if before:
                    parts.append({"text_run": {"content": before}})
                parts.append({"text_run": {"content": remaining[idx + 2 : end], "text_element_style": {"bold": True}}})
                remaining = remaining[end + 2 :]
            if remaining:
                parts.append({"text_run": {"content": remaining}})
            if parts:
                blocks.append({
                    "block_type": 2,
                    "text": {
                        "elements": parts,
                        "style": {},
                    },
                })

    return blocks


def write_to_doc(token: str, doc_token: str, blocks: list[dict]) -> dict:
    """向飞书文档插入块（追加到末尾）"""
    headers = _make_headers(token)
    url = f"{FEISHU_DOCX_API}/docx/v1/documents/{doc_token}/blocks/{doc_token}/children"

    results = {"inserted": 0, "failed": 0, "errors": []}

    # 逐个插入保证顺序
    for block in blocks:
        r = requests.post(
            url,
            headers=headers,
            json={"children": [block]},
            timeout=10,
        )
        data = r.json()
        if data.get("code") == 0:
            results["inserted"] += 1
        else:
            results["failed"] += 1
            results["errors"].append(f"{r.status_code}: {data.get('msg', '')}")

    return results


def write_markdown(doc_token: str, content: str) -> dict:
    """
    将markdown内容写入飞书文档
    """
    token, _ = get_token()
    blocks = md_to_blocks(content)
    return write_to_doc(token, doc_token, blocks)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("用法: python feishu_doc_writer.py <doc_token> <markdown文件>")
        sys.exit(1)

    doc_token = sys.argv[1]
    md_file = sys.argv[2]

    with open(md_file) as f:
        md = f.read()

    print(f"转换 {len(md)} 字符...")
    blocks = md_to_blocks(md)
    print(f"生成 {len(blocks)} 个块")

    print(f"写入文档 {doc_token}...")
    result = write_to_doc(*get_token(), doc_token, blocks)
    print(f"成功 {result['inserted']} 个, 失败 {result['failed']} 个")
    if result["errors"]:
        for e in result["errors"][:5]:
            print(f"  错误: {e}")
