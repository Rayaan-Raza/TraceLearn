"""Application settings (pydantic-settings).

Every security-relevant knob lives here so it can be set from the environment
or a .env file. See .env.example for documented defaults.
"""
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET_PLACEHOLDER = "dev-secret-change-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # `model_diagnosis` and friends are ours; pydantic reserves `model_`.
        protected_namespaces=(),
    )

    # --- environment -------------------------------------------------------
    # "development" relaxes a few checks (docs on, insecure cookies allowed,
    # sandbox optional). "production" enforces all of them at startup.
    app_env: Literal["development", "production", "test"] = "development"

    # --- core --------------------------------------------------------------
    database_url: str = "sqlite:///./tracelearn.db"
    evidence_weights_path: Path = Path("./config/evidence_weights.yaml")

    # --- auth --------------------------------------------------------------
    # Read from TRACELEARN_SECRET for backwards compatibility with earlier
    # versions of this repo, or SECRET_KEY.
    secret_key: str = DEV_SECRET_PLACEHOLDER
    tracelearn_secret: str | None = None
    jwt_expire_minutes: int = 8 * 60
    jwt_issuer: str = "tracelearn"
    jwt_audience: str = "tracelearn-api"
    # Teachers can only self-register when this invite code is set and given.
    # Leave empty to disable teacher self-registration entirely (use
    # scripts/create_teacher.py instead).
    teacher_signup_code: str = ""

    # --- cookies (browser sessions) ---------------------------------------
    cookie_secure: bool | None = None  # None -> True in production
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str | None = None

    # --- http --------------------------------------------------------------
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    enable_docs: bool | None = None  # None -> on in development only
    max_request_bytes: int = 256 * 1024
    # When true, the backend also serves the built frontend (frontend/dist)
    # from the same origin. This is the simplest secure deployment.
    serve_frontend: bool = False
    frontend_dist: Path = Path("./frontend/dist")

    # --- rate limits (per process, in-memory) -----------------------------
    rate_limit_enabled: bool = True
    login_attempts_per_minute: int = 10
    register_attempts_per_hour: int = 20
    join_attempts_per_minute: int = 10
    executions_per_minute: int = 12

    # --- demo / research endpoints ----------------------------------------
    # /api/demo/* mutate synthetic research data. Off unless explicitly on.
    enable_demo_endpoints: bool = False

    # --- code execution ----------------------------------------------------
    execution_mode: str = "sandboxed"
    execution_timeout_seconds: int = 5
    compile_timeout_seconds: int = 30
    # "auto": use bubblewrap if installed, otherwise fall back to resource
    # limits only (and log a warning). "bwrap": require bubblewrap.
    # "none": resource limits only (development on Windows/macOS).
    sandbox_mode: Literal["auto", "bwrap", "none"] = "auto"
    # When true, refuse to execute code without an OS-level sandbox.
    # Defaults to True in production.
    require_sandbox: bool | None = None
    max_source_bytes: int = 64 * 1024
    max_output_bytes: int = 64 * 1024
    max_memory_mb: int = 256
    max_concurrent_executions: int = 4

    # --- trained misconception classifier ----------------------------------
    # Defaults (2026-11-09): the `execution` model decides (model_first), measured on a background
    # worker. On real code from 20 unseen problems it named a misconception with 0.81 precision and
    # scored 0.785 accuracy (docs/MODEL_LOG.md); the rules-only path never named one from the model.
    # Set MODEL_DIAGNOSIS=off (or MODEL_FUSION=points) to go back to the rule engine.
    # off: the model is never loaded. shadow: it runs and its output is
    # stored, but nothing the student or teacher sees changes. on: its output
    # joins the rule evidence in the diagnosis.
    model_diagnosis: Literal["off", "shadow", "on"] = "on"
    model_variant: Literal["full", "common", "best", "execution"] = "execution"
    model_dir: Path = Path("./data/misconception_dataset/models")
    # How the rule stages (class rules, repair-first, narrow repairs) combine with the classifier
    # (`xgb_classifier.runtime_decision`). override: a rule that fires replaces the classifier's
    # answer. fallback: the classifier's named answer stands; the rules run only when it abstains
    # or says OTHER_ERROR. In both, the class rules of the rule-only classes (which the classifier
    # cannot name) decide first. `fallback` is the owner's rule (docs/MODEL_LOG.md 2026-12-04/05).
    model_rule_mode: Literal["override", "fallback"] = "fallback"
    # Largest evidence weight a confident prediction can add. A design
    # parameter, not a learned value: static_strong is 0.30 and
    # diagnostic_match is 0.35, so the model sits just above both.
    model_evidence_weight: float = 0.40
    # Test and repair evidence for the `execution` model, measured in the sandbox for a failing
    # C++ submission (seconds, up to a few minutes). The container needs a memory limit, because
    # sanitizer builds cannot run under an address-space cap.
    # shadow: a background thread stores what `execution` would say, as weightless evidence.
    # on: measured before the diagnosis, so the prediction joins the evidence the diagnosis and
    #     the learner state are built from (needs model_diagnosis=on and model_variant=execution).
    model_run_records: Literal["off", "shadow", "on"] = "on"
    # How a model prediction combines with the rule evidence (`diagnosis/confidence.py`).
    # points: the model is one weighted vote among the rules (the frozen evidence weights decide).
    # model_first: a confident named prediction decides; "none of my classes" leaves only the
    #     misconceptions the model has no class for to the rules; an abstention falls back to points.
    model_fusion: Literal["points", "model_first"] = "model_first"
    # M02 (index vs value) is rule-only. off: a failing M02 diagnostic test supports M02 on its own.
    # output: it supports M02 only when the first failing test printed an index where the value was
    # expected, or the reverse (`execution.index_value_swap`). The swap alone names nothing
    # (docs/BANK_BENCHMARK_V2.md: other bugs fail the same diagnostic tests; the swap alone was
    # right on 12 of 35 programs).
    m02_check: Literal["off", "output"] = "output"
    # History and sequence evidence may only strengthen a misconception this attempt's own
    # (observed) evidence supports; it can no longer name one on its own.
    history_needs_observed_support: bool = True
    # on: a failing C++ submission returns its test result at once and the run record, the
    # model and the diagnosis follow on a background worker (needs model_run_records=on).
    model_async: bool = True

    # ---------------------------------------------------------------------
    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def jwt_secret(self) -> str:
        if self.secret_key and self.secret_key != DEV_SECRET_PLACEHOLDER:
            return self.secret_key
        return self.tracelearn_secret or self.secret_key

    @property
    def effective_cookie_secure(self) -> bool:
        return self.is_production if self.cookie_secure is None else self.cookie_secure

    @property
    def docs_enabled(self) -> bool:
        return (not self.is_production) if self.enable_docs is None else self.enable_docs

    @property
    def sandbox_required(self) -> bool:
        return self.is_production if self.require_sandbox is None else self.require_sandbox

    def validate_for_startup(self) -> list[str]:
        """Return a list of fatal misconfigurations (empty means OK)."""
        problems: list[str] = []
        if self.is_production:
            secret = self.jwt_secret
            if not secret or secret == DEV_SECRET_PLACEHOLDER or len(secret) < 32:
                problems.append("SECRET_KEY must be set to a random value of at least 32 characters in production.")
            if "*" in self.cors_origins:
                problems.append("CORS_ORIGINS must not contain '*' (credentials are used).")
            if self.cookie_samesite == "none" and not self.effective_cookie_secure:
                problems.append("COOKIE_SAMESITE=none requires COOKIE_SECURE=true.")
            if self.enable_demo_endpoints:
                problems.append("ENABLE_DEMO_ENDPOINTS must be false in production.")
            if self.teacher_signup_code and len(self.teacher_signup_code) < 12:
                problems.append("TEACHER_SIGNUP_CODE must be at least 12 characters if set.")
        return problems


settings = Settings()
