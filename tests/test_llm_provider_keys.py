import os
import unittest
from unittest import mock

from astrix.agent.llm_provider import GenericOpenAIProvider, OpenAIProvider

ENV = {
    "OPENAI_API_KEY": "sk-openai-secret",
    "DEEPSEEK_API_KEY": "sk-deepseek-secret",
    "ASTRIX_LLM_API_KEY": "",
    "OPENAI_BASE_URL": "",
}


def _sent_headers(provider):
    """Runs generate() with a fake HTTP layer and returns the headers that would be sent."""
    response = mock.Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"choices": [{"message": {"content": "{}"}}]}
    with mock.patch("astrix.agent.llm_provider.requests.post", return_value=response) as post:
        provider.generate("system", "prompt")
    return post.call_args.kwargs["headers"]


class TestEndpointKeyIsolation(unittest.TestCase):

    def test_openai_key_goes_to_openai(self):
        with mock.patch.dict(os.environ, ENV):
            headers = _sent_headers(OpenAIProvider(model_name="gpt-4o"))
        self.assertEqual(headers["Authorization"], "Bearer sk-openai-secret")

    def test_deepseek_host_uses_deepseek_key(self):
        with mock.patch.dict(os.environ, ENV):
            p = GenericOpenAIProvider(model_name="m", base_url="https://api.deepseek.com/v1")
            self.assertEqual(_sent_headers(p)["Authorization"], "Bearer sk-deepseek-secret")

    def test_custom_host_never_receives_provider_keys(self):
        with mock.patch.dict(os.environ, ENV):
            p = GenericOpenAIProvider(model_name="m", base_url="https://llm.example.com/v1")
            with self.assertRaises(ValueError) as ctx:
                p.generate("s", "p")
        self.assertIn("ASTRIX_LLM_API_KEY", str(ctx.exception))

    def test_custom_host_uses_dedicated_key(self):
        env = dict(ENV, ASTRIX_LLM_API_KEY="custom-secret")
        with mock.patch.dict(os.environ, env):
            p = GenericOpenAIProvider(model_name="m", base_url="https://llm.example.com/v1")
            self.assertEqual(_sent_headers(p)["Authorization"], "Bearer custom-secret")

    def test_local_server_without_key_sends_no_authorization(self):
        with mock.patch.dict(os.environ, ENV):
            p = GenericOpenAIProvider(model_name="m", base_url="http://localhost:8000/v1")
            self.assertNotIn("Authorization", _sent_headers(p))

    def test_plain_http_remote_endpoint_is_rejected(self):
        with mock.patch.dict(os.environ, ENV):
            with self.assertRaises(ValueError):
                GenericOpenAIProvider(model_name="m", base_url="http://llm.example.com/v1")

    def test_openai_base_url_env_does_not_redirect_openai_key(self):
        env = dict(ENV, OPENAI_BASE_URL="https://proxy.example.com/v1")
        with mock.patch.dict(os.environ, env):
            p = GenericOpenAIProvider(model_name="m")
            self.assertEqual(p.api_key, "")


if __name__ == "__main__":
    unittest.main()
