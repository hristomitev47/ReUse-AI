"""Статичен одит на целия изходен код: доказва, че опасни конструкции и неизползвани протоколи ги НЯМА."""
import ast
import re
import time

import pytest

from conftest import BACKEND, ROOT

PY_FILES = sorted([*BACKEND.glob("app/**/*.py"), *ROOT.glob("scripts/*.py")])
TS_FILES = sorted([*ROOT.glob("admin-electron/src/**/*.ts*"), *ROOT.glob("admin-electron/electron/*.ts"),
                   *ROOT.glob("website/src/lib/*.ts"), *ROOT.glob("website/src/site/*.tsx"),
                   *ROOT.glob("website/src/pages/*.tsx"), *ROOT.glob("website/src/main.tsx")])
# Готовите компоненти от React Bits / Kokonut UI (ползват Math.random за анимации — не за тайни).
VENDORED = sorted(ROOT.glob("website/src/components/**/*.tsx"))
KT_FILES = sorted(ROOT.glob("mobile-android/app/src/main/**/*.kt"))

# XML/XXE, SSTI, десериализация, предвидима случайност, CBC/ECB шифри, SAML/OAuth/GraphQL/2FA/плащания, WebSocket
FORBIDDEN_IMPORTS = {
    "xml", "lxml", "xmltodict", "defusedxml", "jinja2", "mako", "pickle", "marshal", "shelve", "yaml", "random",
    "Crypto", "Cryptodome", "saml2", "onelogin", "authlib", "msal", "oauthlib", "graphql",
    "strawberry", "graphene", "ariadne", "pyotp", "stripe", "paypalrestsdk", "braintree", "websockets", "websocket",
}


def test_source_files_were_found():
    assert len(PY_FILES) > 15 and len(TS_FILES) > 10 and len(KT_FILES) > 10


@pytest.mark.parametrize("path", PY_FILES, ids=lambda p: p.name)
def test_python_source_is_clean(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)) and getattr(node, "level", 0) == 0:
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for name in names:
                assert name.split(".")[0] not in FORBIDDEN_IMPORTS, f"{path.name}:{node.lineno} import {name}"
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
            if isinstance(func, ast.Name):
                assert name not in {"eval", "exec", "compile", "__import__"}, f"{path.name}:{node.lineno} {name}()"
            assert name not in {"system", "popen", "Template", "from_string"}, f"{path.name}:{node.lineno} {name}()"
            assert not any(k.arg == "shell" for k in node.keywords), f"{path.name}:{node.lineno} shell="
            # migrate_encryption.py сглобява SQL само от константните имена в COLUMNS (стойностите са параметри)
            if name in {"text", "exec_driver_sql"} and node.args and path.name != "migrate_encryption.py":
                assert isinstance(node.args[0], ast.Constant), f"{path.name}:{node.lineno}: SQL трябва да е константен низ"


def test_requirements_pull_in_no_risky_packages():
    declared = (BACKEND / "requirements.txt").read_text(encoding="utf-8").lower()
    for name in ("jinja2", "lxml", "graphql", "strawberry", "saml", "authlib", "stripe", "paypal", "pycryptodome", "pyyaml"):
        assert name not in declared


def strip_comments(source: str) -> str:
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    return "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("//"))


TS_FORBIDDEN = [
    "eval(", "new Function", "dangerouslySetInnerHTML", "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write",
    "Math.random", "new WebSocket", "graphql", "saml", "localStorage", "nodeIntegration: true", "contextIsolation: false",
    "sandbox: false", "webSecurity: false", "ipcRenderer", "shell.openExternal",
]


@pytest.mark.parametrize("path", TS_FILES, ids=lambda p: p.name)
def test_typescript_source_is_clean(path):
    code = strip_comments(path.read_text(encoding="utf-8-sig"))
    for needle in TS_FORBIDDEN:
        assert needle.lower() not in code.lower(), f"{path.name}: {needle}"


KT_FORBIDDEN = [
    "Math.random", "java.util.Random", "kotlin.random", "AES/CBC", "AES/ECB", "WebView", "addJavascriptInterface",
    "DocumentBuilderFactory", "SAXParser", "XmlPullParser", "WebSocket", "X509TrustManager", "HostnameVerifier",
    "Runtime.getRuntime", "createTempFile", "Level.BODY", "Level.HEADERS",
]


@pytest.mark.parametrize("path", KT_FILES, ids=lambda p: p.name)
def test_kotlin_source_is_clean(path):
    code = strip_comments(path.read_text(encoding="utf-8-sig"))
    for needle in KT_FORBIDDEN:
        assert needle not in code, f"{path.name}: {needle}"


@pytest.mark.parametrize("path", VENDORED, ids=lambda p: p.name)
def test_downloaded_components_do_no_network_or_dynamic_code(path):
    code = strip_comments(path.read_text(encoding="utf-8-sig"))
    for needle in ("eval(", "new Function", "dangerouslySetInnerHTML", "innerHTML", "fetch(", "XMLHttpRequest",
                   "document.cookie", "localStorage", "sendBeacon", "new WebSocket", "<script"):
        assert needle not in code, f"{path.name}: {needle}"


def test_website_registries_are_the_free_ones():
    components = (ROOT / "website/components.json").read_text(encoding="utf-8")
    assert "https://reactbits.dev/r/{name}.json" in components and "https://kokonutui.com/r/{name}.json" in components
    assert "reactbits-pro" not in components
    assert len(VENDORED) >= 7


def test_electron_hardening_flags_are_set():
    main = (ROOT / "admin-electron/electron/main.ts").read_text(encoding="utf-8")
    for flag in ("contextIsolation: true", "nodeIntegration: false", "sandbox: true", "setWindowOpenHandler",
                 "will-navigate", "setPermissionRequestHandler", "will-attach-webview", "Content-Security-Policy"):
        assert flag in main, flag


def test_android_release_build_is_https_only():
    manifest = (ROOT / "mobile-android/app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
    gradle = (ROOT / "mobile-android/app/build.gradle.kts").read_text(encoding="utf-8")
    assert 'android:usesCleartextTraffic="false"' in manifest and "networkSecurityConfig" not in manifest
    assert 'android:allowBackup="false"' in manifest
    release = gradle.split("release {", 1)[1].split("compileOptions", 1)[0]
    assert "$cloudUrl" in release and "http://" not in release
    assert 'require(cloudUrl.startsWith("https://")' in gradle


def test_every_regex_in_the_backend_is_safe_against_redos():
    """Всички регулярни изрази са изброени тук; нов израз трябва да бъде добавен и проверен."""
    from app import ai, idempotency
    from app.schemas import RegisterIn

    found = []
    for path in BACKEND.glob("app/**/*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                regex_call = isinstance(node.func, ast.Attribute) and getattr(node.func.value, "id", "") == "re"
                values = ([node.args[0]] if regex_call and node.args else []) + [
                    k.value for k in node.keywords if k.arg in ("pattern", "allow_origin_regex", "regex")]
                found += [v.value if isinstance(v, ast.Constant) else ast.unparse(v) for v in values]
    assert sorted(found) == sorted([
        r"\{(tools|city|guidance)\}", r"[A-Za-zА-Яа-я]", r"\d", "p", "settings.cors_regex", r"^[A-Za-z0-9_-]{1,40}$",
        "idempotency.KEY_PATTERN", "idempotency.KEY_PATTERN",
    ])
    hostile = ["{" * 100_000, "a" * 100_000 + "!", "{tools" * 20_000, "file://" * 20_000, "-_" * 50_000]
    patterns = [ai._PLACEHOLDER, re.compile(idempotency.KEY_PATTERN), re.compile(r"[A-Za-zА-Яа-я]"), re.compile(r"\d"),
                re.compile(r"^(file://|null)$"), re.compile(r"^[A-Za-z0-9_-]{1,40}$")]
    start = time.perf_counter()
    for pattern in patterns:
        for text in hostile:
            pattern.search(text)
    for text in hostile:  # извличането на JSON от AI отговора (беше regex, вече е find/rfind)
        with pytest.raises(ai.AIFailure):
            ai._extract_json(text)
    assert time.perf_counter() - start < 1.0
    assert RegisterIn.model_fields  # валидаторът с горните изрази съществува


def test_typescript_and_kotlin_regexes_are_absent():
    """Клиентите не ползват регулярни изрази — няма какво да 'закачи' (ReDoS)."""
    for path in TS_FILES:
        code = strip_comments(path.read_text(encoding="utf-8-sig"))
        assert "RegExp" not in code and not re.search(r"\.(match|replace|split|test|search)\(\s*/", code), path.name
    for path in KT_FILES:
        code = strip_comments(path.read_text(encoding="utf-8-sig"))
        assert "Regex" not in code and ".toRegex" not in code, path.name
