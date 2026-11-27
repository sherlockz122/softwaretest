"""从运行中的应用导出 Postman 集合，并带上 docs/04 的接口来源描述。

集合是契约派生物：接口改名或改字段后重跑本脚本即可，不手写集合。
"""

import json
import re
from pathlib import Path

from apps.api.application import create_app
from packages.platform.config import load_settings

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/04-API与数据库规格.md"
TARGET = ROOT / "docs/contracts/defectguard.postman_collection.json"
UUID = "00000000-0000-0000-0000-000000000000"

# 只对少数接口写更可读的示例值，其余按 schema 生成占位。
OVERRIDES = {
    ("POST", "/api/v1/auth/login"): {"username": "<用户名>", "password": "<口令>"},
    ("POST", "/api/v1/datasets"): {
        "name": "演示数据集",
        "asset_id": "<64位资产标识>",
        "source_hash": "<64位来源摘要>",
    },
    ("POST", "/api/v1/model-runs"): {
        "dataset_id": UUID,
        "plugin": "lr",
        "params": {},
        "seed": 42,
    },
    ("POST", "/api/v1/public-assets"): {
        "source_name": "demo.csv",
        "license": "MIT",
        "content": "sha,repo,label,when,...",
        "mapping": {"commit_id": "sha", "project": "repo", "buggy": "label"},
    },
    ("POST", "/api/v1/predictions/candidate"): {
        "repository_id": UUID,
        "model_run_id": UUID,
        "base_ref": "refs/heads/main",
        "candidate_diff": None,
        "allow_approximate": False,
    },
}

AUDIENCE_ZH = {
    "public": "无需登录",
    "viewer": "Viewer 及以上",
    "member": "Member 及以上",
    "admin": "Admin",
}


def normalize(path):
    """路径模板里的参数名在文档与代码里可能不同，比对时统一成 {}。"""
    return re.sub(r"\{[^}]+\}", "{}", path)


def inventory():
    """解析文档里的接口清单：A 编号、方法、路径、说明、权限。

    文档里的路径不带 /api/v1 前缀，这里统一补齐后再与 OpenAPI 对齐。
    """
    rows = {}
    pattern = re.compile(r"^\| (A\d+) \| `([A-Z]+) (/[^`]*)` \| ([^|]*) \| ([^|]*) \|", re.M)
    for match in pattern.finditer(SPEC.read_text(encoding="utf-8")):
        ident, method, path, summary, audience = match.groups()
        full = path if path.startswith("/api/v1") else "/api/v1" + path
        rows[(method.upper(), normalize(full))] = {
            "id": ident,
            "summary": summary.strip(),
            "audience": audience.strip(),
        }
    return rows


def example(schema, name=""):
    """按 JSON Schema 生成一个可读的示例值。"""
    if not isinstance(schema, dict):
        return "<value>"
    if "anyOf" in schema:
        for option in schema["anyOf"]:
            if option.get("type") != "null":
                return example(option, name)
        return None
    kind = schema.get("type")
    if kind == "object" or "properties" in schema:
        required = schema.get("required") or list(schema.get("properties", {}))
        return {
            key: example(schema["properties"].get(key, {}), key)
            for key in required
            if key in schema.get("properties", {})
        }
    if kind == "array":
        return []
    if schema.get("format") == "uuid":
        return UUID
    if kind == "integer":
        return 1
    if kind == "number":
        return 1.0
    if kind == "boolean":
        return False
    return "<" + (name or "string") + ">"


def request_body(spec, method, path):
    body = spec.get("requestBody") or {}
    content = body.get("content", {}).get("application/json")
    if not content:
        return None
    override = OVERRIDES.get((method, path))
    if override is not None:
        return override
    return example(content.get("schema", {}))


def parameters(operation):
    path_params, query_params = [], []
    for parameter in operation.get("parameters", []):
        if parameter.get("in") == "path":
            path_params.append(parameter)
        elif parameter.get("in") == "query":
            query_params.append(parameter)
    return path_params, query_params


def build_item(spec, method, path, operation, source):
    segments = [segment for segment in path.strip("/").split("/")]
    variables, raw_path = [], []
    for segment in segments:
        match = re.fullmatch(r"\{(.+)\}", segment)
        if match:
            name = match.group(1)
            variables.append({"key": name, "value": "<uuid>", "description": f"路径参数 {name}"})
            raw_path.append(":" + name)
        else:
            raw_path.append(segment)
    path_params, query_params = parameters(operation)
    query = [
        {
            "key": parameter["name"],
            "value": str(
                example(
                    parameter.get("schema", {}),
                    parameter["name"],
                )
            ),
            "description": parameter.get("description", ""),
            "disabled": not parameter.get("required", False),
        }
        for parameter in query_params
    ]
    raw = "{{baseUrl}}/" + "/".join(raw_path)
    if query:
        raw += "?" + "&".join(f"{item['key']}={item['value']}" for item in query)
    header = []
    if method in {"POST", "PATCH", "PUT"}:
        header.append({"key": "Content-Type", "value": "application/json"})
    body = request_body(spec, method, path) if header else None
    lines = []
    if source:
        audience = source["audience"].split("，")[0].lower()
        lines.append(f"{source['id']}：{source['summary']}")
        lines.append(f"权限：{AUDIENCE_ZH.get(audience, source['audience'])}")
        lines.append(f"来源：docs/04-API与数据库规格.md 的 {source['id']} 行")
    else:
        lines.append(operation.get("summary") or "接口清单未单列的操作")
        lines.append(
            "来源：docs/04-API与数据库规格.md 正文，或 "
            f"contracts/bootstrap-openapi.json 的 {method} {path}"
        )
    request = {
        "method": method,
        "header": header,
        "url": {
            "raw": raw,
            "host": ["{{baseUrl}}"],
            "path": raw_path,
            "variable": variables,
            "query": query,
        },
        "description": "\n".join(lines),
    }
    if body is not None:
        request["body"] = {
            "mode": "raw",
            "raw": json.dumps(body, ensure_ascii=False, indent=2),
            "options": {"raw": {"language": "json"}},
        }
    if path_params:
        request["url"]["variable"] = variables
    name = f"{source['id']} {method} {path}" if source else f"{method} {path}"
    return {
        "name": name,
        "event": [
            {
                "listen": "test",
                "script": {
                    "type": "text/javascript",
                    "exec": [
                        'pm.test("状态码为 2xx", () => '
                        "pm.expect(pm.response.code).to.be.within(200, 299));",
                        'pm.test("响应可解析", () => { '
                        "const text = pm.response.text(); "
                        "if (text.trim()) { "
                        "pm.expect(() => JSON.parse(text)).to.not.throw(); } });",
                    ],
                },
            }
        ],
        "request": request,
        "response": [],
    }


def folder_name(path):
    """按 /api/v1 之后的第一段分组；szz-runs 这类二级资源归到所属模块。"""
    parts = [part for part in path.split("/") if part]
    if parts[:2] == ["api", "v1"]:
        parts = parts[2:]
    parts = [part for part in parts if not part.startswith("{")]
    if not parts:
        return "其它"
    module = parts[0]
    if module in {"szz-runs", "model-runs"}:
        return "追溯与模型" if module == "szz-runs" else "模型研究"
    mapping = {
        "auth": "认证与会话",
        "users": "认证与会话",
        "tasks": "任务",
        "repositories": "仓库与解析",
        "datasets": "数据集",
        "public-assets": "数据集",
        "assets": "数据集",
        "models": "模型研究",
        "predictions": "候选预测",
        "model-runs": "模型研究",
        "operations": "审计与运维",
        "health": "审计与运维",
    }
    return mapping.get(module, module)


def main():
    spec = create_app(load_settings(environment="test")).openapi()
    sources = inventory()
    folders = {}
    missing = []
    for path, operations in sorted(spec["paths"].items()):
        for method, operation in operations.items():
            method = method.upper()
            if method not in {"GET", "POST", "PATCH", "PUT", "DELETE"}:
                continue
            source = sources.get((method, normalize(path)))
            if source is None:
                missing.append(f"{method} {path}")
            item = build_item(spec, method, path, operation, source)
            folders.setdefault(folder_name(path), []).append(item)
    collection = {
        "info": {
            "name": "DefectGuard 接口测试集合",
            "description": (
                "由 scripts/export_postman.py 从运行中的应用与 docs/04 接口清单导出。"
                "先运行「认证」文件夹里的登录请求获取 access_token 并写入集合变量 token，"
                "其余请求用 Bearer 发送；带会话刷新的请求还需要浏览器 cookie 与 CSRF 头。"
            ),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": {
            "type": "bearer",
            "bearer": [{"key": "token", "value": "{{token}}", "type": "string"}],
        },
        "variable": [
            {"key": "baseUrl", "value": "http://127.0.0.1:18000"},
            {"key": "token", "value": ""},
        ],
        "item": [{"name": name, "item": items} for name, items in sorted(folders.items())],
    }
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(collection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    total = sum(len(items) for items in folders.values())
    print(f"导出 {total} 个请求，{len(folders)} 个分组 -> {TARGET.relative_to(ROOT)}")
    if missing:
        print("文档清单未登记的接口：")
        for line in missing:
            print("  -", line)


if __name__ == "__main__":
    main()
