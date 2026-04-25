#!/usr/bin/env python
from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SYNC_API_DIR = ROOT / "ynab" / "api"
ASYNC_API_DIR = ROOT / "ynab" / "async_api"
PACKAGE_INIT = ROOT / "ynab" / "__init__.py"


def async_class_name(sync_class_name: str) -> str:
    return f"Async{sync_class_name}"


def transform_api_file(path: Path) -> tuple[str, str]:
    text = path.read_text()
    class_match = re.search(r"^class (\w+Api):", text, flags=re.MULTILINE)
    if class_match is None:
        raise RuntimeError(f"Could not find API class in {path}")

    sync_class = class_match.group(1)
    async_class = async_class_name(sync_class)

    text = text.replace(
        "from ynab.api_client import ApiClient, RequestSerialized",
        "from ynab.async_api_client import AsyncApiClient, RequestSerialized",
    )
    text = text.replace("from ynab.rest import RESTResponseType", "from ynab.async_rest import AsyncRESTResponseType")
    text = text.replace(f"class {sync_class}:", f"class {async_class}:")
    text = text.replace("api_client = ApiClient.get_default()", "api_client = AsyncApiClient.get_default()")
    text = text.replace("self.api_client.call_api(", "await self.api_client.call_api(")
    text = text.replace("response_data.read()", "await response_data.read()")
    text = re.sub(r"\bRESTResponseType\b", "AsyncRESTResponseType", text)
    text = re.sub(r"^    def (?!__init__|_)(\w+\()", r"    async def \1", text, flags=re.MULTILINE)

    return async_class, text


def generate_async_api() -> list[tuple[str, str]]:
    ASYNC_API_DIR.mkdir(exist_ok=True)
    generated = []
    for path in sorted(SYNC_API_DIR.glob("*_api.py")):
        if path.name == "__init__.py":
            continue
        async_class, text = transform_api_file(path)
        (ASYNC_API_DIR / path.name).write_text(text)
        generated.append((path.stem, async_class))

    init_lines = ["# flake8: noqa", "", "# import apis into async api package"]
    init_lines.extend(f"from ynab.async_api.{module_name} import {class_name}" for module_name, class_name in generated)
    init_lines.append("")
    (ASYNC_API_DIR / "__init__.py").write_text("\n".join(init_lines))
    return generated


def update_package_init(generated: list[tuple[str, str]]) -> None:
    text = PACKAGE_INIT.read_text()
    async_names = [class_name for _, class_name in generated]

    missing_async_api_names = [name for name in async_names if f'    "{name}",' not in text]
    if missing_async_api_names:
        async_api_exports = "".join(f'    "{name}",\n' for name in missing_async_api_names)
        text = text.replace('    "UserApi",\n', f'    "UserApi",\n{async_api_exports}', 1)

    if '    "AsyncApiClient",' not in text:
        text = text.replace('    "ApiClient",\n', '    "ApiClient",\n    "AsyncApiClient",\n', 1)

    api_import_block = "\n".join(
        f"from ynab.async_api.{module_name} import {class_name} as {class_name}" for module_name, class_name in generated
    )
    if "from ynab.async_api." not in text:
        text = text.replace(
            "from ynab.api.user_api import UserApi as UserApi\n",
            f"from ynab.api.user_api import UserApi as UserApi\n{api_import_block}\n",
            1,
        )

    if "from ynab.async_api_client import AsyncApiClient as AsyncApiClient" not in text:
        text = text.replace(
            "from ynab.api_client import ApiClient as ApiClient\n",
            "from ynab.api_client import ApiClient as ApiClient\nfrom ynab.async_api_client import AsyncApiClient as AsyncApiClient\n",
            1,
        )

    PACKAGE_INIT.write_text(text)


def main() -> None:
    generated = generate_async_api()
    update_package_init(generated)


if __name__ == "__main__":
    main()
