"""Extensions manuelles des ressources générées ; aucune route HTTP ici."""
from __future__ import annotations

from typing import Any, Mapping, Optional

from ._generated_resources import (
    BASE_RESOURCES,
    BETA,
    ApiKeys,
    Artifacts,
    Batch,
    Builds,
    Contacts,
    Costs,
    DomainActions,
    Domains,
    Emails,
    Estimates,
    Jobs,
    Limits,
    Metering,
    Preparations,
    Segments,
    Templates,
    Tools,
    Topics,
    Suppressions,
    ReceivedEmails,
    ReceivingDomains,
    Ai,
    Buckets,
    Uploads,
    Objects,
    Storage,
    Deployments,
    Deploy,
    Production,
    Search,
    _GeneratedWebhooks,
)
from .webhooks import verify_webhook


class Webhooks(_GeneratedWebhooks):
    """Réception locale : vérifie une signature, sans appel HTTP."""

    @staticmethod
    def verify(payload: Any, headers: Optional[Mapping[str, Any]] = None,
               **kwargs: Any) -> dict:
        return verify_webhook(payload, headers, **kwargs)


RESOURCES = {**BASE_RESOURCES, "webhooks": Webhooks}
