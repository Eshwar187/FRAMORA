import { AuthClient } from '$lib/api/authClient';
import type { User, LoginRequest, RegisterRequest } from '$lib/types/auth';

class AuthStore {
	user = $state<User | null>(null);
	accessToken = $state<string | null>(null);
	isLoading = $state(true);
	isInitialized = $state(false);
	error = $state<string | null>(null);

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
	 * Initializes session on client load.
	 */
	async init(): Promise<void> {
		if (this.isInitialized) return;
		this.isLoading = true;
		this.error = null;

		try {
			const session = await AuthClient.getSession();
			this.user = session.user;
			this.accessToken = session.access_token;
		} catch (err: any) {
			this.user = null;
			this.accessToken = null;
			this.error = err?.message || 'Failed to initialize session.';
		} finally {
			this.isLoading = false;
			this.isInitialized = true;
		}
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
	 * End current session and invalidate tokens.
	 */
	async logout(): Promise<void> {
		this.isLoading = true;
		try {
			await AuthClient.logout(this.accessToken);
		} finally {
			this.user = null;
			this.accessToken = null;
			this.isLoading = false;
			this.error = null;
		}
	}

	/**
	 * Ensure an active, valid access token is returned.
	 * Performs automatic refresh if token is absent but HttpOnly cookie is valid.
	 */
	async getValidAccessToken(): Promise<string | null> {
		if (this.accessToken) {
			return this.accessToken;
		}

		try {
			const token = await AuthClient.refresh();
			this.accessToken = token;
			return token;
		} catch {
			this.user = null;
			this.accessToken = null;
			return null;
		}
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
}

export const auth = new AuthStore();
