#!/usr/bin/env python3
"""
将 operates_json 转换为 definition_json 格式

使用方法:
    python migrate_operates_to_definition.py

然后粘贴 operates_json 内容，按两次回车结束输入
"""

import json
import sys
from typing import List, Dict, Any, Optional


def convert_operates_to_definition(operates_json: str) -> Optional[str]:
    """
    将 operates_json 转换为 definition_json
    """
    if not operates_json:
        return None

    try:
        operates: List[Dict[str, Any]] = json.loads(operates_json)
    except json.JSONDecodeError as e:
        print(f"JSON解析失败: {e}", file=sys.stderr)
        return None

    if not operates or not isinstance(operates, list):
        return None

    # 收集所有参数作为 dataIns
    all_params: Dict[str, Dict[str, str]] = {}
    apis: List[Dict[str, Any]] = []

    for op in operates:
        ident = op.get('ident', '')
        desc = op.get('desc', op.get('name', ident))
        parameters = op.get('parameters', [])

        # 收集该 api 的输入字段
        field_ins: List[str] = []
        for param in parameters:
            param_ident = param.get('ident', '')
            param_name = param.get('name', param_ident)
            if param_ident:
                field_ins.append(param_ident)
                # 记录参数信息用于 dataIns
                if param_ident not in all_params:
                    all_params[param_ident] = {
                        'id': param_ident,
                        'desc': param_name
                    }

        # 构建 api 对象
        api = {
            'id': ident,
            'desc': desc,
            'apiType': 'EVENT',
            'eventApi': {},
            'fieldIns': field_ins,
            'fieldOuts': []
        }
        apis.append(api)

    # 构建 definition_json
    definition = {
        'apiOut': {'id': 'done'},
        'apis': apis,
        'dataIns': list(all_params.values()),
        'dataOuts': []
    }

    return json.dumps(definition, ensure_ascii=False)


def main():
    print("请粘贴 operates_json 内容，按两次回车结束输入:")
    print("-" * 50)

    lines = []
    empty_count = 0

    while True:
        try:
            line = input()
            if line == '':
                empty_count += 1
                if empty_count >= 2:
                    break
                lines.append(line)
            else:
                empty_count = 0
                lines.append(line)
        except EOFError:
            break

    operates_json = '\n'.join(lines).strip()

    if not operates_json:
        print("输入为空", file=sys.stderr)
        return

    result = convert_operates_to_definition(operates_json)

    if result:
        print("\n" + "=" * 50)
        print("definition_json 结果:")
        print("=" * 50)
        # 格式化输出便于查看
        print(json.dumps(json.loads(result), indent=2, ensure_ascii=False))
        print("\n" + "=" * 50)
        print("压缩版 (用于写入数据库):")
        print("=" * 50)
        print(result)
    else:
        print("转换失败", file=sys.stderr)


if __name__ == '__main__':
    main()
