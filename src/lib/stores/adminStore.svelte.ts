/**
 * FRAMORA Phase 2K: Owner Control Center State Store
 * Svelte 5 Runes ($state, $derived)
 */

import {
	adminClient,
	type PlatformOverview,
	type AdminUser,
	type AdminProject,
	type AdminMediaAsset,
	type AdminRenderJob,
	type AIServiceConfig,
	type FeatureFlag,
	type MaintenanceStatus,
	type SystemHealth,
	type AdminAuditLog
} from '$lib/api/adminClient';

class AdminStore {
	// Active Navigation Section
	activeSection = $state<string>('overview');

	// High Level Status & Loading
	isLoading = $state<boolean>(false);
	error = $state<string | null>(null);
	successMessage = $state<string | null>(null);

	// Data States
	overview = $state<PlatformOverview | null>(null);
	users = $state<AdminUser[]>([]);
	usersTotal = $state<number>(0);
	usersPage = $state<number>(1);

	projects = $state<AdminProject[]>([]);
	projectsTotal = $state<number>(0);
	projectsPage = $state<number>(1);

	media = $state<AdminMediaAsset[]>([]);
	mediaTotal = $state<number>(0);
	mediaPage = $state<number>(1);

	renders = $state<AdminRenderJob[]>([]);
	rendersTotal = $state<number>(0);
	rendersPage = $state<number>(1);

	aiServices = $state<AIServiceConfig[]>([]);
	featureFlags = $state<FeatureFlag[]>([]);
	maintenance = $state<MaintenanceStatus | null>(null);
	health = $state<SystemHealth | null>(null);

	auditLogs = $state<AdminAuditLog[]>([]);
	auditLogsTotal = $state<number>(0);
	auditLogsPage = $state<number>(1);

	// Filters
	userSearch = $state<string>('');
	userRoleFilter = $state<string>('');
	projectSearch = $state<string>('');
	mediaSearch = $state<string>('');
	mediaTypeFilter = $state<string>('');
	renderStatusFilter = $state<string>('');

	// Action In Progress
	isActionBusy = $state<boolean>(false);

	// Helpers
	setSection(section: string) {
		this.activeSection = section;
		this.error = null;
		this.successMessage = null;
		this.loadSectionData(section);
	}

	clearMessages() {
		this.error = null;
		this.successMessage = null;
	}

	async loadSectionData(section: string = this.activeSection) {
		this.isLoading = true;
		this.error = null;
		try {
			switch (section) {
				case 'overview':
					this.overview = await adminClient.getOverview();
					this.health = await adminClient.checkSystemHealth();
					break;
				case 'users':
					await this.fetchUsers();
					break;
				case 'projects':
					await this.fetchProjects();
					break;
				case 'media':
					await this.fetchMedia();
					break;
				case 'renders':
					await this.fetchRenders();
					break;
				case 'ai':
					this.aiServices = await adminClient.getAIServices();
					break;
				case 'flags':
					this.featureFlags = await adminClient.getFeatureFlags();
					break;
				case 'maintenance':
					this.maintenance = await adminClient.getMaintenanceStatus();
					break;
				case 'health':
					this.health = await adminClient.checkSystemHealth();
					break;
				case 'audit':
					await this.fetchAuditLogs();
					break;
			}
		} catch (err: any) {
			this.error = err.message || 'Failed to load administrative section data.';
		} finally {
			this.isLoading = false;
		}
	}

	async fetchUsers(page = this.usersPage) {
		this.usersPage = page;
		const res = await adminClient.listUsers({
			search: this.userSearch || undefined,
			role: this.userRoleFilter || undefined,
			page,
			limit: 20
		});
		this.users = res.users;
		this.usersTotal = res.total;
	}

	async fetchProjects(page = this.projectsPage) {
		this.projectsPage = page;
		const res = await adminClient.listProjects({
			search: this.projectSearch || undefined,
			page,
			limit: 20
		});
		this.projects = res.projects;
		this.projectsTotal = res.total;
	}

	async fetchMedia(page = this.mediaPage, unreferencedOnly = false) {
		this.mediaPage = page;
		const res = await adminClient.listMedia({
			search: this.mediaSearch || undefined,
			media_type: this.mediaTypeFilter || undefined,
			unreferenced_only: unreferencedOnly,
			page,
			limit: 20
		});
		this.media = res.media;
		this.mediaTotal = res.total;
	}

	async fetchRenders(page = this.rendersPage) {
		this.rendersPage = page;
		const res = await adminClient.listRenders({
			status: this.renderStatusFilter || undefined,
			page,
			limit: 20
		});
		this.renders = res.renders;
		this.rendersTotal = res.total;
	}

	async fetchAuditLogs(page = this.auditLogsPage) {
		this.auditLogsPage = page;
		const res = await adminClient.listAuditLogs({
			page,
			limit: 25
		});
		this.auditLogs = res.logs;
		this.auditLogsTotal = res.total;
	}

	// Actions
	async suspendUser(userId: string, reason: string) {
		this.isActionBusy = true;
		this.error = null;
		try {
			const res = await adminClient.suspendUser(userId, reason);
			this.successMessage = res.message;
			await this.fetchUsers();
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}

	async reactivateUser(userId: string) {
		this.isActionBusy = true;
		this.error = null;
		try {
			const res = await adminClient.reactivateUser(userId);
			this.successMessage = res.message;
			await this.fetchUsers();
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}

	async changeUserRole(userId: string, role: string, reason?: string) {
		this.isActionBusy = true;
		this.error = null;
		try {
			const res = await adminClient.changeUserRole(userId, role, reason);
			this.successMessage = res.message;
			await this.fetchUsers();
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}

	async revokeUserSessions(userId: string) {
		this.isActionBusy = true;
		this.error = null;
		try {
			const res = await adminClient.revokeUserSessions(userId);
			this.successMessage = `Successfully revoked ${res.revoked_tokens_count} active sessions.`;
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}

	async cleanupOrphanedMedia(confirmCleanup: boolean) {
		this.isActionBusy = true;
		this.error = null;
		try {
			const res = await adminClient.cleanupOrphanedMedia(confirmCleanup);
			this.successMessage = `${res.message} Deleted: ${res.deleted_count}, Reclaimed: ${(res.reclaimed_bytes / (1024 * 1024)).toFixed(1)} MB`;
			await this.fetchMedia();
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}

	async retryRender(renderId: string) {
		this.isActionBusy = true;
		this.error = null;
		try {
			const res = await adminClient.retryRender(renderId);
			this.successMessage = res.message;
			await this.fetchRenders();
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}

	async cancelRender(renderId: string) {
		this.isActionBusy = true;
		this.error = null;
		try {
			const res = await adminClient.cancelRender(renderId);
			this.successMessage = res.message;
			await this.fetchRenders();
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}

	async toggleAIService(capabilityId: string, isEnabled: boolean) {
		this.isActionBusy = true;
		this.error = null;
		try {
			await adminClient.updateAIService(capabilityId, { is_enabled: isEnabled });
			this.aiServices = await adminClient.getAIServices();
			this.successMessage = `Updated capability ${capabilityId} enablement: ${isEnabled ? 'ENABLED' : 'DISABLED'}`;
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}

	async updateFeatureFlag(key: string, payload: Partial<FeatureFlag>) {
		this.isActionBusy = true;
		this.error = null;
		try {
			await adminClient.createOrUpdateFeatureFlag(key, payload);
			this.featureFlags = await adminClient.getFeatureFlags();
			this.successMessage = `Saved feature flag ${key}`;
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}

	async setMaintenance(isMaintenance: boolean, reason?: string) {
		this.isActionBusy = true;
		this.error = null;
		try {
			this.maintenance = await adminClient.setMaintenanceMode(isMaintenance, reason);
			this.successMessage = isMaintenance ? 'Platform entered MAINTENANCE MODE.' : 'Platform maintenance mode DEACTIVATED.';
		} catch (err: any) {
			this.error = err.message;
		} finally {
			this.isActionBusy = false;
		}
	}
}

export const adminStore = new AdminStore();
