# GÉNÉRÉ par sdks/generate.py depuis l'OpenAPI ; ne pas éditer.
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from ._generated_routes import BETA
from ._generated_models import AiChatRequest, AiChatResponse, AiEmbeddingsRequest, AiEmbeddingsResponse, AiModelsResponse, ApiKeyCreateResponse, ApiKeyListResponse, ApiKeyResponse, ArtifactListResponse, BucketsAccessResponse, BucketsSetAccessRequest, BucketsSetAccessResponse, BuildCreate, BuildCreateResponse, BuildResponse, Contact, ContactCreate, ContactDeleteResponse, ContactListResponse, ContactUpdate, CrawlCancelResponse, CrawlErrorsResponse, CrawlMapRequest, CrawlMapResponse, CrawlScrapeRequest, CrawlScrapeResponse, CrawlStartRequest, CrawlStartResponse, CrawlStatusResponse, DeployEnvResponse, DeployRuntimeLogsResponse, DeploymentsBuildLogsResponse, DeploymentsCreateRequest, DeploymentsCreateResponse, DeploymentsGetResponse, DeploymentsListResponse, DeploymentsResumeResponse, DomainAction, EmailBatchResponse, EmailJournalEntry, EmailJournalListResponse, EmailMetricsResponse, EmailResponse, EmailSendResponse, EmailUpdate, EmailUpdateResponse, JobCreate, JobResponse, JobSubmissionResponse, MailDomain, MailDomainCreate, MailDomainDeleteResponse, MailDomainListResponse, MailDomainUpdate, ObjectsLinkRequest, ObjectsLinkResponse, ObjectsRestoreResponse, ObjectsVersionsResponse, ProductionAddDomainRequest, ProductionAddDomainResponse, ProductionChoosePlanRequest, ProductionChoosePlanResponse, ProductionPlansResponse, ProductionPromoteRequest, ProductionPromoteResponse, ProductionRemoveDomainResponse, ProductionRollbackResponse, ProductionStatusResponse, ProductionVerifyDomainResponse, ProjectCosts, ProjectEstimate, ProjectEstimateRequest, ProjectLimits, ProjectMetering, ProjectPreparation, ProjectPreparationRequest, ReceivedEmailsAttachmentsResponse, ReceivedEmailsForwardRequest, ReceivedEmailsForwardResponse, ReceivedEmailsGetResponse, ReceivedEmailsListResponse, ReceivingDomainsCreateRequest, ReceivingDomainsCreateResponse, ReceivingDomainsCreateRuleRequest, ReceivingDomainsCreateRuleResponse, ReceivingDomainsGetResponse, ReceivingDomainsListResponse, ReceivingDomainsRemoveResponse, ReceivingDomainsRulesResponse, ReceivingDomainsUpdateRequest, ReceivingDomainsUpdateResponse, Segment, SegmentCreate, SegmentDeleteResponse, SegmentListResponse, StorageBucket, StorageBucketCreate, StorageBucketPage, StorageBucketReceipt, StorageChangeTierRequest, StorageChangeTierResponse, StorageObject, StorageObjectDeletion, StorageObjectPage, StorageTierResponse, StorageUploadCommit, StorageUploadCreate, StorageUploadReceipt, StorageUsage, StorageUsageHistoryResponse, SuppressionsCreateRequest, SuppressionsCreateResponse, SuppressionsListResponse, SuppressionsRemoveResponse, Template, TemplateCreate, TemplateDeleteResponse, TemplateListResponse, TemplatePublishResponse, TemplateUpdate, ToolCatalogResponse, Topic, TopicCreate, TopicDeleteResponse, TopicListResponse, TopicUpdate, WebhookCreate, WebhookCreateResponse, WebhookDeliveryListResponse, WebhookDeliveryResponse, WebhookListResponse, WebhookResponse, WebhookRotateSecretResponse, WebhookUpdate
from ._http import HttpClient
from ._serialize import serialize_email

Json = Dict[str, Any]

_BATCH_EMAIL_FIELDS = frozenset(("from", "from_email", "to", "to_email", "subject",
                                 "html", "text", "replyTo", "reply_to", "cc",
                                 "bcc", "scheduledAt", "scheduled_at", "tags"))

def _api_key_body(params: Mapping[str, Any]) -> Json:
    return {key: value for key, value in {
        "scopes": params.get("scopes"), "environment": params.get("environment"),
        "expires_at": params.get("expires_at"), "name": params.get("name"),
        "restricted_domain": params.get("restricted_domain")}.items() if value is not None}

def _serialize_batch_email(params: Mapping[str, Any]) -> Json:
    for field in params:
        if field not in _BATCH_EMAIL_FIELDS:
            raise ValueError("batch.send does not support field: %s" % field)
    return serialize_email(params)

class _Resource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def _call(self, method: str, path: str, **kwargs: Any) -> Any:
        return self._http.call(method, path, **kwargs)

class Emails(_Resource):
    def send(self, params: Mapping[str, Any], **opts: Any) -> EmailSendResponse:
        return self._call('POST', '/emails', body=serialize_email(params), **opts)

    def get(self, id: str, **opts: Any) -> EmailJournalEntry:
        return self._call('GET', '/emails/{id}', id=id, **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> EmailJournalListResponse:
        return self._call('GET', '/emails', query=params, **opts)

    def metrics(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> EmailMetricsResponse:
        return self._call('GET', '/emails/metrics', query=params, **opts)

    def update(self, id: str, params: EmailUpdate, **opts: Any) -> EmailUpdateResponse:
        return self._call('PATCH', '/emails/{id}', id=id, body=dict(params), **opts)

    def cancel(self, id: str, **opts: Any) -> EmailResponse:
        return self._call('POST', '/emails/{id}/cancel', id=id, **opts)

class Batch(_Resource):
    def send(self, emails: List[Mapping[str, Any]], **opts: Any) -> EmailBatchResponse:
        return self._call('POST', '/emails/batch', body={'emails': [_serialize_batch_email(item) for item in emails]}, **opts)

class Jobs(_Resource):
    def create(self, params: JobCreate, **opts: Any) -> JobSubmissionResponse:
        return self._call('POST', '/jobs', body=dict(params), **opts)

    def get(self, id: str, **opts: Any) -> JobResponse:
        return self._call('GET', '/jobs/{id}', id=id, **opts)

    def cancel(self, id: str, **opts: Any) -> JobResponse:
        return self._call('POST', '/jobs/{id}/cancel', id=id, **opts)

class DomainActions(_Resource):
    def create(self, params: DomainAction, **opts: Any) -> JobSubmissionResponse:
        return self._call('POST', '/domain-actions', body=dict(params), **opts)

class Tools(_Resource):
    def get(self, **opts: Any) -> ToolCatalogResponse:
        return self._call('GET', '/tools', **opts)

class Costs(_Resource):
    def get(self, **opts: Any) -> ProjectCosts:
        return self._call('GET', '/costs', **opts)

class Metering(_Resource):
    def get(self, **opts: Any) -> ProjectMetering:
        return self._call('GET', '/metering', **opts)

class Limits(_Resource):
    def get(self, **opts: Any) -> ProjectLimits:
        return self._call('GET', '/limits', **opts)

class Estimates(_Resource):
    def create(self, params: ProjectEstimateRequest, **opts: Any) -> ProjectEstimate:
        return self._call('POST', '/estimates', body=dict(params), **opts)

class Preparations(_Resource):
    def create(self, params: ProjectPreparationRequest, **opts: Any) -> ProjectPreparation:
        return self._call('POST', '/preparations', body=dict(params), **opts)

    def get(self, id: str, **opts: Any) -> ProjectPreparation:
        return self._call('GET', '/preparations/{id}', id=id, **opts)

class Builds(_Resource):
    def create(self, params: BuildCreate, **opts: Any) -> BuildCreateResponse:
        return self._call('POST', '/builds', body=dict(params), **opts)

    def get(self, id: str, **opts: Any) -> BuildResponse:
        return self._call('GET', '/builds/{id}', id=id, **opts)

    def cancel(self, id: str, **opts: Any) -> BuildResponse:
        return self._call('POST', '/builds/{id}/cancel', id=id, **opts)

class Artifacts(_Resource):
    def list(self, id: str, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> ArtifactListResponse:
        return self._call('GET', '/builds/{id}/artifacts', id=id, query=params, **opts)

class Domains(_Resource):
    def create(self, params: MailDomainCreate, **opts: Any) -> MailDomain:
        return self._call('POST', '/domains', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> MailDomainListResponse:
        return self._call('GET', '/domains', query=params, **opts)

    def get(self, id: str, **opts: Any) -> MailDomain:
        return self._call('GET', '/domains/{id}', id=id, **opts)

    def verify(self, id: str, **opts: Any) -> MailDomain:
        return self._call('POST', '/domains/{id}/verify', id=id, **opts)

    def update(self, id: str, params: MailDomainUpdate, **opts: Any) -> MailDomain:
        return self._call('PATCH', '/domains/{id}', id=id, body=dict(params), **opts)

    def remove(self, id: str, **opts: Any) -> MailDomainDeleteResponse:
        return self._call('DELETE', '/domains/{id}', id=id, **opts)

class ApiKeys(_Resource):
    def create(self, params: Mapping[str, Any], **opts: Any) -> ApiKeyCreateResponse:
        return self._call('POST', '/projects/{project_id}/keys', body=_api_key_body(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> ApiKeyListResponse:
        return self._call('GET', '/projects/{project_id}/keys', query=params, **opts)

    def remove(self, id: str, **opts: Any) -> ApiKeyResponse:
        return self._call('POST', '/projects/{project_id}/keys/{id}/revoke', id=id, **opts)

class _GeneratedWebhooks(_Resource):
    def create(self, params: WebhookCreate, **opts: Any) -> WebhookCreateResponse:
        return self._call('POST', '/projects/{project_id}/webhooks', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> WebhookListResponse:
        return self._call('GET', '/projects/{project_id}/webhooks', query=params, **opts)

    def remove(self, id: str, **opts: Any) -> WebhookResponse:
        return self._call('POST', '/projects/{project_id}/webhooks/{id}/disable', id=id, **opts)

    def deliveries(self, **opts: Any) -> WebhookDeliveryListResponse:
        return self._call('GET', '/projects/{project_id}/webhook-deliveries', **opts)

    def replay(self, id: str, **opts: Any) -> WebhookDeliveryResponse:
        return self._call('POST', '/projects/{project_id}/webhook-deliveries/{id}/replay', id=id, **opts)

    def update(self, id: str, params: WebhookUpdate, **opts: Any) -> WebhookResponse:
        return self._call('PATCH', '/projects/{project_id}/webhooks/{id}', id=id, body=dict(params), **opts)

    def rotate_secret(self, id: str, **opts: Any) -> WebhookRotateSecretResponse:
        return self._call('POST', '/projects/{project_id}/webhooks/{id}/rotate-secret', id=id, **opts)

class Contacts(_Resource):
    def create(self, params: ContactCreate, **opts: Any) -> Contact:
        return self._call('POST', '/contacts', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> ContactListResponse:
        return self._call('GET', '/contacts', query=params, **opts)

    def get(self, id: str, **opts: Any) -> Contact:
        return self._call('GET', '/contacts/{id}', id=id, **opts)

    def update(self, id: str, params: ContactUpdate, **opts: Any) -> Contact:
        return self._call('PATCH', '/contacts/{id}', id=id, body=dict(params), **opts)

    def remove(self, id: str, **opts: Any) -> ContactDeleteResponse:
        return self._call('DELETE', '/contacts/{id}', id=id, **opts)

class Segments(_Resource):
    def create(self, params: SegmentCreate, **opts: Any) -> Segment:
        return self._call('POST', '/segments', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> SegmentListResponse:
        return self._call('GET', '/segments', query=params, **opts)

    def get(self, id: str, **opts: Any) -> Segment:
        return self._call('GET', '/segments/{id}', id=id, **opts)

    def remove(self, id: str, **opts: Any) -> SegmentDeleteResponse:
        return self._call('DELETE', '/segments/{id}', id=id, **opts)

class Topics(_Resource):
    def create(self, params: TopicCreate, **opts: Any) -> Topic:
        return self._call('POST', '/topics', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> TopicListResponse:
        return self._call('GET', '/topics', query=params, **opts)

    def get(self, id: str, **opts: Any) -> Topic:
        return self._call('GET', '/topics/{id}', id=id, **opts)

    def update(self, id: str, params: TopicUpdate, **opts: Any) -> Topic:
        return self._call('PATCH', '/topics/{id}', id=id, body=dict(params), **opts)

    def remove(self, id: str, **opts: Any) -> TopicDeleteResponse:
        return self._call('DELETE', '/topics/{id}', id=id, **opts)

class Templates(_Resource):
    def create(self, params: TemplateCreate, **opts: Any) -> Template:
        return self._call('POST', '/templates', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> TemplateListResponse:
        return self._call('GET', '/templates', query=params, **opts)

    def get(self, id: str, **opts: Any) -> Template:
        return self._call('GET', '/templates/{id}', id=id, **opts)

    def update(self, id: str, params: TemplateUpdate, **opts: Any) -> Template:
        return self._call('PATCH', '/templates/{id}', id=id, body=dict(params), **opts)

    def publish(self, id: str, **opts: Any) -> TemplatePublishResponse:
        return self._call('POST', '/templates/{id}/publish', id=id, **opts)

    def duplicate(self, id: str, **opts: Any) -> Template:
        return self._call('POST', '/templates/{id}/duplicate', id=id, **opts)

    def remove(self, id: str, **opts: Any) -> TemplateDeleteResponse:
        return self._call('DELETE', '/templates/{id}', id=id, **opts)

class Suppressions(_Resource):
    def create(self, params: SuppressionsCreateRequest, **opts: Any) -> SuppressionsCreateResponse:
        return self._call('POST', '/suppressions', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> SuppressionsListResponse:
        return self._call('GET', '/suppressions', query=params, **opts)

    def remove(self, id: str, **opts: Any) -> SuppressionsRemoveResponse:
        return self._call('DELETE', '/suppressions/{id}', id=id, **opts)

class ReceivedEmails(_Resource):
    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> ReceivedEmailsListResponse:
        return self._call('GET', '/received-emails', query=params, **opts)

    def get(self, id: str, **opts: Any) -> ReceivedEmailsGetResponse:
        return self._call('GET', '/received-emails/{id}', id=id, **opts)

    def attachments(self, id: str, **opts: Any) -> ReceivedEmailsAttachmentsResponse:
        return self._call('GET', '/received-emails/{id}/attachments', id=id, **opts)

    def forward(self, id: str, params: ReceivedEmailsForwardRequest, **opts: Any) -> ReceivedEmailsForwardResponse:
        return self._call('POST', '/received-emails/{id}/forward', id=id, body=dict(params), **opts)

class ReceivingDomains(_Resource):
    def create(self, params: ReceivingDomainsCreateRequest, **opts: Any) -> ReceivingDomainsCreateResponse:
        return self._call('POST', '/receiving-domains', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> ReceivingDomainsListResponse:
        return self._call('GET', '/receiving-domains', query=params, **opts)

    def get(self, id: str, **opts: Any) -> ReceivingDomainsGetResponse:
        return self._call('GET', '/receiving-domains/{id}', id=id, **opts)

    def update(self, id: str, params: ReceivingDomainsUpdateRequest, **opts: Any) -> ReceivingDomainsUpdateResponse:
        return self._call('PATCH', '/receiving-domains/{id}', id=id, body=dict(params), **opts)

    def remove(self, id: str, **opts: Any) -> ReceivingDomainsRemoveResponse:
        return self._call('DELETE', '/receiving-domains/{id}', id=id, **opts)

    def rules(self, id: str, **opts: Any) -> ReceivingDomainsRulesResponse:
        return self._call('GET', '/receiving-domains/{id}/rules', id=id, **opts)

    def create_rule(self, id: str, params: ReceivingDomainsCreateRuleRequest, **opts: Any) -> ReceivingDomainsCreateRuleResponse:
        return self._call('POST', '/receiving-domains/{id}/rules', id=id, body=dict(params), **opts)

class Ai(_Resource):
    def chat(self, params: AiChatRequest, **opts: Any) -> AiChatResponse:
        return self._call('POST', '/ai/chat/completions', body=dict(params), **opts)

    def models(self, **opts: Any) -> AiModelsResponse:
        return self._call('GET', '/ai/models', **opts)

    def embeddings(self, params: AiEmbeddingsRequest, **opts: Any) -> AiEmbeddingsResponse:
        return self._call('POST', '/ai/embeddings', body=dict(params), **opts)

class Buckets(_Resource):
    def create(self, params: StorageBucketCreate, **opts: Any) -> StorageBucketReceipt:
        return self._call('POST', '/storage/buckets', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> StorageBucketPage:
        return self._call('GET', '/storage/buckets', query=params, **opts)

    def get(self, id: str, **opts: Any) -> StorageBucket:
        return self._call('GET', '/storage/buckets/{id}', id=id, **opts)

    def objects(self, id: str, **opts: Any) -> StorageObjectPage:
        return self._call('GET', '/storage/buckets/{id}/objects', id=id, **opts)

    def upload(self, id: str, params: StorageUploadCreate, **opts: Any) -> StorageUploadReceipt:
        return self._call('POST', '/storage/buckets/{id}/uploads', id=id, body=dict(params), **opts)

    def access(self, id: str, **opts: Any) -> BucketsAccessResponse:
        return self._call('GET', '/storage/buckets/{id}/access', id=id, **opts)

    def set_access(self, id: str, params: BucketsSetAccessRequest, **opts: Any) -> BucketsSetAccessResponse:
        return self._call('PUT', '/storage/buckets/{id}/access', id=id, body=dict(params), **opts)

class Uploads(_Resource):
    def commit(self, id: str, **opts: Any) -> StorageUploadCommit:
        return self._call('POST', '/storage/uploads/{id}/commit', id=id, **opts)

class Objects(_Resource):
    def get(self, id: str, **opts: Any) -> StorageObject:
        return self._call('GET', '/storage/objects/{id}', id=id, **opts)

    def remove(self, id: str, **opts: Any) -> StorageObjectDeletion:
        return self._call('DELETE', '/storage/objects/{id}', id=id, **opts)

    def versions(self, id: str, **opts: Any) -> ObjectsVersionsResponse:
        return self._call('GET', '/storage/objects/{id}/versions', id=id, **opts)

    def restore(self, id: str, **opts: Any) -> ObjectsRestoreResponse:
        return self._call('POST', '/storage/objects/{id}/restore', id=id, **opts)

    def link(self, id: str, params: ObjectsLinkRequest, **opts: Any) -> ObjectsLinkResponse:
        return self._call('POST', '/storage/objects/{id}/links', id=id, body=dict(params), **opts)

class Storage(_Resource):
    def usage(self, **opts: Any) -> StorageUsage:
        return self._call('GET', '/storage/usage', **opts)

    def usage_history(self, **opts: Any) -> StorageUsageHistoryResponse:
        return self._call('GET', '/storage/usage/history', **opts)

    def tier(self, **opts: Any) -> StorageTierResponse:
        return self._call('GET', '/storage/tier', **opts)

    def change_tier(self, params: StorageChangeTierRequest, **opts: Any) -> StorageChangeTierResponse:
        return self._call('PUT', '/storage/tier', body=dict(params), **opts)

class Deployments(_Resource):
    def create(self, params: DeploymentsCreateRequest, **opts: Any) -> DeploymentsCreateResponse:
        return self._call('POST', '/deploy/journeys', body=dict(params), **opts)

    def list(self, params: Optional[Mapping[str, Any]] = None, **opts: Any) -> DeploymentsListResponse:
        return self._call('GET', '/deploy/journeys', query=params, **opts)

    def get(self, id: str, **opts: Any) -> DeploymentsGetResponse:
        return self._call('GET', '/deploy/journeys/{id}', id=id, **opts)

    def resume(self, id: str, **opts: Any) -> DeploymentsResumeResponse:
        return self._call('POST', '/deploy/journeys/{id}/resume', id=id, **opts)

    def build_logs(self, id: str, **opts: Any) -> DeploymentsBuildLogsResponse:
        return self._call('GET', '/deploy/journeys/{id}/build-logs', id=id, **opts)

class Deploy(_Resource):
    def runtime_logs(self, id: str, **opts: Any) -> DeployRuntimeLogsResponse:
        return self._call('GET', '/deploy/runtime/{id}/logs', id=id, **opts)

    def env(self, **opts: Any) -> DeployEnvResponse:
        return self._call('GET', '/deploy/env', **opts)

class Production(_Resource):
    def plans(self, **opts: Any) -> ProductionPlansResponse:
        return self._call('GET', '/deploy/production/plans', **opts)

    def status(self, **opts: Any) -> ProductionStatusResponse:
        return self._call('GET', '/deploy/production/status', **opts)

    def choose_plan(self, params: ProductionChoosePlanRequest, **opts: Any) -> ProductionChoosePlanResponse:
        return self._call('POST', '/deploy/production/plan', body=dict(params), **opts)

    def add_domain(self, params: ProductionAddDomainRequest, **opts: Any) -> ProductionAddDomainResponse:
        return self._call('POST', '/deploy/production/domains', body=dict(params), **opts)

    def verify_domain(self, id: str, **opts: Any) -> ProductionVerifyDomainResponse:
        return self._call('POST', '/deploy/production/domains/{id}/verify', id=id, **opts)

    def remove_domain(self, id: str, **opts: Any) -> ProductionRemoveDomainResponse:
        return self._call('DELETE', '/deploy/production/domains/{id}', id=id, **opts)

    def promote(self, params: ProductionPromoteRequest, **opts: Any) -> ProductionPromoteResponse:
        return self._call('POST', '/deploy/production/promote', body=dict(params), **opts)

    def rollback(self, **opts: Any) -> ProductionRollbackResponse:
        return self._call('POST', '/deploy/production/rollback', **opts)

class Search(_Resource):
    def scrape(self, params: CrawlScrapeRequest, **opts: Any) -> CrawlScrapeResponse:
        return self._call('POST', '/search/v2/scrape', body=dict(params), **opts)

    def map(self, params: CrawlMapRequest, **opts: Any) -> CrawlMapResponse:
        return self._call('POST', '/search/v2/map', body=dict(params), **opts)

    def start_crawl(self, params: CrawlStartRequest, **opts: Any) -> CrawlStartResponse:
        return self._call('POST', '/search/v2/crawl', body=dict(params), **opts)

    def get_crawl(self, id: str, **opts: Any) -> CrawlStatusResponse:
        return self._call('GET', '/search/v2/crawl/{id}', id=id, **opts)

    def get_crawl_errors(self, id: str, **opts: Any) -> CrawlErrorsResponse:
        return self._call('GET', '/search/v2/crawl/{id}/errors', id=id, **opts)

    def cancel_crawl(self, id: str, **opts: Any) -> CrawlCancelResponse:
        return self._call('DELETE', '/search/v2/crawl/{id}', id=id, **opts)

BASE_RESOURCES = {
    'emails': Emails,
    'batch': Batch,
    'jobs': Jobs,
    'domain_actions': DomainActions,
    'tools': Tools,
    'costs': Costs,
    'metering': Metering,
    'limits': Limits,
    'estimates': Estimates,
    'preparations': Preparations,
    'builds': Builds,
    'artifacts': Artifacts,
    'domains': Domains,
    'api_keys': ApiKeys,
    'contacts': Contacts,
    'segments': Segments,
    'topics': Topics,
    'templates': Templates,
    'suppressions': Suppressions,
    'received_emails': ReceivedEmails,
    'receiving_domains': ReceivingDomains,
    'ai': Ai,
    'buckets': Buckets,
    'uploads': Uploads,
    'objects': Objects,
    'storage': Storage,
    'deployments': Deployments,
    'deploy': Deploy,
    'production': Production,
    'search': Search,
}
