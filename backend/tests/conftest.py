import os
import tempfile

# Configure before the app (and its Settings singleton) is imported.
_tmp = tempfile.mkdtemp(prefix="nexora-test-")
os.environ.setdefault("NEXORA_WORKSPACE", os.path.join(_tmp, "workspace"))
os.environ["NEXORA_STATE_FILE"] = ""
os.environ["NEXORA_DEMO_DELAY"] = "0"
os.environ.pop("NEXORA_LLM_BASE_URL", None)
for _k in ("AWS_BEARER_TOKEN_BEDROCK", "NEXORA_BEDROCK_API_KEY", "NEXORA_LLM_PROVIDER"):
    os.environ.pop(_k, None)
os.environ["NEXORA_SCHEDULER"] = "off"
os.environ.setdefault("NEXORA_HTTP_TIMEOUT", "3")  # web tools fail fast in offline CI

import httpx  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402

from app.main import app  # noqa: E402
from app.store import store  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_store():
    store.load()
    store.preferences.pop("llm", None)
    yield


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
