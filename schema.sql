
CREATE TABLE users (
	status VARCHAR(20) DEFAULT 'PENDING_VERIFICATION' NOT NULL, 
	timezone VARCHAR(64) NOT NULL, 
	terms_accepted_at TIMESTAMP WITH TIME ZONE, 
	paused_at TIMESTAMP WITH TIME ZONE, 
	deletion_requested_at TIMESTAMP WITH TIME ZONE, 
	last_login_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_users PRIMARY KEY (id), 
	CONSTRAINT ck_users_enum_userstatus CHECK (status IN ('PENDING_VERIFICATION', 'ACTIVE', 'PAUSED', 'RECOVERY_REQUIRED', 'DELETION_PENDING', 'DELETED'))
);

CREATE INDEX ix_users_status ON users (status);


CREATE TABLE banks (
	code VARCHAR(40) NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	short_name VARCHAR(80) NOT NULL, 
	status VARCHAR(20) DEFAULT 'PLANNED' NOT NULL, 
	country_code VARCHAR(2) NOT NULL, 
	supports_email_statements BOOLEAN DEFAULT false NOT NULL, 
	supported_account_types JSONB NOT NULL, 
	forwarding_instructions TEXT, 
	support_message TEXT, 
	last_verified_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_banks PRIMARY KEY (id), 
	CONSTRAINT ck_banks_enum_bankstatus CHECK (status IN ('ACTIVE', 'PARTIALLY_SUPPORTED', 'TEMPORARILY_DEGRADED', 'DISABLED', 'PLANNED'))
);

CREATE INDEX ix_banks_status ON banks (status);

CREATE UNIQUE INDEX ix_banks_code ON banks (code);


CREATE TABLE bank_account_types (
	code VARCHAR(64) NOT NULL, 
	display_name VARCHAR(120) NOT NULL, 
	description TEXT, 
	eligible_for_mvp BOOLEAN DEFAULT true NOT NULL, 
	active BOOLEAN DEFAULT true NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_bank_account_types PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_bank_account_types_code ON bank_account_types (code);


CREATE TABLE categories (
	code VARCHAR(80) NOT NULL, 
	display_name VARCHAR(120) NOT NULL, 
	description TEXT, 
	parent_category_id UUID, 
	status VARCHAR(8) DEFAULT 'ACTIVE' NOT NULL, 
	display_order INTEGER DEFAULT 0 NOT NULL, 
	is_special BOOLEAN DEFAULT false NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_categories PRIMARY KEY (id), 
	CONSTRAINT fk_categories_parent_category_id_categories FOREIGN KEY(parent_category_id) REFERENCES categories (id) ON DELETE SET NULL, 
	CONSTRAINT ck_categories_enum_categorystatus CHECK (status IN ('ACTIVE', 'INACTIVE', 'REPLACED'))
);

CREATE UNIQUE INDEX ix_categories_code ON categories (code);

CREATE INDEX ix_categories_parent_category_id ON categories (parent_category_id);

CREATE INDEX ix_categories_status ON categories (status);


CREATE TABLE reports (
	user_id UUID NOT NULL, 
	monthly_period_id UUID NOT NULL, 
	current_version_id UUID, 
	status VARCHAR(18) DEFAULT 'DRAFT' NOT NULL, 
	completeness_status VARCHAR(8) NOT NULL, 
	payment_status VARCHAR(12) DEFAULT 'NOT_REQUIRED' NOT NULL, 
	delivery_status VARCHAR(11) DEFAULT 'NOT_STARTED' NOT NULL, 
	first_generated_at TIMESTAMP WITH TIME ZONE, 
	last_generated_at TIMESTAMP WITH TIME ZONE, 
	first_delivered_at TIMESTAMP WITH TIME ZONE, 
	last_delivered_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_reports PRIMARY KEY (id), 
	CONSTRAINT uq_report_period UNIQUE (monthly_period_id), 
	CONSTRAINT ck_reports_enum_reportstatus CHECK (status IN ('DRAFT', 'READY_FOR_PAYMENT', 'PAYMENT_FAILED', 'READY_FOR_DELIVERY', 'DELIVERING', 'DELIVERED', 'UPDATED', 'DELIVERY_FAILED', 'DELETION_PENDING', 'DELETED')), 
	CONSTRAINT ck_reports_enum_completenessstatus CHECK (completeness_status IN ('NO_DATA', 'PARTIAL', 'COMPLETE')), 
	CONSTRAINT ck_reports_enum_summarypaymentstatus CHECK (payment_status IN ('NOT_REQUIRED', 'PENDING', 'PROCESSING', 'FAILED', 'PAID', 'VOIDED', 'REFUNDED')), 
	CONSTRAINT ck_reports_enum_summarydeliverystatus CHECK (delivery_status IN ('NOT_STARTED', 'PROCESSING', 'DELIVERED', 'FAILED'))
);

CREATE INDEX ix_reports_user_id ON reports (user_id);

CREATE INDEX ix_reports_status ON reports (status);

CREATE INDEX ix_reports_monthly_period_id ON reports (monthly_period_id);

CREATE INDEX ix_reports_current_version_id ON reports (current_version_id);


CREATE TABLE report_versions (
	report_id UUID NOT NULL, 
	period_consolidation_id UUID NOT NULL, 
	version_number INTEGER NOT NULL, 
	status VARCHAR(10) DEFAULT 'GENERATING' NOT NULL, 
	generation_reason VARCHAR(23) NOT NULL, 
	completeness_status VARCHAR(8) NOT NULL, 
	identified_spending_total NUMERIC(18, 2) DEFAULT 0 NOT NULL, 
	pending_transfer_total NUMERIC(18, 2) DEFAULT 0 NOT NULL, 
	movement_count INTEGER DEFAULT 0 NOT NULL, 
	statement_count INTEGER DEFAULT 0 NOT NULL, 
	primary_category_id UUID, 
	html_content_reference VARCHAR(512), 
	pdf_storage_key VARCHAR(512), 
	pdf_checksum VARCHAR(64), 
	generated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	published_at TIMESTAMP WITH TIME ZONE, 
	superseded_at TIMESTAMP WITH TIME ZONE, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_report_versions PRIMARY KEY (id), 
	CONSTRAINT uq_report_version_number UNIQUE (report_id, version_number), 
	CONSTRAINT ck_report_versions_enum_reportversionstatus CHECK (status IN ('GENERATING', 'GENERATED', 'CURRENT', 'SUPERSEDED', 'FAILED', 'DELETED')), 
	CONSTRAINT ck_report_versions_enum_reportgenerationreason CHECK (generation_reason IN ('INITIAL_PARTIAL_REPORT', 'INITIAL_COMPLETE_REPORT', 'LATE_STATEMENT', 'USER_CORRECTION', 'TRANSFER_CONFIRMATION', 'RULE_RECLASSIFICATION', 'STATEMENT_REPLACEMENT', 'TECHNICAL_REGENERATION')), 
	CONSTRAINT ck_report_versions_enum_completenessstatus CHECK (completeness_status IN ('NO_DATA', 'PARTIAL', 'COMPLETE'))
);

CREATE UNIQUE INDEX uq_report_one_current_version ON report_versions (report_id) WHERE status = 'CURRENT';

CREATE INDEX ix_report_versions_period_consolidation_id ON report_versions (period_consolidation_id);

CREATE INDEX ix_report_versions_status ON report_versions (status);

CREATE INDEX ix_report_versions_report_id ON report_versions (report_id);

CREATE INDEX ix_report_versions_primary_category_id ON report_versions (primary_category_id);


CREATE TABLE billing_plans (
	code VARCHAR(80) NOT NULL, 
	display_name VARCHAR(120) NOT NULL, 
	status VARCHAR(8) DEFAULT 'ACTIVE' NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	price_per_delivered_report NUMERIC(18, 2) NOT NULL, 
	maximum_accounts INTEGER, 
	effective_from TIMESTAMP WITH TIME ZONE NOT NULL, 
	effective_until TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_billing_plans PRIMARY KEY (id), 
	CONSTRAINT ck_billing_plans_enum_planstatus CHECK (status IN ('ACTIVE', 'INACTIVE', 'REPLACED'))
);

CREATE UNIQUE INDEX ix_billing_plans_code ON billing_plans (code);

CREATE INDEX ix_billing_plans_status ON billing_plans (status);


CREATE TABLE subscriptions (
	user_id UUID NOT NULL, 
	billing_plan_id UUID NOT NULL, 
	status VARCHAR(23) DEFAULT 'PENDING_PAYMENT_METHOD' NOT NULL, 
	provider_customer_id VARCHAR(255), 
	default_payment_method_id UUID, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	payment_action_required_at TIMESTAMP WITH TIME ZONE, 
	paused_at TIMESTAMP WITH TIME ZONE, 
	cancelled_at TIMESTAMP WITH TIME ZONE, 
	ended_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_subscriptions PRIMARY KEY (id), 
	CONSTRAINT ck_subscriptions_enum_subscriptionstatus CHECK (status IN ('PENDING_PAYMENT_METHOD', 'ACTIVE', 'PAYMENT_ACTION_REQUIRED', 'PAUSED', 'CANCELLED', 'ENDED'))
);

CREATE INDEX ix_subscriptions_billing_plan_id ON subscriptions (billing_plan_id);

CREATE INDEX ix_subscriptions_provider_customer_id ON subscriptions (provider_customer_id);

CREATE UNIQUE INDEX uq_subscription_active_user ON subscriptions (user_id) WHERE status NOT IN ('ENDED');

CREATE INDEX ix_subscriptions_status ON subscriptions (status);

CREATE INDEX ix_subscriptions_default_payment_method_id ON subscriptions (default_payment_method_id);

CREATE INDEX ix_subscriptions_user_id ON subscriptions (user_id);


CREATE TABLE payment_method_references (
	user_id UUID NOT NULL, 
	subscription_id UUID NOT NULL, 
	provider VARCHAR(80) NOT NULL, 
	provider_payment_method_id VARCHAR(255) NOT NULL, 
	payment_method_type VARCHAR(21) NOT NULL, 
	brand VARCHAR(80), 
	last_four_digits VARCHAR(4), 
	expiration_month SMALLINT, 
	expiration_year SMALLINT, 
	status VARCHAR(20) DEFAULT 'PENDING_VERIFICATION' NOT NULL, 
	is_default BOOLEAN DEFAULT false NOT NULL, 
	verified_at TIMESTAMP WITH TIME ZONE, 
	last_successful_use_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_payment_method_references PRIMARY KEY (id), 
	CONSTRAINT ck_payment_method_references_enum_paymentmethodtype CHECK (payment_method_type IN ('CARD', 'BANK_MANDATE', 'OTHER_PROVIDER_METHOD')), 
	CONSTRAINT ck_payment_method_references_enum_paymentmethodstatus CHECK (status IN ('PENDING_VERIFICATION', 'ACTIVE', 'EXPIRED', 'REJECTED', 'REVOKED', 'DELETED'))
);

CREATE UNIQUE INDEX uq_payment_method_one_default ON payment_method_references (subscription_id) WHERE is_default = true AND status = 'ACTIVE';

CREATE INDEX ix_payment_method_references_subscription_id ON payment_method_references (subscription_id);

CREATE INDEX ix_payment_method_references_status ON payment_method_references (status);

CREATE UNIQUE INDEX ix_payment_method_references_provider_payment_method_id ON payment_method_references (provider_payment_method_id);

CREATE INDEX ix_payment_method_references_user_id ON payment_method_references (user_id);


CREATE TABLE data_retention_policies (
	data_type VARCHAR(100) NOT NULL, 
	retention_duration VARCHAR(80) NOT NULL, 
	retention_trigger VARCHAR(100) NOT NULL, 
	deletion_method VARCHAR(100) NOT NULL, 
	legal_hold_allowed BOOLEAN DEFAULT true NOT NULL, 
	status VARCHAR(8) DEFAULT 'ACTIVE' NOT NULL, 
	effective_from TIMESTAMP WITH TIME ZONE NOT NULL, 
	effective_until TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_data_retention_policies PRIMARY KEY (id), 
	CONSTRAINT ck_data_retention_policies_enum_retentionpolicystatus CHECK (status IN ('ACTIVE', 'INACTIVE', 'REPLACED'))
);

CREATE INDEX ix_data_retention_policies_status ON data_retention_policies (status);

CREATE INDEX ix_data_retention_policies_data_type ON data_retention_policies (data_type);


CREATE TABLE outbox_events (
	event_type VARCHAR(120) NOT NULL, 
	aggregate_type VARCHAR(80) NOT NULL, 
	aggregate_id UUID NOT NULL, 
	payload_safe JSONB NOT NULL, 
	status VARCHAR(16) DEFAULT 'PENDING' NOT NULL, 
	available_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	published_at TIMESTAMP WITH TIME ZONE, 
	attempt_count INTEGER DEFAULT 0 NOT NULL, 
	last_error_code VARCHAR(100), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_outbox_events PRIMARY KEY (id), 
	CONSTRAINT ck_outbox_events_enum_outboxstatus CHECK (status IN ('PENDING', 'PUBLISHING', 'PUBLISHED', 'FAILED_RETRYABLE', 'FAILED_FINAL'))
);

CREATE INDEX ix_outbox_events_event_type ON outbox_events (event_type);

CREATE INDEX ix_outbox_events_status ON outbox_events (status);

CREATE INDEX ix_outbox_events_aggregate_type ON outbox_events (aggregate_type);

CREATE INDEX ix_outbox_dispatch ON outbox_events (status, available_at);

CREATE INDEX ix_outbox_events_aggregate_id ON outbox_events (aggregate_id);


CREATE TABLE system_job_executions (
	job_type VARCHAR(120) NOT NULL, 
	scheduled_for TIMESTAMP WITH TIME ZONE NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	status VARCHAR(16) DEFAULT 'SCHEDULED' NOT NULL, 
	task_id VARCHAR(255), 
	processed_count INTEGER DEFAULT 0 NOT NULL, 
	success_count INTEGER DEFAULT 0 NOT NULL, 
	failure_count INTEGER DEFAULT 0 NOT NULL, 
	error_summary_safe TEXT, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_system_job_executions PRIMARY KEY (id), 
	CONSTRAINT ck_system_job_executions_enum_systemjobstatus CHECK (status IN ('SCHEDULED', 'STARTED', 'SUCCEEDED', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'INTERRUPTED'))
);

CREATE INDEX ix_system_job_executions_job_type ON system_job_executions (job_type);

CREATE INDEX ix_system_job_executions_task_id ON system_job_executions (task_id);

CREATE INDEX ix_system_job_executions_status ON system_job_executions (status);


CREATE TABLE user_emails (
	user_id UUID NOT NULL, 
	email_address VARCHAR(320) NOT NULL, 
	normalized_address VARCHAR(320) NOT NULL, 
	email_type VARCHAR(8) NOT NULL, 
	status VARCHAR(20) DEFAULT 'PENDING_VERIFICATION' NOT NULL, 
	verified_at TIMESTAMP WITH TIME ZONE, 
	verification_requested_at TIMESTAMP WITH TIME ZONE, 
	last_delivery_at TIMESTAMP WITH TIME ZONE, 
	last_bounce_at TIMESTAMP WITH TIME ZONE, 
	bounce_type VARCHAR(32), 
	replaced_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_user_emails PRIMARY KEY (id), 
	CONSTRAINT fk_user_emails_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_user_emails_enum_emailtype CHECK (email_type IN ('PRIMARY', 'RECOVERY')), 
	CONSTRAINT ck_user_emails_enum_emailstatus CHECK (status IN ('PENDING_VERIFICATION', 'VERIFIED', 'DELIVERY_WARNING', 'UNAVAILABLE', 'REPLACED', 'DELETED'))
);

CREATE UNIQUE INDEX uq_primary_email_globally_active ON user_emails (normalized_address) WHERE email_type = 'PRIMARY' AND status NOT IN ('REPLACED', 'DELETED');

CREATE INDEX ix_user_emails_normalized_address ON user_emails (normalized_address);

CREATE UNIQUE INDEX uq_user_email_one_primary_active ON user_emails (user_id) WHERE email_type = 'PRIMARY' AND status NOT IN ('REPLACED', 'DELETED');

CREATE INDEX ix_user_emails_status ON user_emails (status);

CREATE UNIQUE INDEX uq_user_email_one_recovery_active ON user_emails (user_id) WHERE email_type = 'RECOVERY' AND status NOT IN ('REPLACED', 'DELETED');

CREATE INDEX ix_user_emails_user_id ON user_emails (user_id);

CREATE INDEX ix_user_emails_email_type ON user_emails (email_type);


CREATE TABLE sessions (
	user_id UUID NOT NULL, 
	token_hash VARCHAR(255) NOT NULL, 
	status VARCHAR(18) DEFAULT 'ACTIVE' NOT NULL, 
	device_name VARCHAR(120), 
	browser_name VARCHAR(80), 
	operating_system VARCHAR(80), 
	ip_address VARCHAR(64), 
	approximate_location VARCHAR(160), 
	last_activity_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	revocation_reason VARCHAR(120), 
	sensitive_verification_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_sessions PRIMARY KEY (id), 
	CONSTRAINT fk_sessions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_sessions_enum_sessionstatus CHECK (status IN ('ACTIVE', 'EXPIRED', 'REVOKED', 'CLOSED_BY_USER', 'CLOSED_BY_SECURITY'))
);

CREATE INDEX ix_sessions_user_id ON sessions (user_id);

CREATE UNIQUE INDEX ix_sessions_token_hash ON sessions (token_hash);

CREATE INDEX ix_sessions_status ON sessions (status);


CREATE TABLE login_attempts (
	email_address_normalized VARCHAR(320) NOT NULL, 
	user_id UUID, 
	ip_address VARCHAR(64), 
	result VARCHAR(20) NOT NULL, 
	failure_reason VARCHAR(120), 
	attempted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_login_attempts PRIMARY KEY (id), 
	CONSTRAINT fk_login_attempts_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	CONSTRAINT ck_login_attempts_enum_loginattemptresult CHECK (result IN ('CODE_REQUESTED', 'CODE_VERIFIED', 'INVALID_CODE', 'EXPIRED_CODE', 'MAX_ATTEMPTS_REACHED', 'ACCOUNT_PAUSED', 'ACCOUNT_DELETED', 'RATE_LIMITED'))
);

CREATE INDEX ix_login_attempts_result ON login_attempts (result);

CREATE INDEX ix_login_attempts_email_address_normalized ON login_attempts (email_address_normalized);

CREATE INDEX ix_login_attempts_ip_address ON login_attempts (ip_address);

CREATE INDEX ix_login_attempts_user_id ON login_attempts (user_id);


CREATE TABLE bank_accounts (
	user_id UUID NOT NULL, 
	bank_id UUID NOT NULL, 
	declared_account_type_id UUID, 
	detected_account_type_id UUID, 
	custom_name VARCHAR(120), 
	partial_identifier VARCHAR(32), 
	status VARCHAR(24) DEFAULT 'PENDING_FIRST_STATEMENT' NOT NULL, 
	confirmation_status VARCHAR(21) DEFAULT 'UNCONFIRMED' NOT NULL, 
	first_expected_period DATE, 
	last_expected_period DATE, 
	first_statement_received_at TIMESTAMP WITH TIME ZONE, 
	last_statement_received_at TIMESTAMP WITH TIME ZONE, 
	confirmed_at TIMESTAMP WITH TIME ZONE, 
	paused_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_bank_accounts PRIMARY KEY (id), 
	CONSTRAINT fk_bank_accounts_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_bank_accounts_bank_id_banks FOREIGN KEY(bank_id) REFERENCES banks (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_bank_accounts_declared_account_type_id_bank_account_types FOREIGN KEY(declared_account_type_id) REFERENCES bank_account_types (id) ON DELETE SET NULL, 
	CONSTRAINT fk_bank_accounts_detected_account_type_id_bank_account_types FOREIGN KEY(detected_account_type_id) REFERENCES bank_account_types (id) ON DELETE SET NULL, 
	CONSTRAINT ck_bank_accounts_enum_bankaccountstatus CHECK (status IN ('PENDING_FIRST_STATEMENT', 'ACTIVE', 'PAUSED', 'PASSWORD_UPDATE_REQUIRED', 'DELETED')), 
	CONSTRAINT ck_bank_accounts_enum_confirmationstatus CHECK (confirmation_status IN ('UNCONFIRMED', 'AUTO_CONFIRMED', 'USER_CONFIRMED', 'REQUIRES_CONFIRMATION'))
);

CREATE INDEX ix_bank_accounts_declared_account_type_id ON bank_accounts (declared_account_type_id);

CREATE INDEX ix_bank_accounts_user_id ON bank_accounts (user_id);

CREATE INDEX ix_bank_accounts_detected_account_type_id ON bank_accounts (detected_account_type_id);

CREATE INDEX ix_bank_accounts_confirmation_status ON bank_accounts (confirmation_status);

CREATE INDEX ix_bank_accounts_bank_id ON bank_accounts (bank_id);

CREATE INDEX ix_bank_accounts_status ON bank_accounts (status);


CREATE TABLE statement_formats (
	bank_id UUID NOT NULL, 
	bank_account_type_id UUID, 
	format_code VARCHAR(100) NOT NULL, 
	format_version VARCHAR(40) NOT NULL, 
	parser_version VARCHAR(40) NOT NULL, 
	detection_signals JSONB NOT NULL, 
	status VARCHAR(12) DEFAULT 'ACTIVE' NOT NULL, 
	last_successful_test_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_statement_formats PRIMARY KEY (id), 
	CONSTRAINT uq_statement_format_version UNIQUE (bank_id, format_code, format_version), 
	CONSTRAINT fk_statement_formats_bank_id_banks FOREIGN KEY(bank_id) REFERENCES banks (id) ON DELETE RESTRICT, 
	CONSTRAINT fk_statement_formats_bank_account_type_id_bank_account_types FOREIGN KEY(bank_account_type_id) REFERENCES bank_account_types (id) ON DELETE SET NULL, 
	CONSTRAINT ck_statement_formats_enum_statementformatstatus CHECK (status IN ('ACTIVE', 'OBSERVATION', 'INCOMPATIBLE', 'DISABLED'))
);

CREATE INDEX ix_statement_formats_bank_id ON statement_formats (bank_id);

CREATE INDEX ix_statement_formats_bank_account_type_id ON statement_formats (bank_account_type_id);

CREATE INDEX ix_statement_formats_status ON statement_formats (status);


CREATE TABLE counterparties (
	scope VARCHAR(6) NOT NULL, 
	owner_user_id UUID, 
	normalized_name VARCHAR(255) NOT NULL, 
	display_name VARCHAR(255) NOT NULL, 
	counterparty_type VARCHAR(16) NOT NULL, 
	default_category_id UUID, 
	status VARCHAR(8) DEFAULT 'ACTIVE' NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_counterparties PRIMARY KEY (id), 
	CONSTRAINT ck_counterparties_enum_counterpartyscope CHECK (scope IN ('SYSTEM', 'USER')), 
	CONSTRAINT fk_counterparties_owner_user_id_users FOREIGN KEY(owner_user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_counterparties_enum_counterpartytype CHECK (counterparty_type IN ('MERCHANT', 'PERSON', 'SERVICE_PROVIDER', 'BANK', 'GOVERNMENT', 'OWN_ACCOUNT', 'UNKNOWN')), 
	CONSTRAINT fk_counterparties_default_category_id_categories FOREIGN KEY(default_category_id) REFERENCES categories (id) ON DELETE SET NULL, 
	CONSTRAINT ck_counterparties_enum_categorystatus CHECK (status IN ('ACTIVE', 'INACTIVE', 'REPLACED'))
);

CREATE INDEX ix_counterparty_scope_owner_name ON counterparties (scope, owner_user_id, normalized_name);

CREATE INDEX ix_counterparties_owner_user_id ON counterparties (owner_user_id);

CREATE INDEX ix_counterparties_default_category_id ON counterparties (default_category_id);

CREATE INDEX ix_counterparties_scope ON counterparties (scope);

CREATE INDEX ix_counterparties_normalized_name ON counterparties (normalized_name);

CREATE INDEX ix_counterparties_status ON counterparties (status);


CREATE TABLE monthly_periods (
	user_id UUID NOT NULL, 
	year SMALLINT NOT NULL, 
	month SMALLINT NOT NULL, 
	timezone VARCHAR(64) NOT NULL, 
	status VARCHAR(23) DEFAULT 'WAITING_FOR_STATEMENTS' NOT NULL, 
	completeness_status VARCHAR(8) DEFAULT 'NO_DATA' NOT NULL, 
	collection_window_starts_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	first_reminder_at TIMESTAMP WITH TIME ZONE, 
	final_reminder_at TIMESTAMP WITH TIME ZONE, 
	scheduled_close_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	opened_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	ready_for_consolidation_at TIMESTAMP WITH TIME ZONE, 
	initially_closed_at TIMESTAMP WITH TIME ZONE, 
	last_reopened_at TIMESTAMP WITH TIME ZONE, 
	last_consolidated_at TIMESTAMP WITH TIME ZONE, 
	last_updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_monthly_periods PRIMARY KEY (id), 
	CONSTRAINT uq_monthly_period_user_month UNIQUE (user_id, year, month), 
	CONSTRAINT ck_monthly_periods_monthly_period_month_range CHECK (month BETWEEN 1 AND 12), 
	CONSTRAINT fk_monthly_periods_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_monthly_periods_enum_monthlyperiodstatus CHECK (status IN ('WAITING_FOR_STATEMENTS', 'READY_FOR_CONSOLIDATION', 'CONSOLIDATING', 'WAITING_FOR_ACTIONS', 'READY_FOR_REPORT', 'REPORT_GENERATED', 'PAYMENT_BLOCKED', 'DELIVERED', 'UPDATED', 'NO_REPORT', 'DELETION_PENDING', 'DELETED')), 
	CONSTRAINT ck_monthly_periods_enum_completenessstatus CHECK (completeness_status IN ('NO_DATA', 'PARTIAL', 'COMPLETE'))
);

CREATE INDEX ix_monthly_periods_user_id ON monthly_periods (user_id);

CREATE INDEX ix_monthly_periods_completeness_status ON monthly_periods (completeness_status);

CREATE INDEX ix_monthly_periods_status ON monthly_periods (status);


CREATE TABLE report_insights (
	report_version_id UUID NOT NULL, 
	insight_type VARCHAR(27) NOT NULL, 
	priority INTEGER NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	message TEXT NOT NULL, 
	supporting_data JSONB NOT NULL, 
	display_order INTEGER DEFAULT 0 NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_report_insights PRIMARY KEY (id), 
	CONSTRAINT fk_report_insights_report_version_id_report_versions FOREIGN KEY(report_version_id) REFERENCES report_versions (id) ON DELETE CASCADE, 
	CONSTRAINT ck_report_insights_enum_insighttype CHECK (insight_type IN ('POSSIBLE_DUPLICATE', 'BANK_FEE_OR_INTEREST', 'NEW_RECURRING_CHARGE', 'SIGNIFICANT_MONTHLY_CHANGE', 'SMALL_PURCHASE_ACCUMULATION', 'MERCHANT_CONCENTRATION', 'PRIMARY_CATEGORY'))
);

CREATE INDEX ix_report_insights_report_version_id ON report_insights (report_version_id);


CREATE TABLE subscription_status_history (
	subscription_id UUID NOT NULL, 
	previous_status VARCHAR(64), 
	new_status VARCHAR(64) NOT NULL, 
	reason VARCHAR(120) NOT NULL, 
	actor_type VARCHAR(16) NOT NULL, 
	actor_id UUID, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_subscription_status_history PRIMARY KEY (id), 
	CONSTRAINT fk_subscription_status_history_subscription_id_subscriptions FOREIGN KEY(subscription_id) REFERENCES subscriptions (id) ON DELETE CASCADE, 
	CONSTRAINT ck_subscription_status_history_enum_actortype CHECK (actor_type IN ('USER', 'SYSTEM', 'WORKER', 'SCHEDULER', 'SUPPORT', 'ADMINISTRATOR', 'PAYMENT_PROVIDER', 'EMAIL_PROVIDER'))
);

CREATE INDEX ix_subscription_status_history_subscription_id ON subscription_status_history (subscription_id);


CREATE TABLE consent_records (
	user_id UUID NOT NULL, 
	consent_type VARCHAR(27) NOT NULL, 
	document_version VARCHAR(40) NOT NULL, 
	status VARCHAR(8) NOT NULL, 
	accepted_at TIMESTAMP WITH TIME ZONE, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	source VARCHAR(80) NOT NULL, 
	ip_address VARCHAR(64), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_consent_records PRIMARY KEY (id), 
	CONSTRAINT fk_consent_records_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_consent_records_enum_consenttype CHECK (consent_type IN ('TERMS_OF_SERVICE', 'PRIVACY_POLICY', 'PAYMENT_AUTHORIZATION', 'REMEMBER_STATEMENT_PASSWORD', 'SUPPORT_DATA_ACCESS')), 
	CONSTRAINT ck_consent_records_enum_consentstatus CHECK (status IN ('ACCEPTED', 'REVOKED'))
);

CREATE INDEX ix_consent_records_user_id ON consent_records (user_id);


CREATE TABLE support_access_grants (
	user_id UUID NOT NULL, 
	support_case_reference VARCHAR(120) NOT NULL, 
	scope VARCHAR(29) NOT NULL, 
	reason TEXT NOT NULL, 
	status VARCHAR(9) DEFAULT 'PENDING' NOT NULL, 
	authorized_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	authorized_by_user BOOLEAN DEFAULT true NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_support_access_grants PRIMARY KEY (id), 
	CONSTRAINT fk_support_access_grants_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_support_access_grants_enum_supportscope CHECK (scope IN ('STATEMENT_PROCESSING_METADATA', 'SPECIFIC_STATEMENT', 'SPECIFIC_MOVEMENTS', 'SPECIFIC_REPORT', 'BILLING_INFORMATION', 'ACCOUNT_RECOVERY')), 
	CONSTRAINT ck_support_access_grants_enum_supportgrantstatus CHECK (status IN ('PENDING', 'ACTIVE', 'EXPIRED', 'REVOKED', 'COMPLETED'))
);

CREATE INDEX ix_support_access_grants_user_id ON support_access_grants (user_id);

CREATE INDEX ix_support_access_grants_support_case_reference ON support_access_grants (support_case_reference);

CREATE INDEX ix_support_access_grants_status ON support_access_grants (status);


CREATE TABLE data_retention_jobs (
	retention_policy_id UUID NOT NULL, 
	entity_type VARCHAR(80) NOT NULL, 
	entity_id UUID NOT NULL, 
	scheduled_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	status VARCHAR(21) DEFAULT 'SCHEDULED' NOT NULL, 
	attempt_count INTEGER DEFAULT 0 NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	last_error_code VARCHAR(100), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_data_retention_jobs PRIMARY KEY (id), 
	CONSTRAINT fk_data_retention_jobs_retention_policy_id_data_retenti_1188 FOREIGN KEY(retention_policy_id) REFERENCES data_retention_policies (id) ON DELETE CASCADE, 
	CONSTRAINT ck_data_retention_jobs_enum_deletionjobstatus CHECK (status IN ('SCHEDULED', 'IN_PROGRESS', 'COMPLETED', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'CANCELLED', 'BLOCKED_BY_LEGAL_HOLD'))
);

CREATE INDEX ix_data_retention_jobs_status ON data_retention_jobs (status);

CREATE INDEX ix_data_retention_jobs_retention_policy_id ON data_retention_jobs (retention_policy_id);

CREATE INDEX ix_data_retention_jobs_entity_id ON data_retention_jobs (entity_id);


CREATE TABLE data_export_requests (
	user_id UUID NOT NULL, 
	scope VARCHAR(21) NOT NULL, 
	status VARCHAR(10) DEFAULT 'REQUESTED' NOT NULL, 
	requested_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	sensitive_verification_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	download_expires_at TIMESTAMP WITH TIME ZONE, 
	file_storage_key VARCHAR(512), 
	file_checksum VARCHAR(64), 
	downloaded_at TIMESTAMP WITH TIME ZONE, 
	failure_code VARCHAR(100), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_data_export_requests PRIMARY KEY (id), 
	CONSTRAINT fk_data_export_requests_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_data_export_requests_enum_exportscope CHECK (scope IN ('FULL_USER_DATA', 'FINANCIAL_HISTORY', 'ACCOUNT_CONFIGURATION', 'BILLING_HISTORY')), 
	CONSTRAINT ck_data_export_requests_enum_exportstatus CHECK (status IN ('REQUESTED', 'VERIFYING', 'QUEUED', 'GENERATING', 'AVAILABLE', 'DOWNLOADED', 'EXPIRED', 'FAILED', 'CANCELLED'))
);

CREATE INDEX ix_data_export_requests_status ON data_export_requests (status);

CREATE INDEX ix_data_export_requests_user_id ON data_export_requests (user_id);


CREATE TABLE deletion_requests (
	user_id UUID NOT NULL, 
	deletion_type VARCHAR(25) NOT NULL, 
	target_entity_type VARCHAR(80), 
	target_entity_id UUID, 
	status VARCHAR(20) DEFAULT 'REQUESTED' NOT NULL, 
	requested_by VARCHAR(16) NOT NULL, 
	sensitive_verification_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	requested_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	scheduled_at TIMESTAMP WITH TIME ZONE, 
	started_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	cancelled_at TIMESTAMP WITH TIME ZONE, 
	failure_code VARCHAR(100), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_deletion_requests PRIMARY KEY (id), 
	CONSTRAINT fk_deletion_requests_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_deletion_requests_enum_deletiontype CHECK (deletion_type IN ('DELETE_REPORT', 'DELETE_FINANCIAL_HISTORY', 'DELETE_BANK_ACCOUNT', 'DELETE_STATEMENT_PASSWORD', 'DELETE_USER_ACCOUNT', 'RETENTION_EXPIRATION')), 
	CONSTRAINT ck_deletion_requests_enum_deletionstatus CHECK (status IN ('REQUESTED', 'PENDING_VERIFICATION', 'VERIFIED', 'SCHEDULED', 'IN_PROGRESS', 'PARTIALLY_COMPLETED', 'COMPLETED', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'CANCELLED')), 
	CONSTRAINT ck_deletion_requests_enum_actortype CHECK (requested_by IN ('USER', 'SYSTEM', 'WORKER', 'SCHEDULER', 'SUPPORT', 'ADMINISTRATOR', 'PAYMENT_PROVIDER', 'EMAIL_PROVIDER'))
);

CREATE INDEX ix_deletion_requests_user_id ON deletion_requests (user_id);

CREATE INDEX ix_deletion_requests_status ON deletion_requests (status);

CREATE INDEX ix_deletion_requests_target_entity_id ON deletion_requests (target_entity_id);


CREATE TABLE privacy_requests (
	user_id UUID NOT NULL, 
	request_type VARCHAR(13) NOT NULL, 
	status VARCHAR(11) DEFAULT 'REQUESTED' NOT NULL, 
	description TEXT, 
	requested_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	verified_at TIMESTAMP WITH TIME ZONE, 
	resolved_at TIMESTAMP WITH TIME ZONE, 
	resolution_summary TEXT, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_privacy_requests PRIMARY KEY (id), 
	CONSTRAINT fk_privacy_requests_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_privacy_requests_enum_privacyrequesttype CHECK (request_type IN ('ACCESS', 'RECTIFICATION', 'RESTRICTION', 'OBJECTION', 'PORTABILITY', 'OTHER')), 
	CONSTRAINT ck_privacy_requests_enum_privacyrequeststatus CHECK (status IN ('REQUESTED', 'VERIFYING', 'IN_PROGRESS', 'RESOLVED', 'REJECTED', 'CANCELLED'))
);

CREATE INDEX ix_privacy_requests_status ON privacy_requests (status);

CREATE INDEX ix_privacy_requests_user_id ON privacy_requests (user_id);


CREATE TABLE access_codes (
	user_id UUID, 
	user_email_id UUID NOT NULL, 
	purpose VARCHAR(25) NOT NULL, 
	code_hash VARCHAR(255) NOT NULL, 
	status VARCHAR(11) DEFAULT 'ACTIVE' NOT NULL, 
	attempt_count SMALLINT DEFAULT 0 NOT NULL, 
	max_attempts SMALLINT DEFAULT 5 NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	sent_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	verified_at TIMESTAMP WITH TIME ZONE, 
	invalidated_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_access_codes PRIMARY KEY (id), 
	CONSTRAINT fk_access_codes_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	CONSTRAINT fk_access_codes_user_email_id_user_emails FOREIGN KEY(user_email_id) REFERENCES user_emails (id) ON DELETE CASCADE, 
	CONSTRAINT ck_access_codes_enum_accesscodepurpose CHECK (purpose IN ('LOGIN', 'VERIFY_PRIMARY_EMAIL', 'VERIFY_RECOVERY_EMAIL', 'CHANGE_PRIMARY_EMAIL', 'RECOVER_ACCOUNT', 'REVEAL_STATEMENT_PASSWORD', 'CHANGE_STATEMENT_PASSWORD', 'DELETE_REPORT', 'DELETE_HISTORY', 'DELETE_ACCOUNT', 'CLOSE_ALL_SESSIONS')), 
	CONSTRAINT ck_access_codes_enum_accesscodestatus CHECK (status IN ('ACTIVE', 'VERIFIED', 'EXPIRED', 'INVALIDATED', 'BLOCKED'))
);

CREATE INDEX ix_access_codes_purpose ON access_codes (purpose);

CREATE INDEX ix_access_codes_user_id ON access_codes (user_id);

CREATE INDEX ix_access_codes_status ON access_codes (status);

CREATE INDEX ix_access_codes_user_email_id ON access_codes (user_email_id);


CREATE TABLE account_recoveries (
	user_id UUID NOT NULL, 
	recovery_method VARCHAR(20) NOT NULL, 
	status VARCHAR(9) DEFAULT 'REQUESTED' NOT NULL, 
	requested_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	verified_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	new_primary_email_id UUID, 
	support_reference VARCHAR(120), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_account_recoveries PRIMARY KEY (id), 
	CONSTRAINT fk_account_recoveries_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_account_recoveries_enum_recoverymethod CHECK (recovery_method IN ('ACTIVE_SESSION', 'RECOVERY_EMAIL', 'SUPPORT_VERIFICATION')), 
	CONSTRAINT ck_account_recoveries_enum_recoverystatus CHECK (status IN ('REQUESTED', 'VERIFYING', 'APPROVED', 'REJECTED', 'COMPLETED', 'EXPIRED')), 
	CONSTRAINT fk_account_recoveries_new_primary_email_id_user_emails FOREIGN KEY(new_primary_email_id) REFERENCES user_emails (id) ON DELETE SET NULL
);

CREATE INDEX ix_account_recoveries_new_primary_email_id ON account_recoveries (new_primary_email_id);

CREATE UNIQUE INDEX uq_account_recovery_active ON account_recoveries (user_id) WHERE status IN ('REQUESTED', 'VERIFYING', 'APPROVED');

CREATE INDEX ix_account_recoveries_status ON account_recoveries (status);

CREATE INDEX ix_account_recoveries_user_id ON account_recoveries (user_id);


CREATE TABLE bank_account_identifiers (
	bank_account_id UUID NOT NULL, 
	identifier_type VARCHAR(23) NOT NULL, 
	normalized_value VARCHAR(160) NOT NULL, 
	masked_value VARCHAR(80) NOT NULL, 
	source VARCHAR(18) NOT NULL, 
	status VARCHAR(10) DEFAULT 'ACTIVE' NOT NULL, 
	first_seen_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	last_seen_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_bank_account_identifiers PRIMARY KEY (id), 
	CONSTRAINT uq_bank_account_identifier_value UNIQUE (bank_account_id, identifier_type, normalized_value), 
	CONSTRAINT fk_bank_account_identifiers_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE CASCADE, 
	CONSTRAINT ck_bank_account_identifiers_enum_identifiertype CHECK (identifier_type IN ('LAST_DIGITS', 'ACCOUNT_ALIAS', 'BANK_INTERNAL_REFERENCE', 'STATEMENT_LABEL', 'OTHER_PARTIAL_REFERENCE')), 
	CONSTRAINT ck_bank_account_identifiers_enum_identifiersource CHECK (source IN ('USER_PROVIDED', 'STATEMENT_DETECTED', 'SUPPORT_VERIFIED', 'SYSTEM_MIGRATION')), 
	CONSTRAINT ck_bank_account_identifiers_enum_identifierstatus CHECK (status IN ('ACTIVE', 'HISTORICAL', 'REJECTED'))
);

CREATE INDEX ix_bank_account_identifiers_bank_account_id ON bank_account_identifiers (bank_account_id);

CREATE INDEX ix_bank_account_identifiers_status ON bank_account_identifiers (status);


CREATE TABLE statement_credentials (
	bank_account_id UUID NOT NULL, 
	encrypted_value TEXT NOT NULL, 
	encryption_key_version VARCHAR(40) NOT NULL, 
	status VARCHAR(15) DEFAULT 'UNVERIFIED' NOT NULL, 
	storage_scope VARCHAR(10) NOT NULL, 
	last_used_at TIMESTAMP WITH TIME ZONE, 
	last_successful_use_at TIMESTAMP WITH TIME ZONE, 
	last_failed_use_at TIMESTAMP WITH TIME ZONE, 
	failure_count INTEGER DEFAULT 0 NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_statement_credentials PRIMARY KEY (id), 
	CONSTRAINT fk_statement_credentials_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE CASCADE, 
	CONSTRAINT ck_statement_credentials_enum_credentialstatus CHECK (status IN ('ACTIVE', 'UNVERIFIED', 'INVALID', 'UPDATE_REQUIRED', 'DELETED')), 
	CONSTRAINT ck_statement_credentials_enum_credentialscope CHECK (storage_scope IN ('ONE_TIME', 'REMEMBERED'))
);

CREATE INDEX ix_statement_credentials_storage_scope ON statement_credentials (storage_scope);

CREATE INDEX ix_statement_credentials_bank_account_id ON statement_credentials (bank_account_id);

CREATE INDEX ix_statement_credentials_status ON statement_credentials (status);

CREATE UNIQUE INDEX uq_statement_credential_remembered_active ON statement_credentials (bank_account_id) WHERE storage_scope = 'REMEMBERED' AND status NOT IN ('DELETED');


CREATE TABLE bank_account_status_history (
	bank_account_id UUID NOT NULL, 
	previous_status VARCHAR(64), 
	new_status VARCHAR(64) NOT NULL, 
	reason VARCHAR(100) NOT NULL, 
	actor_type VARCHAR(16) NOT NULL, 
	actor_id UUID, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_bank_account_status_history PRIMARY KEY (id), 
	CONSTRAINT fk_bank_account_status_history_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE CASCADE, 
	CONSTRAINT ck_bank_account_status_history_enum_actortype CHECK (actor_type IN ('USER', 'SYSTEM', 'WORKER', 'SCHEDULER', 'SUPPORT', 'ADMINISTRATOR', 'PAYMENT_PROVIDER', 'EMAIL_PROVIDER'))
);

CREATE INDEX ix_bank_account_status_history_bank_account_id ON bank_account_status_history (bank_account_id);


CREATE TABLE inbound_emails (
	provider VARCHAR(80) NOT NULL, 
	provider_message_id VARCHAR(255) NOT NULL, 
	provider_thread_id VARCHAR(255), 
	sender_address VARCHAR(320) NOT NULL, 
	recipient_address VARCHAR(320) NOT NULL, 
	subject_normalized VARCHAR(255), 
	received_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	user_id UUID, 
	user_email_id UUID, 
	email_type VARCHAR(20) DEFAULT 'UNKNOWN' NOT NULL, 
	status VARCHAR(18) DEFAULT 'RECEIVED' NOT NULL, 
	attachment_count INTEGER DEFAULT 0 NOT NULL, 
	accepted_pdf_count INTEGER DEFAULT 0 NOT NULL, 
	rejected_attachment_count INTEGER DEFAULT 0 NOT NULL, 
	raw_email_expires_at TIMESTAMP WITH TIME ZONE, 
	processed_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_inbound_emails PRIMARY KEY (id), 
	CONSTRAINT uq_inbound_email_provider_message UNIQUE (provider, provider_message_id), 
	CONSTRAINT fk_inbound_emails_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	CONSTRAINT fk_inbound_emails_user_email_id_user_emails FOREIGN KEY(user_email_id) REFERENCES user_emails (id) ON DELETE SET NULL, 
	CONSTRAINT ck_inbound_emails_enum_inboundemailtype CHECK (email_type IN ('STATEMENT_SUBMISSION', 'REPORT_REPLY', 'SECURITY_REPLY', 'UNREGISTERED_SENDER', 'UNSUPPORTED_MESSAGE', 'UNKNOWN')), 
	CONSTRAINT ck_inbound_emails_enum_inboundemailstatus CHECK (status IN ('RECEIVED', 'VALIDATING', 'ACCEPTED', 'PARTIALLY_ACCEPTED', 'REJECTED', 'DUPLICATE', 'PROCESSED', 'FAILED', 'DELETED'))
);

CREATE INDEX ix_inbound_emails_provider_thread_id ON inbound_emails (provider_thread_id);

CREATE INDEX ix_inbound_emails_user_email_id ON inbound_emails (user_email_id);

CREATE INDEX ix_inbound_emails_status ON inbound_emails (status);

CREATE INDEX ix_inbound_emails_sender_address ON inbound_emails (sender_address);

CREATE INDEX ix_inbound_emails_email_type ON inbound_emails (email_type);

CREATE INDEX ix_inbound_emails_user_id ON inbound_emails (user_id);


CREATE TABLE counterparty_aliases (
	counterparty_id UUID NOT NULL, 
	bank_id UUID, 
	owner_user_id UUID, 
	match_type VARCHAR(18) NOT NULL, 
	normalized_pattern VARCHAR(255) NOT NULL, 
	priority INTEGER DEFAULT 100 NOT NULL, 
	status VARCHAR(8) DEFAULT 'ACTIVE' NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_counterparty_aliases PRIMARY KEY (id), 
	CONSTRAINT fk_counterparty_aliases_counterparty_id_counterparties FOREIGN KEY(counterparty_id) REFERENCES counterparties (id) ON DELETE CASCADE, 
	CONSTRAINT fk_counterparty_aliases_bank_id_banks FOREIGN KEY(bank_id) REFERENCES banks (id) ON DELETE SET NULL, 
	CONSTRAINT fk_counterparty_aliases_owner_user_id_users FOREIGN KEY(owner_user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_counterparty_aliases_enum_matchtype CHECK (match_type IN ('EXACT', 'STARTS_WITH', 'CONTAINS', 'CONTROLLED_PATTERN')), 
	CONSTRAINT ck_counterparty_aliases_enum_categorystatus CHECK (status IN ('ACTIVE', 'INACTIVE', 'REPLACED'))
);

CREATE INDEX ix_counterparty_aliases_counterparty_id ON counterparty_aliases (counterparty_id);

CREATE INDEX ix_counterparty_aliases_bank_id ON counterparty_aliases (bank_id);

CREATE INDEX ix_counterparty_aliases_normalized_pattern ON counterparty_aliases (normalized_pattern);

CREATE INDEX ix_counterparty_aliases_owner_user_id ON counterparty_aliases (owner_user_id);

CREATE INDEX ix_counterparty_aliases_status ON counterparty_aliases (status);


CREATE TABLE period_consolidations (
	monthly_period_id UUID NOT NULL, 
	consolidation_number INTEGER NOT NULL, 
	status VARCHAR(23) DEFAULT 'STARTED' NOT NULL, 
	trigger_reason VARCHAR(32) NOT NULL, 
	ruleset_version VARCHAR(40) NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	statement_count INTEGER DEFAULT 0 NOT NULL, 
	movement_count INTEGER DEFAULT 0 NOT NULL, 
	included_spending_total NUMERIC(18, 2) DEFAULT 0 NOT NULL, 
	pending_transfer_total NUMERIC(18, 2) DEFAULT 0 NOT NULL, 
	uncategorized_spending_total NUMERIC(18, 2) DEFAULT 0 NOT NULL, 
	excluded_total NUMERIC(18, 2) DEFAULT 0 NOT NULL, 
	refund_total NUMERIC(18, 2) DEFAULT 0 NOT NULL, 
	fee_total NUMERIC(18, 2) DEFAULT 0 NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	completeness_status VARCHAR(8) NOT NULL, 
	validation_status VARCHAR(19) NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_period_consolidations PRIMARY KEY (id), 
	CONSTRAINT uq_period_consolidation_number UNIQUE (monthly_period_id, consolidation_number), 
	CONSTRAINT fk_period_consolidations_monthly_period_id_monthly_periods FOREIGN KEY(monthly_period_id) REFERENCES monthly_periods (id) ON DELETE CASCADE, 
	CONSTRAINT ck_period_consolidations_enum_consolidationstatus CHECK (status IN ('STARTED', 'VALIDATING', 'SUCCEEDED', 'SUCCEEDED_WITH_WARNINGS', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'SUPERSEDED')), 
	CONSTRAINT ck_period_consolidations_enum_consolidationtrigger CHECK (trigger_reason IN ('ALL_EXPECTED_STATEMENTS_RECEIVED', 'SCHEDULED_MONTHLY_CLOSE', 'LATE_STATEMENT', 'USER_CORRECTION', 'RULE_CHANGE', 'TRANSFER_CONFIRMATION', 'STATEMENT_REPROCESSING', 'MANUAL_REGENERATION')), 
	CONSTRAINT ck_period_consolidations_enum_completenessstatus CHECK (completeness_status IN ('NO_DATA', 'PARTIAL', 'COMPLETE')), 
	CONSTRAINT ck_period_consolidations_enum_consolidationvalidationstatus CHECK (validation_status IN ('VALID', 'VALID_WITH_WARNINGS', 'INVALID_RETRYABLE', 'INVALID_BLOCKING'))
);

CREATE INDEX ix_period_consolidations_status ON period_consolidations (status);

CREATE INDEX ix_period_consolidations_monthly_period_id ON period_consolidations (monthly_period_id);


CREATE TABLE period_charges (
	user_id UUID NOT NULL, 
	monthly_period_id UUID NOT NULL, 
	report_id UUID NOT NULL, 
	billing_plan_id UUID NOT NULL, 
	amount NUMERIC(18, 2) NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	status VARCHAR(27) DEFAULT 'PENDING' NOT NULL, 
	report_completeness VARCHAR(8) NOT NULL, 
	price_snapshot JSONB NOT NULL, 
	authorized_at TIMESTAMP WITH TIME ZONE, 
	charged_at TIMESTAMP WITH TIME ZONE, 
	delivered_at TIMESTAMP WITH TIME ZONE, 
	voided_at TIMESTAMP WITH TIME ZONE, 
	refunded_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_period_charges PRIMARY KEY (id), 
	CONSTRAINT uq_period_charge_period UNIQUE (monthly_period_id), 
	CONSTRAINT fk_period_charges_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_period_charges_monthly_period_id_monthly_periods FOREIGN KEY(monthly_period_id) REFERENCES monthly_periods (id) ON DELETE CASCADE, 
	CONSTRAINT fk_period_charges_report_id_reports FOREIGN KEY(report_id) REFERENCES reports (id) ON DELETE CASCADE, 
	CONSTRAINT fk_period_charges_billing_plan_id_billing_plans FOREIGN KEY(billing_plan_id) REFERENCES billing_plans (id) ON DELETE RESTRICT, 
	CONSTRAINT ck_period_charges_enum_periodchargestatus CHECK (status IN ('PENDING', 'PAYMENT_PROCESSING', 'AUTHORIZED_PENDING_DELIVERY', 'PAYMENT_FAILED', 'DELIVERY_PROCESSING', 'PAID_AND_DELIVERED', 'VOIDED', 'REFUND_PENDING', 'REFUNDED', 'CANCELLED')), 
	CONSTRAINT ck_period_charges_enum_completenessstatus CHECK (report_completeness IN ('NO_DATA', 'PARTIAL', 'COMPLETE'))
);

CREATE INDEX ix_period_charges_user_id ON period_charges (user_id);

CREATE INDEX ix_period_charges_billing_plan_id ON period_charges (billing_plan_id);

CREATE INDEX ix_period_charges_monthly_period_id ON period_charges (monthly_period_id);

CREATE INDEX ix_period_charges_status ON period_charges (status);

CREATE INDEX ix_period_charges_report_id ON period_charges (report_id);


CREATE TABLE notifications (
	user_id UUID NOT NULL, 
	notification_type VARCHAR(100) NOT NULL, 
	priority VARCHAR(6) NOT NULL, 
	recipient_user_email_id UUID NOT NULL, 
	related_entity_type VARCHAR(80), 
	related_entity_id UUID, 
	template_version VARCHAR(40) NOT NULL, 
	subject_data JSONB, 
	content_data JSONB, 
	status VARCHAR(17) DEFAULT 'PENDING' NOT NULL, 
	scheduled_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	sent_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	cancelled_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_notifications PRIMARY KEY (id), 
	CONSTRAINT fk_notifications_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_notifications_enum_priority CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH')), 
	CONSTRAINT fk_notifications_recipient_user_email_id_user_emails FOREIGN KEY(recipient_user_email_id) REFERENCES user_emails (id) ON DELETE CASCADE, 
	CONSTRAINT ck_notifications_enum_notificationstatus CHECK (status IN ('PENDING', 'QUEUED', 'SENDING', 'SENT', 'ACCEPTED', 'TEMPORARY_FAILURE', 'PERMANENT_FAILURE', 'CANCELLED', 'EXPIRED'))
);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE INDEX ix_notifications_recipient_user_email_id ON notifications (recipient_user_email_id);

CREATE INDEX ix_notifications_notification_type ON notifications (notification_type);

CREATE INDEX ix_notifications_related_entity_id ON notifications (related_entity_id);

CREATE INDEX ix_notifications_status ON notifications (status);


CREATE TABLE audit_events (
	user_id UUID, 
	actor_type VARCHAR(16) NOT NULL, 
	actor_id UUID, 
	session_id UUID, 
	event_type VARCHAR(120) NOT NULL, 
	entity_type VARCHAR(80), 
	entity_id UUID, 
	result VARCHAR(7) NOT NULL, 
	ip_address VARCHAR(64), 
	metadata_safe JSONB, 
	occurred_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_audit_events PRIMARY KEY (id), 
	CONSTRAINT fk_audit_events_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	CONSTRAINT ck_audit_events_enum_actortype CHECK (actor_type IN ('USER', 'SYSTEM', 'WORKER', 'SCHEDULER', 'SUPPORT', 'ADMINISTRATOR', 'PAYMENT_PROVIDER', 'EMAIL_PROVIDER')), 
	CONSTRAINT fk_audit_events_session_id_sessions FOREIGN KEY(session_id) REFERENCES sessions (id) ON DELETE SET NULL, 
	CONSTRAINT ck_audit_events_enum_auditresult CHECK (result IN ('SUCCESS', 'FAILURE', 'DENIED', 'PARTIAL'))
);

CREATE INDEX ix_audit_events_event_type ON audit_events (event_type);

CREATE INDEX ix_audit_events_entity_id ON audit_events (entity_id);

CREATE INDEX ix_audit_events_session_id ON audit_events (session_id);

CREATE INDEX ix_audit_events_user_id ON audit_events (user_id);


CREATE TABLE support_access_events (
	support_access_grant_id UUID NOT NULL, 
	support_actor_id UUID NOT NULL, 
	action VARCHAR(120) NOT NULL, 
	entity_type VARCHAR(80) NOT NULL, 
	entity_id UUID NOT NULL, 
	result VARCHAR(7) NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_support_access_events PRIMARY KEY (id), 
	CONSTRAINT fk_support_access_events_support_access_grant_id_suppor_9408 FOREIGN KEY(support_access_grant_id) REFERENCES support_access_grants (id) ON DELETE CASCADE, 
	CONSTRAINT ck_support_access_events_enum_auditresult CHECK (result IN ('SUCCESS', 'FAILURE', 'DENIED', 'PARTIAL'))
);

CREATE INDEX ix_support_access_events_support_access_grant_id ON support_access_events (support_access_grant_id);


CREATE TABLE deletion_steps (
	deletion_request_id UUID NOT NULL, 
	step_type VARCHAR(120) NOT NULL, 
	entity_type VARCHAR(80), 
	entity_id UUID, 
	execution_order INTEGER NOT NULL, 
	status VARCHAR(20) DEFAULT 'SCHEDULED' NOT NULL, 
	attempt_count INTEGER DEFAULT 0 NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	failure_code VARCHAR(100), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_deletion_steps PRIMARY KEY (id), 
	CONSTRAINT uq_deletion_step_order UNIQUE (deletion_request_id, execution_order), 
	CONSTRAINT fk_deletion_steps_deletion_request_id_deletion_requests FOREIGN KEY(deletion_request_id) REFERENCES deletion_requests (id) ON DELETE CASCADE, 
	CONSTRAINT ck_deletion_steps_enum_deletionstatus CHECK (status IN ('REQUESTED', 'PENDING_VERIFICATION', 'VERIFIED', 'SCHEDULED', 'IN_PROGRESS', 'PARTIALLY_COMPLETED', 'COMPLETED', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'CANCELLED'))
);

CREATE INDEX ix_deletion_steps_deletion_request_id ON deletion_steps (deletion_request_id);

CREATE INDEX ix_deletion_steps_status ON deletion_steps (status);


CREATE TABLE credential_access_events (
	statement_credential_id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	session_id UUID, 
	action VARCHAR(16) NOT NULL, 
	actor_type VARCHAR(16) NOT NULL, 
	result VARCHAR(7) NOT NULL, 
	reason VARCHAR(160), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_credential_access_events PRIMARY KEY (id), 
	CONSTRAINT fk_credential_access_events_statement_credential_id_sta_80ce FOREIGN KEY(statement_credential_id) REFERENCES statement_credentials (id) ON DELETE CASCADE, 
	CONSTRAINT fk_credential_access_events_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_credential_access_events_session_id_sessions FOREIGN KEY(session_id) REFERENCES sessions (id) ON DELETE SET NULL, 
	CONSTRAINT ck_credential_access_events_enum_credentialaction CHECK (action IN ('CREATED', 'VALIDATED', 'USED_BY_WORKER', 'REVEALED_TO_USER', 'UPDATED', 'INVALIDATED', 'DELETED', 'ACCESS_DENIED')), 
	CONSTRAINT ck_credential_access_events_enum_actortype CHECK (actor_type IN ('USER', 'SYSTEM', 'WORKER', 'SCHEDULER', 'SUPPORT', 'ADMINISTRATOR', 'PAYMENT_PROVIDER', 'EMAIL_PROVIDER')), 
	CONSTRAINT ck_credential_access_events_enum_auditresult CHECK (result IN ('SUCCESS', 'FAILURE', 'DENIED', 'PARTIAL'))
);

CREATE INDEX ix_credential_access_events_user_id ON credential_access_events (user_id);

CREATE INDEX ix_credential_access_events_session_id ON credential_access_events (session_id);

CREATE INDEX ix_credential_access_events_statement_credential_id ON credential_access_events (statement_credential_id);


CREATE TABLE inbound_attachments (
	inbound_email_id UUID NOT NULL, 
	user_id UUID, 
	provider_attachment_id VARCHAR(255), 
	original_filename VARCHAR(255), 
	normalized_filename VARCHAR(255), 
	mime_type_declared VARCHAR(120), 
	mime_type_detected VARCHAR(120), 
	file_extension VARCHAR(20), 
	size_bytes INTEGER NOT NULL, 
	sha256_hash VARCHAR(64), 
	storage_key VARCHAR(512), 
	status VARCHAR(22) DEFAULT 'RECEIVED' NOT NULL, 
	validation_result VARCHAR(120), 
	expires_at TIMESTAMP WITH TIME ZONE, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_inbound_attachments PRIMARY KEY (id), 
	CONSTRAINT fk_inbound_attachments_inbound_email_id_inbound_emails FOREIGN KEY(inbound_email_id) REFERENCES inbound_emails (id) ON DELETE CASCADE, 
	CONSTRAINT fk_inbound_attachments_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	CONSTRAINT ck_inbound_attachments_enum_attachmentstatus CHECK (status IN ('RECEIVED', 'DOWNLOADING', 'STORED_TEMPORARILY', 'VALIDATING', 'ACCEPTED_PDF', 'DUPLICATE', 'UNSUPPORTED_FORMAT', 'TOO_LARGE', 'CORRUPTED', 'REJECTED', 'CONVERTED_TO_STATEMENT', 'DELETION_PENDING', 'DELETED'))
);

CREATE INDEX ix_inbound_attachments_user_id ON inbound_attachments (user_id);

CREATE INDEX ix_attachment_user_hash ON inbound_attachments (user_id, sha256_hash);

CREATE INDEX ix_inbound_attachments_sha256_hash ON inbound_attachments (sha256_hash);

CREATE INDEX ix_inbound_attachments_inbound_email_id ON inbound_attachments (inbound_email_id);

CREATE INDEX ix_inbound_attachments_status ON inbound_attachments (status);


CREATE TABLE correction_requests (
	user_id UUID NOT NULL, 
	channel VARCHAR(5) NOT NULL, 
	inbound_email_id UUID, 
	session_id UUID, 
	report_id UUID, 
	report_version_id UUID, 
	status VARCHAR(22) DEFAULT 'RECEIVED' NOT NULL, 
	received_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	processed_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_correction_requests PRIMARY KEY (id), 
	CONSTRAINT fk_correction_requests_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_correction_requests_enum_correctionchannel CHECK (channel IN ('WEB', 'EMAIL')), 
	CONSTRAINT fk_correction_requests_inbound_email_id_inbound_emails FOREIGN KEY(inbound_email_id) REFERENCES inbound_emails (id) ON DELETE SET NULL, 
	CONSTRAINT fk_correction_requests_session_id_sessions FOREIGN KEY(session_id) REFERENCES sessions (id) ON DELETE SET NULL, 
	CONSTRAINT fk_correction_requests_report_id_reports FOREIGN KEY(report_id) REFERENCES reports (id) ON DELETE SET NULL, 
	CONSTRAINT fk_correction_requests_report_version_id_report_versions FOREIGN KEY(report_version_id) REFERENCES report_versions (id) ON DELETE SET NULL, 
	CONSTRAINT ck_correction_requests_enum_correctionrequeststatus CHECK (status IN ('RECEIVED', 'PARSING', 'PARTIALLY_APPLIED', 'APPLIED', 'REQUIRES_CLARIFICATION', 'REJECTED'))
);

CREATE INDEX ix_correction_requests_report_id ON correction_requests (report_id);

CREATE INDEX ix_correction_requests_inbound_email_id ON correction_requests (inbound_email_id);

CREATE INDEX ix_correction_requests_report_version_id ON correction_requests (report_version_id);

CREATE INDEX ix_correction_requests_user_id ON correction_requests (user_id);

CREATE INDEX ix_correction_requests_session_id ON correction_requests (session_id);

CREATE INDEX ix_correction_requests_status ON correction_requests (status);


CREATE TABLE report_generation_attempts (
	report_id UUID NOT NULL, 
	report_version_id UUID, 
	period_consolidation_id UUID NOT NULL, 
	attempt_number INTEGER NOT NULL, 
	task_id VARCHAR(255), 
	status VARCHAR(16) DEFAULT 'STARTED' NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	html_generated BOOLEAN DEFAULT false NOT NULL, 
	pdf_generated BOOLEAN DEFAULT false NOT NULL, 
	error_code VARCHAR(80), 
	retryable BOOLEAN DEFAULT false NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_report_generation_attempts PRIMARY KEY (id), 
	CONSTRAINT uq_report_generation_attempt_number UNIQUE (report_id, attempt_number), 
	CONSTRAINT fk_report_generation_attempts_report_id_reports FOREIGN KEY(report_id) REFERENCES reports (id) ON DELETE CASCADE, 
	CONSTRAINT fk_report_generation_attempts_report_version_id_report_versions FOREIGN KEY(report_version_id) REFERENCES report_versions (id) ON DELETE SET NULL, 
	CONSTRAINT fk_report_generation_attempts_period_consolidation_id_p_ed4c FOREIGN KEY(period_consolidation_id) REFERENCES period_consolidations (id) ON DELETE CASCADE, 
	CONSTRAINT ck_report_generation_attempts_enum_reportattemptstatus CHECK (status IN ('STARTED', 'SUCCEEDED', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'INTERRUPTED'))
);

CREATE INDEX ix_report_generation_attempts_report_id ON report_generation_attempts (report_id);

CREATE INDEX ix_report_generation_attempts_status ON report_generation_attempts (status);

CREATE INDEX ix_report_generation_attempts_report_version_id ON report_generation_attempts (report_version_id);

CREATE INDEX ix_report_generation_attempts_period_consolidation_id ON report_generation_attempts (period_consolidation_id);


CREATE TABLE charge_attempts (
	period_charge_id UUID NOT NULL, 
	payment_method_reference_id UUID NOT NULL, 
	attempt_number INTEGER NOT NULL, 
	operation_type VARCHAR(13) NOT NULL, 
	status VARCHAR(16) DEFAULT 'STARTED' NOT NULL, 
	provider VARCHAR(80) NOT NULL, 
	provider_transaction_id VARCHAR(255), 
	idempotency_key VARCHAR(255) NOT NULL, 
	amount NUMERIC(18, 2) NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	failure_code VARCHAR(100), 
	failure_category VARCHAR(100), 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	retry_scheduled_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_charge_attempts PRIMARY KEY (id), 
	CONSTRAINT uq_charge_attempt_number UNIQUE (period_charge_id, attempt_number, operation_type), 
	CONSTRAINT fk_charge_attempts_period_charge_id_period_charges FOREIGN KEY(period_charge_id) REFERENCES period_charges (id) ON DELETE CASCADE, 
	CONSTRAINT fk_charge_attempts_payment_method_reference_id_payment__fac5 FOREIGN KEY(payment_method_reference_id) REFERENCES payment_method_references (id) ON DELETE CASCADE, 
	CONSTRAINT ck_charge_attempts_enum_chargeoperationtype CHECK (operation_type IN ('AUTHORIZE', 'CAPTURE', 'DIRECT_CHARGE', 'VOID')), 
	CONSTRAINT ck_charge_attempts_enum_chargeattemptstatus CHECK (status IN ('STARTED', 'APPROVED', 'DECLINED', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'CANCELLED'))
);

CREATE INDEX ix_charge_attempts_provider_transaction_id ON charge_attempts (provider_transaction_id);

CREATE INDEX ix_charge_attempts_period_charge_id ON charge_attempts (period_charge_id);

CREATE INDEX ix_charge_attempts_status ON charge_attempts (status);

CREATE UNIQUE INDEX ix_charge_attempts_idempotency_key ON charge_attempts (idempotency_key);

CREATE INDEX ix_charge_attempts_payment_method_reference_id ON charge_attempts (payment_method_reference_id);


CREATE TABLE report_deliveries (
	report_id UUID NOT NULL, 
	report_version_id UUID NOT NULL, 
	period_charge_id UUID, 
	delivery_type VARCHAR(19) NOT NULL, 
	status VARCHAR(16) DEFAULT 'PENDING' NOT NULL, 
	primary_email_id UUID NOT NULL, 
	web_publication_status VARCHAR(11) DEFAULT 'NOT_STARTED' NOT NULL, 
	email_delivery_status VARCHAR(17) DEFAULT 'NOT_STARTED' NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	web_published_at TIMESTAMP WITH TIME ZONE, 
	email_accepted_at TIMESTAMP WITH TIME ZONE, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	failed_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_report_deliveries PRIMARY KEY (id), 
	CONSTRAINT fk_report_deliveries_report_id_reports FOREIGN KEY(report_id) REFERENCES reports (id) ON DELETE CASCADE, 
	CONSTRAINT fk_report_deliveries_report_version_id_report_versions FOREIGN KEY(report_version_id) REFERENCES report_versions (id) ON DELETE CASCADE, 
	CONSTRAINT fk_report_deliveries_period_charge_id_period_charges FOREIGN KEY(period_charge_id) REFERENCES period_charges (id) ON DELETE SET NULL, 
	CONSTRAINT ck_report_deliveries_enum_deliverytype CHECK (delivery_type IN ('INITIAL_PAID_REPORT', 'FREE_UPDATE', 'REDELIVERY')), 
	CONSTRAINT ck_report_deliveries_enum_reportdeliverystatus CHECK (status IN ('PENDING', 'PREPARING', 'PUBLISHING_WEB', 'SENDING_EMAIL', 'DELIVERED', 'PARTIALLY_FAILED', 'FAILED', 'REVOKED')), 
	CONSTRAINT fk_report_deliveries_primary_email_id_user_emails FOREIGN KEY(primary_email_id) REFERENCES user_emails (id) ON DELETE CASCADE, 
	CONSTRAINT ck_report_deliveries_enum_webpublicationstatus CHECK (web_publication_status IN ('NOT_STARTED', 'PUBLISHING', 'PUBLISHED', 'FAILED', 'REVOKED')), 
	CONSTRAINT ck_report_deliveries_enum_emaildeliverystatus CHECK (email_delivery_status IN ('NOT_STARTED', 'SENDING', 'ACCEPTED', 'TEMPORARY_FAILURE', 'PERMANENT_FAILURE'))
);

CREATE INDEX ix_report_deliveries_report_version_id ON report_deliveries (report_version_id);

CREATE INDEX ix_report_deliveries_primary_email_id ON report_deliveries (primary_email_id);

CREATE INDEX ix_report_deliveries_status ON report_deliveries (status);

CREATE INDEX ix_report_deliveries_report_id ON report_deliveries (report_id);

CREATE INDEX ix_report_deliveries_period_charge_id ON report_deliveries (period_charge_id);


CREATE TABLE notification_attempts (
	notification_id UUID NOT NULL, 
	attempt_number INTEGER NOT NULL, 
	provider VARCHAR(80) NOT NULL, 
	provider_message_id VARCHAR(255), 
	idempotency_key VARCHAR(255) NOT NULL, 
	status VARCHAR(17) DEFAULT 'STARTED' NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	failure_type VARCHAR(100), 
	failure_code VARCHAR(100), 
	retryable BOOLEAN DEFAULT false NOT NULL, 
	retry_scheduled_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_notification_attempts PRIMARY KEY (id), 
	CONSTRAINT uq_notification_attempt_number UNIQUE (notification_id, attempt_number), 
	CONSTRAINT fk_notification_attempts_notification_id_notifications FOREIGN KEY(notification_id) REFERENCES notifications (id) ON DELETE CASCADE, 
	CONSTRAINT ck_notification_attempts_enum_notificationattemptstatus CHECK (status IN ('STARTED', 'SUCCEEDED', 'ACCEPTED', 'TEMPORARY_FAILURE', 'PERMANENT_FAILURE', 'CANCELLED'))
);

CREATE INDEX ix_notification_attempts_provider_message_id ON notification_attempts (provider_message_id);

CREATE UNIQUE INDEX ix_notification_attempts_idempotency_key ON notification_attempts (idempotency_key);

CREATE INDEX ix_notification_attempts_notification_id ON notification_attempts (notification_id);

CREATE INDEX ix_notification_attempts_status ON notification_attempts (status);


CREATE TABLE statements (
	user_id UUID NOT NULL, 
	inbound_attachment_id UUID NOT NULL, 
	bank_account_id UUID, 
	detected_bank_id UUID, 
	detected_format_id UUID, 
	detected_account_type_id UUID, 
	statement_period_year SMALLINT, 
	statement_period_month SMALLINT, 
	period_start_date DATE, 
	period_end_date DATE, 
	partial_account_identifier VARCHAR(32), 
	currency VARCHAR(3), 
	status VARCHAR(27) DEFAULT 'RECEIVED' NOT NULL, 
	processing_priority VARCHAR(6) DEFAULT 'NORMAL' NOT NULL, 
	movement_count INTEGER DEFAULT 0 NOT NULL, 
	file_hash VARCHAR(64) NOT NULL, 
	content_fingerprint VARCHAR(128), 
	received_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	queued_at TIMESTAMP WITH TIME ZONE, 
	processing_started_at TIMESTAMP WITH TIME ZONE, 
	processed_at TIMESTAMP WITH TIME ZONE, 
	included_in_report_at TIMESTAMP WITH TIME ZONE, 
	file_expires_at TIMESTAMP WITH TIME ZONE, 
	file_deleted_at TIMESTAMP WITH TIME ZONE, 
	error_code VARCHAR(80), 
	error_summary TEXT, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_statements PRIMARY KEY (id), 
	CONSTRAINT uq_statement_attachment UNIQUE (inbound_attachment_id), 
	CONSTRAINT ck_statements_statement_period_month_range CHECK (statement_period_month IS NULL OR statement_period_month BETWEEN 1 AND 12), 
	CONSTRAINT fk_statements_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_statements_inbound_attachment_id_inbound_attachments FOREIGN KEY(inbound_attachment_id) REFERENCES inbound_attachments (id) ON DELETE CASCADE, 
	CONSTRAINT fk_statements_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE SET NULL, 
	CONSTRAINT fk_statements_detected_bank_id_banks FOREIGN KEY(detected_bank_id) REFERENCES banks (id) ON DELETE SET NULL, 
	CONSTRAINT fk_statements_detected_format_id_statement_formats FOREIGN KEY(detected_format_id) REFERENCES statement_formats (id) ON DELETE SET NULL, 
	CONSTRAINT fk_statements_detected_account_type_id_bank_account_types FOREIGN KEY(detected_account_type_id) REFERENCES bank_account_types (id) ON DELETE SET NULL, 
	CONSTRAINT ck_statements_enum_statementstatus CHECK (status IN ('RECEIVED', 'QUEUED', 'PROCESSING', 'WAITING_PASSWORD', 'WAITING_ACCOUNT_ASSOCIATION', 'WAITING_USER_DECISION', 'PROCESSED', 'INCLUDED_IN_REPORT', 'DUPLICATE', 'UNSUPPORTED', 'TEMPORARY_ERROR', 'FINAL_ERROR', 'IGNORED', 'DELETION_PENDING', 'DELETED')), 
	CONSTRAINT ck_statements_enum_processingpriority CHECK (processing_priority IN ('LOW', 'NORMAL', 'HIGH'))
);

CREATE INDEX ix_statements_user_id ON statements (user_id);

CREATE INDEX ix_statements_detected_bank_id ON statements (detected_bank_id);

CREATE INDEX ix_statements_status ON statements (status);

CREATE INDEX ix_statements_file_hash ON statements (file_hash);

CREATE INDEX ix_statement_user_hash ON statements (user_id, file_hash);

CREATE INDEX ix_statements_inbound_attachment_id ON statements (inbound_attachment_id);

CREATE INDEX ix_statements_detected_format_id ON statements (detected_format_id);

CREATE INDEX ix_statements_content_fingerprint ON statements (content_fingerprint);

CREATE INDEX ix_statements_bank_account_id ON statements (bank_account_id);

CREATE INDEX ix_statements_detected_account_type_id ON statements (detected_account_type_id);

CREATE INDEX ix_statements_error_code ON statements (error_code);


CREATE TABLE temporary_file_deletions (
	inbound_attachment_id UUID NOT NULL, 
	scheduled_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	reason VARCHAR(120) NOT NULL, 
	status VARCHAR(21) DEFAULT 'SCHEDULED' NOT NULL, 
	attempt_count INTEGER DEFAULT 0 NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	last_error_code VARCHAR(80), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_temporary_file_deletions PRIMARY KEY (id), 
	CONSTRAINT fk_temporary_file_deletions_inbound_attachment_id_inbou_c133 FOREIGN KEY(inbound_attachment_id) REFERENCES inbound_attachments (id) ON DELETE CASCADE, 
	CONSTRAINT ck_temporary_file_deletions_enum_deletionjobstatus CHECK (status IN ('SCHEDULED', 'IN_PROGRESS', 'COMPLETED', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'CANCELLED', 'BLOCKED_BY_LEGAL_HOLD'))
);

CREATE INDEX ix_temporary_file_deletions_status ON temporary_file_deletions (status);

CREATE INDEX ix_temporary_file_deletions_inbound_attachment_id ON temporary_file_deletions (inbound_attachment_id);


CREATE TABLE delivery_attempts (
	report_delivery_id UUID NOT NULL, 
	channel VARCHAR(5) NOT NULL, 
	attempt_number INTEGER NOT NULL, 
	status VARCHAR(17) DEFAULT 'STARTED' NOT NULL, 
	provider VARCHAR(80), 
	provider_message_id VARCHAR(255), 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	failure_code VARCHAR(100), 
	retryable BOOLEAN DEFAULT false NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_delivery_attempts PRIMARY KEY (id), 
	CONSTRAINT uq_delivery_attempt_number UNIQUE (report_delivery_id, channel, attempt_number), 
	CONSTRAINT fk_delivery_attempts_report_delivery_id_report_deliveries FOREIGN KEY(report_delivery_id) REFERENCES report_deliveries (id) ON DELETE CASCADE, 
	CONSTRAINT ck_delivery_attempts_enum_deliverychannel CHECK (channel IN ('WEB', 'EMAIL')), 
	CONSTRAINT ck_delivery_attempts_enum_deliveryattemptstatus CHECK (status IN ('STARTED', 'SUCCEEDED', 'ACCEPTED', 'TEMPORARY_FAILURE', 'PERMANENT_FAILURE', 'CANCELLED'))
);

CREATE INDEX ix_delivery_attempts_report_delivery_id ON delivery_attempts (report_delivery_id);

CREATE INDEX ix_delivery_attempts_provider_message_id ON delivery_attempts (provider_message_id);

CREATE INDEX ix_delivery_attempts_status ON delivery_attempts (status);


CREATE TABLE refunds (
	period_charge_id UUID NOT NULL, 
	charge_attempt_id UUID, 
	amount NUMERIC(18, 2) NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	reason VARCHAR(22) NOT NULL, 
	status VARCHAR(16) DEFAULT 'PENDING' NOT NULL, 
	provider_refund_id VARCHAR(255), 
	idempotency_key VARCHAR(255) NOT NULL, 
	requested_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	failure_code VARCHAR(100), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_refunds PRIMARY KEY (id), 
	CONSTRAINT fk_refunds_period_charge_id_period_charges FOREIGN KEY(period_charge_id) REFERENCES period_charges (id) ON DELETE CASCADE, 
	CONSTRAINT fk_refunds_charge_attempt_id_charge_attempts FOREIGN KEY(charge_attempt_id) REFERENCES charge_attempts (id) ON DELETE SET NULL, 
	CONSTRAINT ck_refunds_enum_refundreason CHECK (reason IN ('DELIVERY_FAILED', 'PERMANENT_EMAIL_BOUNCE', 'WEB_PUBLICATION_FAILED', 'DUPLICATE_CHARGE', 'TECHNICAL_ERROR', 'SERVICE_NOT_DELIVERED', 'SUPPORT_APPROVED')), 
	CONSTRAINT ck_refunds_enum_refundstatus CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'CANCELLED'))
);

CREATE INDEX ix_refunds_period_charge_id ON refunds (period_charge_id);

CREATE INDEX ix_refunds_status ON refunds (status);

CREATE UNIQUE INDEX ix_refunds_idempotency_key ON refunds (idempotency_key);

CREATE INDEX ix_refunds_charge_attempt_id ON refunds (charge_attempt_id);

CREATE INDEX ix_refunds_provider_refund_id ON refunds (provider_refund_id);


CREATE TABLE account_association_decisions (
	statement_id UUID, 
	bank_account_id UUID, 
	decision_type VARCHAR(20) NOT NULL, 
	confidence_level VARCHAR(6), 
	reason VARCHAR(160) NOT NULL, 
	remember_for_future BOOLEAN DEFAULT false NOT NULL, 
	user_id UUID NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_account_association_decisions PRIMARY KEY (id), 
	CONSTRAINT fk_account_association_decisions_statement_id_statements FOREIGN KEY(statement_id) REFERENCES statements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_account_association_decisions_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE SET NULL, 
	CONSTRAINT ck_account_association_decisions_enum_associationdecisiontype CHECK (decision_type IN ('AUTO_ASSOCIATED', 'USER_ASSOCIATED', 'NEW_ACCOUNT_CREATED', 'DOCUMENT_IGNORED', 'ASSOCIATION_REJECTED')), 
	CONSTRAINT ck_account_association_decisions_enum_confidencelevel CHECK (confidence_level IN ('HIGH', 'MEDIUM', 'LOW', 'NONE')), 
	CONSTRAINT fk_account_association_decisions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_account_association_decisions_bank_account_id ON account_association_decisions (bank_account_id);

CREATE INDEX ix_account_association_decisions_user_id ON account_association_decisions (user_id);

CREATE INDEX ix_account_association_decisions_statement_id ON account_association_decisions (statement_id);


CREATE TABLE processing_attempts (
	statement_id UUID NOT NULL, 
	attempt_number INTEGER NOT NULL, 
	task_id VARCHAR(255), 
	worker_name VARCHAR(160), 
	parser_version VARCHAR(40), 
	status VARCHAR(16) DEFAULT 'STARTED' NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	heartbeat_at TIMESTAMP WITH TIME ZONE, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	duration_ms INTEGER, 
	error_type VARCHAR(100), 
	error_code VARCHAR(80), 
	safe_error_message TEXT, 
	retryable BOOLEAN DEFAULT false NOT NULL, 
	retry_scheduled_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_processing_attempts PRIMARY KEY (id), 
	CONSTRAINT uq_processing_attempt_number UNIQUE (statement_id, attempt_number), 
	CONSTRAINT fk_processing_attempts_statement_id_statements FOREIGN KEY(statement_id) REFERENCES statements (id) ON DELETE CASCADE, 
	CONSTRAINT ck_processing_attempts_enum_processingattemptstatus CHECK (status IN ('STARTED', 'SUCCEEDED', 'FAILED_RETRYABLE', 'FAILED_FINAL', 'INTERRUPTED', 'CANCELLED'))
);

CREATE INDEX ix_processing_attempts_statement_id ON processing_attempts (statement_id);

CREATE INDEX ix_processing_attempts_task_id ON processing_attempts (task_id);

CREATE UNIQUE INDEX uq_processing_attempt_active ON processing_attempts (statement_id) WHERE status = 'STARTED';

CREATE INDEX ix_processing_attempts_status ON processing_attempts (status);


CREATE TABLE movements (
	user_id UUID NOT NULL, 
	statement_id UUID NOT NULL, 
	bank_account_id UUID NOT NULL, 
	monthly_period_id UUID NOT NULL, 
	source_sequence INTEGER NOT NULL, 
	source_operation_id VARCHAR(160), 
	source_row_fingerprint VARCHAR(128) NOT NULL, 
	booking_date DATE NOT NULL, 
	value_date DATE, 
	original_description TEXT NOT NULL, 
	normalized_description TEXT NOT NULL, 
	amount NUMERIC(18, 2) NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	direction VARCHAR(6) NOT NULL, 
	balance_after NUMERIC(18, 2), 
	bank_operation_code VARCHAR(80), 
	raw_operation_type VARCHAR(100), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_movements PRIMARY KEY (id), 
	CONSTRAINT uq_movement_statement_sequence UNIQUE (statement_id, source_sequence), 
	CONSTRAINT fk_movements_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_movements_statement_id_statements FOREIGN KEY(statement_id) REFERENCES statements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_movements_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE CASCADE, 
	CONSTRAINT fk_movements_monthly_period_id_monthly_periods FOREIGN KEY(monthly_period_id) REFERENCES monthly_periods (id) ON DELETE CASCADE, 
	CONSTRAINT ck_movements_enum_movementdirection CHECK (direction IN ('DEBIT', 'CREDIT'))
);

CREATE INDEX ix_movements_user_id ON movements (user_id);

CREATE INDEX ix_movements_monthly_period_id ON movements (monthly_period_id);

CREATE INDEX ix_movements_bank_operation_code ON movements (bank_operation_code);

CREATE INDEX ix_movement_period_date ON movements (monthly_period_id, booking_date);

CREATE INDEX ix_movements_statement_id ON movements (statement_id);

CREATE INDEX ix_movements_direction ON movements (direction);

CREATE INDEX ix_movements_bank_account_id ON movements (bank_account_id);


CREATE TABLE period_expected_accounts (
	monthly_period_id UUID NOT NULL, 
	bank_account_id UUID NOT NULL, 
	expectation_status VARCHAR(15) DEFAULT 'EXPECTED' NOT NULL, 
	expectation_reason VARCHAR(23) NOT NULL, 
	expected_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	statement_id UUID, 
	received_at TIMESTAMP WITH TIME ZONE, 
	fulfilled_at TIMESTAMP WITH TIME ZONE, 
	excluded_at TIMESTAMP WITH TIME ZONE, 
	exclusion_reason VARCHAR(160), 
	reminder_count INTEGER DEFAULT 0 NOT NULL, 
	last_reminder_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_period_expected_accounts PRIMARY KEY (id), 
	CONSTRAINT uq_period_expected_account UNIQUE (monthly_period_id, bank_account_id), 
	CONSTRAINT fk_period_expected_accounts_monthly_period_id_monthly_periods FOREIGN KEY(monthly_period_id) REFERENCES monthly_periods (id) ON DELETE CASCADE, 
	CONSTRAINT fk_period_expected_accounts_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE CASCADE, 
	CONSTRAINT ck_period_expected_accounts_enum_expectedaccountstatus CHECK (expectation_status IN ('EXPECTED', 'RECEIVED', 'PROCESSING', 'ACTION_REQUIRED', 'FULFILLED', 'MISSING', 'EXCLUDED', 'RECEIVED_LATE')), 
	CONSTRAINT ck_period_expected_accounts_enum_expectationreason CHECK (expectation_reason IN ('ACTIVE_AT_PERIOD_OPEN', 'CONFIRMED_DURING_WINDOW', 'USER_REQUESTED', 'STATEMENT_RECEIVED')), 
	CONSTRAINT fk_period_expected_accounts_statement_id_statements FOREIGN KEY(statement_id) REFERENCES statements (id) ON DELETE SET NULL
);

CREATE INDEX ix_period_expected_accounts_expectation_status ON period_expected_accounts (expectation_status);

CREATE INDEX ix_period_expected_accounts_statement_id ON period_expected_accounts (statement_id);

CREATE INDEX ix_period_expected_accounts_bank_account_id ON period_expected_accounts (bank_account_id);

CREATE INDEX ix_period_expected_accounts_monthly_period_id ON period_expected_accounts (monthly_period_id);


CREATE TABLE period_statements (
	monthly_period_id UUID NOT NULL, 
	statement_id UUID NOT NULL, 
	bank_account_id UUID NOT NULL, 
	inclusion_status VARCHAR(8) DEFAULT 'PENDING' NOT NULL, 
	received_late BOOLEAN DEFAULT false NOT NULL, 
	included_from_version_id UUID, 
	excluded_reason VARCHAR(160), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_period_statements PRIMARY KEY (id), 
	CONSTRAINT uq_period_statement_statement UNIQUE (statement_id), 
	CONSTRAINT fk_period_statements_monthly_period_id_monthly_periods FOREIGN KEY(monthly_period_id) REFERENCES monthly_periods (id) ON DELETE CASCADE, 
	CONSTRAINT fk_period_statements_statement_id_statements FOREIGN KEY(statement_id) REFERENCES statements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_period_statements_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE CASCADE, 
	CONSTRAINT ck_period_statements_enum_periodstatementstatus CHECK (inclusion_status IN ('PENDING', 'INCLUDED', 'EXCLUDED', 'REPLACED', 'REMOVED')), 
	CONSTRAINT fk_period_statements_included_from_version_id_report_versions FOREIGN KEY(included_from_version_id) REFERENCES report_versions (id) ON DELETE SET NULL
);

CREATE INDEX ix_period_statements_monthly_period_id ON period_statements (monthly_period_id);

CREATE INDEX ix_period_statements_inclusion_status ON period_statements (inclusion_status);

CREATE INDEX ix_period_statements_statement_id ON period_statements (statement_id);

CREATE INDEX ix_period_statements_bank_account_id ON period_statements (bank_account_id);

CREATE INDEX ix_period_statements_included_from_version_id ON period_statements (included_from_version_id);


CREATE TABLE report_statement_references (
	report_version_id UUID NOT NULL, 
	statement_id UUID NOT NULL, 
	bank_account_id UUID NOT NULL, 
	included_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	inclusion_reason VARCHAR(120) NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_report_statement_references PRIMARY KEY (id), 
	CONSTRAINT uq_report_statement_reference UNIQUE (report_version_id, statement_id), 
	CONSTRAINT fk_report_statement_references_report_version_id_report_107e FOREIGN KEY(report_version_id) REFERENCES report_versions (id) ON DELETE CASCADE, 
	CONSTRAINT fk_report_statement_references_statement_id_statements FOREIGN KEY(statement_id) REFERENCES statements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_report_statement_references_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE CASCADE
);

CREATE INDEX ix_report_statement_references_statement_id ON report_statement_references (statement_id);

CREATE INDEX ix_report_statement_references_bank_account_id ON report_statement_references (bank_account_id);

CREATE INDEX ix_report_statement_references_report_version_id ON report_statement_references (report_version_id);


CREATE TABLE billing_events (
	provider VARCHAR(80) NOT NULL, 
	provider_event_id VARCHAR(255) NOT NULL, 
	event_type VARCHAR(120) NOT NULL, 
	related_charge_attempt_id UUID, 
	related_refund_id UUID, 
	received_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	processed_at TIMESTAMP WITH TIME ZONE, 
	status VARCHAR(10) DEFAULT 'RECEIVED' NOT NULL, 
	safe_payload_reference VARCHAR(512), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_billing_events PRIMARY KEY (id), 
	CONSTRAINT uq_billing_event_provider_event UNIQUE (provider, provider_event_id), 
	CONSTRAINT fk_billing_events_related_charge_attempt_id_charge_attempts FOREIGN KEY(related_charge_attempt_id) REFERENCES charge_attempts (id) ON DELETE SET NULL, 
	CONSTRAINT fk_billing_events_related_refund_id_refunds FOREIGN KEY(related_refund_id) REFERENCES refunds (id) ON DELETE SET NULL, 
	CONSTRAINT ck_billing_events_enum_billingeventstatus CHECK (status IN ('RECEIVED', 'PROCESSING', 'PROCESSED', 'FAILED', 'DUPLICATE'))
);

CREATE INDEX ix_billing_events_related_refund_id ON billing_events (related_refund_id);

CREATE INDEX ix_billing_events_status ON billing_events (status);

CREATE INDEX ix_billing_events_related_charge_attempt_id ON billing_events (related_charge_attempt_id);


CREATE TABLE statement_detections (
	statement_id UUID NOT NULL, 
	processing_attempt_id UUID NOT NULL, 
	detected_bank_id UUID, 
	detected_format_id UUID, 
	detected_account_type_id UUID, 
	partial_identifier VARCHAR(32), 
	period_year SMALLINT, 
	period_month SMALLINT, 
	confidence_level VARCHAR(6) NOT NULL, 
	detection_method VARCHAR(18) NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_statement_detections PRIMARY KEY (id), 
	CONSTRAINT fk_statement_detections_statement_id_statements FOREIGN KEY(statement_id) REFERENCES statements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_statement_detections_processing_attempt_id_processin_52a9 FOREIGN KEY(processing_attempt_id) REFERENCES processing_attempts (id) ON DELETE CASCADE, 
	CONSTRAINT fk_statement_detections_detected_bank_id_banks FOREIGN KEY(detected_bank_id) REFERENCES banks (id) ON DELETE SET NULL, 
	CONSTRAINT fk_statement_detections_detected_format_id_statement_formats FOREIGN KEY(detected_format_id) REFERENCES statement_formats (id) ON DELETE SET NULL, 
	CONSTRAINT fk_statement_detections_detected_account_type_id_bank_a_5f27 FOREIGN KEY(detected_account_type_id) REFERENCES bank_account_types (id) ON DELETE SET NULL, 
	CONSTRAINT ck_statement_detections_enum_confidencelevel CHECK (confidence_level IN ('HIGH', 'MEDIUM', 'LOW', 'NONE')), 
	CONSTRAINT ck_statement_detections_enum_detectionmethod CHECK (detection_method IN ('DOCUMENT_SIGNATURE', 'TEXT_PATTERN', 'LAYOUT_PATTERN', 'ACCOUNT_IDENTIFIER', 'USER_CONFIRMATION'))
);

CREATE INDEX ix_statement_detections_detected_bank_id ON statement_detections (detected_bank_id);

CREATE INDEX ix_statement_detections_statement_id ON statement_detections (statement_id);

CREATE INDEX ix_statement_detections_detected_format_id ON statement_detections (detected_format_id);

CREATE INDEX ix_statement_detections_processing_attempt_id ON statement_detections (processing_attempt_id);

CREATE INDEX ix_statement_detections_detected_account_type_id ON statement_detections (detected_account_type_id);


CREATE TABLE statement_validations (
	statement_id UUID NOT NULL, 
	processing_attempt_id UUID NOT NULL, 
	validation_type VARCHAR(20) NOT NULL, 
	result VARCHAR(19) NOT NULL, 
	severity VARCHAR(8) NOT NULL, 
	code VARCHAR(100) NOT NULL, 
	details_safe TEXT, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_statement_validations PRIMARY KEY (id), 
	CONSTRAINT fk_statement_validations_statement_id_statements FOREIGN KEY(statement_id) REFERENCES statements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_statement_validations_processing_attempt_id_processi_7c53 FOREIGN KEY(processing_attempt_id) REFERENCES processing_attempts (id) ON DELETE CASCADE, 
	CONSTRAINT ck_statement_validations_enum_validationtype CHECK (validation_type IN ('FILE_INTEGRITY', 'DOCUMENT_TYPE', 'BANK_DETECTION', 'FORMAT_DETECTION', 'PERIOD_VALIDATION', 'MOVEMENT_STRUCTURE', 'TOTAL_RECONCILIATION', 'DUPLICATE_DETECTION', 'ACCOUNT_ASSOCIATION')), 
	CONSTRAINT ck_statement_validations_enum_validationresult CHECK (result IN ('VALID', 'VALID_WITH_WARNINGS', 'INVALID_RETRYABLE', 'INVALID_FINAL')), 
	CONSTRAINT ck_statement_validations_enum_severity CHECK (severity IN ('INFO', 'WARNING', 'ERROR', 'BLOCKING'))
);

CREATE INDEX ix_statement_validations_statement_id ON statement_validations (statement_id);

CREATE INDEX ix_statement_validations_processing_attempt_id ON statement_validations (processing_attempt_id);


CREATE TABLE transfer_matches (
	user_id UUID NOT NULL, 
	outgoing_movement_id UUID NOT NULL, 
	incoming_movement_id UUID NOT NULL, 
	match_status VARCHAR(14) DEFAULT 'SUGGESTED' NOT NULL, 
	match_level VARCHAR(6) NOT NULL, 
	match_method VARCHAR(22) NOT NULL, 
	amount_difference NUMERIC(18, 2) DEFAULT 0 NOT NULL, 
	date_difference_days INTEGER NOT NULL, 
	confirmed_by_user BOOLEAN DEFAULT false NOT NULL, 
	confirmed_at TIMESTAMP WITH TIME ZONE, 
	rejected_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_transfer_matches PRIMARY KEY (id), 
	CONSTRAINT uq_transfer_match_pair UNIQUE (outgoing_movement_id, incoming_movement_id), 
	CONSTRAINT ck_transfer_matches_transfer_match_distinct_movements CHECK (outgoing_movement_id <> incoming_movement_id), 
	CONSTRAINT fk_transfer_matches_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_transfer_matches_outgoing_movement_id_movements FOREIGN KEY(outgoing_movement_id) REFERENCES movements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_transfer_matches_incoming_movement_id_movements FOREIGN KEY(incoming_movement_id) REFERENCES movements (id) ON DELETE CASCADE, 
	CONSTRAINT ck_transfer_matches_enum_transfermatchstatus CHECK (match_status IN ('SUGGESTED', 'AUTO_CONFIRMED', 'USER_CONFIRMED', 'REJECTED', 'REVOKED')), 
	CONSTRAINT ck_transfer_matches_enum_confidencelevel CHECK (match_level IN ('HIGH', 'MEDIUM', 'LOW', 'NONE')), 
	CONSTRAINT ck_transfer_matches_enum_transfermatchmethod CHECK (match_method IN ('EXACT_AMOUNT_AND_DATE', 'EXACT_AMOUNT_NEAR_DATE', 'KNOWN_OWN_ACCOUNT', 'BANK_REFERENCE', 'USER_CONFIRMATION'))
);

CREATE INDEX ix_transfer_matches_incoming_movement_id ON transfer_matches (incoming_movement_id);

CREATE INDEX ix_transfer_matches_match_status ON transfer_matches (match_status);

CREATE INDEX ix_transfer_matches_user_id ON transfer_matches (user_id);

CREATE INDEX ix_transfer_matches_outgoing_movement_id ON transfer_matches (outgoing_movement_id);


CREATE TABLE correction_instructions (
	correction_request_id UUID NOT NULL, 
	movement_id UUID, 
	reference_code VARCHAR(20), 
	original_instruction TEXT, 
	normalized_command VARCHAR(255), 
	requested_movement_type VARCHAR(20), 
	requested_category_id UUID, 
	requested_spending_treatment VARCHAR(8), 
	requested_scope VARCHAR(21) DEFAULT 'CURRENT_MOVEMENT_ONLY' NOT NULL, 
	status VARCHAR(22) DEFAULT 'RECEIVED' NOT NULL, 
	failure_reason VARCHAR(160), 
	applied_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_correction_instructions PRIMARY KEY (id), 
	CONSTRAINT fk_correction_instructions_correction_request_id_correc_0dd4 FOREIGN KEY(correction_request_id) REFERENCES correction_requests (id) ON DELETE CASCADE, 
	CONSTRAINT fk_correction_instructions_movement_id_movements FOREIGN KEY(movement_id) REFERENCES movements (id) ON DELETE SET NULL, 
	CONSTRAINT ck_correction_instructions_enum_movementtype CHECK (requested_movement_type IN ('PURCHASE', 'TRANSFER_OUT', 'TRANSFER_IN', 'OWN_ACCOUNT_TRANSFER', 'FEE', 'INTEREST', 'CASH_WITHDRAWAL', 'REFUND', 'REVERSAL', 'SALARY', 'DEPOSIT', 'LOAN', 'REIMBURSEMENT', 'SERVICE_PAYMENT', 'TAX_PAYMENT', 'OTHER_DEBIT', 'OTHER_CREDIT', 'UNKNOWN')), 
	CONSTRAINT fk_correction_instructions_requested_category_id_categories FOREIGN KEY(requested_category_id) REFERENCES categories (id) ON DELETE SET NULL, 
	CONSTRAINT ck_correction_instructions_enum_spendingtreatment CHECK (requested_spending_treatment IN ('INCLUDED', 'EXCLUDED', 'PENDING')), 
	CONSTRAINT ck_correction_instructions_enum_correctionscope CHECK (requested_scope IN ('CURRENT_MOVEMENT_ONLY', 'REMEMBER_SIMILAR')), 
	CONSTRAINT ck_correction_instructions_enum_correctioninstructionstatus CHECK (status IN ('RECEIVED', 'INTERPRETED', 'APPLIED', 'AMBIGUOUS', 'INVALID_REFERENCE', 'REQUIRES_CLARIFICATION', 'REJECTED'))
);

CREATE INDEX ix_correction_instructions_correction_request_id ON correction_instructions (correction_request_id);

CREATE INDEX ix_correction_instructions_movement_id ON correction_instructions (movement_id);

CREATE INDEX ix_correction_instructions_requested_category_id ON correction_instructions (requested_category_id);

CREATE INDEX ix_correction_instructions_status ON correction_instructions (status);

CREATE INDEX ix_correction_instructions_reference_code ON correction_instructions (reference_code);


CREATE TABLE pending_actions (
	user_id UUID NOT NULL, 
	action_type VARCHAR(32) NOT NULL, 
	priority VARCHAR(6) NOT NULL, 
	status VARCHAR(9) DEFAULT 'PENDING' NOT NULL, 
	title VARCHAR(180) NOT NULL, 
	description TEXT NOT NULL, 
	blocking_scope VARCHAR(14) NOT NULL, 
	related_entity_type VARCHAR(80) NOT NULL, 
	related_entity_id UUID NOT NULL, 
	monthly_period_id UUID, 
	statement_id UUID, 
	movement_id UUID, 
	bank_account_id UUID, 
	report_id UUID, 
	available_options JSONB, 
	default_behavior VARCHAR(180) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE, 
	resolved_at TIMESTAMP WITH TIME ZONE, 
	discarded_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_pending_actions PRIMARY KEY (id), 
	CONSTRAINT fk_pending_actions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_pending_actions_enum_pendingactiontype CHECK (action_type IN ('ENTER_STATEMENT_PASSWORD', 'UPDATE_STATEMENT_PASSWORD', 'ASSOCIATE_STATEMENT_ACCOUNT', 'CONFIRM_TRANSFER', 'CLASSIFY_RELEVANT_MOVEMENT', 'RESOLVE_DIFFERENT_BANK', 'CONFIRM_STATEMENT_VERSION', 'REVIEW_UNSUPPORTED_DOCUMENT', 'RECOVER_PRIMARY_EMAIL', 'UPDATE_PAYMENT_METHOD', 'CONFIRM_PERIOD_ACCOUNT_EXCLUSION', 'CLARIFY_EMAIL_CORRECTION')), 
	CONSTRAINT ck_pending_actions_enum_priority CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH')), 
	CONSTRAINT ck_pending_actions_enum_pendingactionstatus CHECK (status IN ('PENDING', 'IN_REVIEW', 'RESOLVED', 'DISCARDED', 'EXPIRED', 'CANCELLED')), 
	CONSTRAINT ck_pending_actions_enum_blockingscope CHECK (blocking_scope IN ('NONE', 'STATEMENT', 'MOVEMENT', 'BANK_ACCOUNT', 'MONTHLY_PERIOD', 'REPORT', 'DELIVERY', 'ACCOUNT')), 
	CONSTRAINT fk_pending_actions_monthly_period_id_monthly_periods FOREIGN KEY(monthly_period_id) REFERENCES monthly_periods (id) ON DELETE CASCADE, 
	CONSTRAINT fk_pending_actions_statement_id_statements FOREIGN KEY(statement_id) REFERENCES statements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_pending_actions_movement_id_movements FOREIGN KEY(movement_id) REFERENCES movements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_pending_actions_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE CASCADE, 
	CONSTRAINT fk_pending_actions_report_id_reports FOREIGN KEY(report_id) REFERENCES reports (id) ON DELETE CASCADE
);

CREATE INDEX ix_pending_actions_related_entity_id ON pending_actions (related_entity_id);

CREATE INDEX ix_pending_actions_movement_id ON pending_actions (movement_id);

CREATE INDEX ix_pending_actions_user_id ON pending_actions (user_id);

CREATE INDEX ix_pending_actions_priority ON pending_actions (priority);

CREATE INDEX ix_pending_actions_monthly_period_id ON pending_actions (monthly_period_id);

CREATE INDEX ix_pending_actions_bank_account_id ON pending_actions (bank_account_id);

CREATE INDEX ix_pending_actions_action_type ON pending_actions (action_type);

CREATE INDEX ix_pending_actions_statement_id ON pending_actions (statement_id);

CREATE INDEX ix_pending_actions_report_id ON pending_actions (report_id);

CREATE INDEX ix_pending_actions_status ON pending_actions (status);


CREATE TABLE classification_rules (
	rule_type VARCHAR(19) NOT NULL, 
	scope VARCHAR(15) NOT NULL, 
	owner_user_id UUID, 
	bank_id UUID, 
	bank_account_id UUID, 
	counterparty_id UUID, 
	priority INTEGER DEFAULT 100 NOT NULL, 
	status VARCHAR(10) DEFAULT 'ACTIVE' NOT NULL, 
	version INTEGER DEFAULT 1 NOT NULL, 
	supersedes_rule_id UUID, 
	authorized_by_user BOOLEAN DEFAULT false NOT NULL, 
	created_from_correction_id UUID, 
	application_scope VARCHAR(25) DEFAULT 'CURRENT_PERIOD_AND_FUTURE' NOT NULL, 
	effective_from TIMESTAMP WITH TIME ZONE NOT NULL, 
	effective_until TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_classification_rules PRIMARY KEY (id), 
	CONSTRAINT ck_classification_rules_enum_ruletype CHECK (rule_type IN ('BANK_OPERATION', 'SYSTEM_COUNTERPARTY', 'SYSTEM_GENERAL', 'USER_REMEMBERED', 'MOVEMENT_OVERRIDE', 'OWN_TRANSFER', 'REVERSAL', 'REFUND')), 
	CONSTRAINT ck_classification_rules_enum_rulescope CHECK (scope IN ('SINGLE_MOVEMENT', 'BANK_ACCOUNT', 'USER', 'BANK', 'SYSTEM')), 
	CONSTRAINT fk_classification_rules_owner_user_id_users FOREIGN KEY(owner_user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT fk_classification_rules_bank_id_banks FOREIGN KEY(bank_id) REFERENCES banks (id) ON DELETE SET NULL, 
	CONSTRAINT fk_classification_rules_bank_account_id_bank_accounts FOREIGN KEY(bank_account_id) REFERENCES bank_accounts (id) ON DELETE CASCADE, 
	CONSTRAINT fk_classification_rules_counterparty_id_counterparties FOREIGN KEY(counterparty_id) REFERENCES counterparties (id) ON DELETE SET NULL, 
	CONSTRAINT ck_classification_rules_enum_rulestatus CHECK (status IN ('ACTIVE', 'PAUSED', 'SUPERSEDED', 'DELETED')), 
	CONSTRAINT fk_classification_rules_supersedes_rule_id_classification_rules FOREIGN KEY(supersedes_rule_id) REFERENCES classification_rules (id) ON DELETE SET NULL, 
	CONSTRAINT fk_classification_rules_created_from_correction_id_corr_6c43 FOREIGN KEY(created_from_correction_id) REFERENCES correction_instructions (id) ON DELETE SET NULL, 
	CONSTRAINT ck_classification_rules_enum_ruleapplicationscope CHECK (application_scope IN ('FUTURE_ONLY', 'CURRENT_PERIOD_AND_FUTURE', 'SELECTED_MOVEMENTS'))
);

CREATE INDEX ix_classification_rules_owner_user_id ON classification_rules (owner_user_id);

CREATE INDEX ix_classification_rules_counterparty_id ON classification_rules (counterparty_id);

CREATE INDEX ix_classification_rules_supersedes_rule_id ON classification_rules (supersedes_rule_id);

CREATE INDEX ix_classification_rules_scope ON classification_rules (scope);

CREATE INDEX ix_classification_rules_bank_id ON classification_rules (bank_id);

CREATE INDEX ix_classification_rules_status ON classification_rules (status);

CREATE INDEX ix_classification_rules_created_from_correction_id ON classification_rules (created_from_correction_id);

CREATE INDEX ix_classification_rules_rule_type ON classification_rules (rule_type);

CREATE INDEX ix_classification_rules_bank_account_id ON classification_rules (bank_account_id);


CREATE TABLE action_responses (
	pending_action_id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	channel VARCHAR(16) NOT NULL, 
	session_id UUID, 
	inbound_email_id UUID, 
	response_type VARCHAR(100) NOT NULL, 
	structured_value JSONB, 
	remember_decision BOOLEAN DEFAULT false NOT NULL, 
	status VARCHAR(22) DEFAULT 'RECEIVED' NOT NULL, 
	received_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	applied_at TIMESTAMP WITH TIME ZONE, 
	failure_code VARCHAR(100), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_action_responses PRIMARY KEY (id), 
	CONSTRAINT fk_action_responses_pending_action_id_pending_actions FOREIGN KEY(pending_action_id) REFERENCES pending_actions (id) ON DELETE CASCADE, 
	CONSTRAINT fk_action_responses_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	CONSTRAINT ck_action_responses_enum_actionchannel CHECK (channel IN ('WEB', 'EMAIL', 'SUPPORT_ASSISTED')), 
	CONSTRAINT fk_action_responses_session_id_sessions FOREIGN KEY(session_id) REFERENCES sessions (id) ON DELETE SET NULL, 
	CONSTRAINT fk_action_responses_inbound_email_id_inbound_emails FOREIGN KEY(inbound_email_id) REFERENCES inbound_emails (id) ON DELETE SET NULL, 
	CONSTRAINT ck_action_responses_enum_actionresponsestatus CHECK (status IN ('RECEIVED', 'VALIDATING', 'APPLIED', 'REJECTED', 'REQUIRES_CLARIFICATION'))
);

CREATE INDEX ix_action_responses_pending_action_id ON action_responses (pending_action_id);

CREATE INDEX ix_action_responses_session_id ON action_responses (session_id);

CREATE INDEX ix_action_responses_user_id ON action_responses (user_id);

CREATE INDEX ix_action_responses_inbound_email_id ON action_responses (inbound_email_id);

CREATE INDEX ix_action_responses_status ON action_responses (status);


CREATE TABLE rule_conditions (
	classification_rule_id UUID NOT NULL, 
	field_name VARCHAR(80) NOT NULL, 
	operator VARCHAR(18) NOT NULL, 
	comparison_value JSONB NOT NULL, 
	condition_order INTEGER DEFAULT 0 NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_rule_conditions PRIMARY KEY (id), 
	CONSTRAINT fk_rule_conditions_classification_rule_id_classification_rules FOREIGN KEY(classification_rule_id) REFERENCES classification_rules (id) ON DELETE CASCADE, 
	CONSTRAINT ck_rule_conditions_enum_ruleoperator CHECK (operator IN ('EQUALS', 'NOT_EQUALS', 'CONTAINS', 'STARTS_WITH', 'BETWEEN', 'GREATER_THAN', 'LESS_THAN', 'IN', 'CONTROLLED_PATTERN'))
);

CREATE INDEX ix_rule_conditions_classification_rule_id ON rule_conditions (classification_rule_id);


CREATE TABLE rule_actions (
	classification_rule_id UUID NOT NULL, 
	movement_type VARCHAR(20), 
	category_id UUID, 
	counterparty_id UUID, 
	spending_treatment VARCHAR(8), 
	requires_confirmation BOOLEAN DEFAULT false NOT NULL, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_rule_actions PRIMARY KEY (id), 
	CONSTRAINT fk_rule_actions_classification_rule_id_classification_rules FOREIGN KEY(classification_rule_id) REFERENCES classification_rules (id) ON DELETE CASCADE, 
	CONSTRAINT ck_rule_actions_enum_movementtype CHECK (movement_type IN ('PURCHASE', 'TRANSFER_OUT', 'TRANSFER_IN', 'OWN_ACCOUNT_TRANSFER', 'FEE', 'INTEREST', 'CASH_WITHDRAWAL', 'REFUND', 'REVERSAL', 'SALARY', 'DEPOSIT', 'LOAN', 'REIMBURSEMENT', 'SERVICE_PAYMENT', 'TAX_PAYMENT', 'OTHER_DEBIT', 'OTHER_CREDIT', 'UNKNOWN')), 
	CONSTRAINT fk_rule_actions_category_id_categories FOREIGN KEY(category_id) REFERENCES categories (id) ON DELETE SET NULL, 
	CONSTRAINT fk_rule_actions_counterparty_id_counterparties FOREIGN KEY(counterparty_id) REFERENCES counterparties (id) ON DELETE SET NULL, 
	CONSTRAINT ck_rule_actions_enum_spendingtreatment CHECK (spending_treatment IN ('INCLUDED', 'EXCLUDED', 'PENDING'))
);

CREATE INDEX ix_rule_actions_category_id ON rule_actions (category_id);

CREATE INDEX ix_rule_actions_classification_rule_id ON rule_actions (classification_rule_id);

CREATE INDEX ix_rule_actions_counterparty_id ON rule_actions (counterparty_id);


CREATE TABLE movement_classifications (
	movement_id UUID NOT NULL, 
	movement_type VARCHAR(20) NOT NULL, 
	classification_status VARCHAR(20) NOT NULL, 
	spending_treatment VARCHAR(8) NOT NULL, 
	category_id UUID, 
	counterparty_id UUID, 
	applied_rule_id UUID, 
	transfer_match_id UUID, 
	confidence_level VARCHAR(6) NOT NULL, 
	classification_source VARCHAR(22) NOT NULL, 
	requires_user_action BOOLEAN DEFAULT false NOT NULL, 
	classified_at TIMESTAMP WITH TIME ZONE, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_movement_classifications PRIMARY KEY (id), 
	CONSTRAINT uq_movement_current_classification UNIQUE (movement_id), 
	CONSTRAINT fk_movement_classifications_movement_id_movements FOREIGN KEY(movement_id) REFERENCES movements (id) ON DELETE CASCADE, 
	CONSTRAINT ck_movement_classifications_enum_movementtype CHECK (movement_type IN ('PURCHASE', 'TRANSFER_OUT', 'TRANSFER_IN', 'OWN_ACCOUNT_TRANSFER', 'FEE', 'INTEREST', 'CASH_WITHDRAWAL', 'REFUND', 'REVERSAL', 'SALARY', 'DEPOSIT', 'LOAN', 'REIMBURSEMENT', 'SERVICE_PAYMENT', 'TAX_PAYMENT', 'OTHER_DEBIT', 'OTHER_CREDIT', 'UNKNOWN')), 
	CONSTRAINT ck_movement_classifications_enum_classificationstatus CHECK (classification_status IN ('UNCLASSIFIED', 'SYSTEM_CLASSIFIED', 'USER_CLASSIFIED', 'PENDING_CONFIRMATION', 'CONFIRMED', 'EXCLUDED', 'REVIEW_REQUIRED')), 
	CONSTRAINT ck_movement_classifications_enum_spendingtreatment CHECK (spending_treatment IN ('INCLUDED', 'EXCLUDED', 'PENDING')), 
	CONSTRAINT fk_movement_classifications_category_id_categories FOREIGN KEY(category_id) REFERENCES categories (id) ON DELETE SET NULL, 
	CONSTRAINT fk_movement_classifications_counterparty_id_counterparties FOREIGN KEY(counterparty_id) REFERENCES counterparties (id) ON DELETE SET NULL, 
	CONSTRAINT fk_movement_classifications_applied_rule_id_classificat_e1b2 FOREIGN KEY(applied_rule_id) REFERENCES classification_rules (id) ON DELETE SET NULL, 
	CONSTRAINT fk_movement_classifications_transfer_match_id_transfer_matches FOREIGN KEY(transfer_match_id) REFERENCES transfer_matches (id) ON DELETE SET NULL, 
	CONSTRAINT ck_movement_classifications_enum_confidencelevel CHECK (confidence_level IN ('HIGH', 'MEDIUM', 'LOW', 'NONE')), 
	CONSTRAINT ck_movement_classifications_enum_classificationsource CHECK (classification_source IN ('INITIAL_PROCESSING', 'RULE_REEVALUATION', 'USER_WEB_CORRECTION', 'USER_EMAIL_CORRECTION', 'TRANSFER_CONFIRMATION', 'STATEMENT_REPROCESSING', 'SUPPORT_CORRECTION'))
);

CREATE INDEX ix_movement_classifications_counterparty_id ON movement_classifications (counterparty_id);

CREATE INDEX ix_movement_classifications_movement_id ON movement_classifications (movement_id);

CREATE INDEX ix_movement_classifications_applied_rule_id ON movement_classifications (applied_rule_id);

CREATE INDEX ix_movement_classifications_category_id ON movement_classifications (category_id);

CREATE INDEX ix_movement_classifications_transfer_match_id ON movement_classifications (transfer_match_id);


CREATE TABLE movement_classification_history (
	movement_id UUID NOT NULL, 
	previous_type VARCHAR(64), 
	new_type VARCHAR(64) NOT NULL, 
	previous_category_id UUID, 
	new_category_id UUID, 
	previous_spending_treatment VARCHAR(32), 
	new_spending_treatment VARCHAR(32) NOT NULL, 
	previous_counterparty_id UUID, 
	new_counterparty_id UUID, 
	classification_rule_id UUID, 
	correction_instruction_id UUID, 
	transfer_match_id UUID, 
	change_source VARCHAR(22) NOT NULL, 
	actor_type VARCHAR(16) NOT NULL, 
	actor_id UUID, 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_movement_classification_history PRIMARY KEY (id), 
	CONSTRAINT fk_movement_classification_history_movement_id_movements FOREIGN KEY(movement_id) REFERENCES movements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_movement_classification_history_previous_category_id_b428 FOREIGN KEY(previous_category_id) REFERENCES categories (id) ON DELETE SET NULL, 
	CONSTRAINT fk_movement_classification_history_new_category_id_categories FOREIGN KEY(new_category_id) REFERENCES categories (id) ON DELETE SET NULL, 
	CONSTRAINT fk_movement_classification_history_previous_counterpart_87ca FOREIGN KEY(previous_counterparty_id) REFERENCES counterparties (id) ON DELETE SET NULL, 
	CONSTRAINT fk_movement_classification_history_new_counterparty_id__2960 FOREIGN KEY(new_counterparty_id) REFERENCES counterparties (id) ON DELETE SET NULL, 
	CONSTRAINT fk_movement_classification_history_classification_rule__a1f8 FOREIGN KEY(classification_rule_id) REFERENCES classification_rules (id) ON DELETE SET NULL, 
	CONSTRAINT fk_movement_classification_history_correction_instructi_0b9b FOREIGN KEY(correction_instruction_id) REFERENCES correction_instructions (id) ON DELETE SET NULL, 
	CONSTRAINT fk_movement_classification_history_transfer_match_id_tr_74b7 FOREIGN KEY(transfer_match_id) REFERENCES transfer_matches (id) ON DELETE SET NULL, 
	CONSTRAINT ck_movement_classification_history_enum_classificationsource CHECK (change_source IN ('INITIAL_PROCESSING', 'RULE_REEVALUATION', 'USER_WEB_CORRECTION', 'USER_EMAIL_CORRECTION', 'TRANSFER_CONFIRMATION', 'STATEMENT_REPROCESSING', 'SUPPORT_CORRECTION')), 
	CONSTRAINT ck_movement_classification_history_enum_actortype CHECK (actor_type IN ('USER', 'SYSTEM', 'WORKER', 'SCHEDULER', 'SUPPORT', 'ADMINISTRATOR', 'PAYMENT_PROVIDER', 'EMAIL_PROVIDER'))
);

CREATE INDEX ix_movement_classification_history_previous_category_id ON movement_classification_history (previous_category_id);

CREATE INDEX ix_movement_classification_history_new_counterparty_id ON movement_classification_history (new_counterparty_id);

CREATE INDEX ix_movement_classification_history_transfer_match_id ON movement_classification_history (transfer_match_id);

CREATE INDEX ix_movement_classification_history_new_category_id ON movement_classification_history (new_category_id);

CREATE INDEX ix_movement_classification_history_classification_rule_id ON movement_classification_history (classification_rule_id);

CREATE INDEX ix_movement_classification_history_movement_id ON movement_classification_history (movement_id);

CREATE INDEX ix_movement_classification_history_previous_counterparty_id ON movement_classification_history (previous_counterparty_id);

CREATE INDEX ix_movement_classification_history_correction_instruction_id ON movement_classification_history (correction_instruction_id);


CREATE TABLE report_movement_references (
	report_version_id UUID NOT NULL, 
	movement_id UUID NOT NULL, 
	classification_history_id UUID, 
	category_id UUID, 
	spending_treatment VARCHAR(8) NOT NULL, 
	amount_effect NUMERIC(18, 2) NOT NULL, 
	reference_code VARCHAR(20), 
	id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	CONSTRAINT pk_report_movement_references PRIMARY KEY (id), 
	CONSTRAINT uq_report_movement_reference UNIQUE (report_version_id, movement_id), 
	CONSTRAINT fk_report_movement_references_report_version_id_report_versions FOREIGN KEY(report_version_id) REFERENCES report_versions (id) ON DELETE CASCADE, 
	CONSTRAINT fk_report_movement_references_movement_id_movements FOREIGN KEY(movement_id) REFERENCES movements (id) ON DELETE CASCADE, 
	CONSTRAINT fk_report_movement_references_classification_history_id_b9aa FOREIGN KEY(classification_history_id) REFERENCES movement_classification_history (id) ON DELETE SET NULL, 
	CONSTRAINT fk_report_movement_references_category_id_categories FOREIGN KEY(category_id) REFERENCES categories (id) ON DELETE SET NULL, 
	CONSTRAINT ck_report_movement_references_enum_spendingtreatment CHECK (spending_treatment IN ('INCLUDED', 'EXCLUDED', 'PENDING'))
);

CREATE INDEX ix_report_movement_references_classification_history_id ON report_movement_references (classification_history_id);

CREATE INDEX ix_report_movement_references_reference_code ON report_movement_references (reference_code);

CREATE INDEX ix_report_movement_references_report_version_id ON report_movement_references (report_version_id);

CREATE INDEX ix_report_movement_references_category_id ON report_movement_references (category_id);

CREATE INDEX ix_report_movement_references_movement_id ON report_movement_references (movement_id);

ALTER TABLE reports ADD CONSTRAINT fk_reports_current_version_id_report_versions FOREIGN KEY(current_version_id) REFERENCES report_versions (id) ON DELETE SET NULL;

ALTER TABLE reports ADD CONSTRAINT fk_reports_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE subscriptions ADD CONSTRAINT fk_subscriptions_billing_plan_id_billing_plans FOREIGN KEY(billing_plan_id) REFERENCES billing_plans (id) ON DELETE RESTRICT;

ALTER TABLE report_versions ADD CONSTRAINT fk_report_versions_primary_category_id_categories FOREIGN KEY(primary_category_id) REFERENCES categories (id) ON DELETE SET NULL;

ALTER TABLE payment_method_references ADD CONSTRAINT fk_payment_method_references_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE report_versions ADD CONSTRAINT fk_report_versions_report_id_reports FOREIGN KEY(report_id) REFERENCES reports (id) ON DELETE CASCADE;

ALTER TABLE subscriptions ADD CONSTRAINT fk_subscriptions_default_payment_method_id_payment_meth_3e76 FOREIGN KEY(default_payment_method_id) REFERENCES payment_method_references (id) ON DELETE SET NULL;

ALTER TABLE reports ADD CONSTRAINT fk_reports_monthly_period_id_monthly_periods FOREIGN KEY(monthly_period_id) REFERENCES monthly_periods (id) ON DELETE CASCADE;

ALTER TABLE subscriptions ADD CONSTRAINT fk_subscriptions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE payment_method_references ADD CONSTRAINT fk_payment_method_references_subscription_id_subscriptions FOREIGN KEY(subscription_id) REFERENCES subscriptions (id) ON DELETE CASCADE;

ALTER TABLE report_versions ADD CONSTRAINT fk_report_versions_period_consolidation_id_period_conso_0382 FOREIGN KEY(period_consolidation_id) REFERENCES period_consolidations (id) ON DELETE CASCADE;
