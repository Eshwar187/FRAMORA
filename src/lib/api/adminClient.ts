/**
 * FRAMORA Phase 2K: Owner Control Center & Platform Administration API Client
 */

import { API_BASE_URL } from '$lib/config/api';

export interface PlatformOverview {
	user_metrics: {
		total_users: number;
		active_users: number;
		suspended_users: number;
		owners: number;
		admins: number;
		new_users_in_period: number;
	};
	project_metrics: {
		total_projects: number;
		new_projects_in_period: number;
	};
	media_metrics: {
		total_media_assets: number;
		total_storage_bytes: number;
		total_storage_gb: number;
		video_assets: number;
		audio_assets: number;
		image_assets: number;
		unreferenced_assets: number;
	};
	render_metrics: {
		total_renders: number;
		renders_queued: number;
		renders_in_progress: number;
		renders_completed: number;
		renders_failed: number;
	};
	recent_audit_logs: AdminAuditLog[];
	generated_at: string;
}

export interface AdminUser {
	id: string;
	email: string;
	studio_name: string | null;
	role: 'owner' | 'admin' | 'user' | string;
	is_active: boolean;
	is_suspended: boolean;
	suspended_at: string | null;
	suspension_reason: string | null;
	project_count: number;
	media_count: number;
	render_count: number;
	created_at: string | null;
	last_login_at: string | null;
}

export interface AdminUserListResponse {
	users: AdminUser[];
	total: number;
	page: number;
	limit: number;
}

export interface AdminUserDetails {
	user: AdminUser;
	stats: {
		storage_quota_bytes: number;
		used_storage_bytes: number;
		storage_usage_percent: number;
		project_count: number;
		media_count: number;
		render_count: number;
	};
	recent_projects: any[];
	recent_media: any[];
	recent_renders: any[];
}

export interface AdminProject {
	id: string;
	title: string;
	user_id: string;
	user_email: string | null;
	user_studio: string | null;
	asset_count: number;
	render_count: number;
	created_at: string | null;
	updated_at: string | null;
}

export interface AdminMediaAsset {
	id: string;
	original_filename: string;
	media_type: string;
	file_size_bytes: number;
	duration_seconds: number | null;
	user_id: string;
	user_email: string | null;
	has_proxy: boolean;
	project_count: number;
	project_ids: string[];
	created_at: string | null;
}

export interface AdminRenderJob {
	id: string;
	project_id: string;
	project_title: string | null;
	user_id: string;
	user_email: string | null;
	status: 'queued' | 'rendering' | 'completed' | 'failed' | 'cancelled' | string;
	progress: number;
	target_format: string | null;
	resolution: string | null;
	duration_seconds: number | null;
	file_size_bytes: number | null;
	error_message: string | null;
	created_at: string | null;
	completed_at: string | null;
}

export interface AIServiceConfig {
	capability_id: string;
	name: string;
	is_enabled: boolean;
	max_processing_duration_sec: number;
	rate_limit_per_min: number;
	config_json: Record<string, any>;
	updated_at: string | null;
	updated_by: string | null;
}

export interface FeatureFlag {
	key: string;
	name: string;
	description: string | null;
	is_enabled: boolean;
	rollout_percentage: number;
	user_targets: string[];
	updated_at: string | null;
	updated_by: string | null;
}

export interface MaintenanceStatus {
	is_maintenance_mode: boolean;
	reason: string | null;
	allowed_service_prefixes: string[];
	disabled_services: string[];
	active_since: string | null;
	set_by: string | null;
}

export interface ServiceHealth {
	status: 'healthy' | 'degraded' | 'unavailable' | 'unknown' | string;
	latency_ms: number | null;
	message: string | null;
	details?: Record<string, any> | null;
}

export interface SystemHealth {
	overall_status: 'healthy' | 'degraded' | 'unavailable';
	database: ServiceHealth;
	redis: ServiceHealth;
	storage: ServiceHealth;
	celery_queues: ServiceHealth;
	timestamp: string;
}

export interface AdminAuditLog {
	id: string;
	actor_id: string;
	actor_email: string;
	action: string;
	target_resource: string;
	target_id: string | null;
	previous_value_json: Record<string, any> | null;
	new_value_json: Record<string, any> | null;
	reason: string | null;
	ip_address: string | null;
	status: string;
	created_at: string;
}

class AdminClient {
	private baseUrl = `${API_BASE_URL}/api/v2/admin`;

	private getHeaders(): HeadersInit {
		const token = typeof localStorage !== 'undefined' ? localStorage.getItem('framora_access_token') : null;
		return {
			'Content-Type': 'application/json',
			...(token ? { Authorization: `Bearer ${token}` } : {})
		};
	}

	private async handleResponse<T>(res: Response): Promise<T> {
		if (!res.ok) {
			let errorMsg = `Admin Request Failed (${res.status})`;
			try {
				const data = await res.json();
				if (data.detail) errorMsg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
			} catch (_) {}
			throw new Error(errorMsg);
		}
		return res.json();
	}

	// Bootstrap
	async bootstrap(email: string, secretKey?: string): Promise<{ success: boolean; message: string; role?: string }> {
		const res = await fetch(`${this.baseUrl}/bootstrap`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ email, secret_key: secretKey })
		});
		return this.handleResponse(res);
	}

	// Overview
	async getOverview(days = 30): Promise<PlatformOverview> {
		const res = await fetch(`${this.baseUrl}/overview?days=${days}`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	// Users
	async listUsers(params?: { search?: string; role?: string; is_suspended?: boolean; page?: number; limit?: number }): Promise<{ users: AdminUser[]; total: number; page: number; limit: number }> {
		const query = new URLSearchParams();
		if (params?.search) query.set('search', params.search);
		if (params?.role) query.set('role', params.role);
		if (params?.is_suspended !== undefined) query.set('is_suspended', String(params.is_suspended));
		if (params?.page) query.set('page', String(params.page));
		if (params?.limit) query.set('limit', String(params.limit));

		const res = await fetch(`${this.baseUrl}/users?${query.toString()}`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	async getUserDetails(userId: string): Promise<AdminUserDetails> {
		const res = await fetch(`${this.baseUrl}/users/${userId}`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	async suspendUser(userId: string, reason: string): Promise<{ success: boolean; message: string }> {
		const res = await fetch(`${this.baseUrl}/users/${userId}/suspend`, {
			method: 'POST',
			headers: this.getHeaders(),
			body: JSON.stringify({ reason })
		});
		return this.handleResponse(res);
	}

	async reactivateUser(userId: string): Promise<{ success: boolean; message: string }> {
		const res = await fetch(`${this.baseUrl}/users/${userId}/reactivate`, {
			method: 'POST',
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	async changeUserRole(userId: string, role: string, reason?: string): Promise<{ success: boolean; message: string }> {
		const res = await fetch(`${this.baseUrl}/users/${userId}/role`, {
			method: 'POST',
			headers: this.getHeaders(),
			body: JSON.stringify({ role, reason })
		});
		return this.handleResponse(res);
	}

	async revokeUserSessions(userId: string): Promise<{ success: boolean; revoked_tokens_count: number }> {
		const res = await fetch(`${this.baseUrl}/users/${userId}/revoke-sessions`, {
			method: 'POST',
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	// Projects
	async listProjects(params?: { search?: string; user_id?: string; page?: number; limit?: number }): Promise<{ projects: AdminProject[]; total: number; page: number; limit: number }> {
		const query = new URLSearchParams();
		if (params?.search) query.set('search', params.search);
		if (params?.user_id) query.set('user_id', params.user_id);
		if (params?.page) query.set('page', String(params.page));
		if (params?.limit) query.set('limit', String(params.limit));

		const res = await fetch(`${this.baseUrl}/projects?${query.toString()}`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	// Media
	async listMedia(params?: { search?: string; media_type?: string; user_id?: string; unreferenced_only?: boolean; page?: number; limit?: number }): Promise<{ media: AdminMediaAsset[]; total: number; page: number; limit: number }> {
		const query = new URLSearchParams();
		if (params?.search) query.set('search', params.search);
		if (params?.media_type) query.set('media_type', params.media_type);
		if (params?.user_id) query.set('user_id', params.user_id);
		if (params?.unreferenced_only) query.set('unreferenced_only', 'true');
		if (params?.page) query.set('page', String(params.page));
		if (params?.limit) query.set('limit', String(params.limit));

		const res = await fetch(`${this.baseUrl}/media?${query.toString()}`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	async cleanupOrphanedMedia(confirmCleanup: boolean): Promise<{ success: boolean; message: string; deleted_count: number; reclaimed_bytes: number }> {
		const res = await fetch(`${this.baseUrl}/media/cleanup-orphaned`, {
			method: 'POST',
			headers: this.getHeaders(),
			body: JSON.stringify({ confirm_cleanup: confirmCleanup })
		});
		return this.handleResponse(res);
	}

	// Renders
	async listRenders(params?: { status?: string; user_id?: string; page?: number; limit?: number }): Promise<{ renders: AdminRenderJob[]; total: number; page: number; limit: number }> {
		const query = new URLSearchParams();
		if (params?.status) query.set('status', params.status);
		if (params?.user_id) query.set('user_id', params.user_id);
		if (params?.page) query.set('page', String(params.page));
		if (params?.limit) query.set('limit', String(params.limit));

		const res = await fetch(`${this.baseUrl}/renders?${query.toString()}`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	async retryRender(renderId: string): Promise<{ success: boolean; message: string }> {
		const res = await fetch(`${this.baseUrl}/renders/${renderId}/retry`, {
			method: 'POST',
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	async cancelRender(renderId: string): Promise<{ success: boolean; message: string }> {
		const res = await fetch(`${this.baseUrl}/renders/${renderId}/cancel`, {
			method: 'POST',
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	// AI Services
	async getAIServices(): Promise<AIServiceConfig[]> {
		const res = await fetch(`${this.baseUrl}/ai-services`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	async updateAIService(capabilityId: string, payload: Partial<AIServiceConfig>): Promise<AIServiceConfig> {
		const res = await fetch(`${this.baseUrl}/ai-services/${capabilityId}`, {
			method: 'PUT',
			headers: this.getHeaders(),
			body: JSON.stringify(payload)
		});
		return this.handleResponse(res);
	}

	// Feature Flags
	async getFeatureFlags(): Promise<FeatureFlag[]> {
		const res = await fetch(`${this.baseUrl}/feature-flags`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	async createOrUpdateFeatureFlag(key: string, payload: Partial<FeatureFlag>): Promise<FeatureFlag> {
		const res = await fetch(`${this.baseUrl}/feature-flags/${key}`, {
			method: 'POST',
			headers: this.getHeaders(),
			body: JSON.stringify(payload)
		});
		return this.handleResponse(res);
	}

	// Maintenance
	async getMaintenanceStatus(): Promise<MaintenanceStatus> {
		const res = await fetch(`${this.baseUrl}/maintenance`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	async setMaintenanceMode(isMaintenance: boolean, reason?: string, disabledServices?: string[]): Promise<MaintenanceStatus> {
		const res = await fetch(`${this.baseUrl}/maintenance`, {
			method: 'POST',
			headers: this.getHeaders(),
			body: JSON.stringify({
				is_maintenance_mode: isMaintenance,
				reason,
				disabled_services: disabledServices
			})
		});
		return this.handleResponse(res);
	}

	// Health
	async checkSystemHealth(): Promise<SystemHealth> {
		const res = await fetch(`${this.baseUrl}/health`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}

	// Audit Logs
	async listAuditLogs(params?: { actor_id?: string; action?: string; target_resource?: string; page?: number; limit?: number }): Promise<{ logs: AdminAuditLog[]; total: number; page: number; limit: number }> {
		const query = new URLSearchParams();
		if (params?.actor_id) query.set('actor_id', params.actor_id);
		if (params?.action) query.set('action', params.action);
		if (params?.target_resource) query.set('target_resource', params.target_resource);
		if (params?.page) query.set('page', String(params.page));
		if (params?.limit) query.set('limit', String(params.limit));

		const res = await fetch(`${this.baseUrl}/audit-logs?${query.toString()}`, {
			headers: this.getHeaders()
		});
		return this.handleResponse(res);
	}
}

export const adminClient = new AdminClient();
