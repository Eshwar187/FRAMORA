import type {
	User,
	RegisterRequest,
	LoginRequest,
	LoginResponse,
	ForgotPasswordResponse,
	ValidateResetTokenResponse,
	ResetPasswordRequest,
	UserPreferences,
	AccountSecurityInfo,
	AuthoritativeStorage,
	UpdateProfilePayload,
	ChangePasswordPayload,
	DeleteAccountPayload
} from '$lib/types/auth';

import { API_BASE_URL } from '$lib/config/api';

const API_BASE = API_BASE_URL;

/**
 * Authentication Client
 * Interacts with SvelteKit /api/auth endpoints which handle HttpOnly cookie rotation,
 * CSRF mitigation, and proxying to the FastAPI backend.
 */
export class AuthClient {
	/**
	 * Register a new user account.
	 */
	static async register(payload: RegisterRequest): Promise<User> {
		const res = await fetch('/api/auth/register', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Registration failed.');
		}
		return data;
	}

	/**
	 * Authenticate user credentials and establish session.
	 */
	static async login(payload: LoginRequest): Promise<LoginResponse> {
		const res = await fetch('/api/auth/login', {
			method: 'POST',
			credentials: 'same-origin',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Authentication failed.');
		}
		return data;
	}

	/**
	 * Retrieve active session and user from HttpOnly cookie.
	 */
	static async getSession(): Promise<{ user: User | null; access_token: string | null }> {
		try {
			const res = await fetch('/api/auth/session', {
				credentials: 'same-origin'
			});
			if (!res.ok) {
				return { user: null, access_token: null };
			}
			return await res.json();
		} catch {
			return { user: null, access_token: null };
		}
	}

	/**
	 * Explicitly refresh the access token using the HttpOnly cookie.
	 */
	static async refresh(): Promise<string> {
		const res = await fetch('/api/auth/refresh', {
			method: 'POST',
			credentials: 'same-origin',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({})
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || 'Session refresh expired.');
		}
		return data.access_token;
	}

	/**
	 * Terminate session and invalidate server-side tokens.
	 */
	static async logout(accessToken?: string | null): Promise<void> {
		const headers: Record<string, string> = {
			'Content-Type': 'application/json'
		};
		if (accessToken) {
			headers['Authorization'] = `Bearer ${accessToken}`;
		}

		await fetch('/api/auth/logout', {
			method: 'POST',
			credentials: 'same-origin',
			headers
		});
	}

	/**
	 * Request a password reset instructions link.
	 */
	static async forgotPassword(email: string): Promise<ForgotPasswordResponse> {
		const res = await fetch('/api/auth/forgot-password', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ email })
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Password reset request failed.');
		}
		return data;
	}

	/**
	 * Verify if a password reset token is valid.
	 */
	static async validateResetToken(token: string): Promise<ValidateResetTokenResponse> {
		const res = await fetch('/api/auth/validate-reset-token', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ token })
		});

		const data = await res.json();
		if (!res.ok) {
			return { valid: false, message: data.detail || 'Invalid or expired token.' };
		}
		return data;
	}

	/**
	 * Reset password using validated token.
	 */
	static async resetPassword(payload: ResetPasswordRequest): Promise<{ message: string }> {
		const res = await fetch('/api/auth/reset-password', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(payload)
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Failed to reset password.');
		}
		return data;
	}

	/**
	 * Update creator/studio name and metadata.
	 */
	static async updateProfile(payload: UpdateProfilePayload, token?: string | null): Promise<User> {
		const headers: Record<string, string> = { 'Content-Type': 'application/json' };
		if (token) headers['Authorization'] = `Bearer ${token}`;

		const res = await fetch(`${API_BASE}/api/auth/profile`, {
			method: 'PATCH',
			headers,
			body: JSON.stringify(payload)
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Failed to update profile.');
		}
		return data;
	}

	/**
	 * Change password after verifying current credentials.
	 */
	static async changePassword(payload: ChangePasswordPayload, token?: string | null): Promise<{ message: string }> {
		const headers: Record<string, string> = { 'Content-Type': 'application/json' };
		if (token) headers['Authorization'] = `Bearer ${token}`;

		const res = await fetch(`${API_BASE}/api/auth/change-password`, {
			method: 'POST',
			headers,
			body: JSON.stringify(payload)
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Password update failed.');
		}
		return data;
	}

	/**
	 * Revoke all active sessions across devices.
	 */
	static async revokeAllSessions(token?: string | null): Promise<{ message: string }> {
		const headers: Record<string, string> = { 'Content-Type': 'application/json' };
		if (token) headers['Authorization'] = `Bearer ${token}`;

		const res = await fetch(`${API_BASE}/api/auth/revoke-all-sessions`, {
			method: 'POST',
			headers
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Failed to revoke sessions.');
		}
		return data;
	}

	/**
	 * Retrieve security metrics and session telemetry.
	 */
	static async getSecurityInfo(token?: string | null): Promise<AccountSecurityInfo> {
		const headers: Record<string, string> = {};
		if (token) headers['Authorization'] = `Bearer ${token}`;

		const res = await fetch(`${API_BASE}/api/auth/security`, {
			headers
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Failed to retrieve security info.');
		}
		return data;
	}

	/**
	 * Retrieve persisted preferences merged with defaults.
	 */
	static async getPreferences(token?: string | null): Promise<UserPreferences> {
		const headers: Record<string, string> = {};
		if (token) headers['Authorization'] = `Bearer ${token}`;

		const res = await fetch(`${API_BASE}/api/auth/preferences`, {
			headers
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Failed to retrieve preferences.');
		}
		return data;
	}

	/**
	 * Update and persist studio & editor preferences.
	 */
	static async updatePreferences(
		preferences: Partial<UserPreferences>,
		token?: string | null
	): Promise<UserPreferences> {
		const headers: Record<string, string> = { 'Content-Type': 'application/json' };
		if (token) headers['Authorization'] = `Bearer ${token}`;

		const res = await fetch(`${API_BASE}/api/auth/preferences`, {
			method: 'PATCH',
			headers,
			body: JSON.stringify({ preferences })
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Failed to update preferences.');
		}
		return data;
	}

	/**
	 * Fetch authoritative storage usage calculations.
	 */
	static async getAuthoritativeStorage(token?: string | null): Promise<AuthoritativeStorage> {
		const headers: Record<string, string> = {};
		if (token) headers['Authorization'] = `Bearer ${token}`;

		const res = await fetch(`${API_BASE}/api/auth/storage`, {
			headers
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Failed to retrieve storage metrics.');
		}
		return data;
	}

	/**
	 * Safely deactivate account and revoke access.
	 */
	static async deleteAccount(payload: DeleteAccountPayload, token?: string | null): Promise<{ message: string }> {
		const headers: Record<string, string> = { 'Content-Type': 'application/json' };
		if (token) headers['Authorization'] = `Bearer ${token}`;

		const res = await fetch(`${API_BASE}/api/auth/account/delete`, {
			method: 'POST',
			headers,
			body: JSON.stringify(payload)
		});

		const data = await res.json();
		if (!res.ok) {
			throw new Error(data.detail || data.message || 'Failed to deactivate account.');
		}
		return data;
	}
}
