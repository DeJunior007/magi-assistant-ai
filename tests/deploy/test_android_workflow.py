"""CA-M37: teste estático do workflow do APK (A0.3; spec §11 do condessa-celular). Só lê o YAML."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
WORKFLOW = RAIZ / ".github" / "workflows" / "android.yml"

IP = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w.])")
SEGREDO_LITERAL = re.compile(
    r"ayn_[A-Za-z0-9]|sk-[A-Za-z0-9]|ghp_|github_pat_|BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{8}"
    r"|ssh-(?:ed25519|rsa) AAAA|storePassword\s*=|MII[A-Za-z0-9+/]{20}"
)
# spec §7 / verbo `app` do ci-deploy.sh.
CHAVES_VERSAO = "versionCode versionName sha256 bytes minimo notas publicado cert_sha256".split()
SECRETS_PERMITIDOS = {
    "ANDROID_KEYSTORE_B64",
    "ANDROID_KEYSTORE_SENHA",
    "ANDROID_KEY_ALIAS",
    "ANDROID_KEY_SENHA",
    "AYANAMI_HOST",
    "AYANAMI_USER",
    "AYANAMI_SSH_KEY",
    "AYANAMI_KNOWN_HOSTS",
}


@pytest.fixture(scope="module")
def texto() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def wf(texto: str) -> dict:
    return yaml.safe_load(texto)


def _gatilhos(wf: dict) -> dict:
    # PyYAML (YAML 1.1) lê a chave `on` como True.
    return wf.get("on", wf.get(True))


def _runs(job: dict) -> str:
    return "\n".join(p.get("run", "") for p in job["steps"])


def test_gatilhos_pr_main_e_tag(wf: dict) -> None:
    on = _gatilhos(wf)
    assert on["push"]["tags"] == ["android-v*"]
    assert on["push"]["branches"] == ["main"]
    assert "android/**" in on["push"]["paths"]
    assert "android/**" in on["pull_request"]["paths"]


def test_testar_roda_testes_e_lint_sem_assinar(wf: dict) -> None:
    job = wf["jobs"]["testar"]
    assert job["timeout-minutes"] <= 30
    runs = _runs(job)
    for tarefa in (":retrato:test", ":voz:test", ":rede:test", ":app:testDebugUnitTest", "lintDebug"):
        assert tarefa in runs
    assert "assembleRelease" not in runs
    assert "secrets." not in yaml.safe_dump(job)


def test_publicar_so_em_tag_e_depois_de_testar(wf: dict) -> None:
    job = wf["jobs"]["publicar"]
    needs = job["needs"]
    assert needs == "testar" or needs == ["testar"]
    cond = job["if"]
    assert "startsWith(github.ref, 'refs/tags/android-v')" in cond
    assert "github.event_name == 'push'" in cond
    assert job["environment"] == "android-release"
    assert job["concurrency"]["group"] == "android-publicar"
    assert job["concurrency"]["cancel-in-progress"] is False


def test_publicar_assina_confere_e_envia_pelo_verbo_app(wf: dict) -> None:
    runs = _runs(wf["jobs"]["publicar"])
    assert ":app:assembleRelease" in runs and '-Pvc="$VC"' in runs
    assert "verify --print-certs" in runs
    assert "25 * 1024 * 1024" in runs
    for chave in CHAVES_VERSAO:
        assert f'"{chave}"' in runs
    assert re.search(r'"app \$VC \$sha \$b64"', runs)
    assert "tr '+/' '-_'" in runs


def test_nenhum_upload_artifact(texto: str, wf: dict) -> None:
    assert "upload-artifact" not in texto
    for job in wf["jobs"].values():
        for passo in job["steps"]:
            assert "upload-artifact" not in passo.get("uses", "")


def test_keystore_e_chave_apagados_em_if_always(wf: dict) -> None:
    passos = wf["jobs"]["publicar"]["steps"]
    ultimo = passos[-1]
    assert ultimo.get("if") == "always()"
    assert "k.jks" in ultimo["run"] and "chave" in ultimo["run"]
    assert ultimo["run"].lstrip().startswith("rm -f")


def test_actions_fixadas_por_sha(wf: dict) -> None:
    usos = [p["uses"] for job in wf["jobs"].values() for p in job["steps"] if "uses" in p]
    assert usos
    for uso in usos:
        assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", uso), uso


def test_so_secrets_conhecidos(texto: str) -> None:
    usados = set(re.findall(r"secrets\.([A-Z0-9_]+)", texto))
    assert usados <= SECRETS_PERMITIDOS, usados - SECRETS_PERMITIDOS
    assert {"ANDROID_KEYSTORE_B64", "AYANAMI_SSH_KEY"} <= usados


def test_nenhum_literal_de_host_ip_ou_chave(texto: str) -> None:
    assert ".ts.net" not in texto
    assert not IP.search(texto), IP.search(texto)
    assert not SEGREDO_LITERAL.search(texto)
    assert "dekasis" not in texto.lower()
