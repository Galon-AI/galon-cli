"""Galon Cloud SDK for Python (standard library only): Mail, AI, Geo, Search, Storage, Backend, Compute, Deploy,
Domains and Functions.

    from galon import Galon
    galon = Galon()  # reads GALON_API_KEY
    galon.emails.send({"from": "you@your-domain.com", "to": "ana@example.com",
                       "subject": "Hi", "html": "<p>Hi</p>"})
"""
from __future__ import annotations

from typing import Any, Optional

from ._errors import (GalonAuthenticationError, GalonConflictError, GalonConnectionError, GalonError,
                      GalonNotFoundError, GalonPermissionError, GalonRateLimitError, GalonServerError,
                      GalonValidationError, GalonWebhookVerificationError)
from ._http import DEFAULT_BASE_URL, VERSION, HttpClient, backoff, parse_retry_after
from ._generated_models import *  # noqa: F403 — surface publique générée depuis l'OpenAPI
from ._generated_models import __all__ as _MODEL_NAMES
from ._serialize import serialize_email
from .resources import (BETA, RESOURCES, ApiKeys, Artifacts, Batch, Builds, Contacts, Costs,
                        DomainActions, Domains, Emails, Estimates, Jobs, Limits, Metering,
                        Preparations, Segments, Templates, Tools, Topics, Webhooks,
                        Suppressions, ReceivedEmails, ReceivingDomains, Ai, Buckets, Uploads, Objects,
                        Storage, Deployments, Deploy, Production, Search)
from ._generated_services import SERVICE_RESOURCES  # lot geo-c : namespaces par service, générés
from ._generated_services import Backend, Compute, DomainNames, Functions, Geo, Previews, SearchIndexes, StorageExtra
from .webhooks import (EVENT_ID_HEADER, SIGNATURE_HEADER, compute_signature, parse_signature_header,
                       verify_webhook)

__version__ = VERSION


class Galon:
    """Client. Keyword options: base_url, project_id, max_retries, timeout, transport, sleep, idempotency_key."""

    emails: Emails
    batch: Batch
    jobs: Jobs
    domain_actions: DomainActions
    tools: Tools
    costs: Costs
    metering: Metering
    limits: Limits
    estimates: Estimates
    preparations: Preparations
    builds: Builds
    artifacts: Artifacts
    domains: Domains
    api_keys: ApiKeys
    webhooks: Webhooks
    contacts: Contacts
    segments: Segments
    topics: Topics
    templates: Templates
    suppressions: Suppressions
    received_emails: ReceivedEmails
    receiving_domains: ReceivingDomains
    ai: Ai
    buckets: Buckets
    uploads: Uploads
    objects: Objects
    storage: Storage
    deployments: Deployments
    deploy: Deploy
    production: Production
    search: Search
    search_indexes: SearchIndexes
    storage_extra: StorageExtra
    previews: Previews
    geo: Geo
    compute: Compute
    backend: Backend
    functions: Functions
    domain_names: DomainNames

    def __init__(self, api_key: Optional[str] = None, **options: Any) -> None:
        self.http = HttpClient(api_key, **options)
        for name, cls in {**RESOURCES, **SERVICE_RESOURCES}.items():
            setattr(self, name, cls(self.http))

    def __repr__(self) -> str:
        return "Galon(%r)" % self.http


__all__ = [
    "Galon", "HttpClient", "VERSION", "DEFAULT_BASE_URL", "BETA", "serialize_email", "verify_webhook",
    "compute_signature", "parse_signature_header", "SIGNATURE_HEADER", "EVENT_ID_HEADER", "backoff",
    "parse_retry_after", "GalonError", "GalonValidationError", "GalonAuthenticationError",
    "GalonPermissionError", "GalonNotFoundError", "GalonConflictError", "GalonRateLimitError",
    "GalonServerError", "GalonConnectionError", "GalonWebhookVerificationError",
] + _MODEL_NAMES
