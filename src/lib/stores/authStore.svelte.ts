import { goto } from '$app/navigation';
import { AuthClient } from '$lib/api/authClient';
import type {
	User,
	LoginRequest,
	RegisterRequest,
	UserPreferences,
	AccountSecurityInfo,
	AuthoritativeStorage,
	UpdateProfilePayload,
	ChangePasswordPayload,
	DeleteAccountPayload
} from '$lib/types/auth';

class AuthStore {
	user = $state<User | null>(null);
	accessToken = $state<string | null>(null);
	preferences = $state<UserPreferences | null>(null);
	security = $state<AccountSecurityInfo | null>(null);
	storageMetrics = $state<AuthoritativeStorage | null>(null);
	isLoading = $state(true);
	isInitialized = $state(false);
	error = $state<string | null>(null);
	private initPromise: Promise<void> | null = null;
	private refreshPromise: Promise<string | null> | null = null;
	private tokenEpoch = 0;

	// Derived state
	isAuthenticated = $derived(!!this.user);

	userInitials = $derived.by(() => {
		if (!this.user) return 'FR';
		if (this.user.full_name) {
			const parts = this.user.full_name.trim().split(/\s+/);
			if (parts.length >= 2) {
				return (parts[0][0] + parts[1][0]).toUpperCase();
			}
			return parts[0].slice(0, 2).toUpperCase();
		}
		return this.user.email.slice(0, 2).toUpperCase();
	});

	storageQuotaFormatted = $derived.by(() => {
		if (!this.user) return '0 GB';
		const gb = (this.user.storage_quota_bytes / (1024 * 1024 * 1024)).toFixed(1);
		return `${gb} GB`;
	});

	storageUsedFormatted = $derived.by(() => {
		if (!this.user) return '0 MB';
		const mb = (this.user.used_storage_bytes / (1024 * 1024)).toFixed(1);
		if (Number(mb) > 1024) {
			return `${(Number(mb) / 1024).toFixed(2)} GB`;
		}
		return `${mb} MB`;
	});

	/**
	 * Initializes session on client load (deduplicated across concurrent callers).
	 */
	async init(): Promise<void> {
		if (this.isInitialized) return;
		if (this.initPromise) return this.initPromise;

		this.isLoading = true;
		this.error = null;
		const startEpoch = this.tokenEpoch;

		this.initPromise = (async () => {
			try {
				const session = await AuthClient.getSession();
				if (this.tokenEpoch === startEpoch) {
					this.user = session.user;
					this.accessToken = session.access_token;
					this.tokenEpoch++;
				}
				if (this.user) {
					this.loadPreferences().catch(() => {});
				}
			} catch (err: any) {
				if (this.tokenEpoch === startEpoch) {
					this.user = null;
					this.accessToken = null;
				}
				this.error = err?.message || 'Failed to initialize session.';
			} finally {
				this.isLoading = false;
				this.isInitialized = true;
				this.initPromise = null;
			}
		})();

		return this.initPromise;
	}

	/**
	 * Log in with email and password.
	 */
	async login(credentials: LoginRequest): Promise<void> {
		this.isLoading = true;
		this.error = null;

		try {
			const response = await AuthClient.login(credentials);
			this.accessToken = response.access_token;
			this.user = response.user || null;
			this.tokenEpoch++;
			this.isInitialized = true;
			if (this.user) {
				this.loadPreferences().catch(() => {});
			}
		} catch (err: any) {
			this.error = err?.message || 'Invalid email or password.';
			throw err;
		} finally {
			this.isLoading = false;
		}
	}

	/**
	 * Register a new user account.
	 */
	async register(credentials: RegisterRequest): Promise<void> {
		this.isLoading = true;
		this.error = null;

		try {
			await AuthClient.register(credentials);
			// Auto-login after successful registration
			await this.login({
				email: credentials.email,
				password: credentials.password
			});
		} catch (err: any) {
			this.error = err?.message || 'Registration failed.';
			throw err;
		} finally {
			this.isLoading = false;
		}
	}

	/**
	 * End current session, invalidate server tokens, clear local state, and redirect if on a protected route.
	 */
	async logout(redirectTo?: string): Promise<void> {
		this.isLoading = true;
		try {
			await AuthClient.logout(this.accessToken);
		} finally {
			this.user = null;
			this.accessToken = null;
			this.preferences = null;
			this.security = null;
			this.storageMetrics = null;
			this.tokenEpoch++;
			this.isLoading = false;
			this.error = null;
			if (typeof window !== 'undefined') {
				try {
					localStorage.removeItem('framora_current_project_id');
				} catch {}
				const target = redirectTo ?? (
					['/editor', '/workspace', '/review', '/captions', '/export', '/exports', '/ingest', '/media', '/settings', '/admin']
						.some((p) => window.location.pathname === p || window.location.pathname.startsWith(`${p}/`))
						? '/login'
						: undefined
				);
				if (target) {
					goto(target);
				}
			}
		}
	}

	/**
	 * Forces a single deduplicated access-token refresh via the HttpOnly refresh cookie.
	 * Prevents older in-flight responses from overwriting a newer tokenEpoch.
	 */
	async forceRefreshAccessToken(): Promise<string | null> {
		if (this.refreshPromise) {
			return this.refreshPromise;
		}
		if (!this.isInitialized) {
			await this.init();
			if (this.accessToken) {
				return this.accessToken;
			}
		}
		const startEpoch = ++this.tokenEpoch;
		this.accessToken = null;
		this.refreshPromise = (async () => {
			try {
				const token = await AuthClient.refresh();
				if (this.tokenEpoch === startEpoch) {
					this.accessToken = token;
					this.tokenEpoch++;
				}
				return this.accessToken;
			} catch {
				if (this.tokenEpoch === startEpoch) {
					this.user = null;
					this.accessToken = null;
				}
				return null;
			} finally {
				this.refreshPromise = null;
			}
		})();
		return this.refreshPromise;
	}

	/**
	 * Ensure an active, valid access token is returned.
	 * Awaits initial session hydration first so /api/auth/session and /api/auth/refresh never race.
	 */
	async getValidAccessToken(): Promise<string | null> {
		if (!this.isInitialized) {
			await this.init();
		}
		if (this.accessToken) {
			return this.accessToken;
		}
		return this.forceRefreshAccessToken();
	}

	/**
	 * Manually updates user state (e.g. after storage update).
	 */
	setUser(user: User | null): void {
		this.user = user;
	}

	clearError(): void {
		this.error = null;
	}

	/**
	 * Fetch and cache user preferences.
	 */
	async loadPreferences(): Promise<UserPreferences | null> {
		try {
			const token = await this.getValidAccessToken();
			const prefs = await AuthClient.getPreferences(token);
			this.preferences = prefs;
			return prefs;
		} catch (err: any) {
			console.error('Failed to load user preferences:', err);
			return null;
		}
	}

	/**
	 * Persist updated preferences and update local state.
	 */
	async savePreferences(partial: Partial<UserPreferences>): Promise<UserPreferences> {
		const token = await this.getValidAccessToken();
		const updated = await AuthClient.updatePreferences(partial, token);
		this.preferences = updated;
		return updated;
	}

	/**
	 * Fetch security information and session counts.
	 */
	async loadSecurityInfo(): Promise<AccountSecurityInfo | null> {
		try {
			const token = await this.getValidAccessToken();
			const sec = await AuthClient.getSecurityInfo(token);
			this.security = sec;
			return sec;
		} catch (err: any) {
			console.error('Failed to load security info:', err);
			return null;
		}
	}

	/**
	 * Fetch authoritative storage utilization calculations.
	 */
	async loadAuthoritativeStorage(): Promise<AuthoritativeStorage | null> {
		try {
			const token = await this.getValidAccessToken();
			const storage = await AuthClient.getAuthoritativeStorage(token);
			this.storageMetrics = storage;
			if (this.user) {
				this.user.used_storage_bytes = storage.total_used_bytes;
				this.user.storage_quota_bytes = storage.total_quota_bytes;
				this.user.storage_usage_percent = storage.percent_used;
			}
			return storage;
		} catch (err: any) {
			console.error('Failed to load authoritative storage:', err);
			return null;
		}
	}

	/**
	 * Update profile creator name and metadata.
	 */
	async updateProfile(payload: UpdateProfilePayload): Promise<User> {
		const token = await this.getValidAccessToken();
		const updatedUser = await AuthClient.updateProfile(payload, token);
		this.user = updatedUser;
		return updatedUser;
	}

	/**
	 * Change password after verifying current credentials.
	 */
	async changePassword(payload: ChangePasswordPayload): Promise<string> {
		const token = await this.getValidAccessToken();
		const res = await AuthClient.changePassword(payload, token);
		return res.message;
	}

	/**
	 * Revoke all active sessions across devices.
	 */
	async revokeAllSessions(): Promise<string> {
		const token = await this.getValidAccessToken();
		const res = await AuthClient.revokeAllSessions(token);
		await this.loadSecurityInfo();
		return res.message;
	}

	/**
	 * Deactivate account with password verification and phrase confirmation.
	 */
	async deleteAccount(payload: DeleteAccountPayload): Promise<string> {
		const token = await this.getValidAccessToken();
		const res = await AuthClient.deleteAccount(payload, token);
		await this.logout();
		return res.message;
	}
}

export const auth = new AuthStore();
