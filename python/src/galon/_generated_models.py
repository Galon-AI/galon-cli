# GÉNÉRÉ par sdks/generate.py depuis components.schemas ; ne pas éditer.
from typing import Any, Dict, List, Literal, TypedDict, Union

# Python 3.9 ne fournit pas Required/NotRequired : les champs restent total=False ;
# les listes OpenAPI 'required' demeurent la source de validation d'exécution.

ProjectCreate = TypedDict('ProjectCreate', {
    'name': str,
    'environment': Literal['test', 'live'],
}, total=False)

KeyCreate = TypedDict('KeyCreate', {
    'environment': Literal['test', 'live'],
    'scopes': List[Literal['mail:send', 'build:create', 'build:android', 'build:read', 'build:cancel', 'artifact:read', 'source:publish', 'deploy:create', 'database:create', 'job:read', 'job:cancel', 'domain:lookup', 'domain:quote', 'domain:read', 'domain:purchase', 'domain:transfer', 'domain:renew', 'domain:restore', 'domain:update', 'domain:dns_read', 'domain:dns_write', 'domain:connect', 'contact:read', 'contact:write', 'template:read', 'template:write', 'validation:check', 'usage:read']],
    'expires_at': str,
    'name': str,
    'restricted_domain': str,
}, total=False)

ApiKeyMetadata = TypedDict('ApiKeyMetadata', {
    'id': str,
    'prefix': str,
    'scopes': List[str],
    'status': Literal['active', 'revoquee'],
    'environment': Literal['test', 'live'],
    'expires_at': str,
    'created_at': str,
    'last_used_at': str,
}, total=False)

ApiKeyCreateResponse = TypedDict('ApiKeyCreateResponse', {
    'api_key': str,
    'id': str,
    'prefix': str,
    'scopes': List[str],
    'environment': Literal['test', 'live'],
    'expires_at': Union[str, None],
    'warning': str,
    'name': str,
    'restricted_domain': str,
    'warnings': List['ApiKeyWarning'],
}, total=False)

ApiKeyWarning = TypedDict('ApiKeyWarning', {
    'code': Literal['mail_not_ready'],
    'scope': str,
    'reason': Literal['mail_subscription_inactive', 'mail_no_verified_domain', 'mail_account_not_ready'],
    'message': str,
}, total=False)

ScopeNotAvailableError = TypedDict('ScopeNotAvailableError', {
    'detail': Dict[str, Any],
}, total=False)

ApiKeyListResponse = TypedDict('ApiKeyListResponse', {
    'keys': List['ApiKeyMetadata'],
}, total=False)

ApiKeyResponse = TypedDict('ApiKeyResponse', {
    'key': 'ApiKeyMetadata',
}, total=False)

JobCreate = TypedDict('JobCreate', {
    'type': Literal['build.application_web', 'build.application_android', 'domain.lookup', 'domain.quote', 'domain.inspect', 'domain.dns.read'],
    'input': Dict[str, Any],
}, total=False)

Job = TypedDict('Job', {
    'schema': Literal['galon.api.job.v1'],
    'object': Literal['job'],
    'id': str,
    'project_id': str,
    'created_at': str,
    'state_version': str,
    'type': str,
    'status': Literal['queued', 'running', 'succeeded', 'failed', 'cancelled', 'uncertain'],
    'attempt_count': int,
    'started_at': Union[str, None],
    'completed_at': Union[str, None],
    'result': Dict[str, Any],
    'error_code': Union[str, None],
    'final': bool,
    'cancellable': bool,
    'scheduled_at': str,
    'links': Dict[str, Any],
}, total=False)

EmailJob = TypedDict('EmailJob', {
    'schema': Literal['galon.api.job.v1'],
    'object': Literal['job'],
    'id': str,
    'project_id': str,
    'created_at': str,
    'state_version': str,
    'type': str,
    'status': Literal['queued', 'running', 'succeeded', 'failed', 'cancelled', 'uncertain'],
    'attempt_count': int,
    'started_at': Union[str, None],
    'completed_at': Union[str, None],
    'result': Dict[str, Any],
    'error_code': Union[str, None],
    'final': bool,
    'cancellable': bool,
    'scheduled_at': str,
    'links': Dict[str, Any],
}, total=False)

JobResponse = TypedDict('JobResponse', {
    'job': 'Job',
}, total=False)

JobListResponse = TypedDict('JobListResponse', {
    'jobs': List['Job'],
    'next_cursor': Union[str, None],
    'limit': int,
    'status': Union[Literal['en_file', 'en_cours', 'reussi', 'echoue', 'annule', 'indetermine'], None],
    'type': str,
}, total=False)

JobCancelResponse = TypedDict('JobCancelResponse', {
    'job': 'Job',
    'cancelled': bool,
    'changed': bool,
    'final': bool,
}, total=False)

JobSubmissionIdempotency = TypedDict('JobSubmissionIdempotency', {
    'status': Literal['created', 'replayed'],
    'same_key_required_for_retry': Literal[True],
    'key_returned': Literal[False],
}, total=False)

JobSubmissionResponse = TypedDict('JobSubmissionResponse', {
    'schema': Literal['galon.api.submission.v1'],
    'object': Literal['job_submission'],
    'job': 'Job',
    'replayed': bool,
    'idempotency': 'JobSubmissionIdempotency',
}, total=False)

Tool = TypedDict('Tool', {
    'id': str,
    'version': Literal['v1'],
    'description': str,
    'scope': str,
    'asynchrone': Literal[True],
    'queue': str,
    'risk': Literal['faible', 'moyen', 'eleve'],
    'approval': Literal['aucune', 'mandat', 'humaine_exacte'],
    'required': List[str],
    'optional': List[str],
}, total=False)

ToolCatalogResponse = TypedDict('ToolCatalogResponse', {
    'tools': List['Tool'],
    'project_id': str,
    'environment': Literal['test', 'live'],
    'unavailable': List['ToolUnavailable'],
}, total=False)

ToolUnavailable = TypedDict('ToolUnavailable', {
    'id': str,
    'scope': str,
    'reason': Literal['scope_missing', 'environment', 'not_open', 'tenant_capability'],
    'next_action': 'NextAction',
}, total=False)

BuildCreate = TypedDict('BuildCreate', {
    'plan': Dict[str, Any],
}, total=False)

BuildResponse = TypedDict('BuildResponse', {
    'build': 'Job',
}, total=False)

BuildCreateResponse = TypedDict('BuildCreateResponse', {
    'schema': Literal['galon.api.submission.v1'],
    'object': Literal['job_submission'],
    'job': 'Job',
    'replayed': bool,
    'idempotency': 'JobSubmissionIdempotency',
    'build': 'Job',
}, total=False)

Artifact = TypedDict('Artifact', {
    'schema': Literal['galon.api.artifact.v1'],
    'object': Literal['artifact'],
    'id': str,
    'project_id': str,
    'created_at': str,
    'state_version': str,
    'job_id': str,
    'type': str,
    'filename': str,
    'content_type': str,
    'sha256': str,
    'size_bytes': int,
}, total=False)

Event = TypedDict('Event', {
    'schema': Literal['galon.api.event.v1'],
    'object': Literal['event'],
    'id': str,
    'project_id': str,
    'created_at': str,
    'state_version': str,
    'type': Literal['job.queued', 'job.started', 'job.succeeded', 'job.failed', 'job.cancelled', 'job.uncertain', 'artifact.ready', 'broadcast.sent', 'broadcast.completed', 'deploy.created', 'deploy.succeeded', 'deploy.failed', 'deploy.promoted', 'deploy.rolled_back'],
    'data': Dict[str, Any],
}, total=False)

ArtifactListResponse = TypedDict('ArtifactListResponse', {
    'artifacts': List['Artifact'],
}, total=False)

MailSend = TypedDict('MailSend', {
    'from_email': str,
    'to_email': str,
    'to': Union[str, List[str]],
    'cc': List[str],
    'bcc': List[str],
    'attachments': List[Dict[str, Any]],
    'scheduled_at': str,
    'subject': str,
    'text': str,
    'html': str,
    'reply_to': str,
    'tags': Dict[str, str],
}, total=False)

MailBatch = TypedDict('MailBatch', {
    'emails': List[Any],
}, total=False)

EmailResponse = TypedDict('EmailResponse', {
    'email': 'EmailJob',
}, total=False)

EmailUpdate = TypedDict('EmailUpdate', {
    'scheduled_at': str,
}, total=False)

EmailUpdateResponse = TypedDict('EmailUpdateResponse', {
    'email': 'EmailJob',
    'scheduled_at': str,
}, total=False)

EmailSendResponse = TypedDict('EmailSendResponse', {
    'schema': Literal['galon.api.submission.v1'],
    'object': Literal['job_submission'],
    'job': 'EmailJob',
    'replayed': bool,
    'idempotency': 'JobSubmissionIdempotency',
    'email': 'EmailJob',
    'scheduled_at': str,
}, total=False)

EmailBatchItem = TypedDict('EmailBatchItem', {
    'index': int,
    'job': 'EmailJob',
    'replayed': bool,
}, total=False)

EmailBatchResponse = TypedDict('EmailBatchResponse', {
    'schema': Literal['galon.api.batch-submission.v1'],
    'object': Literal['job_submission_batch'],
    'data': List['EmailBatchItem'],
    'atomic': Literal[True],
    'replayed': bool,
    'idempotency': 'JobSubmissionIdempotency',
    'emails': List['EmailJob'],
}, total=False)

EmailJournalStatus = Literal['queued', 'scheduled', 'sent', 'delivered', 'delivery_delayed', 'bounced', 'complained', 'failed', 'suppressed', 'opened', 'clicked', 'canceled']

EmailJournalEvent = TypedDict('EmailJournalEvent', {
    'type': 'EmailJournalStatus',
    'occurred_at': str,
    'scheduled_at': str,
    'bounce': Dict[str, Any],
    'click': Dict[str, Any],
    'open': Dict[str, Any],
    'delivery_delayed': Dict[str, Any],
    'complaint': Dict[str, Any],
    'failed': Dict[str, Any],
    'suppressed': Dict[str, Any],
}, total=False)

EmailJournalEntry = TypedDict('EmailJournalEntry', {
    'object': Literal['email'],
    'id': str,
    'from': Union[str, None],
    'to': Union[List[str], None],
    'cc': Union[List[str], None],
    'bcc': Union[List[str], None],
    'reply_to': Union[List[str], None],
    'subject': Union[str, None],
    'tags': Union[Dict[str, str], None],
    'created_at': str,
    'scheduled_at': Union[str, None],
    'last_event': 'EmailJournalStatus',
    'content_retained': bool,
    'html': Union[str, None],
    'text': Union[str, None],
    'events': List['EmailJournalEvent'],
}, total=False)

EmailJournalListResponse = TypedDict('EmailJournalListResponse', {
    'object': Literal['list'],
    'has_more': bool,
    'data': List['EmailJournalEntry'],
}, total=False)

EmailMetricsRates = TypedDict('EmailMetricsRates', {
    'delivery': Union[float, None],
    'bounce': Union[float, None],
    'complaint': Union[float, None],
    'open': Union[float, None],
    'click': Union[float, None],
}, total=False)

EmailMetricsCounters = TypedDict('EmailMetricsCounters', {
    'sent': int,
    'delivered': int,
    'delivery_delayed': int,
    'bounced': int,
    'complained': int,
    'opened': int,
    'clicked': int,
    'failed': int,
    'rates': 'EmailMetricsRates',
}, total=False)

EmailMetricsDay = TypedDict('EmailMetricsDay', {
    'date': str,
    'sent': int,
    'delivered': int,
    'delivery_delayed': int,
    'bounced': int,
    'complained': int,
    'opened': int,
    'clicked': int,
    'failed': int,
    'rates': 'EmailMetricsRates',
}, total=False)

EmailMetricsResponse = TypedDict('EmailMetricsResponse', {
    'object': Literal['email_metrics'],
    'from': str,
    'to': str,
    'cohort': Literal['email_created_at_utc'],
    'totals': 'EmailMetricsCounters',
    'days': List['EmailMetricsDay'],
}, total=False)

ContactPropertyValue = Union[str, float, bool]

ContactProperties = Dict[str, 'ContactPropertyValue']

ContactPropertiesPatch = Dict[str, Union['ContactPropertyValue', None]]

ContactCreate = TypedDict('ContactCreate', {
    'email': str,
    'first_name': Union[str, None],
    'last_name': Union[str, None],
    'unsubscribed': bool,
    'properties': 'ContactProperties',
}, total=False)

ContactUpdate = TypedDict('ContactUpdate', {
    'first_name': Union[str, None],
    'last_name': Union[str, None],
    'unsubscribed': bool,
    'properties': 'ContactPropertiesPatch',
}, total=False)

Contact = TypedDict('Contact', {
    'object': Literal['contact'],
    'id': str,
    'email': str,
    'first_name': Union[str, None],
    'last_name': Union[str, None],
    'unsubscribed': bool,
    'properties': 'ContactProperties',
    'created_at': str,
    'updated_at': str,
    'previously_erased': bool,
}, total=False)

ContactListResponse = TypedDict('ContactListResponse', {
    'object': Literal['list'],
    'data': List['Contact'],
    'has_more': bool,
}, total=False)

ContactDeleteResponse = TypedDict('ContactDeleteResponse', {
    'object': Literal['contact'],
    'id': str,
    'deleted': Literal[True],
    'consent_revoked': bool,
}, total=False)

SegmentCreate = TypedDict('SegmentCreate', {
    'name': str,
}, total=False)

Segment = TypedDict('Segment', {
    'object': Literal['segment'],
    'id': str,
    'name': str,
    'created_at': str,
}, total=False)

SegmentListResponse = TypedDict('SegmentListResponse', {
    'object': Literal['list'],
    'data': List['Segment'],
    'has_more': Literal[False],
}, total=False)

SegmentDeleteResponse = TypedDict('SegmentDeleteResponse', {
    'object': Literal['segment'],
    'id': str,
    'deleted': Literal[True],
}, total=False)

TopicCreate = TypedDict('TopicCreate', {
    'name': str,
    'description': Union[str, None],
    'default_subscription': Literal['opt_in', 'opt_out'],
    'visibility': Literal['public', 'private'],
}, total=False)

TopicUpdate = TypedDict('TopicUpdate', {
    'name': str,
    'description': Union[str, None],
    'visibility': Literal['public', 'private'],
}, total=False)

Topic = TypedDict('Topic', {
    'object': Literal['topic'],
    'id': str,
    'name': str,
    'description': Union[str, None],
    'default_subscription': Literal['opt_in', 'opt_out'],
    'visibility': Literal['public', 'private'],
    'created_at': str,
}, total=False)

TopicListResponse = TypedDict('TopicListResponse', {
    'object': Literal['list'],
    'data': List['Topic'],
    'has_more': Literal[False],
}, total=False)

TopicDeleteResponse = TypedDict('TopicDeleteResponse', {
    'object': Literal['topic'],
    'id': str,
    'deleted': Literal[True],
}, total=False)

TemplateVariable = TypedDict('TemplateVariable', {
    'key': str,
    'type': Literal['string', 'number'],
    'fallback_value': Union[str, float, None],
}, total=False)

TemplateCreate = TypedDict('TemplateCreate', {
    'name': str,
    'alias': Union[str, None],
    'subject': Union[str, None],
    'html': Union[str, None],
    'text': Union[str, None],
    'variables': List['TemplateVariable'],
    'from': Union[str, None],
    'reply_to': Union[str, None],
}, total=False)

TemplateUpdate = TypedDict('TemplateUpdate', {
    'name': str,
    'alias': Union[str, None],
    'subject': Union[str, None],
    'html': Union[str, None],
    'text': Union[str, None],
    'variables': List['TemplateVariable'],
    'from': Union[str, None],
    'reply_to': Union[str, None],
}, total=False)

Template = TypedDict('Template', {
    'object': Literal['template'],
    'id': str,
    'name': str,
    'alias': Union[str, None],
    'status': Literal['draft', 'published'],
    'subject': Union[str, None],
    'html': Union[str, None],
    'text': Union[str, None],
    'variables': List['TemplateVariable'],
    'from': Union[str, None],
    'reply_to': Union[str, None],
    'published_version': Union[int, None],
    'has_unpublished_changes': bool,
    'created_at': str,
    'updated_at': str,
}, total=False)

TemplateListResponse = TypedDict('TemplateListResponse', {
    'object': Literal['list'],
    'data': List['Template'],
    'has_more': bool,
}, total=False)

TemplateVersion = TypedDict('TemplateVersion', {
    'object': Literal['template_version'],
    'template_id': str,
    'version': int,
    'name': str,
    'subject': str,
    'html': Union[str, None],
    'text': Union[str, None],
    'variables': List['TemplateVariable'],
    'from': Union[str, None],
    'reply_to': Union[str, None],
    'published_at': str,
}, total=False)

TemplatePublishResponse = TypedDict('TemplatePublishResponse', {
    'object': Literal['template_version'],
    'template_id': str,
    'version': int,
    'name': str,
    'subject': str,
    'html': Union[str, None],
    'text': Union[str, None],
    'variables': List['TemplateVariable'],
    'from': Union[str, None],
    'reply_to': Union[str, None],
    'published_at': str,
    'created': bool,
}, total=False)

TemplateDeleteResponse = TypedDict('TemplateDeleteResponse', {
    'object': Literal['template'],
    'id': str,
    'deleted': Literal[True],
}, total=False)

MailDomainBimi = TypedDict('MailDomainBimi', {
    'logo_url': str,
    'authority_url': str,
}, total=False)

MailDomainRecord = TypedDict('MailDomainRecord', {
    'record': Literal['DKIM', 'MAIL_FROM', 'SPF', 'DMARC', 'BIMI'],
    'name': str,
    'type': Literal['CNAME', 'MX', 'TXT'],
    'value': str,
    'ttl': Literal['Auto'],
    'required': bool,
    'status': Literal['pending', 'verified', 'not_checked'],
    'priority': int,
    'requires_dmarc_enforcement': bool,
}, total=False)

MailDomain = TypedDict('MailDomain', {
    'object': Literal['domain'],
    'id': str,
    'name': str,
    'status': Literal['pending', 'verified', 'failed', 'disabled'],
    'region': str,
    'created_at': str,
    'open_tracking': bool,
    'click_tracking': bool,
    'tls': Literal['opportunistic', 'enforced'],
    'custom_return_path': str,
    'mail_from_domain': str,
    'bimi': Union['MailDomainBimi', None],
    'records': List['MailDomainRecord'],
}, total=False)

MailDomainCreate = TypedDict('MailDomainCreate', {
    'name': str,
    'region': str,
    'tls': Literal['opportunistic', 'enforced'],
    'custom_return_path': str,
    'open_tracking': bool,
    'click_tracking': bool,
    'bimi': Union['MailDomainBimi', None],
}, total=False)

MailDomainUpdate = TypedDict('MailDomainUpdate', {
    'tls': Literal['opportunistic', 'enforced'],
    'custom_return_path': str,
    'open_tracking': bool,
    'click_tracking': bool,
    'bimi': Union['MailDomainBimi', None],
}, total=False)

MailDomainListResponse = TypedDict('MailDomainListResponse', {
    'object': Literal['list'],
    'data': List['MailDomain'],
}, total=False)

MailDomainDeleteResponse = TypedDict('MailDomainDeleteResponse', {
    'object': Literal['domain'],
    'id': str,
    'name': str,
    'deleted': Literal[True],
}, total=False)

DomainClaim = TypedDict('DomainClaim', {
    'object': Literal['domain_claim'],
    'id': str,
    'domain': str,
    'status': Literal['pending', 'transferred', 'blocked', 'expired', 'cancelled'],
    'record': Dict[str, Any],
    'created_at': str,
    'expires_at': str,
    'checked_at': Union[str, None],
    'concluded_at': Union[str, None],
    'domain_id': str,
    'reason': Literal['domain_active_on_another_account'],
}, total=False)

MailPlan = TypedDict('MailPlan', {
    'id': Literal['free', 'micro', 'starter', 'pro_50k', 'pro_100k', 'scale_250k', 'scale_500k', 'scale_1m', 'scale_2_5m', 'marketing_free', 'marketing_5k', 'marketing_10k', 'marketing_25k', 'marketing_50k', 'marketing_100k', 'marketing_150k'],
    'label': str,
    'included_emails': int,
    'included_contacts': int,
    'monthly_usd_cents': int,
    'annual_usd_cents': int,
    'annual_list_usd_cents': int,
    'overage_policy': Literal['blocked', 'billed'],
    'overage_proposal': Literal['blocked', 'billed'],
    'overage_usd_cents_per_1000': int,
    'daily_email_limit': int,
    'domain_limit': int,
    'webhook_limit': int,
    'retention_days': int,
    'archive_max_days': int,
    'segment_limit': int,
    'contact_limit': int,
    'inbox_limit': int,
    'monthly_send_limit': int,
    'subsidized': bool,
    'monthly_minimum_sale_cents': int,
    'annual_saving_months': Literal[0],
}, total=False)

MailPricingProduct = TypedDict('MailPricingProduct', {
    'id': Literal['transactional', 'marketing'],
    'label': Literal['Transactional', 'Marketing'],
    'meter': Literal['emails_per_month', 'active_contacts'],
    'usage_meter': Literal['', 'marketing_emails_per_month'],
    'plans': List['MailPlan'],
}, total=False)

MailPricing = TypedDict('MailPricing', {
    'schema': Literal['galon.mail.pricing.v1'],
    'version': str,
    'currency': Literal['USD'],
    'price_status': Literal['proposal', 'validated'],
    'markup_bps': Literal[10000],
    'products': List['MailPricingProduct'],
    'plans': List['MailPlan'],
    'promotions': List[Dict[str, Any]],
    'add_ons': Dict[str, Any],
    'fingerprint': str,
}, total=False)

MailOnboardingAnswer = TypedDict('MailOnboardingAnswer', {
    'version': int,
    'message': str,
}, total=False)

PaymentMethods = TypedDict('PaymentMethods', {
    'country': str,
    'methods': List[Dict[str, Any]],
}, total=False)

UsageSpend = TypedDict('UsageSpend', {
    'month': str,
    'currency': Literal['USD'],
    'basis': Literal['active_subscriptions_monthly'],
    'projects': List[Dict[str, Any]],
    'spend_usd_cents': int,
    'excluded_lines': int,
}, total=False)

MailCancellation = TypedDict('MailCancellation', {
    'checkout_id': str,
    'project_id': str,
    'product': Literal['transactional', 'marketing'],
    'status': Literal['cancel_scheduled'],
    'display': Literal['ok', 'att', 'err', 'prog', 'brouillon', 'neutre'],
    'cancel_at_period_end': Literal[True],
    'renews_at': None,
    'ends_at': Union[str, None],
    'paid_until': Union[str, None],
}, total=False)

BillingSubscription = TypedDict('BillingSubscription', {
    'project_id': str,
    'project_name': str,
    'product': Literal['transactional', 'marketing'],
    'plan_id': str,
    'plan_label': str,
    'period': Literal['monthly', 'annual'],
    'renews_at': Union[str, None],
    'amount_usd_cents': int,
    'status': Literal['active', 'cancel_scheduled', 'past_due'],
    'display': Literal['ok', 'att', 'err', 'prog', 'brouillon', 'neutre'],
    'cancel_at_period_end': bool,
    'ends_at': Union[str, None],
}, total=False)

BillingDetails = TypedDict('BillingDetails', {
    'legal_name': str,
    'emails': List[str],
    'address': Dict[str, Any],
    'tax_id': str,
}, total=False)

Invoice = TypedDict('Invoice', {
    'id': str,
    'number': str,
    'issued_at': str,
    'description': str,
    'amount_usd_cents': int,
    'status': Literal['paid', 'refunded'],
    'display': Literal['ok', 'att', 'err', 'prog', 'brouillon', 'neutre'],
}, total=False)

Budget = TypedDict('Budget', {
    'monthly_usd_cents': Union[int, None],
    'thresholds': List[Literal[50, 80, 100]],
}, total=False)

PaymentMethodCard = TypedDict('PaymentMethodCard', {
    'kind': Literal['card'],
    'brand': str,
    'last4': str,
    'exp_month': int,
    'exp_year': int,
}, total=False)

Pricing = TypedDict('Pricing', {
    'currency': Literal['USD'],
    'services': List[Dict[str, Any]],
}, total=False)

SalesContact = TypedDict('SalesContact', {
    'name': str,
    'email': str,
    'company': str,
    'product': Literal['mail', 'storage', 'domain', 'functions', 'compute', 'backend', 'geo', 'search', 'transactional', 'marketing', 'other'],
    'monthly_volume': Union[int, None],
    'message': str,
}, total=False)

JobType = TypedDict('JobType', {
    'type': str,
    'label_code': str,
}, total=False)

BounceReason = TypedDict('BounceReason', {
    'code': str,
    'reason': str,
    'count': int,
    'share': float,
}, total=False)

MailDeliverability = TypedDict('MailDeliverability', {
    'object': Literal['mail_deliverability'],
    'project_id': Union[str, None],
    'generated_at': str,
    'classification_version': str,
    'cohort': Literal['email_sent_at_utc'],
    'minimum_volume': int,
    'windows': List['MailDeliverabilityWindow'],
    'recommendations': List['MailDeliverabilityRecommendation'],
    'thresholds': List[Dict[str, Any]],
}, total=False)

MailDeliverabilityWindow = TypedDict('MailDeliverabilityWindow', {
    'window': Literal['7d', '30d'],
    'from': str,
    'to': str,
    'providers': List['MailDeliverabilityProvider'],
    'total': Dict[str, Any],
}, total=False)

MailDeliverabilityProvider = TypedDict('MailDeliverabilityProvider', {
    'provider': Literal['gmail', 'microsoft', 'yahoo_aol', 'apple', 'orange', 'other', 'unattributed'],
    'label': str,
    'sent': int,
    'delivered': int,
    'hard_bounces': int,
    'soft_bounces': int,
    'undetermined_bounces': int,
    'complaints': int,
    'rejects': int,
    'delayed': int,
    'median_delivery_seconds': Union[float, None],
    'rates': Dict[str, Any],
    'judged': bool,
    'status': Literal['ok', 'warning', 'critical', 'insufficient_volume'],
}, total=False)

MailDeliverabilityRecommendation = TypedDict('MailDeliverabilityRecommendation', {
    'code': Literal['gmail_complaint_rate_over_google_limit', 'gmail_complaint_rate_over_google_target', 'yahoo_complaint_rate_over_limit', 'complaint_rate_high', 'complaint_rate_overall_critical', 'complaint_rate_overall_high', 'hard_bounce_rate_critical', 'hard_bounce_rate_high', 'soft_bounce_rate_high', 'reject_rate_high', 'delivery_rate_low', 'delivery_median_delay_high', 'unattributed_share_high', 'volume_too_low_to_judge'],
    'severity': Literal['critical', 'warning', 'info'],
    'provider': Literal['all', 'gmail', 'microsoft', 'yahoo_aol', 'apple', 'orange', 'other', 'unattributed'],
    'metric': Literal['complaint_rate', 'delivery_rate', 'hard_bounce_rate', 'median_delivery_seconds', 'reject_rate', 'sent', 'soft_bounce_rate', 'unattributed_share'],
    'comparison': Literal['>=', '>', '<'],
    'threshold': float,
    'windows': Dict[str, Any],
    'message': str,
}, total=False)

MailCheckout = TypedDict('MailCheckout', {
    'version': int,
    'billing_country': str,
    'payment_method': Literal['card', 'mobile_money', 'carte'],
    'phone': str,
}, total=False)

MailSubscription = TypedDict('MailSubscription', {
    'renews_at': Union[str, None],
    'cancel_at_period_end': bool,
    'ends_at': Union[str, None],
    'charged_currency': str,
    'charged_amount_cents': int,
    'charged_currency_label': str,
    'schema': Literal['galon.mail.subscription.v1'],
    'checkout_id': str,
    'project_id': str,
    'onboarding_version': int,
    'product': Literal['transactional', 'marketing'],
    'plan_id': Literal['micro', 'starter', 'pro_50k', 'pro_100k', 'scale_250k', 'scale_500k', 'scale_1m', 'scale_2_5m', 'marketing_5k', 'marketing_10k', 'marketing_25k', 'marketing_50k', 'marketing_100k', 'marketing_150k'],
    'billing_period': Literal['monthly', 'annual'],
    'promotion_code': Literal[''],
    'included_messages': int,
    'included_contacts': int,
    'included_marketing_sends': int,
    'catalog_amount_cents': int,
    'payable_amount_cents': int,
    'currency': Literal['USD'],
    'quote_fingerprint': str,
    'quoted_on': str,
    'status': Literal['creating', 'pending', 'paid', 'past_due', 'canceled', 'refused', 'reconcile', 'refunded'],
    'checkout_url': Union[str, None],
    'created_at': str,
    'updated_at': str,
}, total=False)

MailFreeEntitlement = TypedDict('MailFreeEntitlement', {
    'renews_at': None,
    'cancel_at_period_end': Literal[False],
    'ends_at': None,
    'schema': Literal['galon.mail.free-entitlement.v1', 'galon.mail.free-entitlement.v2'],
    'project_id': str,
    'onboarding_version': int,
    'product': Literal['transactional', 'marketing'],
    'plan_id': Literal['free', 'marketing_free'],
    'billing_period': Literal['monthly'],
    'promotion_code': Literal[''],
    'included_messages': int,
    'included_contacts': int,
    'included_marketing_sends': int,
    'daily_messages': int,
    'catalog_amount_cents': Literal[0],
    'payable_amount_cents': Literal[0],
    'currency': Literal['USD'],
    'policy_version': str,
    'policy_fingerprint': str,
    'status': Literal['active', 'suspended', 'canceled'],
    'checkout_url': None,
    'created_at': str,
    'last_activity_at': Union[str, None],
    'updated_at': str,
}, total=False)

FreeTierLimit = TypedDict('FreeTierLimit', {
    'service': str,
    'metric': str,
    'unit': str,
    'period': str,
    'limit': int,
    'availability': Literal['available', 'preview'],
}, total=False)

FreeTier = TypedDict('FreeTier', {
    'schema': Literal['galon.cloud.free-tier.v1'],
    'version': str,
    'id': Literal['free'],
    'label': str,
    'monthly_usd_cents': Literal[0],
    'limits': List['FreeTierLimit'],
    'restrictions': List[str],
    'upgrade_policy': Literal['hard_limit_then_upgrade'],
    'fingerprint': str,
}, total=False)

DomainLookup = TypedDict('DomainLookup', {
    'domain': str,
}, total=False)

DomainPortfolioItem = TypedDict('DomainPortfolioItem', {
    'id': str,
    'domain': str,
    'provider': str,
    'status': str,
    'expiration_at': str,
    'renewal_at': str,
    'auto_renew': bool,
    'locked': bool,
    'private_whois': bool,
    'dnssec': bool,
    'created_at': str,
    'updated_at': str,
}, total=False)

DomainQuote = TypedDict('DomainQuote', {
    'id': str,
    'domain': str,
    'operation': Literal['create', 'transfer', 'renew', 'restore'],
    'period': int,
    'provider': str,
    'sale_price': 'Money',
    'premium': Literal[False],
    'status': Literal['active', 'consumed'],
    'created_at': str,
    'expires_at': str,
}, total=False)

DomainOrder = TypedDict('DomainOrder', {
    'id': str,
    'job_id': str,
    'quote_id': str,
    'domain_id': str,
    'domain': str,
    'operation': Literal['create', 'transfer', 'renew', 'restore'],
    'amount_minor': int,
    'currency': Literal['USD'],
    'status': Literal['paid', 'fulfilled', 'failed', 'refund_requested', 'refunded', 'refund_refused'],
    'refund_reason': str,
    'paid_at': str,
    'fulfilled_at': str,
    'refund_requested_at': str,
    'refunded_at': str,
    'updated_at': str,
}, total=False)

DomainNotice = TypedDict('DomainNotice', {
    'id': str,
    'domain_id': str,
    'type': Literal['expiration_warning', 'renewal_preparation', 'expired', 'redemption'],
    'threshold_days': Literal[0, 1, 7, 30, 90],
    'expiration_at': str,
    'status': Literal['unread', 'read', 'dismissed'],
    'created_at': str,
    'read_at': str,
}, total=False)

DomainNoticeUpdate = TypedDict('DomainNoticeUpdate', {
    'status': Literal['read', 'dismissed'],
}, total=False)

DomainRefundRequest = TypedDict('DomainRefundRequest', {
    'reason': Literal['provider_failed', 'duplicate_charge', 'domain_unavailable', 'other_review'],
}, total=False)

DomainCheckout = TypedDict('DomainCheckout', {
    'quote_id': str,
    'lookup_job_id': str,
    'registrant': Dict[str, Any],
    'registry_data': Dict[str, Any],
}, total=False)

Money = TypedDict('Money', {
    'amount_minor': int,
    'currency': str,
}, total=False)

DomainRegistryData = TypedDict('DomainRegistryData', {
    'intended_use': str,
}, total=False)

DomainTransferClientSteps = TypedDict('DomainTransferClientSteps', {
    'domain_unlocked': Literal[True],
    'owner_consent_confirmed': Literal[True],
    'email_access_confirmed': Literal[True],
    'terms_accepted': Literal[True],
}, total=False)

DomainTransferQuoteInput = TypedDict('DomainTransferQuoteInput', {
    'domain': str,
    'quote_id': str,
    'registrant': Dict[str, Any],
    'client_steps': 'DomainTransferClientSteps',
    'registry_data': 'DomainRegistryData',
    'auto_renew': bool,
    'import_nameservers': bool,
}, total=False)

DomainTransferLegacyInput = TypedDict('DomainTransferLegacyInput', {
    'domain': str,
    'provider_price': 'Money',
    'registrant': Dict[str, Any],
    'client_steps': 'DomainTransferClientSteps',
    'registry_data': 'DomainRegistryData',
    'auto_renew': bool,
    'import_nameservers': bool,
}, total=False)

DomainRenewQuoteInput = TypedDict('DomainRenewQuoteInput', {
    'domain': str,
    'quote_id': str,
    'period': int,
}, total=False)

DomainRenewLegacyInput = TypedDict('DomainRenewLegacyInput', {
    'domain': str,
    'provider_price': 'Money',
    'period': int,
}, total=False)

DomainRestoreQuoteInput = TypedDict('DomainRestoreQuoteInput', {
    'domain': str,
    'quote_id': str,
}, total=False)

DomainRestoreLegacyInput = TypedDict('DomainRestoreLegacyInput', {
    'domain': str,
    'provider_price': 'Money',
}, total=False)

DomainAction = Union['DomainTransferAction', 'DomainRenewAction', 'DomainRestoreAction', 'DomainUpdateAction', 'DomainDnsAction', 'DomainConnectAction']

DomainTransferAction = Union['DomainTransferQuoteAction', 'DomainTransferLegacyAction']

DomainTransferQuoteAction = TypedDict('DomainTransferQuoteAction', {
    'type': Literal['domain.transfer'],
    'epp_code': str,
    'input': 'DomainTransferQuoteInput',
}, total=False)

DomainTransferLegacyAction = TypedDict('DomainTransferLegacyAction', {
    'type': Literal['domain.transfer'],
    'epp_code': str,
    'input': 'DomainTransferLegacyInput',
}, total=False)

DomainRenewAction = Union['DomainRenewQuoteAction', 'DomainRenewLegacyAction']

DomainRenewQuoteAction = TypedDict('DomainRenewQuoteAction', {
    'type': Literal['domain.renew'],
    'input': 'DomainRenewQuoteInput',
}, total=False)

DomainRenewLegacyAction = TypedDict('DomainRenewLegacyAction', {
    'type': Literal['domain.renew'],
    'input': 'DomainRenewLegacyInput',
}, total=False)

DomainRestoreAction = Union['DomainRestoreQuoteAction', 'DomainRestoreLegacyAction']

DomainRestoreQuoteAction = TypedDict('DomainRestoreQuoteAction', {
    'type': Literal['domain.restore'],
    'input': 'DomainRestoreQuoteInput',
}, total=False)

DomainRestoreLegacyAction = TypedDict('DomainRestoreLegacyAction', {
    'type': Literal['domain.restore'],
    'input': 'DomainRestoreLegacyInput',
}, total=False)

DomainUpdateAction = TypedDict('DomainUpdateAction', {
    'type': Literal['domain.update'],
    'input': Dict[str, Any],
}, total=False)

DomainDnsAction = TypedDict('DomainDnsAction', {
    'type': Literal['domain.dns.apply'],
    'input': Dict[str, Any],
}, total=False)

DomainConnectAction = TypedDict('DomainConnectAction', {
    'type': Literal['domain.connect'],
    'input': Dict[str, Any],
}, total=False)

WebhookCreate = TypedDict('WebhookCreate', {
    'url': str,
    'events': List[Literal['job.queued', 'job.started', 'job.succeeded', 'job.failed', 'job.cancelled', 'job.uncertain', 'artifact.ready', 'email.sent', 'email.delivered', 'email.delivery_delayed', 'email.bounced', 'email.complained', 'email.failed', 'email.suppressed', 'email.scheduled', 'email.opened', 'email.clicked', 'email.received', 'broadcast.sent', 'broadcast.completed', 'deploy.created', 'deploy.succeeded', 'deploy.failed', 'deploy.promoted', 'deploy.rolled_back']],
}, total=False)

WebhookUpdate = TypedDict('WebhookUpdate', {
    'url': str,
    'events': List[Literal['job.queued', 'job.started', 'job.succeeded', 'job.failed', 'job.cancelled', 'job.uncertain', 'artifact.ready', 'email.sent', 'email.delivered', 'email.delivery_delayed', 'email.bounced', 'email.complained', 'email.failed', 'email.suppressed', 'email.scheduled', 'email.opened', 'email.clicked', 'email.received', 'broadcast.sent', 'broadcast.completed', 'deploy.created', 'deploy.succeeded', 'deploy.failed', 'deploy.promoted', 'deploy.rolled_back']],
    'active': bool,
}, total=False)

WebhookEndpoint = TypedDict('WebhookEndpoint', {
    'id': str,
    'tenant_id': str,
    'projet_id': str,
    'url': str,
    'events': List[str],
    'secret_prefix': str,
    'active': bool,
    'created_at': str,
    'delivery_rate_24h': Union[float, None],
    'failed_24h': int,
    'display': Literal['ok', 'att', 'err', 'prog', 'brouillon', 'neutre'],
}, total=False)

WebhookCreateResponse = TypedDict('WebhookCreateResponse', {
    'webhook': 'WebhookEndpoint',
    'signing_secret': str,
    'warning': str,
}, total=False)

WebhookRotateSecretResponse = TypedDict('WebhookRotateSecretResponse', {
    'webhook': 'WebhookEndpoint',
    'signing_secret': str,
    'previous_secret_expires_at': str,
    'warning': str,
}, total=False)

WebhookResponse = TypedDict('WebhookResponse', {
    'webhook': 'WebhookEndpoint',
}, total=False)

WebhookListResponse = TypedDict('WebhookListResponse', {
    'webhooks': List['WebhookEndpoint'],
}, total=False)

WebhookDelivery = TypedDict('WebhookDelivery', {
    'id': str,
    'project_id': str,
    'endpoint_id': str,
    'event_id': str,
    'status': Literal['pending', 'delivering', 'retry', 'succeeded', 'dead'],
    'attempts': int,
    'next_attempt_at': str,
    'http_status': Union[int, None],
    'error': str,
    'delivered_at': str,
    'created_at': str,
    'event_type': str,
    'duration_ms': Union[int, None],
    'response_body': None,
    'request_body': Union[str, None],
}, total=False)

WebhookDeliveryListResponse = TypedDict('WebhookDeliveryListResponse', {
    'deliveries': List['WebhookDelivery'],
}, total=False)

WebhookDeliveryResponse = TypedDict('WebhookDeliveryResponse', {
    'delivery': 'WebhookDelivery',
}, total=False)

EmailValidationRequest = Dict[str, Any]

EmailValidation = TypedDict('EmailValidation', {
    'object': Literal['email_validation'],
    'email': str,
    'normalized': Union[str, None],
    'verdict': Literal['valid', 'risky', 'invalid', 'unknown'],
    'reasons': List[Literal['syntax_empty', 'syntax_too_long', 'syntax_at_sign', 'syntax_local_part', 'syntax_domain', 'domain_literal', 'reserved_domain', 'domain_not_found', 'no_mail_server', 'null_mx', 'disposable_domain', 'role_account', 'possible_typo', 'implicit_mx', 'quoted_local_part', 'unicode_local_part', 'dns_unavailable']],
    'suggestion': Union[str, None],
    'checks': Dict[str, Any],
}, total=False)

EmailValidationList = TypedDict('EmailValidationList', {
    'object': Literal['list'],
    'data': List['EmailValidation'],
}, total=False)

ProjectCostService = TypedDict('ProjectCostService', {
    'service': Literal['mail', 'storage', 'domain', 'functions', 'compute', 'backend', 'geo', 'search', 'deploy', 'ai', 'mail_pro', 'telecom'],
    'spend_usd_cents': int,
}, total=False)

ProjectCostCoverage = TypedDict('ProjectCostCoverage', {
    'subscriptions': Literal['measured'],
    'usage_based': Literal['not_measured'],
}, total=False)

ProjectCosts = TypedDict('ProjectCosts', {
    'schema': Literal['galon.api.project-costs.v1'],
    'project_id': str,
    'environment': Literal['test', 'live'],
    'generated_at': str,
    'month': str,
    'currency': Literal['USD'],
    'basis': Literal['active_subscriptions_monthly'],
    'spend_usd_cents': int,
    'services': List['ProjectCostService'],
    'excluded_lines': int,
    'coverage': 'ProjectCostCoverage',
}, total=False)

ProjectMeteringLine = TypedDict('ProjectMeteringLine', {
    'service': Literal['mail', 'storage', 'domain', 'functions', 'compute', 'backend', 'geo', 'search', 'deploy', 'ai', 'mail_pro', 'telecom'],
    'unit': Literal['byte_hour', 'request', 'second', 'token_input', 'token_output', 'message', 'segment', 'domain_year', 'gigabyte_month', 'object'],
    'quantity': str,
}, total=False)

ProjectMeteringCoverage = TypedDict('ProjectMeteringCoverage', {
    'quantities': Literal['recorded', 'not_recorded'],
    'customer_spend': Literal['see_costs'],
    'provider_reconciliation': Literal['not_exposed'],
}, total=False)

ProjectMetering = TypedDict('ProjectMetering', {
    'schema': Literal['galon.api.project-metering.v1'],
    'project_id': str,
    'environment': Literal['test', 'live'],
    'generated_at': str,
    'month': str,
    'status': Literal['recorded', 'not_recorded'],
    'source': Literal['galon_usage_ledger_meter'],
    'billing_status': Literal['not_invoice'],
    'lines': List['ProjectMeteringLine'],
    'coverage': 'ProjectMeteringCoverage',
}, total=False)

PublicLimitCounter = TypedDict('PublicLimitCounter', {
    'customer_spend_usd_cents': str,
    'operations': str,
    'quantities': Dict[str, str],
}, total=False)

PublicLimitWindow = TypedDict('PublicLimitWindow', {
    'start': str,
    'end': str,
    'limit': 'PublicLimitCounter',
    'used': 'PublicLimitCounter',
    'reserved': 'PublicLimitCounter',
    'remaining': 'PublicLimitCounter',
}, total=False)

PublicCircuit = TypedDict('PublicCircuit', {
    'state': Literal['closed', 'open', 'half_open'],
    'reason': Literal[None, 'operator', 'provider_unavailable', 'failure_rate', 'reconciliation', 'cost_drift', 'security'],
    'retry_at': Union[str, None],
}, total=False)

ProjectServiceLimits = TypedDict('ProjectServiceLimits', {
    'service': Literal['mail', 'storage', 'domain', 'functions', 'compute', 'backend', 'geo', 'search', 'deploy', 'ai', 'mail_pro', 'telecom'],
    'circuit_gate': Literal['normal', 'paused', 'probe_only'],
    'circuit': 'PublicCircuit',
    'soft_threshold_percent': int,
    'per_request': 'PublicLimitCounter',
    'daily': 'PublicLimitWindow',
    'monthly': 'PublicLimitWindow',
    'observed_at': str,
    'valid_until': str,
}, total=False)

ProjectLimitsCoverage = TypedDict('ProjectLimitsCoverage', {
    'customer_limits': Literal['measured', 'not_configured'],
    'provider_limits': Literal['not_exposed'],
    'preflight_decision': Literal['required_before_execution'],
}, total=False)

ProjectLimits = TypedDict('ProjectLimits', {
    'schema': Literal['galon.api.project-limits.v1'],
    'project_id': str,
    'environment': Literal['test', 'live'],
    'generated_at': str,
    'currency': Literal['USD'],
    'status': Literal['configured', 'not_configured'],
    'source': Literal['galon_budget_guard'],
    'services': List['ProjectServiceLimits'],
    'coverage': 'ProjectLimitsCoverage',
}, total=False)

ProjectEstimateUsage = TypedDict('ProjectEstimateUsage', {
    'mail': Dict[str, Any],
    'storage': Dict[str, Any],
    'domain': Dict[str, Any],
    'functions': Dict[str, Any],
    'compute': Dict[str, Any],
    'backend': Dict[str, Any],
    'geo': Dict[str, Any],
    'search': Dict[str, Any],
}, total=False)

ProjectEstimateRequest = TypedDict('ProjectEstimateRequest', {
    'besoin': str,
    'priorite': Literal['prix', 'simplicite', 'performance', 'souverainete'],
    'volume_mensuel': int,
    'budget_mensuel_usd': int,
    'region': str,
    'usage': 'ProjectEstimateUsage',
}, total=False)

CloudEstimateLine = TypedDict('CloudEstimateLine', {
    'service': Literal['mail', 'storage', 'domain', 'functions', 'compute', 'backend', 'geo', 'search'],
    'product': str,
    'status': Literal['missing_usage', 'quote_required', 'priced'],
    'plan_id': str,
    'requested_usage': Dict[str, int],
    'included_usage': Dict[str, int],
    'monthly_price_cents': Union[int, None],
    'availability': Literal['indisponible', 'pilote', 'beta', 'disponible'],
    'price_status': Literal['validated', 'proposal'],
    'free_tier_eligibility_required': bool,
    'execution_ready': bool,
}, total=False)

CloudEstimate = TypedDict('CloudEstimate', {
    'schema': Literal['galon.cloud.estimate.v1'],
    'catalog_version': str,
    'price_version': str,
    'pricing_fingerprint': str,
    'estimated_at': str,
    'expires_at': str,
    'currency': Literal['USD'],
    'amount_unit': Literal['cent'],
    'tax_status': Literal['no_tax_applied'],
    'overage_policy': Literal['blocked_or_requoted'],
    'status': Literal['priced_ready', 'priced_blocked', 'incomplete'],
    'orientation_fingerprint': str,
    'primary_service': str,
    'declared_monthly_volume': Union[int, None],
    'requested_region': str,
    'lines': List['CloudEstimateLine'],
    'monthly_total_cents': Union[int, None],
    'budget_fit': Literal['unknown', 'within', 'exceeded'],
    'questions': List[str],
    'warnings': List[str],
    'blockers': List[str],
    'activation_seal': str,
    'effects_allowed': Literal[False],
    'execution': Dict[str, Any],
    'fingerprint': str,
}, total=False)

ProjectEstimate = TypedDict('ProjectEstimate', {
    'schema': Literal['galon.api.project-estimate.v1'],
    'project_id': str,
    'environment': Literal['test', 'live'],
    'estimate': 'CloudEstimate',
    'fingerprint': str,
}, total=False)

ProjectPreparationRequest = TypedDict('ProjectPreparationRequest', {
    'estimate': 'ProjectEstimate',
}, total=False)

ProjectPreparationSelection = TypedDict('ProjectPreparationSelection', {
    'service': Literal['mail', 'storage', 'domain', 'functions', 'compute', 'backend', 'geo', 'search'],
    'product': str,
    'plan_id': str,
    'monthly_price_cents': int,
    'requested_usage': Dict[str, int],
}, total=False)

ProjectPreparation = TypedDict('ProjectPreparation', {
    'schema': Literal['galon.api.project-preparation.v1'],
    'project_id': str,
    'environment': Literal['test', 'live'],
    'preparation_id': str,
    'estimate_fingerprint': str,
    'preparation_fingerprint': str,
    'status': Literal['prepared', 'blocked'],
    'monthly_total_cents': int,
    'selections': List['ProjectPreparationSelection'],
    'blockers': List[str],
    'expires_at': str,
    'effects_allowed': Literal[False],
    'executable': Literal[False],
    'approval_required': Literal[True],
    'next_step': str,
    'replayed': bool,
    'fingerprint': str,
}, total=False)

StorageBucketCreate = TypedDict('StorageBucketCreate', {
    'name': str,
    'placement': Literal['global', 'eu', 'africa-west'],
}, total=False)

StorageBucket = TypedDict('StorageBucket', {
    'schema': Literal['galon.object.bucket.v1'],
    'id': str,
    'name': str,
    'placement': Literal['global', 'eu', 'africa-west'],
    'state': Literal['provisioning', 'ready', 'suspended', 'deleting', 'error'],
    'created_at': str,
}, total=False)

StorageJob = TypedDict('StorageJob', {
    'schema': Literal['galon.object.job.v1'],
    'id': str,
    'operation': Literal['bucket.create', 'bucket.delete', 'object.put', 'object.delete'],
    'state': Literal['queued', 'running', 'retrying', 'succeeded', 'failed', 'indeterminate', 'reconciling', 'canceled'],
    'resource_id': str,
    'error_code': Union[str, None],
    'created_at': str,
    'updated_at': str,
}, total=False)

StorageBucketReceipt = TypedDict('StorageBucketReceipt', {
    'schema': Literal['galon.object.operation.v1'],
    'operation_id': str,
    'bucket': 'StorageBucket',
    'job': 'StorageJob',
    'replayed': bool,
}, total=False)

StorageBucketPage = TypedDict('StorageBucketPage', {
    'schema': Literal['galon.object.bucket-page.v1'],
    'items': List['StorageBucket'],
    'next_cursor': Union[str, None],
}, total=False)

StorageObject = TypedDict('StorageObject', {
    'schema': Literal['galon.object.item.v1'],
    'id': str,
    'bucket_id': str,
    'key': str,
    'size_bytes': int,
    'checksum': str,
    'state': Literal['available', 'deleting'],
    'created_at': str,
    'updated_at': str,
}, total=False)

StorageObjectPage = TypedDict('StorageObjectPage', {
    'schema': Literal['galon.object.object-page.v1'],
    'items': List['StorageObject'],
    'next_cursor': Union[str, None],
}, total=False)

StorageBucketDeletion = TypedDict('StorageBucketDeletion', {
    'schema': Literal['galon.object.bucket-deletion.v1'],
    'id': str,
    'state': Literal['deleted'],
    'replayed': bool,
}, total=False)

StorageObjectDeletion = TypedDict('StorageObjectDeletion', {
    'schema': Literal['galon.object.deletion.v1'],
    'object': 'StorageObject',
    'job': 'StorageJob',
    'replayed': bool,
}, total=False)

StorageUploadCreate = TypedDict('StorageUploadCreate', {
    'key': str,
    'size_bytes': int,
    'checksum': str,
}, total=False)

StorageUpload = TypedDict('StorageUpload', {
    'schema': Literal['galon.object.upload.v1'],
    'id': str,
    'bucket_id': str,
    'key': str,
    'size_bytes': int,
    'checksum': str,
    'state': Literal['reserved', 'committed', 'expired'],
    'reservation_expires_at': str,
    'created_at': str,
    'updated_at': str,
}, total=False)

StorageUploadCapability = TypedDict('StorageUploadCapability', {
    'schema': Literal['galon.object.upload-capability.v1'],
    'id': str,
    'method': Literal['PUT'],
    'url': str,
    'headers': Dict[str, Any],
    'expires_at': str,
}, total=False)

StorageUploadCommit = TypedDict('StorageUploadCommit', {
    'schema': Literal['galon.object.upload-commit.v1'],
    'upload': 'StorageUpload',
    'object': 'StorageObject',
    'job': 'StorageJob',
    'replayed': bool,
}, total=False)

StorageUploadReceipt = TypedDict('StorageUploadReceipt', {
    'schema': Literal['galon.object.upload.v1.receipt'],
    'upload': 'StorageUpload',
    'capability': Union['StorageUploadCapability', None],
    'commit': Union['StorageUploadCommit', None],
    'replayed': bool,
}, total=False)

StorageUsage = TypedDict('StorageUsage', {
    'schema': Literal['galon.object.usage.v1'],
    'quota_bytes': int,
    'reserved_bytes': int,
    'committed_bytes': int,
    'pending_deletion_bytes': int,
    'available_bytes': int,
}, total=False)

NextAction = TypedDict('NextAction', {
    'code': Literal['use_valid_api_key', 'add_missing_scope', 'use_full_access_key', 'use_key_of_right_environment', 'sign_in_again', 'check_project_access', 'top_up_balance', 'raise_limit_or_plan', 'raise_app_spend_limit', 'add_and_verify_domain', 'activate_mail_plan', 'choose_plan', 'retry_after_delay', 'check_resource_id', 'fix_request', 'fix_tool_arguments', 'resolve_conflict', 'start_again', 'retry_later', 'request_human_approval', 'await_human_approval', 'connect_app_with_oauth', 'list_tools', 'use_supported_method', 'fix_jsonrpc_message', 'choose_another_url', 'free_bucket_or_change_plan', 'list_actions', 'fix_mcp_request', 'list_resources', 'delete_database', 'connect_github', 'paste_secret_in_console', 'request_secret'],
    'hint': str,
    'docs_url': str,
    'console_url': str,
}, total=False)

Error = TypedDict('Error', {
    'detail': Dict[str, Any],
    'next_action': 'NextAction',
}, total=False)

GeoPlace = Union[List[float], Dict[str, Any], str]

GeoResolvedPlace = TypedDict('GeoResolvedPlace', {
    'input': Literal['coordinates', 'address'],
    'coordinates': List[float],
    'label': Union[str, None],
}, total=False)

GeoFeatureCollection = TypedDict('GeoFeatureCollection', {
    'type': Literal['FeatureCollection'],
    'operation': str,
    'features': List[Dict[str, Any]],
    'attribution': Dict[str, Any],
    'receipt': 'GeoReceipt',
}, total=False)

GeoReceipt = TypedDict('GeoReceipt', {
    'id': str,
    'operation': str,
    'units': int,
    'amount_micro_usd': int,
    'lines': List[Dict[str, Any]],
}, total=False)

GeoRouteRequest = TypedDict('GeoRouteRequest', {
    'profile': Literal['driving', 'walking', 'cycling', 'two_wheeler'],
    'language': Literal['en', 'fr', 'es', 'de', 'pt', 'it', 'ar', 'zh', 'ja', 'ko', 'hi', 'bn', 'ru', 'id', 'sw', 'ha', 'yo'],
    'waypoints': List['GeoPlace'],
}, total=False)

GeoMatrixRequest = TypedDict('GeoMatrixRequest', {
    'profile': Literal['driving', 'walking', 'cycling', 'two_wheeler'],
    'sources': List['GeoPlace'],
    'destinations': List['GeoPlace'],
}, total=False)

GeoMatrix = TypedDict('GeoMatrix', {
    'object': Literal['geo_matrix'],
    'profile': Literal['driving', 'walking', 'cycling', 'two_wheeler'],
    'sources': List['GeoResolvedPlace'],
    'destinations': List['GeoResolvedPlace'],
    'durations_s': List[List[Union[int, None]]],
    'distances_m': List[List[Union[int, None]]],
    'attribution': Dict[str, Any],
    'receipt': 'GeoReceipt',
}, total=False)

GeoIsochroneRequest = TypedDict('GeoIsochroneRequest', {
    'profile': Literal['driving', 'walking', 'cycling', 'two_wheeler'],
    'center': 'GeoPlace',
    'minutes': List[int],
    'meters': List[int],
}, total=False)

BrowserKey = TypedDict('BrowserKey', {
    'id': str,
    'type': Literal['browser'],
    'api_key': str,
    'prefix': str,
    'name': Union[str, None],
    'environment': Literal['test', 'live'],
    'scopes': List[str],
    'origins': List[str],
    'daily_cap': int,
    'status': Literal['active', 'revoquee'],
    'created_at': str,
}, total=False)

BrowserKeyList = TypedDict('BrowserKeyList', {
    'browser_keys': List['BrowserKey'],
    'scopes': List[str],
    'limits': Dict[str, Any],
}, total=False)

BrowserKeyCreate = TypedDict('BrowserKeyCreate', {
    'origins': List[str],
    'scopes': List[Literal['geo:geocode', 'geo:route', 'geo:maps']],
    'daily_cap': int,
    'name': str,
    'environment': Literal['test', 'live'],
}, total=False)

BrowserKeyUpdate = TypedDict('BrowserKeyUpdate', {
    'origins': List[str],
    'daily_cap': int,
    'name': str,
}, total=False)

CrawlErrorsResponse = TypedDict('CrawlErrorsResponse', {
    'success': Literal[True],
    'errors': List[Dict[str, Any]],
    'robotsBlocked': List[str],
}, total=False)

CrawlFormat = Literal['markdown', 'html', 'rawHtml', 'links']

CrawlScrapeOptions = TypedDict('CrawlScrapeOptions', {
    'formats': List['CrawlFormat'],
    'onlyMainContent': bool,
    'includeTags': List[str],
    'excludeTags': List[str],
    'timeout': int,
    'waitFor': int,
    'actions': List[Any],
    'removeBase64Images': bool,
    'blockAds': bool,
    'storeInCache': bool,
    'maxAge': int,
    'proxy': Literal['basic', 'auto'],
}, total=False)

CrawlScrapeRequest = Any

CrawlMetadata = TypedDict('CrawlMetadata', {
    'title': str,
    'description': str,
    'language': str,
    'canonicalURL': str,
    'ogImage': str,
    'sourceURL': str,
    'url': str,
    'statusCode': int,
    'contentType': str,
}, total=False)

CrawlPage = TypedDict('CrawlPage', {
    'markdown': str,
    'html': str,
    'rawHtml': str,
    'links': List[str],
    'metadata': 'CrawlMetadata',
}, total=False)

CrawlScrapeResponse = TypedDict('CrawlScrapeResponse', {
    'success': Literal[True],
    'data': 'CrawlPage',
    'warning': str,
    'warnings': List[str],
}, total=False)

CrawlMapRequest = TypedDict('CrawlMapRequest', {
    'url': str,
    'search': str,
    'limit': int,
    'includeSubdomains': bool,
    'ignoreSitemap': bool,
    'sitemapOnly': bool,
    'sitemap': Literal['include', 'skip', 'only'],
    'timeout': int,
    'ignoreQueryParameters': bool,
}, total=False)

CrawlMapResponse = TypedDict('CrawlMapResponse', {
    'success': Literal[True],
    'links': List[Dict[str, Any]],
    'warning': str,
    'warnings': List[str],
}, total=False)

CrawlStartRequest = TypedDict('CrawlStartRequest', {
    'url': str,
    'limit': int,
    'maxDepth': int,
    'maxDiscoveryDepth': int,
    'includePaths': List[str],
    'excludePaths': List[str],
    'crawlEntireDomain': bool,
    'allowBackwardLinks': bool,
    'allowSubdomains': bool,
    'allowExternalLinks': bool,
    'ignoreSitemap': bool,
    'sitemap': Literal['include', 'skip', 'only'],
    'ignoreQueryParameters': bool,
    'delay': float,
    'maxConcurrency': int,
    'scrapeOptions': 'CrawlScrapeOptions',
    'webhook': Any,
    'prompt': str,
}, total=False)

CrawlStartResponse = TypedDict('CrawlStartResponse', {
    'success': Literal[True],
    'id': str,
    'url': str,
    'warning': str,
    'warnings': List[str],
}, total=False)

CrawlStatusResponse = TypedDict('CrawlStatusResponse', {
    'success': Literal[True],
    'status': Literal['scraping', 'completed', 'failed', 'cancelled'],
    'id': str,
    'total': int,
    'completed': int,
    'creditsUsed': int,
    'expiresAt': str,
    'next': str,
    'data': List['CrawlPage'],
    'error': str,
    'code': str,
}, total=False)

CrawlCancelResponse = TypedDict('CrawlCancelResponse', {
    'success': Literal[True],
    'status': Literal['scraping', 'completed', 'failed', 'cancelled'],
}, total=False)

CrawlError = TypedDict('CrawlError', {
    'success': Literal[False],
    'error': str,
    'code': str,
    'detail': Dict[str, Any],
}, total=False)

SuppressionsCreateRequest = TypedDict('SuppressionsCreateRequest', {
    'emails': List[str],
}, total=False)

SuppressionsCreateResponse = Dict[str, Any]

SuppressionsListResponse = Dict[str, Any]

SuppressionsRemoveResponse = Dict[str, Any]

ReceivedEmailsListResponse = Dict[str, Any]

ReceivedEmailsGetResponse = Dict[str, Any]

ReceivedEmailsAttachmentsResponse = Dict[str, Any]

ReceivedEmailsForwardRequest = TypedDict('ReceivedEmailsForwardRequest', {
    'to': List[str],
    'from': str,
    'note': str,
}, total=False)

ReceivedEmailsForwardResponse = Dict[str, Any]

ReceivingDomainsCreateRequest = TypedDict('ReceivingDomainsCreateRequest', {
    'domain': str,
}, total=False)

ReceivingDomainsCreateResponse = Dict[str, Any]

ReceivingDomainsListResponse = Dict[str, Any]

ReceivingDomainsGetResponse = Dict[str, Any]

ReceivingDomainsUpdateRequest = TypedDict('ReceivingDomainsUpdateRequest', {
    'enabled': bool,
}, total=False)

ReceivingDomainsUpdateResponse = Dict[str, Any]

ReceivingDomainsRemoveResponse = Dict[str, Any]

ReceivingDomainsRulesResponse = Dict[str, Any]

ReceivingDomainsCreateRuleRequest = TypedDict('ReceivingDomainsCreateRuleRequest', {
    'address': str,
    'forward_to': str,
    'from': str,
}, total=False)

ReceivingDomainsCreateRuleResponse = Dict[str, Any]

AiChatRequest = TypedDict('AiChatRequest', {
    'model': str,
    'messages': List[Dict[str, Any]],
    'max_tokens': int,
    'temperature': float,
    'top_p': float,
    'stop': Any,
    'stream': bool,
    'seed': int,
    'tools': List[Dict[str, Any]],
    'tool_choice': Any,
    'response_format': Dict[str, Any],
}, total=False)

AiChatResponse = Dict[str, Any]

AiModelsResponse = Dict[str, Any]

AiEmbeddingsRequest = TypedDict('AiEmbeddingsRequest', {
    'model': str,
    'input': Any,
    'encoding_format': Literal['float', 'base64'],
}, total=False)

AiEmbeddingsResponse = Dict[str, Any]

BucketsAccessResponse = Dict[str, Any]

BucketsSetAccessRequest = TypedDict('BucketsSetAccessRequest', {
    'public': bool,
    'confirm': Literal['allow', 'disallow'],
}, total=False)

BucketsSetAccessResponse = Dict[str, Any]

ObjectsVersionsResponse = Dict[str, Any]

ObjectsRestoreResponse = Dict[str, Any]

ObjectsLinkRequest = TypedDict('ObjectsLinkRequest', {
    'expires_in': int,
    'disposition': Literal['attachment', 'inline'],
}, total=False)

ObjectsLinkResponse = Dict[str, Any]

StorageUsageHistoryResponse = Dict[str, Any]

StorageTierResponse = Dict[str, Any]

StorageChangeTierRequest = TypedDict('StorageChangeTierRequest', {
    'tier_id': str,
}, total=False)

StorageChangeTierResponse = Dict[str, Any]

DeploymentsCreateRequest = TypedDict('DeploymentsCreateRequest', {
    'intention': Dict[str, Any],
    'expires_at': str,
}, total=False)

DeploymentsCreateResponse = TypedDict('DeploymentsCreateResponse', {
    'wait': Dict[str, Any],
}, total=False)

DeploymentsListResponse = Dict[str, Any]

DeploymentsGetResponse = Dict[str, Any]

DeploymentsResumeResponse = Dict[str, Any]

DeploymentsBuildLogsResponse = Dict[str, Any]

DeployRuntimeLogsResponse = Dict[str, Any]

DeployEnvResponse = Dict[str, Any]

ProductionPlansResponse = Dict[str, Any]

ProductionStatusResponse = Dict[str, Any]

ProductionChoosePlanRequest = TypedDict('ProductionChoosePlanRequest', {
    'plan_id': str,
}, total=False)

ProductionChoosePlanResponse = Dict[str, Any]

ProductionAddDomainRequest = TypedDict('ProductionAddDomainRequest', {
    'domain': str,
}, total=False)

ProductionAddDomainResponse = Dict[str, Any]

ProductionVerifyDomainResponse = Dict[str, Any]

ProductionRemoveDomainResponse = Dict[str, Any]

ProductionPromoteRequest = TypedDict('ProductionPromoteRequest', {
    'journey_id': str,
}, total=False)

ProductionPromoteResponse = Dict[str, Any]

ProductionRollbackResponse = Dict[str, Any]

__component_models__ = ['ProjectCreate', 'KeyCreate', 'ApiKeyMetadata', 'ApiKeyCreateResponse', 'ApiKeyWarning', 'ScopeNotAvailableError', 'ApiKeyListResponse', 'ApiKeyResponse', 'JobCreate', 'Job', 'EmailJob', 'JobResponse', 'JobListResponse', 'JobCancelResponse', 'JobSubmissionIdempotency', 'JobSubmissionResponse', 'Tool', 'ToolCatalogResponse', 'ToolUnavailable', 'BuildCreate', 'BuildResponse', 'BuildCreateResponse', 'Artifact', 'Event', 'ArtifactListResponse', 'MailSend', 'MailBatch', 'EmailResponse', 'EmailUpdate', 'EmailUpdateResponse', 'EmailSendResponse', 'EmailBatchItem', 'EmailBatchResponse', 'EmailJournalStatus', 'EmailJournalEvent', 'EmailJournalEntry', 'EmailJournalListResponse', 'EmailMetricsRates', 'EmailMetricsCounters', 'EmailMetricsDay', 'EmailMetricsResponse', 'ContactPropertyValue', 'ContactProperties', 'ContactPropertiesPatch', 'ContactCreate', 'ContactUpdate', 'Contact', 'ContactListResponse', 'ContactDeleteResponse', 'SegmentCreate', 'Segment', 'SegmentListResponse', 'SegmentDeleteResponse', 'TopicCreate', 'TopicUpdate', 'Topic', 'TopicListResponse', 'TopicDeleteResponse', 'TemplateVariable', 'TemplateCreate', 'TemplateUpdate', 'Template', 'TemplateListResponse', 'TemplateVersion', 'TemplatePublishResponse', 'TemplateDeleteResponse', 'MailDomainBimi', 'MailDomainRecord', 'MailDomain', 'MailDomainCreate', 'MailDomainUpdate', 'MailDomainListResponse', 'MailDomainDeleteResponse', 'DomainClaim', 'MailPlan', 'MailPricingProduct', 'MailPricing', 'MailOnboardingAnswer', 'PaymentMethods', 'UsageSpend', 'MailCancellation', 'BillingSubscription', 'BillingDetails', 'Invoice', 'Budget', 'PaymentMethodCard', 'Pricing', 'SalesContact', 'JobType', 'BounceReason', 'MailDeliverability', 'MailDeliverabilityWindow', 'MailDeliverabilityProvider', 'MailDeliverabilityRecommendation', 'MailCheckout', 'MailSubscription', 'MailFreeEntitlement', 'FreeTierLimit', 'FreeTier', 'DomainLookup', 'DomainPortfolioItem', 'DomainQuote', 'DomainOrder', 'DomainNotice', 'DomainNoticeUpdate', 'DomainRefundRequest', 'DomainCheckout', 'Money', 'DomainRegistryData', 'DomainTransferClientSteps', 'DomainTransferQuoteInput', 'DomainTransferLegacyInput', 'DomainRenewQuoteInput', 'DomainRenewLegacyInput', 'DomainRestoreQuoteInput', 'DomainRestoreLegacyInput', 'DomainAction', 'DomainTransferAction', 'DomainTransferQuoteAction', 'DomainTransferLegacyAction', 'DomainRenewAction', 'DomainRenewQuoteAction', 'DomainRenewLegacyAction', 'DomainRestoreAction', 'DomainRestoreQuoteAction', 'DomainRestoreLegacyAction', 'DomainUpdateAction', 'DomainDnsAction', 'DomainConnectAction', 'WebhookCreate', 'WebhookUpdate', 'WebhookEndpoint', 'WebhookCreateResponse', 'WebhookRotateSecretResponse', 'WebhookResponse', 'WebhookListResponse', 'WebhookDelivery', 'WebhookDeliveryListResponse', 'WebhookDeliveryResponse', 'EmailValidationRequest', 'EmailValidation', 'EmailValidationList', 'ProjectCostService', 'ProjectCostCoverage', 'ProjectCosts', 'ProjectMeteringLine', 'ProjectMeteringCoverage', 'ProjectMetering', 'PublicLimitCounter', 'PublicLimitWindow', 'PublicCircuit', 'ProjectServiceLimits', 'ProjectLimitsCoverage', 'ProjectLimits', 'ProjectEstimateUsage', 'ProjectEstimateRequest', 'CloudEstimateLine', 'CloudEstimate', 'ProjectEstimate', 'ProjectPreparationRequest', 'ProjectPreparationSelection', 'ProjectPreparation', 'StorageBucketCreate', 'StorageBucket', 'StorageJob', 'StorageBucketReceipt', 'StorageBucketPage', 'StorageObject', 'StorageObjectPage', 'StorageBucketDeletion', 'StorageObjectDeletion', 'StorageUploadCreate', 'StorageUpload', 'StorageUploadCapability', 'StorageUploadCommit', 'StorageUploadReceipt', 'StorageUsage', 'NextAction', 'Error', 'GeoPlace', 'GeoResolvedPlace', 'GeoFeatureCollection', 'GeoReceipt', 'GeoRouteRequest', 'GeoMatrixRequest', 'GeoMatrix', 'GeoIsochroneRequest', 'BrowserKey', 'BrowserKeyList', 'BrowserKeyCreate', 'BrowserKeyUpdate', 'CrawlErrorsResponse', 'CrawlFormat', 'CrawlScrapeOptions', 'CrawlScrapeRequest', 'CrawlMetadata', 'CrawlPage', 'CrawlScrapeResponse', 'CrawlMapRequest', 'CrawlMapResponse', 'CrawlStartRequest', 'CrawlStartResponse', 'CrawlStatusResponse', 'CrawlCancelResponse', 'CrawlError']
__route_models__ = ['SuppressionsCreateRequest', 'SuppressionsCreateResponse', 'SuppressionsListResponse', 'SuppressionsRemoveResponse', 'ReceivedEmailsListResponse', 'ReceivedEmailsGetResponse', 'ReceivedEmailsAttachmentsResponse', 'ReceivedEmailsForwardRequest', 'ReceivedEmailsForwardResponse', 'ReceivingDomainsCreateRequest', 'ReceivingDomainsCreateResponse', 'ReceivingDomainsListResponse', 'ReceivingDomainsGetResponse', 'ReceivingDomainsUpdateRequest', 'ReceivingDomainsUpdateResponse', 'ReceivingDomainsRemoveResponse', 'ReceivingDomainsRulesResponse', 'ReceivingDomainsCreateRuleRequest', 'ReceivingDomainsCreateRuleResponse', 'AiChatRequest', 'AiChatResponse', 'AiModelsResponse', 'AiEmbeddingsRequest', 'AiEmbeddingsResponse', 'BucketsAccessResponse', 'BucketsSetAccessRequest', 'BucketsSetAccessResponse', 'ObjectsVersionsResponse', 'ObjectsRestoreResponse', 'ObjectsLinkRequest', 'ObjectsLinkResponse', 'StorageUsageHistoryResponse', 'StorageTierResponse', 'StorageChangeTierRequest', 'StorageChangeTierResponse', 'DeploymentsCreateRequest', 'DeploymentsCreateResponse', 'DeploymentsListResponse', 'DeploymentsGetResponse', 'DeploymentsResumeResponse', 'DeploymentsBuildLogsResponse', 'DeployRuntimeLogsResponse', 'DeployEnvResponse', 'ProductionPlansResponse', 'ProductionStatusResponse', 'ProductionChoosePlanRequest', 'ProductionChoosePlanResponse', 'ProductionAddDomainRequest', 'ProductionAddDomainResponse', 'ProductionVerifyDomainResponse', 'ProductionRemoveDomainResponse', 'ProductionPromoteRequest', 'ProductionPromoteResponse', 'ProductionRollbackResponse']
__all__ = __component_models__ + __route_models__
