"""Test offline di ai_provider: nessuna chiamata di rete reale."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import ai_provider
from ai_provider import client as client_module
from ai_provider import config as config_module


class FakeResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self) -> dict:
        return self._payload


class BaseTest(unittest.TestCase):
    def setUp(self) -> None:
        config_module.reset()
        self._saved_env = {
            key: os.environ.pop(key)
            for key in list(os.environ)
            if key.startswith("DEEPSEEK_")
        }
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "dati.csv").write_text(
            "mese,prodotto\n2026-01,Widget A\n", encoding="utf-8"
        )
        (self.root / "dati.json").write_text('{"a": 1}', encoding="utf-8")

    def tearDown(self) -> None:
        config_module.reset()
        os.environ.update(self._saved_env)


class RenderTests(BaseTest):
    def test_sostituisce_path_stringa(self) -> None:
        testo = ai_provider.render(
            "INPUT:\n{{ base_di_dati }}",
            base_di_dati=str(self.root / "dati.csv"),
        )
        self.assertIn("Widget A", testo)

    def test_legge_file_json(self) -> None:
        testo = ai_provider.render("{{ dati }}", dati=self.root / "dati.json")
        self.assertEqual(json.loads(testo), {"a": 1})

    def test_serializza_dict(self) -> None:
        testo = ai_provider.render("{{ dati }}", dati={"x": [1, 2]})
        self.assertEqual(json.loads(testo), {"x": [1, 2]})

    def test_template_da_file(self) -> None:
        template = self.root / "prompt.md"
        template.write_text("Ciao {{ nome }}", encoding="utf-8")
        self.assertEqual(ai_provider.render(template, nome="Mario"), "Ciao Mario")

    def test_placeholder_con_spazi(self) -> None:
        self.assertEqual(
            ai_provider.render("{{nome}} {{ nome }}", nome="X"),
            "X X",
        )

    def test_placeholder_mancante(self) -> None:
        with self.assertRaises(ai_provider.AIProviderError) as ctx:
            ai_provider.render("{{ a }} e {{ b }}")
        self.assertIn("a, b", str(ctx.exception))


class ReadPromptTests(BaseTest):
    def setUp(self) -> None:
        super().setUp()
        self.prompt_dir = self.root / "prompt" / "sys"
        self.prompt_dir.mkdir(parents=True)
        self.prompt_file = self.prompt_dir / "scrittore_sys.md"
        self.prompt_file.write_text(
            "Sei uno scrittore {{ stile }}.", encoding="utf-8"
        )

    def test_da_path(self) -> None:
        self.assertEqual(
            ai_provider.read_prompt(self.prompt_file, stile="ironico"),
            "Sei uno scrittore ironico.",
        )

    def test_da_stringa(self) -> None:
        self.assertEqual(
            ai_provider.read_prompt(str(self.prompt_file), stile="serio"),
            "Sei uno scrittore serio.",
        )

    def test_file_senza_estensione(self) -> None:
        path = self.prompt_dir / "scrittore"
        path.write_text("Ciao {{ nome }}", encoding="utf-8")
        self.assertEqual(
            ai_provider.read_prompt(str(path), nome="Mario"),
            "Ciao Mario",
        )

    def test_testo_inline(self) -> None:
        self.assertEqual(
            ai_provider.read_prompt("Ciao {{ nome }}", nome="Mario"),
            "Ciao Mario",
        )

    def test_testo_con_slash_non_e_path(self) -> None:
        testo = "Spiega HTTP/2 e la data 06/12/2026."
        self.assertEqual(ai_provider.read_prompt(testo), testo)

    def test_file_mancante(self) -> None:
        with self.assertRaises(FileNotFoundError) as ctx:
            ai_provider.read_prompt(str(self.prompt_dir / "manca.md"))
        self.assertIn("manca.md", str(ctx.exception))

    def test_preserva_markdown(self) -> None:
        path = self.root / "prompt" / "usr" / "riassumi.md"
        path.parent.mkdir(parents=True)
        contenuto = "# Titolo\n\n- uno\n- due\n"
        path.write_text(contenuto, encoding="utf-8")
        self.assertEqual(ai_provider.read_prompt(path), contenuto)


class EnvTests(BaseTest):
    def test_parser_env(self) -> None:
        env = self.root / "custom.env"
        env.write_text(
            "# commento\n"
            'DEEPSEEK_API_KEY="sk-test"\n'
            "export DEEPSEEK_MODEL=deepseek-reasoner\n"
            "DEEPSEEK_BASE_URL=https://example.test/ # inline\n",
            encoding="utf-8",
        )

        cfg = ai_provider.init(env_file=env)

        self.assertEqual(cfg.api_key, "sk-test")
        self.assertEqual(cfg.model, "deepseek-reasoner")
        self.assertEqual(cfg.base_url, "https://example.test")
        self.assertNotIn("sk-test", repr(cfg))

    def test_env_personalizzato_mancante(self) -> None:
        with self.assertRaises(FileNotFoundError):
            ai_provider.init(env_file=self.root / "manca.env")

    def test_chiave_mancante(self) -> None:
        with self.assertRaises(ai_provider.MissingAPIKeyError):
            ai_provider.init(env_file=None)

    def test_api_key_esplicita(self) -> None:
        cfg = ai_provider.init(api_key="sk-x", env_file=None)
        self.assertEqual(cfg.model, "deepseek-chat")
        self.assertEqual(cfg.base_url, "https://api.deepseek.com")


class ClientTests(BaseTest):
    def setUp(self) -> None:
        super().setUp()
        ai_provider.init(api_key="sk-test", env_file=None)

    def test_get_response_con_files(self) -> None:
        chiamate = []

        def fake_post(url, headers, json=None, timeout=None):
            chiamate.append((url, headers, json, timeout))
            return FakeResponse(
                200,
                {
                    "choices": [{"message": {"content": "  ok  "}}],
                    "usage": {"total_tokens": 15},
                },
            )

        with mock.patch.object(
            client_module.requests, "post", side_effect=fake_post
        ):
            testo = ai_provider.get_response(
                "sys",
                "Dati:\n{{ dati }}",
                files={"dati": self.root / "dati.csv"},
                temperature=0.1,
                max_tokens=32,
            )

        self.assertEqual(testo, "ok")
        self.assertEqual(ai_provider.last_usage["total_tokens"], 15)

        url, headers, payload, timeout = chiamate[0]
        self.assertTrue(url.endswith("/chat/completions"))
        self.assertEqual(headers["Authorization"], "Bearer sk-test")
        self.assertEqual(payload["messages"][0]["role"], "system")
        self.assertIn("Widget A", payload["messages"][1]["content"])
        self.assertEqual(payload["temperature"], 0.1)
        self.assertEqual(payload["max_tokens"], 32)
        self.assertEqual(timeout, 120.0)

    def test_system_e_user_da_path(self) -> None:
        prompt_dir = self.root / "prompt"
        prompt_dir.mkdir()
        system_path = prompt_dir / "sys.md"
        user_path = prompt_dir / "usr.md"
        system_path.write_text("Sei un {{ ruolo }}.", encoding="utf-8")
        user_path.write_text("Riassumi {{ articolo }}.", encoding="utf-8")
        articolo = self.root / "articolo.md"
        articolo.write_text("Testo dell'articolo", encoding="utf-8")

        risposta = FakeResponse(
            200,
            {"choices": [{"message": {"content": "ok"}}], "usage": {}},
        )
        with mock.patch.object(
            client_module.requests, "post", return_value=risposta
        ) as fake_post:
            ai_provider.get_response(
                system_path,
                user_path,
                files={"ruolo": "editor", "articolo": articolo},
            )

        messages = fake_post.call_args.kwargs["json"]["messages"]
        self.assertEqual(messages[0]["content"], "Sei un editor.")
        self.assertIn("Testo dell'articolo", messages[1]["content"])

    def test_files_applica_anche_al_system(self) -> None:
        risposta = FakeResponse(
            200,
            {"choices": [{"message": {"content": "ok"}}], "usage": {}},
        )
        with mock.patch.object(
            client_module.requests, "post", return_value=risposta
        ) as fake_post:
            ai_provider.get_response(
                "Sei un {{ ruolo }}",
                "ciao",
                files={"ruolo": "editor"},
            )

        messages = fake_post.call_args.kwargs["json"]["messages"]
        self.assertEqual(messages[0]["content"], "Sei un editor")

    def test_stringa_path_resta_testo(self) -> None:
        path = self.root / "prompt" / "usr.md"
        path.parent.mkdir(parents=True)
        path.write_text("CONTENUTO FILE", encoding="utf-8")

        risposta = FakeResponse(
            200,
            {"choices": [{"message": {"content": "ok"}}], "usage": {}},
        )
        with mock.patch.object(
            client_module.requests, "post", return_value=risposta
        ) as fake_post:
            ai_provider.get_response("sys", str(path))

        messages = fake_post.call_args.kwargs["json"]["messages"]
        self.assertEqual(messages[1]["content"], str(path))
        self.assertNotIn("CONTENUTO FILE", messages[1]["content"])

    def test_path_mancante(self) -> None:
        with self.assertRaises(FileNotFoundError):
            ai_provider.get_response(
                system=self.root / "manca.md",
                user="ciao",
            )

    def test_tipo_prompt_non_valido(self) -> None:
        with self.assertRaises(ai_provider.AIProviderError):
            ai_provider.get_response(123, "ciao")  # type: ignore[arg-type]

    def test_json_mode(self) -> None:
        risposta = FakeResponse(
            200,
            {
                "choices": [{"message": {"content": '{"ok": true}'}}],
                "usage": {},
            },
        )
        with mock.patch.object(
            client_module.requests, "post", return_value=risposta
        ):
            self.assertEqual(
                ai_provider.get_response("s", "rispondi in json", json=True),
                {"ok": True},
            )

    def test_errore_http(self) -> None:
        risposta = FakeResponse(401, {"error": {"message": "Invalid API key"}})
        with mock.patch.object(
            client_module.requests, "post", return_value=risposta
        ):
            with self.assertRaises(ai_provider.APIResponseError) as ctx:
                ai_provider.get_response("s", "u")

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("Invalid API key", str(ctx.exception))

    def test_timeout(self) -> None:
        with mock.patch.object(
            client_module.requests,
            "post",
            side_effect=client_module.requests.Timeout(),
        ):
            with self.assertRaises(ai_provider.AIProviderError):
                ai_provider.get_response("s", "u")


class DisplayTests(unittest.TestCase):
    def test_fallback_senza_ipython(self) -> None:
        with mock.patch.dict(
            sys.modules, {"IPython": None, "IPython.display": None}
        ):
            with mock.patch("builtins.print") as fake_print:
                ai_provider.show_markdown("# Titolo")

        fake_print.assert_called_once_with("# Titolo")


if __name__ == "__main__":
    unittest.main()
