"""Clientes falsos (sin red) que imitan la forma de las respuestas de cada SDK."""
from types import SimpleNamespace as NS


class Scripted:
    """Devuelve textos en orden; registra los kwargs de cada llamada."""

    def __init__(self, texts):
        self.texts = list(texts)
        self.calls = []

    def next(self, kwargs):
        self.calls.append(kwargs)
        t = self.texts.pop(0)
        if isinstance(t, Exception):
            raise t
        return t


# ---------------- Anthropic
class _Stream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.msg


class FakeAnthropic:
    def __init__(self, texts, stop_reason="end_turn"):
        self.script = Scripted(texts)
        self.stop_reason = stop_reason
        self.messages = self

    def stream(self, **kw):
        text = self.script.next(kw)
        usage = NS(input_tokens=1000, output_tokens=500, cache_read_input_tokens=200, cache_creation_input_tokens=300)
        return _Stream(NS(content=[NS(type="text", text=text)], stop_reason=self.stop_reason, usage=usage))


# ---------------- OpenAI
class FakeOpenAI:
    def __init__(self, texts):
        self.script = Scripted(texts)
        self.uploaded = []
        self.deleted = []
        self.files = NS(create=self._create, delete=self._delete)
        self.responses = NS(create=self._resp)

    def _create(self, file, purpose):
        self.uploaded.append(purpose)
        return NS(id="file-abc123")

    def _delete(self, fid):
        self.deleted.append(fid)

    def _resp(self, **kw):
        text = self.script.next(kw)
        usage = NS(input_tokens=3000, output_tokens=900, input_tokens_details=NS(cached_tokens=1000),
                   output_tokens_details=NS(reasoning_tokens=400))
        return NS(output_text=text, status="completed", usage=usage)


# ---------------- Gemini
class FakeGemini:
    def __init__(self, texts, states=("PROCESSING", "ACTIVE")):
        self.script = Scripted(texts)
        self.states = list(states)
        self.deleted = []
        self.files = NS(upload=self._upload, get=self._get, delete=self._delete)
        self.models = NS(generate_content=self._gen)

    def _file(self):
        st = self.states.pop(0) if self.states else "ACTIVE"
        return NS(name="files/abc", uri="https://example.invalid/files/abc", mime_type="video/mp4", state=NS(name=st))

    def _upload(self, file):
        return self._file()

    def _get(self, name):
        return self._file()

    def _delete(self, name):
        self.deleted.append(name)

    def _gen(self, **kw):
        text = self.script.next(kw)
        um = NS(prompt_token_count=5000, cached_content_token_count=0, candidates_token_count=800, thoughts_token_count=200)
        return NS(text=text, usage_metadata=um)
